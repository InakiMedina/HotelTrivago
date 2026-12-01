"""Documents to JSON. Money is stored as integer cents and shown in pesos."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from bson import ObjectId


def pesos(amount_cents: int | None) -> float | None:
    """Cents to MXN."""
    return None if amount_cents is None else round(amount_cents / 100, 2)


def cents(value: float) -> int:
    """MXN to cents, rounded to the nearest centavo."""
    return int(round(value * 100))


def iso(value: Any) -> Any:
    """Dates and instants to ISO 8601 strings."""
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return value


def user_public(user: dict) -> dict:
    """The fields of a user that are safe to show."""
    return {
        "id": str(user["_id"]),
        "email": user["email"],
        "role": user["role"],
        "status": user["status"],
        "first_name": user.get("first_name"),
        "last_name": user.get("last_name"),
        "phone": user.get("phone"),
        "created_at": iso(user["created_at"]),
    }


def room_type(doc: dict, **extra) -> dict:
    """A room category."""
    return {
        "_id": doc["_id"],
        "id": doc["_id"],
        "name": doc["name"],
        "room_type": doc["room_type"],
        "description": doc.get("description", ""),
        "price_cents": doc["price_cents"],
        "price": pesos(doc["price_cents"]),
        "amenities": doc.get("amenities", []),
        "photos": doc.get("photos", []),
        "max_guests": doc.get("max_guests"),
        "bed_configuration": doc.get("bed_configuration"),
        "upgrade_rank": doc.get("upgrade_rank"),
        "active": doc.get("active", True),
        **extra,
    }


def card(doc: dict) -> dict:
    """A saved card (never the full number)."""
    return {
        "id": str(doc["_id"]),
        "holder_name": doc["holder_name"],
        "brand": doc["brand"],
        "last4": doc["last4"],
        "exp_month": doc["exp_month"],
        "exp_year": doc["exp_year"],
    }


def oid_str(value: ObjectId | None) -> str | None:
    """ObjectId to its 24 character string."""
    return None if value is None else str(value)
