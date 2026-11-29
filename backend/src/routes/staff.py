"""Front desk (booking staff and admin): reservations, check-in/out, overrides,
plus the staff member's own hours and payouts."""

from __future__ import annotations

from flask import Blueprint, g, jsonify, request

from ..core import auth, validation
from ..core.db import db
from ..core.errors import invalid
from ..services import availability, housekeeping, staff as staff_svc
from ..services import reservations as svc

bp = Blueprint("staff", __name__, url_prefix="/api/staff")
FRONT_DESK = ("booking_staff", "admin")
EMPLOYEES = ("booking_staff", "cleaning_staff", "admin")


@bp.get("/reservations")
@auth.login_required(*FRONT_DESK)
def list_reservations():
    """All reservations; filter by ``status``, ``date`` (a stay night) or ``user_id``."""
    query: dict = {}
    status = request.args.get("status")
    if status:
        if status not in ("reserved", "checked_in", "checked_out", "early_departure", "evicted", "cancelled"):
            raise invalid("invalid_status", "Unknown status")
        query["status"] = status
    day = request.args.get("date")
    if day:
        parsed = validation.iso_date(day, "date_required", "invalid_date", "Date").isoformat()
        query.update({"check_in": {"$lte": parsed}, "check_out": {"$gt": parsed}})
    user_id = request.args.get("user_id")
    if user_id:
        oid = validation.object_id(user_id)
        if oid is None:
            raise invalid("invalid_user_id", "Invalid user id")
        query["user_id"] = oid
    docs = list(db().reservations.find(query).sort("check_in", 1).limit(500))
    return jsonify(reservations=[svc.serialize(svc.sync(doc)) for doc in docs])


@bp.get("/reservations/<reservation_id>")
@auth.login_required(*FRONT_DESK)
def reservation_detail(reservation_id: str):
    """One reservation with its guest."""
    reservation = svc.sync(svc.load(reservation_id))
    guest = db().users.find_one({"_id": reservation["user_id"]}) or {}
    return jsonify(
        reservation=svc.serialize(reservation),
        guest={
            "email": guest.get("email"),
            "first_name": guest.get("first_name"),
            "last_name": guest.get("last_name"),
            "phone": guest.get("phone"),
        },
    )


def _act(action):
    reservation = svc.load(request.view_args["reservation_id"])
    result = action(reservation, validation.json_body(), g.user)
    return jsonify(reservation=svc.serialize(result))


@bp.post("/reservations/<reservation_id>/check-in")
@auth.login_required(*FRONT_DESK)
def check_in(reservation_id: str):  # pylint: disable=unused-argument
    """Assign a room to a present client: this is the check-in (BR-11)."""
    return _act(svc.check_in)


@bp.post("/reservations/<reservation_id>/check-out")
@auth.login_required(*FRONT_DESK)
def check_out(reservation_id: str):  # pylint: disable=unused-argument
    """Check-out, with the early-departure refund when days are left."""
    return _act(svc.check_out)


@bp.post("/reservations/<reservation_id>/evict")
@auth.login_required(*FRONT_DESK)
def evict(reservation_id: str):  # pylint: disable=unused-argument
    """Remove a guest (BR-14)."""
    return _act(svc.evict)


@bp.post("/reservations/<reservation_id>/switch-room")
@auth.login_required(*FRONT_DESK)
def switch_room(reservation_id: str):  # pylint: disable=unused-argument
    """Move a guest to another physical room or category (BR-14)."""
    return _act(svc.switch_room)


@bp.post("/reservations/<reservation_id>/extend")
@auth.login_required(*FRONT_DESK)
def extend(reservation_id: str):  # pylint: disable=unused-argument
    """Extend a stay in progress."""
    return _act(svc.extend)


@bp.post("/reservations/<reservation_id>/change-dates")
@auth.login_required(*FRONT_DESK)
def change_dates(reservation_id: str):
    """Free date change for a client (BR-31)."""
    return jsonify(reservation=svc.serialize(svc.reschedule(svc.load(reservation_id), validation.json_body())))


@bp.post("/reservations/<reservation_id>/rebook-expired")
@auth.login_required(*FRONT_DESK)
def rebook_expired(reservation_id: str):
    """Move an expired day for a client (BR-32)."""
    return jsonify(reservation=svc.serialize(svc.rebook_expired(svc.load(reservation_id), validation.json_body())))


@bp.get("/rooms")
@auth.login_required(*FRONT_DESK)
def occupancy():
    """Every physical room with its state, to pick one at check-in. ``room_type_id`` and
    ``assignable=true`` narrow the list."""
    housekeeping.refresh_dirty()
    query: dict = {}
    if request.args.get("room_type_id"):
        query["room_type_id"] = str(request.args["room_type_id"])
    if request.args.get("assignable") == "true":
        query.update({"occupancy": "vacant", "cleanliness": "clean", "out_of_order": False})
    units = list(db().room_units.find(query).sort("_id", 1))
    return jsonify(rooms=[housekeeping.serialize(unit) for unit in units], count=len(units))


@bp.get("/me")
@auth.login_required(*EMPLOYEES)
def my_profile():
    """The employee's own rate, hours, metrics and payouts."""
    profile = db().staff_profiles.find_one({"user_id": g.user["_id"]})
    payouts = db().payroll_history.find({"user_id": g.user["_id"]}).sort("created_at", -1)
    return jsonify(staff=staff_svc.serialize(g.user, profile), payouts=[staff_svc.payout_json(p) for p in payouts])


@bp.post("/me/hours")
@auth.login_required("booking_staff", "cleaning_staff")
def log_hours():
    """Log worked hours for payroll."""
    profile = staff_svc.log_hours(g.user, validation.json_body().get("hours"))
    return jsonify(staff=staff_svc.serialize(g.user, profile))


__all__ = ["bp", "availability"]
