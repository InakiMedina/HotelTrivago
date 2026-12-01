"""Room cleanliness (BR-23, BR-33, BR-34, ST-4).

``cleanliness`` is ``clean``, ``dirty`` or ``cleaning`` and is stored apart from
``occupancy``; an occupied room is never clean.
"""

from __future__ import annotations

from datetime import timedelta

from ..core import clock
from ..core.db import db
from ..core.errors import conflict, not_found
from .reservations import bump
from .settings import get_settings


def refresh_dirty() -> int:
    """Vacant rooms that stayed clean longer than ``dirty_after_days`` become dirty."""
    limit = clock.now() - timedelta(days=get_settings()["dirty_after_days"])
    result = db().room_units.update_many(
        {"occupancy": "vacant", "cleanliness": "clean", "clean_since": {"$lt": limit}},
        {"$set": {"cleanliness": "dirty", "clean_since": None, "updated_at": clock.now()}},
    )
    return result.modified_count


def status_of(unit: dict) -> str:
    """Combined status name used by the state machine ST-4."""
    if unit["out_of_order"]:
        return "out_of_order"
    occupied = unit["occupancy"] == "occupied"
    if unit["cleanliness"] == "clean":
        return "available_clean"
    if unit["cleanliness"] == "cleaning":
        return "occupied_currently_cleaning" if occupied else "currently_cleaning"
    return "occupied_dirty" if occupied else "vacant_dirty"


def serialize(unit: dict) -> dict:
    """JSON shape of a physical room."""
    return {
        "id": unit["_id"],
        "floor": unit["floor"],
        "room_type_id": unit["room_type_id"],
        "occupancy": unit["occupancy"],
        "cleanliness": unit["cleanliness"],
        "status": status_of(unit),
        "needs_cleaning": unit["cleanliness"] == "dirty",
        "out_of_order": unit["out_of_order"],
        "current_reservation_id": (
            None if unit.get("current_reservation_id") is None else str(unit["current_reservation_id"])
        ),
    }


def _unit(unit_id: str) -> dict:
    unit = db().room_units.find_one({"_id": unit_id}) if isinstance(unit_id, str) else None
    if unit is None:
        raise not_found("room_unit_not_found", "Room not found")
    return unit


def start_cleaning(unit_id: str, actor: dict) -> dict:
    """``dirty`` to ``cleaning``."""
    unit = _unit(unit_id)
    if unit["cleanliness"] != "dirty":
        raise conflict("invalid_transition", "Only a dirty room can start cleaning")
    db().room_units.update_one({"_id": unit_id}, {"$set": {"cleanliness": "cleaning", "updated_at": clock.now()}})
    bump(actor, active_cleaning_tasks=1)
    return _unit(unit_id)


def finish_cleaning(unit_id: str, actor: dict) -> dict:
    """``cleaning`` to ``clean`` when vacant, back to ``dirty`` while the guest stays."""
    unit = _unit(unit_id)
    if unit["cleanliness"] != "cleaning":
        raise conflict("invalid_transition", "The room is not being cleaned")
    now = clock.now()
    if unit["occupancy"] == "occupied":
        changes = {"cleanliness": "dirty", "clean_since": None}
    else:
        changes = {"cleanliness": "clean", "clean_since": now}
    db().room_units.update_one({"_id": unit_id}, {"$set": {**changes, "updated_at": now}})
    bump(actor, rooms_cleaned=1, active_cleaning_tasks=-1)
    return _unit(unit_id)
