"""Reservation document helpers."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from typing import Iterable, NamedTuple

from bson import ObjectId


class Item(NamedTuple):
    """One room type of a reservation, with its nightly price frozen."""

    room_type_id: str
    rooms: int
    price_cents: int


def utc_midnight(day: date | datetime) -> datetime:
    """The UTC midnight that stores a hotel calendar date."""
    if isinstance(day, datetime):
        day = day.date()
    return datetime.combine(day, time.min, tzinfo=timezone.utc)


def stay_nights(check_in: date | datetime, check_out: date | datetime) -> list[datetime]:
    """Every night of a stay: check_in included, check_out excluded."""
    first, last = utc_midnight(check_in), utc_midnight(check_out)
    return [first + timedelta(days=n) for n in range((last - first).days)]


def build_reservation(  # pylint: disable=too-many-arguments
    *,
    user_id: ObjectId,
    card_id: ObjectId,
    items: Iterable[Item],
    guests: int,
    check_in: date | datetime,
    check_out: date | datetime,
    now: datetime,
) -> dict:
    """Build a reservation with one virtual room per booking and one ledger day per night."""
    items = [Item(*item) for item in items]
    nights = stay_nights(check_in, check_out)
    virtual_rooms = [
        {
            "index": index,
            "room_type_id": item.room_type_id,
            "price_cents": item.price_cents,
            "state": "reserved",
            "virtual_reserved": [night.date().isoformat() for night in nights],
            "converted": [],
            "expired": [],
            "refunded": [],
            "forfeited": [],
            "unit_id": None,
            "checked_in_at": None,
            "checked_out_at": None,
        }
        for index, item in enumerate(item for item in items for _ in range(item.rooms))
    ]
    virtual_days = [
        {
            "date": night,
            "virtual_room_index": room["index"],
            "room_type_id": room["room_type_id"],
            "price_cents": room["price_cents"],
            "status": "reserved",
            "room_unit_id": None,
        }
        for room in virtual_rooms
        for night in nights
    ]
    return {
        "_id": ObjectId(),
        "user_id": user_id,
        "card_id": card_id,
        "items": [item._asdict() for item in items],
        "guests": guests,
        "check_in": utc_midnight(check_in),
        "check_out": utc_midnight(check_out),
        "nights": len(nights),
        "total_cents": sum(day["price_cents"] for day in virtual_days),
        "status": "reserved",
        "late_arrival": False,
        "virtual_rooms": virtual_rooms,
        "virtual_days": virtual_days,
        "assignments": [],
        "terms_accepted_at": now,
        "checked_in_at": None,
        "checked_out_at": None,
        "cancelled_at": None,
        "created_at": now,
        "updated_at": now,
    }
