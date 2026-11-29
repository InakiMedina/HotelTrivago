"""Search criteria (BR-02 to BR-05) and the 10% overbooking cap (BR-10)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from ..core import clock, validation
from ..core.db import db
from ..core.errors import invalid
from ..core.serialize import cents

ROOM_TYPES = ("single", "double", "suite")
AMENITIES = ("wifi", "balcony", "minibar")
SORTS = ("price_asc", "price_desc")
MAX_NIGHTS = 30
ACTIVE_STATUSES = ("reserved", "checked_in")


@dataclass
class Criteria:
    """A validated stay request."""

    check_in: date
    check_out: date
    guests: int
    rooms: int

    @property
    def nights(self) -> int:
        """Number of nights."""
        return (self.check_out - self.check_in).days

    @property
    def days(self) -> list[date]:
        """Every night of the stay."""
        return clock.date_range(self.check_in, self.check_out)


def parse_stay(check_in: Any, check_out: Any) -> tuple[date, date]:
    """BR-02 and BR-03."""
    start = validation.iso_date(check_in, "checkin_required", "invalid_checkin", "Check-in date")
    end = validation.iso_date(check_out, "checkout_required", "invalid_checkout", "Check-out date")
    if start < clock.today():
        raise invalid("checkin_in_past", "Check-in date can't be in the past")
    if end <= start:
        raise invalid("checkout_not_after_checkin", "Check-out must be after check-in")
    if (end - start).days > MAX_NIGHTS:
        raise invalid("stay_too_long", "Stays are limited to 30 nights")
    return start, end


def check_party(guests: Any, rooms: Any) -> tuple[int, int]:
    """BR-04: 1-10 guests, 1-5 rooms, rooms <= guests and guests / 4 <= rooms."""
    guest_count = validation.integer(guests, "invalid_guests", "Guests must be a whole number")
    if not 1 <= guest_count <= 10:
        raise invalid("guests_out_of_range", "Guests must be between 1 and 10")
    room_count = validation.integer(rooms, "invalid_rooms", "Rooms must be a whole number")
    if not 1 <= room_count <= 5:
        raise invalid("rooms_out_of_range", "Rooms must be between 1 and 5")
    if room_count > guest_count:
        raise invalid("rooms_exceed_guests", "Each room needs at least one guest")
    if guest_count > room_count * 4:
        raise invalid("rooms_too_few", "A room holds at most 4 guests; add rooms")
    return guest_count, room_count


def parse_criteria(source: Any) -> Criteria:
    """Validate a dict-like source (query string or JSON body)."""
    start, end = parse_stay(source.get("check_in"), source.get("check_out"))
    guests, rooms = check_party(source.get("guests", 1), source.get("rooms", 1))
    return Criteria(start, end, guests, rooms)


def capacity(room_type_id: str) -> int:
    """Reservations allowed per night: floor(N * 1.1) over rooms in service."""
    units = db().room_units.count_documents({"room_type_id": room_type_id, "out_of_order": False})
    return units * 11 // 10


def booked_by_day(room_type_id: str, days: list[date], exclude: Any = None) -> dict[str, int]:
    """How many virtual rooms of the type hold each night in ``days``."""
    wanted = {day.isoformat() for day in days}
    counts = {key: 0 for key in wanted}
    query: dict = {
        "status": {"$in": list(ACTIVE_STATUSES)},
        "check_in": {"$lte": days[-1].isoformat()},
        "check_out": {"$gt": days[0].isoformat()},
        "virtual_rooms.room_type_id": room_type_id,
    }
    for reservation in db().reservations.find(query):
        if exclude is not None and reservation["_id"] == exclude:
            continue
        for room in reservation["virtual_rooms"]:
            if room["room_type_id"] != room_type_id or room["state"] not in ("reserved", "checked_in"):
                continue
            for key in set(room["virtual_reserved"]) | set(room["converted"]):
                if key in counts:
                    counts[key] += 1
    return counts


def remaining(room_type_id: str, days: list[date], exclude: Any = None) -> int:
    """Rooms of the type still bookable on every night in ``days``."""
    cap = capacity(room_type_id)
    booked = booked_by_day(room_type_id, days, exclude)
    return max(0, cap - max(booked.values(), default=0))


def parse_filters(args: Any) -> dict:
    """FR-5 and FR-6 query parameters (prices in MXN, bounds inclusive)."""
    filters: dict = {"min": None, "max": None, "room_type": None, "amenities": [], "sort": "price_asc"}
    raw_min, raw_max = args.get("min_price"), args.get("max_price")
    if raw_min not in (None, "") or raw_max not in (None, ""):
        message = "Min price must be between 0 and max price"
        low = validation.number(raw_min if raw_min not in (None, "") else 0, "invalid_price_range", message, minimum=0)
        high = None
        if raw_max not in (None, ""):
            high = validation.number(raw_max, "invalid_price_range", message, minimum=0)
            if low > high:
                raise invalid("invalid_price_range", message)
        filters["min"] = cents(low)
        filters["max"] = None if high is None else cents(high)
    room_type = args.get("room_type")
    if room_type not in (None, ""):
        if room_type not in ROOM_TYPES:
            raise invalid("invalid_room_type", "Room type must be single, double or suite")
        filters["room_type"] = room_type
    getter = args.getlist if hasattr(args, "getlist") else lambda key: [args[key]] if key in args else []
    amenities: list[str] = []
    for raw in getter("amenities"):
        amenities.extend(part.strip() for part in str(raw).split(",") if part.strip())
    for amenity in amenities:
        if amenity not in AMENITIES:
            raise invalid("invalid_amenity", "Unknown amenity")
    filters["amenities"] = amenities
    sort = args.get("sort")
    if sort not in (None, ""):
        if sort not in SORTS:
            raise invalid("invalid_sort", "Sort must be price_asc or price_desc")
        filters["sort"] = sort
    return filters


def next_day(day: date) -> date:
    """The day after ``day``."""
    return day + timedelta(days=1)
