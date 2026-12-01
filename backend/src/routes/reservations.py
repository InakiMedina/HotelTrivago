"""Client reservations: book, list, cancel, change dates (BR-09 to BR-17, BR-30 to BR-32)."""

from __future__ import annotations

from flask import Blueprint, g, jsonify

from ..core import auth, validation
from ..core.db import db
from ..services import reservations as svc

bp = Blueprint("reservations", __name__, url_prefix="/api/reservations")


@bp.post("")
@auth.login_required("user")
def create():
    """Book one or more rooms; the card is authorized now and charged a day before check-in."""
    reservation = svc.create(g.user, validation.json_body())
    return jsonify(reservation=svc.serialize(reservation)), 201


@bp.get("")
@auth.login_required("user")
def history():
    """My Account: the reservation history of the logged-in client."""
    docs = list(db().reservations.find({"user_id": g.user["_id"]}).sort("created_at", -1))
    return jsonify(reservations=[svc.serialize(svc.sync(doc)) for doc in docs])


@bp.get("/<reservation_id>")
@auth.login_required("user")
def detail(reservation_id: str):
    """One of my reservations."""
    reservation = svc.load(reservation_id, owner=g.user["_id"])
    return jsonify(reservation=svc.serialize(svc.sync(reservation)))


@bp.post("/<reservation_id>/cancel")
@auth.login_required("user")
def cancel(reservation_id: str):
    """Cancel an upcoming reservation and refund per the policy."""
    reservation = svc.cancel(svc.load(reservation_id, owner=g.user["_id"]))
    return jsonify(reservation=svc.serialize(reservation))


@bp.post("/<reservation_id>/change-dates")
@auth.login_required("user")
def change_dates(reservation_id: str):
    """Free date change at least one day before check-in."""
    reservation = svc.reschedule(svc.load(reservation_id, owner=g.user["_id"]), validation.json_body())
    return jsonify(reservation=svc.serialize(reservation))


@bp.post("/<reservation_id>/rebook-expired")
@auth.login_required("user")
def rebook_expired(reservation_id: str):
    """Move an expired day to a new date at 120% of its rate."""
    reservation = svc.rebook_expired(svc.load(reservation_id, owner=g.user["_id"]), validation.json_body())
    return jsonify(reservation=svc.serialize(reservation))
