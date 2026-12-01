"""Virtual room reservations, from booking to check-out (BR-09 to BR-17,
BR-25 to BR-38).

A reservation bundles one *virtual room* per booked room. Each virtual room
keeps one entry per reserved day in ``virtual_reserved``; entries move to
``converted`` (the stay consumed them), ``expired`` (the date passed before
check-in), ``refunded`` or ``forfeited`` (eviction).
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from typing import Any

from bson import ObjectId

from ..core import clock, validation
from ..core.db import db
from ..core.errors import conflict, invalid, not_found
from ..core.serialize import iso, pesos
from . import availability, payments
from .settings import get_settings

TERMINAL = ("checked_out", "early_departure", "evicted", "cancelled")
REBOOKING_PREMIUM_PCT = 20  # an expired day moves at 120% of its rate; 100% was already paid
MAX_QUANTITY = 5


# --------------------------------------------------------------------------- helpers
def load(reservation_id: Any, *, owner: ObjectId | None = None) -> dict:
    """Fetch a reservation or raise 404 (never 500 for a malformed id)."""
    oid = validation.object_id(reservation_id)
    doc = db().reservations.find_one({"_id": oid}) if oid else None
    if doc is None or (owner is not None and doc["user_id"] != owner):
        raise not_found("reservation_not_found", "Reservation not found")
    return doc


def _virtual_day_datetime(value: str | datetime) -> datetime:
    if isinstance(value, datetime):
        day = value.astimezone(timezone.utc).date() if value.tzinfo else value.date()
    else:
        day = date.fromisoformat(value)
    return datetime.combine(day, time.min, tzinfo=timezone.utc)


def _sync_virtual_days(reservation: dict) -> None:
    """Keep the per-night ownership ledger aligned with each virtual room."""
    days = reservation.setdefault("virtual_days", [])
    by_room_and_date = {}
    unlinked_days = {}
    for day in days:
        day_date = _virtual_day_datetime(day["date"])
        day["date"] = day_date
        index = day.get("virtual_room_index")
        if index is None:
            unlinked_days.setdefault((day["room_type_id"], day_date), []).append(day)
        else:
            by_room_and_date[(index, day_date)] = day
    states = (
        ("virtual_reserved", "reserved"),
        ("converted", "converted"),
        ("expired", "expired"),
        ("refunded", "refunded"),
        ("forfeited", "forfeited"),
    )
    for room in reservation.get("virtual_rooms", []):
        for field, status in states:
            for value in room.get(field, []):
                day_date = _virtual_day_datetime(value)
                key = (room["index"], day_date)
                day = by_room_and_date.get(key)
                if day is None:
                    candidates = unlinked_days.get((room["room_type_id"], day_date), [])
                    if candidates:
                        day = candidates.pop(0)
                        day["virtual_room_index"] = room["index"]
                        by_room_and_date[key] = day
                if day is None:
                    day = {
                        "date": day_date,
                        "virtual_room_index": room["index"],
                        "room_type_id": room["room_type_id"],
                        "price_cents": room["price_cents"],
                        "status": status,
                        "room_unit_id": None,
                    }
                    days.append(day)
                    by_room_and_date[key] = day
                day["status"] = status
                if status == "reserved":
                    day["room_unit_id"] = room.get("unit_id")
                elif status == "converted":
                    day["room_unit_id"] = day.get("room_unit_id") or room.get("unit_id")


def _mark_virtual_day(reservation: dict, room: dict, value: str, status: str) -> None:
    _sync_virtual_days(reservation)
    key = (room["index"], _virtual_day_datetime(value))
    for day in reservation["virtual_days"]:
        if (day.get("virtual_room_index"), _virtual_day_datetime(day["date"])) == key:
            day["status"] = status
            return


def save(reservation: dict) -> None:
    """Persist the reservation as it is in memory."""
    _sync_virtual_days(reservation)
    reservation["updated_at"] = clock.now()
    db().reservations.replace_one({"_id": reservation["_id"]}, reservation)


def derive_status(reservation: dict) -> str:
    """Reservation status from the states of its virtual rooms."""
    states = [room["state"] for room in reservation["virtual_rooms"]]
    if "checked_in" in states:
        return "checked_in"
    if all(state in TERMINAL for state in states):
        if "evicted" in states:
            return "evicted"
        if "early_departure" in states:
            return "early_departure"
        if all(state == "cancelled" for state in states):
            return "cancelled"
        return "checked_out"
    return "reserved"


def virtual_status(room: dict) -> str:
    """Status names from ``docs/domain/rooms-and-pricing.md`` section 3.3."""
    if room["state"] == "cancelled":
        return "cancelled"
    if room["state"] == "reserved":
        return "expired" if room["expired"] and not room["virtual_reserved"] else "active"
    if room["virtual_reserved"]:
        return "partially_converted" if room["converted"] else "active"
    return "converted"


def bump(actor: dict, **metrics: int) -> None:
    """Increase work metrics of a staff member (BR-21). Admins have no profile."""
    if actor.get("staff") is None:
        return
    db().users.update_one(
        {"_id": actor["_id"], "staff": {"$type": "object"}},
        {"$inc": {f"staff.metrics.{name}": value for name, value in metrics.items()}},
    )


def _room(reservation: dict, index: Any) -> dict:
    number = validation.integer(index, "invalid_virtual_room", "Virtual room must be a number", minimum=0)
    for room in reservation["virtual_rooms"]:
        if room["index"] == number:
            return room
    raise not_found("virtual_room_not_found", "Virtual room not found")


def serialize(reservation: dict) -> dict:
    """JSON shape of a reservation."""
    rooms = []
    for room in reservation["virtual_rooms"]:
        rooms.append(
            {
                **{
                    key: room.get(key)
                    for key in (
                        "index",
                        "room_type_id",
                        "price_cents",
                        "state",
                        "virtual_reserved",
                        "converted",
                        "expired",
                        "refunded",
                        "forfeited",
                        "unit_id",
                    )
                },
                "forfeited": room.get("forfeited", []),
                "price": pesos(room["price_cents"]),
                "virtual_status": virtual_status(room),
                "checked_in_at": iso(room.get("checked_in_at")),
                "checked_out_at": iso(room.get("checked_out_at")),
            }
        )
    return {
        "id": str(reservation["_id"]),
        "user_id": str(reservation["user_id"]),
        "status": reservation["status"],
        "check_in": reservation["check_in"],
        "check_out": reservation["check_out"],
        "nights": reservation["nights"],
        "guests": reservation["guests"],
        "rooms_count": reservation["rooms_count"],
        "virtual_rooms": rooms,
        "total_cents": reservation["total_cents"],
        "total": pesos(reservation["total_cents"]),
        "paid_cents": reservation["paid_cents"],
        "paid": pesos(reservation["paid_cents"]),
        "refunded_cents": reservation["refunded_cents"],
        "refunded": pesos(reservation["refunded_cents"]),
        "payment_status": reservation["payment_status"],
        "capture_on": reservation["capture_on"],
        "card_id": str(reservation["card_id"]),
        "cancelled_at": iso(reservation.get("cancelled_at")),
        "created_at": iso(reservation["created_at"]),
    }


# --------------------------------------------------------------------------- daily sync
def sync(reservation: dict) -> dict:
    """Apply what the passing of days does (BR-26, BR-28) and capture due payments.

    * before check-in, a reserved day that passed expires (only that day);
    * after check-in, each stay day up to today is consumed (converted);
    * the card is charged on ``check_in - 1 day``.
    """
    if reservation["status"] not in ("reserved", "checked_in"):
        return reservation
    today = clock.today().isoformat()
    changed = False
    for room in reservation["virtual_rooms"]:
        if room["state"] == "reserved":
            past = [day for day in room["virtual_reserved"] if day < today]
            if past:
                room["virtual_reserved"] = [d for d in room["virtual_reserved"] if d >= today]
                room["expired"] = sorted(room["expired"] + past)
                changed = True
        elif room["state"] == "checked_in":
            due = [day for day in room["virtual_reserved"] if day <= today]
            if due:
                room["virtual_reserved"] = [d for d in room["virtual_reserved"] if d > today]
                room["converted"] = sorted(room["converted"] + due)
                changed = True
    if payments.capture_if_due(reservation, clock.today()):
        changed = True
    if changed:
        save(reservation)
    return reservation


def sync_all() -> int:
    """Run ``sync`` over every active reservation. Returns how many changed."""
    count = 0
    for reservation in list(db().reservations.find({"status": {"$in": ["reserved", "checked_in"]}})):
        before = reservation["updated_at"]
        sync(reservation)
        count += reservation["updated_at"] != before
    return count


# --------------------------------------------------------------------------- booking
def _parse_items(raw: Any) -> list[dict]:
    if not isinstance(raw, list) or not raw:
        raise invalid("rooms_required", "Choose at least one room")
    merged: dict[str, int] = {}
    for item in raw:
        if not isinstance(item, dict) or not isinstance(item.get("room_type_id"), str):
            raise invalid("invalid_rooms", "Each room needs a room_type_id")
        quantity = validation.integer(
            item.get("quantity", 1),
            "invalid_rooms",
            "Quantity must be between 1 and 5",
            minimum=1,
            maximum=MAX_QUANTITY,
        )
        merged[item["room_type_id"]] = merged.get(item["room_type_id"], 0) + quantity
    return [{"room_type_id": key, "quantity": value} for key, value in merged.items()]


def _check_card(user: dict, card_id: Any) -> dict:
    if card_id in (None, ""):
        raise invalid("card_required", "A payment card is required")
    oid = validation.object_id(card_id)
    card = db().payment_cards.find_one({"_id": oid, "user_id": user["_id"]}) if oid else None
    if card is None:
        raise invalid("card_not_found", "Payment card not found")
    today = clock.today()
    if (card["exp_year"], card["exp_month"]) < (today.year, today.month):
        raise invalid("card_expired", "The payment card has expired")
    return card


def create(user: dict, data: dict) -> dict:
    """Book virtual rooms (BR-02 to BR-05, BR-09, BR-10, BR-15)."""
    items = _parse_items(data.get("rooms"))
    total_rooms = sum(item["quantity"] for item in items)
    start, end = availability.parse_stay(data.get("check_in"), data.get("check_out"))
    guests, _ = availability.check_party(data.get("guests", 1), total_rooms)
    card = _check_card(user, data.get("card_id"))

    types = {
        doc["_id"]: doc
        for doc in db().room_types.find({"_id": {"$in": [item["room_type_id"] for item in items]}, "active": True})
    }
    missing = [item["room_type_id"] for item in items if item["room_type_id"] not in types]
    if missing:
        raise not_found("room_not_found", "Room not found")
    if sum(types[i["room_type_id"]].get("max_guests", 2) * i["quantity"] for i in items) < guests:
        raise invalid("capacity_exceeded", "The selected rooms cannot hold that many guests")

    days = clock.date_range(start, end)
    for item in items:
        if availability.remaining(item["room_type_id"], days) < item["quantity"]:
            raise conflict(
                "room_unavailable", f"Not enough {types[item['room_type_id']]['name']} rooms for those dates"
            )

    now = clock.now()
    virtual_rooms = []
    for item in items:
        for _ in range(item["quantity"]):
            virtual_rooms.append(
                {
                    "index": len(virtual_rooms),
                    "room_type_id": item["room_type_id"],
                    "price_cents": types[item["room_type_id"]]["price_cents"],
                    "state": "reserved",
                    "virtual_reserved": [day.isoformat() for day in days],
                    "converted": [],
                    "expired": [],
                    "refunded": [],
                    "forfeited": [],
                    "unit_id": None,
                    "checked_in_at": None,
                    "checked_out_at": None,
                }
            )
    reservation = {
        "_id": ObjectId(),
        "user_id": user["_id"],
        "status": "reserved",
        "check_in": start.isoformat(),
        "check_out": end.isoformat(),
        "nights": len(days),
        "guests": guests,
        "rooms_count": total_rooms,
        "virtual_rooms": virtual_rooms,
        "total_cents": sum(room["price_cents"] for room in virtual_rooms) * len(days),
        "paid_cents": 0,
        "refunded_cents": 0,
        "payment_status": "authorized",
        "card_id": card["_id"],
        "capture_on": (start - timedelta(days=1)).isoformat(),
        "cancelled_at": None,
        "created_at": now,
        "updated_at": now,
    }
    _sync_virtual_days(reservation)
    payments.record(reservation, "authorization", reservation["total_cents"], "Card authorized at booking")
    payments.capture_if_due(reservation, clock.today())
    db().reservations.insert_one(reservation)
    return reservation


# --------------------------------------------------------------------------- client actions
def cancel(reservation: dict) -> dict:
    """Cancel before check-in (BR-16, BR-17, BR-29)."""
    sync(reservation)
    if reservation["status"] != "reserved" or any(r["state"] != "reserved" for r in reservation["virtual_rooms"]):
        raise conflict("not_cancellable", "This reservation can no longer be cancelled")
    settings = get_settings()
    today = clock.today()
    free_until = date.fromisoformat(reservation["check_in"]) - timedelta(days=1)
    if today <= free_until:
        if reservation["payment_status"] == "authorized":
            payments.record(reservation, "void", reservation["total_cents"], "Cancelled at least 1 day before check-in")
            reservation["payment_status"] = "voided"
        else:
            payments.record(reservation, "refund", reservation["paid_cents"], "Full refund (BR-16)")
        for room in reservation["virtual_rooms"]:
            room["refunded"] = sorted(room["refunded"] + room["virtual_reserved"])
            room["virtual_reserved"] = []
    else:
        refund = 0
        for room in reservation["virtual_rooms"]:
            refund += payments.percent_of(
                len(room["virtual_reserved"]), room["price_cents"], settings["non_expired_refund_pct"]
            )
            refund += payments.percent_of(len(room["expired"]), room["price_cents"], settings["expired_refund_pct"])
            room["refunded"] = sorted(room["refunded"] + room["virtual_reserved"] + room["expired"])
            room["virtual_reserved"], room["expired"] = [], []
        payments.record(reservation, "refund", refund, "Late cancellation (BR-17, BR-29)")
    for room in reservation["virtual_rooms"]:
        room["state"] = "cancelled"
    reservation["status"] = "cancelled"
    reservation["cancelled_at"] = clock.now()
    save(reservation)
    return reservation


def reschedule(reservation: dict, data: dict) -> dict:
    """Free date change one or more days before check-in (BR-30, BR-31)."""
    sync(reservation)
    if reservation["status"] != "reserved" or any(r["state"] != "reserved" for r in reservation["virtual_rooms"]):
        raise conflict("date_change_not_allowed", "Only untouched reservations can change dates")
    if clock.today() > date.fromisoformat(reservation["check_in"]) - timedelta(days=1):
        raise conflict("date_change_not_allowed", "Dates can only be changed at least 1 day before check-in")
    if any(room["expired"] for room in reservation["virtual_rooms"]):
        raise conflict("date_change_not_allowed", "Use the expired-day rebooking for expired days")
    start, end = availability.parse_stay(data.get("check_in"), data.get("check_out"))
    if (end - start).days != reservation["nights"]:
        raise invalid("nights_must_match", "The number of nights cannot change in a free date change")
    days = clock.date_range(start, end)
    needed: dict[str, int] = {}
    for room in reservation["virtual_rooms"]:
        needed[room["room_type_id"]] = needed.get(room["room_type_id"], 0) + 1
    for type_id, quantity in needed.items():
        if availability.remaining(type_id, days, exclude=reservation["_id"]) < quantity:
            raise conflict("room_unavailable", "Not enough rooms for the new dates")
    for room in reservation["virtual_rooms"]:
        for old_day in room["virtual_reserved"]:
            _mark_virtual_day(reservation, room, old_day, "rebooked")
    for room in reservation["virtual_rooms"]:
        room["virtual_reserved"] = [day.isoformat() for day in days]
    reservation["check_in"], reservation["check_out"] = start.isoformat(), end.isoformat()
    reservation["capture_on"] = (start - timedelta(days=1)).isoformat()
    payments.capture_if_due(reservation, clock.today())
    save(reservation)
    return reservation


def rebook_expired(reservation: dict, data: dict) -> dict:
    """Move one expired day to another date at 120% of its rate (BR-28, BR-30, BR-32)."""
    sync(reservation)
    room = _room(reservation, data.get("virtual_room", 0))
    old = validation.iso_date(data.get("from_date"), "from_date_required", "invalid_from_date", "From date").isoformat()
    new_day = validation.iso_date(data.get("to_date"), "to_date_required", "invalid_to_date", "To date")
    if reservation["status"] not in ("reserved", "checked_in") or room["state"] != "reserved":
        raise conflict("rebooking_not_allowed", "This virtual room cannot be rebooked")
    if old not in room["expired"]:
        raise conflict("day_not_expired", "Only expired days can be moved (BR-30)")
    if new_day < max(clock.today(), date.fromisoformat(reservation["check_in"])):
        raise invalid("invalid_to_date", "The new date must be today or later and not before check-in")
    if (new_day - clock.today()).days > 365:
        raise invalid("invalid_to_date", "The new date is too far away")
    new = new_day.isoformat()
    if new in room["virtual_reserved"] or new in room["converted"] or new in room["expired"]:
        raise conflict("day_already_booked", "That date is already part of this virtual room")
    if availability.remaining(room["room_type_id"], [new_day]) < 1:
        raise conflict("room_unavailable", "No rooms of this type are available on that date")
    fee = payments.percent_of(1, room["price_cents"], REBOOKING_PREMIUM_PCT)
    payments.record(reservation, "rebooking_fee", fee, f"Rebooked {old} to {new} at 120%")
    _mark_virtual_day(reservation, room, old, "rebooked")
    room["expired"].remove(old)
    room["virtual_reserved"] = sorted(room["virtual_reserved"] + [new])
    reservation["total_cents"] += fee
    if new >= reservation["check_out"]:
        reservation["check_out"] = (new_day + timedelta(days=1)).isoformat()
    save(reservation)
    return reservation


# --------------------------------------------------------------------------- staff actions
def _assignable(unit_id: Any) -> dict:
    if not isinstance(unit_id, str) or not unit_id.strip():
        raise invalid("room_unit_required", "Room number is required")
    unit = db().room_units.find_one({"_id": unit_id.strip()})
    if unit is None:
        raise not_found("room_unit_not_found", "Room not found")
    if unit["out_of_order"] or unit["occupancy"] != "vacant" or unit["cleanliness"] != "clean":
        raise conflict("room_not_assignable", "The room must be vacant, clean and in service (BR-38)")
    return unit


def check_in(reservation: dict, data: dict, actor: dict) -> dict:
    """Assign a physical room and check the client in (BR-11, BR-26, BR-35, BR-36)."""
    sync(reservation)
    if reservation["status"] not in ("reserved", "checked_in"):
        raise conflict("not_checkable", "This reservation cannot be checked in")
    settings = get_settings()
    room = None
    if data.get("virtual_room") is None:
        room = next((r for r in reservation["virtual_rooms"] if r["state"] == "reserved"), None)
    else:
        room = _room(reservation, data["virtual_room"])
    if room is None or room["state"] != "reserved":
        raise conflict("already_checked_in", "That virtual room is already checked in or closed")
    today = clock.today()
    if today < date.fromisoformat(reservation["check_in"]):
        raise conflict("too_early", "The stay has not started yet")
    if today.isoformat() not in room["virtual_reserved"]:
        raise conflict("no_valid_virtual_days", "No reserved day is left for today")
    if not clock.within_window(settings["check_in_start"], settings["check_in_end"]):
        raise conflict("outside_check_in_window", "Check-in is only possible inside the check-in window")

    unit = _assignable(data.get("room_unit_id"))
    collision = False
    if unit["room_type_id"] != room["room_type_id"]:
        booked = db().room_types.find_one({"_id": room["room_type_id"]}) or {}
        chosen = db().room_types.find_one({"_id": unit["room_type_id"]}) or {}
        if chosen.get("upgrade_rank", 0) <= booked.get("upgrade_rank", 0):
            raise conflict("room_type_mismatch", "The room must be of the booked type or a higher tier (BR-13)")
        if (
            db().room_units.count_documents(
                {
                    "room_type_id": room["room_type_id"],
                    "occupancy": "vacant",
                    "cleanliness": "clean",
                    "out_of_order": False,
                }
            )
            > 0
        ):
            raise conflict(
                "room_type_mismatch", "A room of the booked type is available; upgrades are only for collisions"
            )
        collision = True

    now = clock.now()
    claimed = db().room_units.update_one(
        {"_id": unit["_id"], "occupancy": "vacant", "cleanliness": "clean", "out_of_order": False},
        {
            "$set": {
                "occupancy": "occupied",
                "cleanliness": "dirty",
                "clean_since": None,
                "current_reservation_id": reservation["_id"],
                "updated_at": now,
            }
        },
    )
    if claimed.matched_count != 1:
        raise conflict("room_not_assignable", "The room was just taken")

    # Late arrival: days that passed before check-in are lost and refunded (BR-17, BR-28).
    lost = list(room["expired"])
    if lost:
        refund = payments.percent_of(len(lost), room["price_cents"], settings["expired_refund_pct"])
        payments.record(reservation, "refund", refund, "Late check-in: lost days (BR-17)")
        room["refunded"] = sorted(room["refunded"] + lost)
        room["expired"] = []
    room["virtual_reserved"] = [d for d in room["virtual_reserved"] if d > today.isoformat()]
    room["converted"] = sorted(room["converted"] + [today.isoformat()])
    room.update(state="checked_in", unit_id=unit["_id"], checked_in_at=now)
    reservation["status"] = "checked_in"
    save(reservation)
    bump(actor, checkins_completed=1, room_assignments_made=1, collisions_resolved=int(collision))
    return reservation


def check_out(reservation: dict, data: dict, actor: dict) -> dict:
    """Check the client out (BR-12, BR-17, BR-27, BR-36, BR-37)."""
    sync(reservation)
    room = _room(reservation, data.get("virtual_room", 0))
    if room["state"] != "checked_in":
        raise conflict("not_checked_in", "That virtual room is not checked in")
    settings = get_settings()
    if clock.local_now().time().replace(second=0, microsecond=0) < clock.parse_hhmm(settings["check_out_start"]):
        raise conflict("outside_check_out_window", "Check-out opens at " + settings["check_out_start"])
    past_window = clock.local_now().time() > clock.parse_hhmm(settings["check_out_end"])
    extra = data.get("charge_extra_night", False)
    if not isinstance(extra, bool):
        raise invalid("invalid_charge_extra_night", "charge_extra_night must be true or false")
    if extra and not (past_window and clock.today().isoformat() >= reservation["check_out"]):
        raise conflict("late_checkout_not_applicable", "An extra night only applies after the check-out window ends")
    now = clock.now()
    early = list(room["virtual_reserved"])
    if early:
        refund = payments.percent_of(len(early), room["price_cents"], settings["early_departure_refund_pct"])
        payments.record(reservation, "refund", refund, "Early departure: unused days (BR-17, BR-27)")
        room["refunded"] = sorted(room["refunded"] + early)
        room["virtual_reserved"] = []
    if extra:
        reservation["total_cents"] += room["price_cents"]
        payments.record(reservation, "extra_charge", room["price_cents"], "Late check-out extra night (BR-37)")
    room.update(state="early_departure" if early else "checked_out", checked_out_at=now)
    _release_unit(room["unit_id"], now)
    reservation["status"] = derive_status(reservation)
    save(reservation)
    bump(actor, checkouts_completed=1)
    return reservation


def _release_unit(unit_id: str | None, now) -> None:
    """The room is vacant but not assignable until it is clean (BR-38)."""
    unit = db().room_units.find_one({"_id": unit_id}) if unit_id else None
    if unit is None:
        return
    db().room_units.update_one(
        {"_id": unit_id},
        {
            "$set": {
                "occupancy": "vacant",
                "clean_since": None,
                "current_reservation_id": None,
                "cleanliness": "cleaning" if unit["cleanliness"] == "cleaning" else "dirty",
                "updated_at": now,
            }
        },
    )


def evict(reservation: dict, data: dict, actor: dict) -> dict:
    """Remove a guest from the room (BR-14). Unused days are forfeited."""
    sync(reservation)
    room = _room(reservation, data.get("virtual_room", 0))
    if room["state"] != "checked_in":
        raise conflict("not_checked_in", "That virtual room is not checked in")
    now = clock.now()
    room["forfeited"] = sorted(room.get("forfeited", []) + room["virtual_reserved"])
    room["virtual_reserved"] = []
    room.update(state="evicted", checked_out_at=now)
    _release_unit(room["unit_id"], now)
    reservation["status"] = derive_status(reservation)
    save(reservation)
    bump(actor, checkouts_completed=1)
    return reservation


def switch_room(reservation: dict, data: dict, actor: dict) -> dict:
    """Move a guest to another room, optionally of another category (BR-14)."""
    sync(reservation)
    room = _room(reservation, data.get("virtual_room", 0))
    if room["state"] != "checked_in":
        raise conflict("not_checked_in", "That virtual room is not checked in")
    unit = _assignable(data.get("room_unit_id"))
    now = clock.now()
    claimed = db().room_units.update_one(
        {"_id": unit["_id"], "occupancy": "vacant", "cleanliness": "clean", "out_of_order": False},
        {
            "$set": {
                "occupancy": "occupied",
                "cleanliness": "dirty",
                "clean_since": None,
                "current_reservation_id": reservation["_id"],
                "updated_at": now,
            }
        },
    )
    if claimed.matched_count != 1:
        raise conflict("room_not_assignable", "The room was just taken")
    _release_unit(room["unit_id"], now)
    room["unit_id"] = unit["_id"]
    room["room_type_id"] = unit["room_type_id"]  # the price stays the booked one
    save(reservation)
    bump(actor, room_assignments_made=1)
    return reservation


def extend(reservation: dict, data: dict, _actor: dict) -> dict:
    """Add nights to every open virtual room, charged at once (BR-03)."""
    sync(reservation)
    if reservation["status"] != "checked_in":
        raise conflict("not_checked_in", "Only a stay in progress can be extended")
    extra = validation.integer(
        data.get("extra_nights"), "invalid_extra_nights", "Extra nights must be between 1 and 30", minimum=1, maximum=30
    )
    if reservation["nights"] + extra > availability.MAX_NIGHTS:
        raise invalid("stay_too_long", "Stays are limited to 30 nights")
    old_end = date.fromisoformat(reservation["check_out"])
    days = clock.date_range(old_end, old_end + timedelta(days=extra))
    open_rooms = [r for r in reservation["virtual_rooms"] if r["state"] in ("reserved", "checked_in")]
    needed: dict[str, int] = {}
    for room in open_rooms:
        needed[room["room_type_id"]] = needed.get(room["room_type_id"], 0) + 1
    for type_id, quantity in needed.items():
        if availability.remaining(type_id, days) < quantity:
            raise conflict("room_unavailable", "Not enough rooms to extend the stay")
    charge = 0
    for room in open_rooms:
        room["virtual_reserved"] = sorted(room["virtual_reserved"] + [d.isoformat() for d in days])
        charge += room["price_cents"] * extra
    payments.record(reservation, "extra_charge", charge, f"Stay extended by {extra} night(s)")
    reservation["total_cents"] += charge
    reservation["nights"] += extra
    reservation["check_out"] = (days[-1] + timedelta(days=1)).isoformat()
    save(reservation)
    return reservation
