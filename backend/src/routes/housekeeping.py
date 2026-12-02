"""Housekeeping queue and cleaning transitions (BR-23, ST-4)."""

from __future__ import annotations

from flask import Blueprint, g, jsonify, request

from ..core import auth
from ..core.db import db
from ..core.errors import invalid
from ..services import housekeeping as svc

bp = Blueprint("housekeeping", __name__, url_prefix="/api/housekeeping")
CLEANERS = ("cleaning_staff", "admin")


@bp.get("/rooms")
@auth.login_required("booking_staff", "cleaning_staff", "admin")
def queue():
    """Rooms that need cleaning (default). ``status=all`` lists every room."""
    svc.refresh_dirty()
    status = request.args.get("status", "needs_cleaning")
    query: dict = {}
    if status == "needs_cleaning":
        query["cleanliness"] = "dirty"
    elif status == "cleaning":
        query["cleanliness"] = "cleaning"
    elif status != "all":
        raise invalid("invalid_status", "status must be needs_cleaning, cleaning or all")
    units = list(db().room_units.find(query).sort("_id", 1))
    return jsonify(rooms=[svc.serialize(unit) for unit in units], count=len(units))


@bp.post("/rooms/<room_id>/start")
@auth.login_required(*CLEANERS)
def start(room_id: str):
    """Mark the room as being cleaned."""
    return jsonify(room=svc.serialize(svc.start_cleaning(room_id, g.user)))


@bp.post("/rooms/<room_id>/finish")
@auth.login_required(*CLEANERS)
def finish(room_id: str):
    """Mark cleaning as done."""
    return jsonify(room=svc.serialize(svc.finish_cleaning(room_id, g.user)))
