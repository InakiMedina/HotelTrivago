"""Reservation documents and the overbooking counter.

Helpers for the backend and for tests that need reservations (their dates are
relative to today, so the seed has none):

- ``build_reservation()`` returns a valid ``reservations`` document with one
  virtual day per night and per room.
- ``reserve_inventory()`` / ``release_inventory()`` keep ``inventory_days`` under
  the overbooking limit floor(N x 1.1) (BR-10), also when two clients book at
  the same time.

The MongoDB in Docker Compose is a single server, which has no multi-document
transactions, so ``reserve_inventory()`` undoes its own changes when a night is
full instead of relying on a rollback.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from typing import Iterable, NamedTuple

from bson import ObjectId
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

OVERBOOKING_PERCENT = 110  # BR-10: up to 110% of the physical rooms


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


def overbooking_limit(rooms: int) -> int:
    """floor(N x 1.1): reservations accepted per night for N physical rooms (BR-10)."""
    return rooms * OVERBOOKING_PERCENT // 100


def physical_rooms(db: Database, room_type_id: str) -> int:
    """N: rooms of a type that are not out of order."""
    return db.room_units.count_documents({"room_type_id": room_type_id, "out_of_order": False})


def build_reservation(  # pylint: disable=too-many-arguments
    *,
    user_id: ObjectId,
    payment_card_id: ObjectId,
    items: Iterable[Item],
    guests: int,
    check_in: date | datetime,
    check_out: date | datetime,
    now: datetime,
) -> dict:
    """A new ``reserved`` reservation with all its virtual days."""
    items = [Item(*item) for item in items]
    nights = stay_nights(check_in, check_out)
    virtual_days = [
        {
            "date": night,
            "room_type_id": item.room_type_id,
            "price_cents": item.price_cents,
            "status": "reserved",
            "room_unit_id": None,
        }
        for item in items
        for _ in range(item.rooms)
        for night in nights
    ]
    return {
        "_id": ObjectId(),
        "user_id": user_id,
        "payment_card_id": payment_card_id,
        "items": [item._asdict() for item in items],
        "guests": guests,
        "check_in": utc_midnight(check_in),
        "check_out": utc_midnight(check_out),
        "nights": len(nights),
        "total_cents": sum(day["price_cents"] for day in virtual_days),
        "status": "reserved",
        "late_arrival": False,
        "virtual_days": virtual_days,
        "assignments": [],
        "terms_accepted_at": now,
        "checked_in_at": None,
        "checked_out_at": None,
        "cancelled_at": None,
        "created_at": now,
        "updated_at": now,
    }


def reserve_inventory(  # pylint: disable=too-many-arguments
    db: Database,
    room_type_id: str,
    nights: Iterable[datetime],
    rooms: int,
    limit: int,
    *,
    now: datetime,
) -> bool:
    """Add ``rooms`` to every night, or change nothing when one is full.

    For each night the counter is created first (at 0) and then raised with
    one atomic update that only matches while there is room left, so two
    simultaneous bookings can never both get the last room. When a night is
    full, the nights already raised are given back.
    """
    if rooms > limit:
        return False
    done = []
    for night in nights:
        key = {"room_type_id": room_type_id, "date": night}
        try:
            db.inventory_days.update_one(
                key, {"$setOnInsert": {"reserved": 0, "updated_at": now}}, upsert=True
            )
        except DuplicateKeyError:  # pragma: no cover - another booking created it first
            pass
        result = db.inventory_days.update_one(
            {**key, "reserved": {"$lte": limit - rooms}},
            {"$inc": {"reserved": rooms}, "$set": {"updated_at": now}},
        )
        if result.modified_count == 0:
            release_inventory(db, room_type_id, done, rooms, now=now)
            return False
        done.append(night)
    return True


def release_inventory(
    db: Database, room_type_id: str, nights: Iterable[datetime], rooms: int, *, now: datetime
) -> None:
    """Give back ``rooms`` on every night (cancellation, refund, undo)."""
    for night in nights:
        db.inventory_days.update_one(
            {"room_type_id": room_type_id, "date": night, "reserved": {"$gte": rooms}},
            {"$inc": {"reserved": -rooms}, "$set": {"updated_at": now}},
        )
