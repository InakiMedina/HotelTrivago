"""Admin: staff, salaries, payroll, policies and maintenance (BR-18 to BR-22, BR-29, BR-36)."""

from __future__ import annotations

from flask import Blueprint, jsonify, request

from ..core import auth, clock, validation
from ..core.db import db
from ..core.errors import invalid
from ..services import housekeeping, reservations, settings as settings_svc, staff as svc

bp = Blueprint("admin_staff", __name__, url_prefix="/api/admin")
ADMIN = ("admin",)


def _staff_json(user: dict, profile: dict | None) -> dict:
    return svc.serialize(user, profile)


@bp.get("/staff")
@auth.login_required(*ADMIN)
def list_staff():
    """All staff accounts, ``status=active|terminated`` and ``role`` filters."""
    query: dict = {"role": {"$in": list(svc.STAFF_ROLES)}}
    if request.args.get("role"):
        query["role"] = svc.staff_role(request.args["role"])
    if request.args.get("status"):
        if request.args["status"] not in ("active", "terminated"):
            raise invalid("invalid_status", "Status must be active or terminated")
        query["status"] = request.args["status"]
    users = list(db().users.find(query).sort("email", 1))
    profiles = {p["user_id"]: p for p in db().staff_profiles.find({"user_id": {"$in": [u["_id"] for u in users]}})}
    return jsonify(staff=[_staff_json(u, profiles.get(u["_id"])) for u in users])


@bp.post("/staff")
@auth.login_required(*ADMIN)
def hire():
    """Hire: create an account at the role's current base rate."""
    user, profile = svc.hire(validation.json_body())
    return jsonify(staff=_staff_json(user, profile)), 201


@bp.get("/staff/<user_id>")
@auth.login_required(*ADMIN)
def staff_detail(user_id: str):
    """Worked hours and output metrics of one employee (BR-21)."""
    user, profile = svc.get_staff(user_id)
    payouts = db().payroll_history.find({"user_id": user["_id"]}).sort("created_at", -1)
    return jsonify(staff=_staff_json(user, profile), payouts=[svc.payout_json(p) for p in payouts])


@bp.delete("/staff/<user_id>")
@auth.login_required(*ADMIN)
def fire(user_id: str):
    """Fire: the account is terminated and its sessions end at once."""
    return jsonify(staff=_staff_json(svc.fire(user_id), None))


@bp.patch("/staff/<user_id>/salary")
@auth.login_required(*ADMIN)
def salary(user_id: str):
    """Set one employee's hourly rate (MXN), not below the role minimum."""
    profile = svc.set_salary(user_id, validation.json_body().get("hourly_rate"))
    user, _ = svc.get_staff(user_id)
    return jsonify(staff=_staff_json(user, profile))


@bp.get("/role-configs")
@auth.login_required(*ADMIN)
def role_configs():
    """Base and minimum rates of both roles."""
    return jsonify(
        roles=[
            {
                "role": role,
                "base_hourly_rate": cfg["base_hourly_rate_cents"] / 100,
                "min_hourly_rate": cfg["min_hourly_rate_cents"] / 100,
            }
            for role, cfg in ((r, svc.role_config(r)) for r in svc.STAFF_ROLES)
        ]
    )


@bp.put("/role-configs/<role>")
@auth.login_required(*ADMIN)
def put_role_config(role: str):
    """Change a role's base (and minimum) hourly rate."""
    return jsonify(svc.set_role_config(svc.staff_role(role), validation.json_body()))


@bp.get("/payroll")
@auth.login_required(*ADMIN)
def payroll_history():
    """Latest payouts of everyone."""
    payouts = db().payroll_history.find().sort("created_at", -1).limit(500)
    return jsonify(payouts=[svc.payout_json(p) for p in payouts])


@bp.post("/payroll/run")
@auth.login_required(*ADMIN)
def payroll_run():
    """Run the simulated payroll for all active staff (BR-22)."""
    payouts = svc.run_payroll()
    return (
        jsonify(payouts=[svc.payout_json(p) for p in payouts], total_cents=sum(p["amount_cents"] for p in payouts)),
        201,
    )


@bp.get("/settings")
@auth.login_required(*ADMIN)
def get_settings():
    """Refund percentages, windows and the dirty-room threshold."""
    return jsonify(settings=settings_svc.get_settings())


@bp.put("/settings")
@auth.login_required(*ADMIN)
def put_settings():
    """Change any of the policies (BR-29, BR-34, BR-36)."""
    data = validation.json_body()
    changes: dict = {}
    for field in settings_svc.PERCENT_FIELDS:
        if field in data:
            changes[field] = validation.integer(
                data[field], f"invalid_{field}", "Percentage must be between 0 and 100", minimum=0, maximum=100
            )
    if "dirty_after_days" in data:
        changes["dirty_after_days"] = validation.integer(
            data["dirty_after_days"],
            "invalid_dirty_after_days",
            "Days must be between 1 and 365",
            minimum=1,
            maximum=365,
        )
    for field in settings_svc.TIME_FIELDS:
        if field in data:
            value = data[field]
            try:
                valid = isinstance(value, str) and len(value) == 5 and clock.parse_hhmm(value) and value[2] == ":"
            except ValueError:
                valid = False
            if not valid:
                raise invalid(f"invalid_{field}", "Times use the format HH:MM")
            changes[field] = value
    if not changes:
        raise invalid("nothing_to_update", "Send at least one setting")
    merged = {**settings_svc.get_settings(), **changes}
    for start, end in (
        ("check_in_start", "check_in_end"),
        ("check_out_start", "check_out_end"),
        ("day_open", "day_close"),
    ):
        if merged[start] >= merged[end]:
            raise invalid("invalid_window", f"{start} must be earlier than {end}")
    return jsonify(settings=settings_svc.save_settings(changes))


@bp.post("/maintenance/run")
@auth.login_required(*ADMIN)
def maintenance():
    """Run the daily jobs now: capture due payments, expire days, convert stay days, mark dirty rooms."""
    return jsonify(reservations_updated=reservations.sync_all(), rooms_marked_dirty=housekeeping.refresh_dirty())
