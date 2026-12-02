"""Public room catalog: list, search, filter, sort and detail (FR-4 to FR-7)."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from ..core.db import db
from ..core.errors import not_found
from ..core.serialize import room_type
from ..services import availability

bp = Blueprint("rooms", __name__, url_prefix="/api/rooms")
SEARCH_PARAMS = ("check_in", "check_out", "guests", "rooms")


@bp.get("")
def list_rooms():
    """Active room types. Dates turn it into an availability search (FR-4)."""
    filters = availability.parse_filters(request.args)
    criteria = None
    if any(request.args.get(name) not in (None, "") for name in SEARCH_PARAMS) or any(
        name in request.args for name in ("check_in", "check_out")
    ):
        criteria = availability.parse_criteria(request.args)

    query: dict = {"active": True}
    if filters["room_type"]:
        query["room_type"] = filters["room_type"]
    if filters["amenities"]:
        query["amenities"] = {"$all": filters["amenities"]}
    price: dict = {}
    if filters["min"] is not None:
        price["$gte"] = filters["min"]
    if filters["max"] is not None:
        price["$lte"] = filters["max"]
    if price:
        query["price_cents"] = price
    direction = -1 if filters["sort"] == "price_desc" else 1
    docs = list(db().room_types.find(query).sort([("price_cents", direction), ("_id", 1)]))

    results = []
    for doc in docs:
        extra: dict = {}
        if criteria:
            per_room = -(-criteria.guests // criteria.rooms)
            if doc.get("max_guests", 2) < per_room:
                continue
            left = availability.remaining(doc["_id"], criteria.days)
            if left < 1:
                continue
            extra = {
                "nights": criteria.nights,
                "total_cents": doc["price_cents"] * criteria.nights,
                "total": doc["price_cents"] * criteria.nights / 100,
                "rooms_left": left,
            }
        results.append(room_type(doc, **extra))
    return jsonify(rooms=results, count=len(results))


@bp.get("/<room_id>")
def room_detail(room_id: str):
    """FR-7: one room. Any unknown or malformed id is a plain 404 (TC-017, TC-022)."""
    doc = db().room_types.find_one({"_id": room_id, "active": True})
    if doc is None:
        raise not_found("room_not_found", "Room not found")
    return jsonify(room=room_type(doc))
