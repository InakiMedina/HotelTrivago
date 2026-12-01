"""Staff accounts, salaries and simulated payroll (BR-18 to BR-22)."""

from __future__ import annotations

from datetime import timezone
from typing import Any

from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from ..core import auth, clock, validation
from ..core.db import db
from ..core.errors import conflict, invalid, not_found
from ..core.serialize import cents, iso, pesos
from ..db import hash_password, normalize_email

STAFF_ROLES = ("booking_staff", "cleaning_staff")
EMPTY_METRICS = {
    "checkins_completed": 0,
    "checkouts_completed": 0,
    "room_assignments_made": 0,
    "collisions_resolved": 0,
    "rooms_cleaned": 0,
    "active_cleaning_tasks": 0,
}
DEFAULT_ROLE_CONFIGS = {
    "booking_staff": {"base_hourly_rate_cents": 12000, "min_hourly_rate_cents": 8000},
    "cleaning_staff": {"base_hourly_rate_cents": 9000, "min_hourly_rate_cents": 6000},
}


def role_config(role: str) -> dict:
    """Base and minimum hourly rate of a role."""
    doc = db().role_configs.find_one({"_id": role})
    return doc or {"_id": role, **DEFAULT_ROLE_CONFIGS[role]}


def staff_role(value: Any) -> str:
    """A staff role name."""
    if value not in STAFF_ROLES:
        raise invalid("invalid_role", "Role must be booking_staff or cleaning_staff")
    return value


def serialize(user: dict, profile: dict | None) -> dict:
    """A staff member for the admin portal."""
    out = {
        "id": str(user["_id"]),
        "email": user["email"],
        "role": user["role"],
        "status": user["status"],
        "first_name": user.get("first_name"),
        "last_name": user.get("last_name"),
        "phone": user.get("phone"),
    }
    if profile:
        out.update(
            hourly_rate_cents=profile["hourly_rate_cents"],
            hourly_rate=pesos(profile["hourly_rate_cents"]),
            tied_to_base=profile["tied_to_base"],
            hours_worked_in_period=profile["minutes_in_period"] / 60,
            total_lifetime_hours=profile["lifetime_minutes"] / 60,
            metrics=profile["metrics"],
        )
    return out


def get_staff(user_id: Any) -> tuple[dict, dict | None]:
    """A staff user (never a client or admin) and their profile."""
    oid = validation.object_id(user_id)
    user = db().users.find_one({"_id": oid, "role": {"$in": list(STAFF_ROLES)}}) if oid else None
    if user is None:
        raise not_found("staff_not_found", "Staff member not found")
    return user, user.get("staff")


def hire(data: dict) -> tuple[dict, dict]:
    """Create a staff account at the role's base rate (BR-18, BR-19)."""
    role = staff_role(data.get("role"))
    address = validation.email(data.get("email"))
    password = validation.password(data.get("password"))
    now = clock.now()
    user = {
        "email": normalize_email(address),
        "password_hash": hash_password(password),
        "role": role,
        "status": "active",
        **validation.person_names(data),
        "created_at": now,
        "updated_at": now,
        "staff": {
            "hourly_rate_cents": role_config(role)["base_hourly_rate_cents"],
            "tied_to_base": True,
            "hired_at": now,
            "terminated_at": None,
            "minutes_in_period": 0,
            "lifetime_minutes": 0,
            "metrics": dict(EMPTY_METRICS),
        },
    }
    try:
        user["_id"] = db().users.insert_one(user).inserted_id
    except DuplicateKeyError as error:
        raise conflict("email_already_registered", "This email is already registered") from error
    return user, user["staff"]


def fire(user_id: Any) -> dict:
    """Terminate an account and close its sessions (ST-5)."""
    user, profile = get_staff(user_id)
    if profile is None:
        raise not_found("staff_profile_not_found", "Staff profile not found")
    now = clock.now()
    db().users.update_one(
        {"_id": user["_id"]},
        {"$set": {"status": "terminated", "staff.terminated_at": now, "updated_at": now}},
    )
    auth.end_sessions(user["_id"])
    user["status"] = "terminated"
    profile["terminated_at"] = now
    return user


def set_salary(user_id: Any, hourly_rate: Any) -> dict:
    """Change one employee's rate, never below the role floor (BR-20B)."""
    user, profile = get_staff(user_id)
    if profile is None:
        raise not_found("staff_profile_not_found", "Staff profile not found")
    rate = cents(
        validation.number(hourly_rate, "invalid_salary", "Hourly rate must be a positive number", minimum=0.01)
    )
    floor = role_config(user["role"])["min_hourly_rate_cents"]
    if rate < floor:
        raise invalid(
            "salary_below_minimum", f"The hourly rate cannot be below {pesos(floor)} MXN", minimum=pesos(floor)
        )
    now = clock.now()
    db().users.update_one(
        {"_id": user["_id"]},
        {
            "$set": {
                "staff.hourly_rate_cents": rate,
                "staff.tied_to_base": False,
                "updated_at": now,
            }
        },
    )
    profile.update(hourly_rate_cents=rate, tied_to_base=False)
    return profile


def set_role_config(role: str, data: dict) -> dict:
    """Change a role's base rate (BR-20, BR-20A) and optionally its minimum."""
    current = role_config(role)
    base = current["base_hourly_rate_cents"]
    floor = current["min_hourly_rate_cents"]
    if "base_hourly_rate" in data:
        base = cents(
            validation.number(
                data["base_hourly_rate"], "invalid_salary", "Base rate must be a positive number", minimum=0.01
            )
        )
    if "min_hourly_rate" in data:
        floor = cents(
            validation.number(
                data["min_hourly_rate"], "invalid_salary", "Minimum rate must be a positive number", minimum=0.01
            )
        )
    if "base_hourly_rate" not in data and "min_hourly_rate" not in data:
        raise invalid("nothing_to_update", "Send base_hourly_rate or min_hourly_rate")
    if base < floor:
        raise invalid("salary_below_minimum", "The base rate cannot be below the minimum rate")
    now = clock.now()
    db().role_configs.update_one(
        {"_id": role},
        {"$set": {"base_hourly_rate_cents": base, "min_hourly_rate_cents": floor, "updated_at": now}},
        upsert=True,
    )
    if base > current["base_hourly_rate_cents"]:
        # Raising the base lifts employees still tied to it; lowering never touches anyone.
        db().users.update_many(
            {
                "role": role,
                "staff.tied_to_base": True,
                "staff.hourly_rate_cents": {"$lt": base},
            },
            {"$set": {"staff.hourly_rate_cents": base, "updated_at": now}},
        )
    return {
        "role": role,
        "base_hourly_rate_cents": base,
        "base_hourly_rate": pesos(base),
        "min_hourly_rate_cents": floor,
        "min_hourly_rate": pesos(floor),
    }


def log_hours(user: dict, hours: Any) -> dict:
    """A staff member logs worked hours (BR-21)."""
    value = validation.number(hours, "invalid_hours", "Hours must be between 0 and 24", minimum=0.01, maximum=24)
    minutes = int(round(value * 60))
    result = db().users.find_one_and_update(
        {"_id": user["_id"], "staff": {"$type": "object"}},
        {
            "$inc": {
                "staff.minutes_in_period": minutes,
                "staff.lifetime_minutes": minutes,
            },
            "$set": {"updated_at": clock.now()},
        },
        return_document=ReturnDocument.AFTER,
    )
    if result is None or result.get("staff") is None:
        raise not_found("staff_profile_not_found", "Staff profile not found")
    return result["staff"]


def run_payroll() -> list[dict]:
    """Pay every active employee and reset the period counter (BR-22)."""
    now = clock.now()
    payouts = []
    for user in db().users.find(
        {"role": {"$in": list(STAFF_ROLES)}, "status": "active", "staff": {"$type": "object"}}
    ):
        profile = user["staff"]
        minutes = profile["minutes_in_period"]
        if minutes == 0:
            continue
        previous = db().payroll_history.find_one(
            {"user_id": user["_id"]}, sort=[("period_end", -1), ("created_at", -1)]
        )
        period_start = (
            previous.get("period_end", previous.get("created_at"))
            if previous
            else now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        )
        if period_start.tzinfo is None:
            period_start = period_start.replace(tzinfo=timezone.utc)
        else:
            period_start = period_start.astimezone(timezone.utc)
        if period_start >= now:
            raise conflict("payroll_period_not_elapsed", "Payroll period end must be after its start")
        card = db().payment_cards.find_one({"user_id": user["_id"]})
        payout = {
            "user_id": user["_id"],
            "period_start": period_start,
            "period_end": now,
            "minutes": minutes,
            "hourly_rate_cents": profile["hourly_rate_cents"],
            "gross_cents": int(round(profile["hourly_rate_cents"] * minutes / 60)),
            "status": "paid",
            "paid_at": now,
            "card_id": card["_id"] if card else None,
            "created_at": now,
        }
        payout["_id"] = db().payroll_history.insert_one(payout).inserted_id
        db().users.update_one(
            {"_id": user["_id"]},
            {"$set": {"staff.minutes_in_period": 0, "updated_at": now}},
        )
        payout.update(
            role=user["role"],
            hours_worked=minutes / 60,
            amount_cents=payout["gross_cents"],
        )
        payouts.append(payout)
    return payouts


def payout_json(payout: dict) -> dict:
    """JSON shape of a payroll record."""
    role = payout.get("role")
    if role is None:
        user = db().users.find_one({"_id": payout["user_id"]}, {"role": 1})
        if user is None:
            raise not_found("staff_not_found", "Staff member not found")
        role = user["role"]
    hours = payout.get("hours_worked")
    if hours is None:
        hours = payout["minutes"] / 60
    amount_cents = payout["amount_cents"] if "amount_cents" in payout else payout["gross_cents"]
    created_at = payout["created_at"] if "created_at" in payout else payout["paid_at"]
    return {
        "id": str(payout["_id"]),
        "user_id": str(payout["user_id"]),
        "role": role,
        "hours_worked": hours,
        "hourly_rate": pesos(payout["hourly_rate_cents"]),
        "amount_cents": amount_cents,
        "amount": pesos(amount_cents),
        "status": payout["status"],
        "created_at": iso(created_at),
    }
