"""Time helpers. Tests replace ``app.config["CLOCK"]`` to freeze or move time.

Stay dates are plain ``YYYY-MM-DD`` strings in the hotel's time zone; instants
(``created_at`` and friends) are UTC datetimes.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from flask import current_app


def now() -> datetime:
    """Current instant (UTC, timezone aware)."""
    clock = current_app.config.get("CLOCK")
    return clock() if clock else datetime.now(timezone.utc)


def hotel_tz() -> ZoneInfo:
    """The hotel's time zone."""
    return ZoneInfo(current_app.config["APP_CONFIG"].hotel_timezone)


def local_now() -> datetime:
    """Current time in the hotel's zone."""
    return now().astimezone(hotel_tz())


def today() -> date:
    """Today's date in the hotel's zone (BR-02)."""
    return local_now().date()


def to_iso(day: date) -> str:
    """``date`` to ``YYYY-MM-DD``."""
    return day.isoformat()


def from_iso(text: str) -> date:
    """``YYYY-MM-DD`` to ``date``."""
    return date.fromisoformat(text)


def date_range(start: date, end: date) -> list[date]:
    """Dates from ``start`` (inclusive) to ``end`` (exclusive)."""
    return [start + timedelta(days=i) for i in range((end - start).days)]


def parse_hhmm(value: str) -> time:
    """``HH:MM`` to ``time``."""
    hour, minute = value.split(":")
    return time(int(hour), int(minute))


def within_window(start: str, end: str) -> bool:
    """True when the hotel's current time is inside ``[start, end]``."""
    current = local_now().time().replace(second=0, microsecond=0)
    return parse_hhmm(start) <= current <= parse_hhmm(end)
