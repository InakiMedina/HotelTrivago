"""Hotel policies the admin can change (BR-29, BR-34, BR-36)."""

from __future__ import annotations

from ..core import clock
from ..core.db import db

SETTINGS_ID = "hotel"
DEFAULTS = {
    "non_expired_refund_pct": 70,
    "expired_refund_pct": 50,
    "early_departure_refund_pct": 50,
    "dirty_after_days": 10,
    "check_in_start": "15:00",
    "check_in_end": "22:00",
    "check_out_start": "07:00",
    "check_out_end": "13:00",
    "day_open": "07:00",
    "day_close": "22:00",
}
PERCENT_FIELDS = ("non_expired_refund_pct", "expired_refund_pct", "early_departure_refund_pct")
TIME_FIELDS = ("check_in_start", "check_in_end", "check_out_start", "check_out_end", "day_open", "day_close")


def get_settings() -> dict:
    """Current policies, falling back to the defaults for missing values."""
    doc = db().settings.find_one({"_id": SETTINGS_ID}) or {}
    return {**DEFAULTS, **{key: doc[key] for key in DEFAULTS if key in doc}}


def save_settings(changes: dict) -> dict:
    """Store new policies and return the full set."""
    merged = {**get_settings(), **changes}
    db().settings.update_one(
        {"_id": SETTINGS_ID},
        {"$set": {**merged, "updated_at": clock.now()}},
        upsert=True,
    )
    return merged
