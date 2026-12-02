"""Admin room catalog (FR-14): room types, photos and physical units."""

from __future__ import annotations

import os
import re
import secrets
from pathlib import Path

from flask import Blueprint, current_app, jsonify, request, send_from_directory
from pymongo.errors import DuplicateKeyError

from ..core import auth, clock, validation
from ..core.db import db
from ..core.errors import ApiError, conflict, invalid, not_found
from ..core.serialize import cents, room_type
from ..services import availability

bp = Blueprint("admin_rooms", __name__)
ADMIN = ("admin",)
IMAGE_TYPES = {"jpg": b"\xff\xd8\xff", "png": b"\x89PNG\r\n\x1a\n", "webp": b"RIFF"}
ID_RE = re.compile(r"^R-(\d{3})$")


# --------------------------------------------------------------------------- parsing
def _price(data: dict) -> int:
    raw = data.get("price_cents")
    if raw is None and data.get("price") is not None:
        raw = cents(validation.number(data["price"], "invalid_price", "Price must be greater than 0"))
    if raw is None or raw == "":
        raise invalid("price_required", "Price is required")
    value = validation.integer(raw, "invalid_price", "Price must be greater than 0")
    if value <= 0:
        raise invalid("invalid_price", "Price must be greater than 0")
    return value


def _parse(data: dict) -> dict:
    """Validate the writable fields of a room type; every field is required on create."""
    name = validation.text(data, "name", max_len=80, required_code="name_required")
    kind = data.get("room_type")
    if kind in (None, ""):
        raise invalid("room_type_required", "Room type is required")
    if kind not in availability.ROOM_TYPES:
        raise invalid("invalid_room_type", "Room type must be single, double or suite")
    amenities = data.get("amenities", [])
    if (
        not isinstance(amenities, list)
        or len(set(map(str, amenities))) != len(amenities)
        or any(a not in availability.AMENITIES for a in amenities)
    ):
        raise invalid("invalid_amenities", "Amenities must be a list without repeats: wifi, balcony, minibar")
    photos = data.get("photos", [])
    if not isinstance(photos, list) or len(photos) > 20:
        raise invalid("invalid_photos", "Photos must be a list of up to 20 items")
    clean_photos = []
    for photo in photos:
        if (
            not isinstance(photo, dict)
            or not isinstance(photo.get("url"), str)
            or not photo["url"].strip()
            or photo["url"].lower().startswith(("javascript:", "data:"))
        ):
            raise invalid("invalid_photos", "Each photo needs a valid url")
        entry = {"url": photo["url"].strip()}
        if isinstance(photo.get("alt"), str) and photo["alt"].strip():
            entry["alt"] = photo["alt"].strip()
        clean_photos.append(entry)
    doc = {
        "name": name,
        "room_type": kind,
        "price_cents": _price(data),
        "amenities": amenities,
        "photos": clean_photos,
        "description": validation.text(data, "description", required=False, max_len=2000, default="") or "",
    }
    if data.get("max_guests") is not None:
        doc["max_guests"] = validation.integer(
            data["max_guests"], "invalid_max_guests", "Max guests must be between 1 and 10", minimum=1, maximum=10
        )
    if data.get("bed_configuration") is not None:
        doc["bed_configuration"] = validation.text(data, "bed_configuration", required=False, max_len=100)
    if data.get("upgrade_rank") is not None:
        doc["upgrade_rank"] = validation.integer(
            data["upgrade_rank"], "invalid_upgrade_rank", "Upgrade rank must be 1 or more", minimum=1
        )
    return doc


def _room_or_404(room_id: str) -> dict:
    doc = db().room_types.find_one({"_id": room_id}) if isinstance(room_id, str) else None
    if doc is None:
        raise not_found("room_not_found", "Room not found")
    return doc


def _with_counts(doc: dict) -> dict:
    units = db().room_units.count_documents({"room_type_id": doc["_id"]})
    in_service = db().room_units.count_documents({"room_type_id": doc["_id"], "out_of_order": False})
    return room_type(doc, units=units, units_in_service=in_service, max_reservations=in_service * 11 // 10)


def _next_id() -> str:
    numbers = [int(m.group(1)) for d in db().room_types.find({}, {"_id": 1}) if (m := ID_RE.match(d["_id"]))]
    return f"R-{max(numbers, default=0) + 1:03d}"


# --------------------------------------------------------------------------- room types
@bp.get("/api/admin/rooms")
@auth.login_required(*ADMIN)
def list_rooms():
    """All room types, ``include_inactive=true`` adds deleted ones."""
    query = {} if request.args.get("include_inactive") == "true" else {"active": True}
    docs = db().room_types.find(query).sort("_id", 1)
    rooms = [_with_counts(doc) for doc in docs]
    return jsonify(rooms=rooms, count=len(rooms))


@bp.get("/api/admin/rooms/<room_id>")
@auth.login_required(*ADMIN)
def get_room(room_id: str):
    """One room type with its inventory."""
    return jsonify(room=_with_counts(_room_or_404(room_id)))


@bp.post("/api/admin/rooms")
@auth.login_required(*ADMIN)
def create_room():
    """Create a room type with the next free ``R-###`` id."""
    fields = _parse(validation.json_body())
    now = clock.now()
    for _ in range(5):  # a second admin may take the same id at the same moment
        doc = {"_id": _next_id(), **fields, "active": True, "created_at": now, "updated_at": now}
        try:
            db().room_types.insert_one(doc)
            return jsonify(room=_with_counts(doc)), 201
        except DuplicateKeyError as error:
            if "upgrade_rank" in str(error):
                raise conflict("upgrade_rank_taken", "That upgrade rank is already used") from error
    raise conflict("id_conflict", "Could not allocate a room id, try again")


@bp.route("/api/admin/rooms/<room_id>", methods=["PUT", "PATCH"])
@auth.login_required(*ADMIN)
def update_room(room_id: str):
    """Update a room type. PUT needs every field; PATCH only the ones sent."""
    current = _room_or_404(room_id)
    data = validation.json_body()
    if request.method == "PATCH":
        merged = {
            **{
                k: current[k]
                for k in (
                    "name",
                    "room_type",
                    "price_cents",
                    "amenities",
                    "photos",
                    "description",
                    "max_guests",
                    "bed_configuration",
                    "upgrade_rank",
                )
                if k in current
            },
            **data,
        }
        if "price" in data:
            merged.pop("price_cents", None)
        data = merged
    fields = _parse(data)
    try:
        db().room_types.update_one({"_id": room_id}, {"$set": {**fields, "updated_at": clock.now()}})
    except DuplicateKeyError as error:
        raise conflict("upgrade_rank_taken", "That upgrade rank is already used") from error
    return jsonify(room=_with_counts(_room_or_404(room_id)))


@bp.delete("/api/admin/rooms/<room_id>")
@auth.login_required(*ADMIN)
def delete_room(room_id: str):
    """Logical delete: hidden from search and detail (TC-018 step 5)."""
    _room_or_404(room_id)
    if db().reservations.count_documents(
        {"status": {"$in": ["reserved", "checked_in"]}, "virtual_rooms.room_type_id": room_id}
    ):
        raise conflict("has_active_reservations", "Open reservations use this room type")
    db().room_types.update_one({"_id": room_id}, {"$set": {"active": False, "updated_at": clock.now()}})
    return jsonify(message="Room deleted")


# --------------------------------------------------------------------------- photos
def _upload_dir() -> Path:
    path = Path(current_app.config["APP_CONFIG"].upload_dir).resolve()
    path.mkdir(parents=True, exist_ok=True)
    return path


@bp.post("/api/admin/rooms/<room_id>/photos")
@auth.login_required(*ADMIN)
def upload_photo(room_id: str):
    """Upload one image (JPEG, PNG or WebP); it is served from ``/media/<file>``."""
    room = _room_or_404(room_id)
    file = request.files.get("photo")
    if file is None or not file.filename:
        raise invalid("photo_required", "Send the image in the 'photo' field")
    head = file.stream.read(12)
    file.stream.seek(0)
    kind = next(
        (
            ext
            for ext, magic in IMAGE_TYPES.items()
            if head.startswith(magic) and (ext != "webp" or head[8:12] == b"WEBP")
        ),
        None,
    )
    if kind is None:
        raise invalid("invalid_photo", "Only JPEG, PNG or WebP images are accepted")
    if len(room.get("photos", [])) >= 20:
        raise conflict("too_many_photos", "A room can have up to 20 photos")
    name = f"{room_id.lower()}-{secrets.token_hex(8)}.{kind}"
    file.save(_upload_dir() / name)
    photo = {"url": f"/media/{name}", "alt": str(request.form.get("alt") or f"{room['name']} photo")[:200]}
    db().room_types.update_one({"_id": room_id}, {"$push": {"photos": photo}, "$set": {"updated_at": clock.now()}})
    return jsonify(photo=photo), 201


@bp.get("/media/<path:filename>")
def media(filename: str):
    """Serve uploaded images."""
    if os.path.basename(filename) != filename:
        raise not_found()
    return send_from_directory(_upload_dir(), filename)


# --------------------------------------------------------------------------- physical units
@bp.post("/api/admin/rooms/<room_id>/units")
@auth.login_required(*ADMIN)
def add_units(room_id: str):
    """Add physical rooms to a type: ``{"floor": 2, "numbers": ["221", "222"]}``."""
    _room_or_404(room_id)
    data = validation.json_body()
    floor = validation.integer(data.get("floor"), "invalid_floor", "Floor must be 1 or more", minimum=1)
    numbers = data.get("numbers")
    if (
        not isinstance(numbers, list)
        or not numbers
        or len(numbers) > 100
        or any(not isinstance(n, str) or not re.fullmatch(r"\d{3,4}", n) for n in numbers)
    ):
        raise invalid("invalid_numbers", "Numbers must be a list of 3-4 digit room numbers")
    now = clock.now()
    docs = [
        {
            "_id": n,
            "floor": floor,
            "room_type_id": room_id,
            "occupancy": "vacant",
            "cleanliness": "clean",
            "out_of_order": False,
            "clean_since": now,
            "updated_at": now,
        }
        for n in dict.fromkeys(numbers)
    ]
    if db().room_units.count_documents({"_id": {"$in": [d["_id"] for d in docs]}}):
        raise conflict("room_number_taken", "One of those room numbers already exists")
    db().room_units.insert_many(docs)
    return jsonify(added=[d["_id"] for d in docs]), 201


@bp.patch("/api/admin/units/<unit_id>")
@auth.login_required(*ADMIN)
def patch_unit(unit_id: str):
    """Take a room out of service or back (``out_of_order``)."""
    unit = db().room_units.find_one({"_id": unit_id}) if isinstance(unit_id, str) else None
    if unit is None:
        raise not_found("room_unit_not_found", "Room not found")
    flag = validation.json_body().get("out_of_order")
    if not isinstance(flag, bool):
        raise invalid("invalid_out_of_order", "out_of_order must be true or false")
    if flag and unit["occupancy"] == "occupied":
        raise conflict("room_occupied", "An occupied room cannot be taken out of service")
    db().room_units.update_one({"_id": unit_id}, {"$set": {"out_of_order": flag, "updated_at": clock.now()}})
    return jsonify(message="Room updated", out_of_order=flag)


@bp.delete("/api/admin/units/<unit_id>")
@auth.login_required(*ADMIN)
def delete_unit(unit_id: str):
    """Remove a vacant physical room."""
    unit = db().room_units.find_one({"_id": unit_id}) if isinstance(unit_id, str) else None
    if unit is None:
        raise not_found("room_unit_not_found", "Room not found")
    if unit["occupancy"] == "occupied":
        raise conflict("room_occupied", "An occupied room cannot be removed")
    db().room_units.delete_one({"_id": unit_id})
    return jsonify(message="Room removed")


__all__ = ["bp", "ApiError"]
