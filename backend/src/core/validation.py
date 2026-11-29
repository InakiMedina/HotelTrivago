"""Input checks. Every value is checked to be the right type before it reaches
a query, so ``{"$ne": null}`` can never be used as an operator (TC-022)."""

from __future__ import annotations

import math
import re
from datetime import date
from typing import Any

from bson import ObjectId
from bson.errors import InvalidId
from flask import request

from .errors import ApiError, invalid

EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
MIN_PASSWORD = 8
MAX_PASSWORD = 64


def json_body() -> dict:
    """The request body as a dict, or 400."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError(400, "invalid_json", "The request body must be a JSON object")
    return data


def text(
    data: dict,
    field: str,
    *,
    required: bool = True,
    max_len: int = 200,
    required_code: str | None = None,
    default: str | None = None,
) -> str | None:
    """A string field, trimmed. Non strings are rejected."""
    value = data.get(field)
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            raise invalid(required_code or f"{field}_required", f"{field.replace('_', ' ').capitalize()} is required")
        return default
    if not isinstance(value, str):
        raise invalid(f"invalid_{field}", f"{field.replace('_', ' ').capitalize()} must be text")
    value = value.strip()
    if len(value) > max_len:
        raise invalid(f"{field}_too_long", f"{field.replace('_', ' ').capitalize()} is too long")
    return value


def integer(value: Any, code: str, message: str, *, minimum: int | None = None, maximum: int | None = None) -> int:
    """A whole number from an int or a digit string (query strings)."""
    if isinstance(value, bool):
        raise invalid(code, message)
    if isinstance(value, str) and re.fullmatch(r"-?\d+", value.strip()):
        value = int(value.strip())
    if not isinstance(value, int):
        raise invalid(code, message)
    if (minimum is not None and value < minimum) or (maximum is not None and value > maximum):
        raise invalid(code, message)
    return value


def number(value: Any, code: str, message: str, *, minimum: float | None = None, maximum: float | None = None) -> float:
    """A finite number (int, float or numeric string)."""
    if isinstance(value, bool):
        raise invalid(code, message)
    if isinstance(value, str):
        try:
            value = float(value.strip())
        except ValueError as error:
            raise invalid(code, message) from error
    if not isinstance(value, (int, float)) or not math.isfinite(value):
        raise invalid(code, message)
    if (minimum is not None and value < minimum) or (maximum is not None and value > maximum):
        raise invalid(code, message)
    return value


def iso_date(value: Any, missing_code: str, invalid_code: str, label: str) -> date:
    """A ``YYYY-MM-DD`` date."""
    if value is None or (isinstance(value, str) and not value.strip()):
        raise invalid(missing_code, f"{label} is required")
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value.strip()):
        raise invalid(invalid_code, f"{label} must be a valid date (YYYY-MM-DD)")
    try:
        return date.fromisoformat(value.strip())
    except ValueError as error:
        raise invalid(invalid_code, f"{label} must be a valid date (YYYY-MM-DD)") from error


def email(value: Any) -> str:
    """A well formed email address (not yet normalized)."""
    if value is None or (isinstance(value, str) and not value.strip()):
        raise invalid("email_required", "Email is required")
    if not isinstance(value, str) or not EMAIL_RE.match(value.strip()) or len(value.strip()) > 254:
        raise invalid("invalid_email_format", "Enter a valid email address")
    return value.strip()


def password(value: Any) -> str:
    """BR-01: 8 to 64 characters with at least one letter and one digit."""
    if value is None or value == "":
        raise invalid("password_required", "Password is required")
    if not isinstance(value, str):
        raise invalid("invalid_password", "Password must be text")
    if not MIN_PASSWORD <= len(value) <= MAX_PASSWORD or len(value.encode("utf-8")) > 72:
        raise invalid("password_length", "Password must be 8-64 characters")
    if not re.search(r"[A-Za-z]", value) or not re.search(r"\d", value):
        raise invalid("password_weak", "Password must contain at least one letter and one digit")
    return value


def object_id(value: Any) -> ObjectId | None:
    """An ObjectId from a 24 hex string, or None when it is not one."""
    if not isinstance(value, str):
        return None
    try:
        return ObjectId(value)
    except (InvalidId, TypeError):
        return None


def phone(value: Any) -> dict | None:
    """Optional phone ``{country_code, number}``."""
    if value is None:
        return None
    if not isinstance(value, dict):
        raise invalid("invalid_phone", "Phone must be an object")
    code, num = value.get("country_code"), value.get("number")
    if not (
        isinstance(code, str)
        and re.fullmatch(r"\+\d{1,3}", code)
        and isinstance(num, str)
        and re.fullmatch(r"\d{4,14}", num)
    ):
        raise invalid("invalid_phone", "Phone needs a country code like +52 and 4-14 digits")
    return {"country_code": code, "number": num}


def person_names(data: dict) -> dict:
    """Optional ``first_name`` / ``last_name`` / ``phone`` profile fields."""
    out: dict = {}
    first = text(data, "first_name", required=False, max_len=60)
    last = text(data, "last_name", required=False, max_len=80)
    if first:
        out["first_name"] = first
    if last:
        out["last_name"] = last
    if data.get("phone") is not None:
        out["phone"] = phone(data["phone"])
    return out
