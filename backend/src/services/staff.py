"""Staff accounts, salaries and simulated payroll (BR-18 to BR-22)."""

from __future__ import annotations

from typing import Any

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
            hours_worked_in_period=profile["hours_worked_in_period"],
            total_lifetime_hours=profile["total_lifetime_hours"],
            metrics=profile["metrics"],
        )
    return out


def get_staff(user_id: Any) -> tuple[dict, dict | None]:
    """A staff user (never a client or admin) and their profile."""
    oid = validation.object_id(user_id)
    user = db().users.find_one({"_id": oid, "role": {"$in": list(STAFF_ROLES)}}) if oid else None
    if user is None:
        raise not_found("staff_not_found", "Staff member not found")
    return user, db().staff_profiles.find_one({"user_id": user["_id"]})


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
    }
    try:
        user["_id"] = db().users.insert_one(user).inserted_id
    except DuplicateKeyError as error:
        raise conflict("email_already_registered", "This email is already registered") from error
    profile = {
        "user_id": user["_id"],
        "role": role,
        "hourly_rate_cents": role_config(role)["base_hourly_rate_cents"],
        "tied_to_base": True,
        "hours_worked_in_period": 0,
        "total_lifetime_hours": 0,
        "metrics": dict(EMPTY_METRICS),
        "created_at": now,
        "updated_at": now,
    }
    profile["_id"] = db().staff_profiles.insert_one(profile).inserted_id
    return user, profile


def fire(user_id: Any) -> dict:
    """Terminate an account and close its sessions (ST-5)."""
    user, _ = get_staff(user_id)
    db().users.update_one({"_id": user["_id"]}, {"$set": {"status": "terminated", "updated_at": clock.now()}})
    auth.end_sessions(user["_id"])
    user["status"] = "terminated"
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
    db().staff_profiles.update_one(
        {"_id": profile["_id"]}, {"$set": {"hourly_rate_cents": rate, "tied_to_base": False, "updated_at": clock.now()}}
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
        db().staff_profiles.update_many(
            {"role": role, "tied_to_base": True, "hourly_rate_cents": {"$lt": base}},
            {"$set": {"hourly_rate_cents": base, "updated_at": now}},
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
    result = db().staff_profiles.find_one_and_update(
        {"user_id": user["_id"]},
        {"$inc": {"hours_worked_in_period": value, "total_lifetime_hours": value}, "$set": {"updated_at": clock.now()}},
        return_document=True,
    )
    if result is None:
        raise not_found("staff_profile_not_found", "Staff profile not found")
    return result


def run_payroll() -> list[dict]:
    """Pay every active employee and reset the period counter (BR-22)."""
    now = clock.now()
    payouts = []
    for profile in db().staff_profiles.find():
        user = db().users.find_one({"_id": profile["user_id"], "status": "active"})
        if user is None:
            continue
        hours = profile["hours_worked_in_period"]
        payout = {
            "user_id": user["_id"],
            "role": profile["role"],
            "hours_worked": hours,
            "hourly_rate_cents": profile["hourly_rate_cents"],
            "amount_cents": int(round(profile["hourly_rate_cents"] * hours)),
            "status": "paid",
            "created_at": now,
        }
        payout["_id"] = db().payroll_history.insert_one(payout).inserted_id
        db().staff_profiles.update_one(
            {"_id": profile["_id"]}, {"$set": {"hours_worked_in_period": 0, "updated_at": now}}
        )
        payouts.append(payout)
    return payouts


def payout_json(payout: dict) -> dict:
    """JSON shape of a payroll record."""
    return {
        "id": str(payout["_id"]),
        "user_id": str(payout["user_id"]),
        "role": payout["role"],
        "hours_worked": payout["hours_worked"],
        "hourly_rate": pesos(payout["hourly_rate_cents"]),
        "amount_cents": payout["amount_cents"],
        "amount": pesos(payout["amount_cents"]),
        "status": payout["status"],
        "created_at": iso(payout["created_at"]),
    }
