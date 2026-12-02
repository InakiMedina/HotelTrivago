"""Staff management, salaries, payroll, policies and maintenance (BR-18 to BR-22, BR-29, BR-36)."""

import pytest

from .test_reservations import book
from .test_staff_flow import START, check_in, go

HIRE = {
    "email": "newdesk@example.com",
    "password": "DeskPass123",
    "role": "booking_staff",
    "first_name": "New",
    "last_name": "Desk",
}


def hire(admin, **change):
    return admin.post("/api/admin/staff", {**HIRE, **change})


def test_hire_inherits_the_role_base_rate(admin, anon):
    response = hire(admin)
    assert response.status_code == 201
    staff = response.get_json()["staff"]
    assert staff["hourly_rate"] == 120 and staff["tied_to_base"] is True and staff["metrics"]["checkins_completed"] == 0
    assert anon.post("/api/auth/login", {"email": "newdesk@example.com", "password": "DeskPass123"}).status_code == 200
    assert hire(admin, email="clean@example.com", role="cleaning_staff").get_json()["staff"]["hourly_rate"] == 90


@pytest.mark.parametrize(
    ("change", "status", "code"),
    [
        ({"role": "admin"}, 422, "invalid_role"),
        ({"role": "user"}, 422, "invalid_role"),
        ({"email": "bad"}, 422, "invalid_email_format"),
        ({"password": "short1"}, 422, "password_length"),
        ({"email": "booking1@example.com"}, 409, "email_already_registered"),
    ],
)
def test_hire_validation(admin, change, status, code):
    response = hire(admin, **change)
    assert response.status_code == status and response.get_json()["code"] == code


def test_only_admins_manage_staff(desk, cleaner, client1, anon):
    for who in (desk, cleaner, client1):
        assert who.get("/api/admin/staff").status_code == 403
        assert who.post("/api/admin/staff", HIRE).status_code == 403
        assert who.put("/api/admin/settings", {"dirty_after_days": 3}).status_code == 403
        assert who.post("/api/admin/payroll/run").status_code == 403
    assert anon.get("/api/admin/staff").status_code == 401


def test_list_and_filter(admin):
    hire(admin)
    assert len(admin.get("/api/admin/staff").get_json()["staff"]) == 3
    assert [s["email"] for s in admin.get("/api/admin/staff?role=cleaning_staff").get_json()["staff"]] == [
        "cleaning1@example.com"
    ]
    assert admin.get("/api/admin/staff?role=admin").status_code == 422
    assert admin.get("/api/admin/staff?status=bogus").status_code == 422


def test_fire_ends_sessions_and_blocks_login(admin, desk, anon):
    user_id = admin.get("/api/admin/staff?role=booking_staff").get_json()["staff"][0]["id"]
    assert desk.get("/api/staff/reservations").status_code == 200
    assert admin.delete(f"/api/admin/staff/{user_id}").get_json()["staff"]["status"] == "terminated"
    assert desk.get("/api/staff/reservations").status_code == 401
    assert (
        anon.post("/api/auth/login", {"email": "booking1@example.com", "password": "Booking1Pass"}).status_code == 401
    )
    assert admin.delete("/api/admin/staff/000000000000000000000001").status_code == 404  # a client, not staff
    assert admin.delete("/api/admin/staff/nope").status_code == 404


def test_individual_salary_respects_the_floor(admin):
    user_id = admin.get("/api/admin/staff?role=booking_staff").get_json()["staff"][0]["id"]
    ok = admin.patch(f"/api/admin/staff/{user_id}/salary", {"hourly_rate": 110})  # above the beta floor of 100
    assert (
        ok.status_code == 200
        and ok.get_json()["staff"]["hourly_rate"] == 110
        and ok.get_json()["staff"]["tied_to_base"] is False
    )
    assert admin.patch(f"/api/admin/staff/{user_id}/salary", {"hourly_rate": 100}).status_code == 200
    below = admin.patch(f"/api/admin/staff/{user_id}/salary", {"hourly_rate": 99.99})
    assert below.status_code == 422 and below.get_json()["code"] == "salary_below_minimum"
    for bad in (0, -5, "abc", None, True):
        assert admin.patch(f"/api/admin/staff/{user_id}/salary", {"hourly_rate": bad}).status_code == 422


def test_base_rate_increase_lifts_tied_staff_only(admin):
    tied = hire(admin).get_json()["staff"]["id"]
    detached = hire(admin, email="other@example.com").get_json()["staff"]["id"]
    admin.patch(f"/api/admin/staff/{detached}/salary", {"hourly_rate": 150})
    assert admin.put("/api/admin/role-configs/booking_staff", {"base_hourly_rate": 140}).status_code == 200
    rate = lambda user_id: admin.get(f"/api/admin/staff/{user_id}").get_json()["staff"]["hourly_rate"]
    assert rate(tied) == 140 and rate(detached) == 150


def test_base_rate_decrease_changes_nobody(admin):
    tied = hire(admin).get_json()["staff"]["id"]
    assert admin.put("/api/admin/role-configs/booking_staff", {"base_hourly_rate": 100}).status_code == 200
    assert admin.get(f"/api/admin/staff/{tied}").get_json()["staff"]["hourly_rate"] == 120
    assert hire(admin, email="later@example.com").get_json()["staff"]["hourly_rate"] == 100


def test_role_config_validation(admin):
    assert (
        admin.put("/api/admin/role-configs/booking_staff", {"base_hourly_rate": 50}).status_code == 422
    )  # below the floor of 80
    assert admin.put("/api/admin/role-configs/booking_staff", {}).status_code == 422
    assert admin.put("/api/admin/role-configs/admin", {"base_hourly_rate": 300}).status_code == 422
    assert admin.put("/api/admin/role-configs/booking_staff", {"min_hourly_rate": 70}).status_code == 200
    roles = {r["role"]: r for r in admin.get("/api/admin/role-configs").get_json()["roles"]}
    assert roles["booking_staff"]["min_hourly_rate"] == 70 and roles["cleaning_staff"]["base_hourly_rate"] == 90


def test_logging_hours_and_payroll(admin, desk, cleaner, db):
    assert desk.post("/api/staff/me/hours", {"hours": 8}).status_code == 200
    assert desk.post("/api/staff/me/hours", {"hours": 7.5}).get_json()["staff"]["hours_worked_in_period"] == 15.5
    cleaner.post("/api/staff/me/hours", {"hours": 10})
    for bad in (0, 25, "x", None, -1):
        assert desk.post("/api/staff/me/hours", {"hours": bad}).status_code == 422
    assert admin.post("/api/staff/me/hours", {"hours": 1}).status_code == 403
    run = admin.post("/api/admin/payroll/run")
    assert run.status_code == 201
    amounts = {p["role"]: p["amount_cents"] for p in run.get_json()["payouts"]}
    assert amounts == {"booking_staff": 186000, "cleaning_staff": 90000} and run.get_json()["total_cents"] == 276000
    me = desk.get("/api/staff/me").get_json()
    assert me["staff"]["hours_worked_in_period"] == 0 and me["staff"]["total_lifetime_hours"] == 15.5
    assert me["payouts"][0]["amount"] == 1860
    assert len(admin.get("/api/admin/payroll").get_json()["payouts"]) == 2
    again = admin.post("/api/admin/payroll/run").get_json()
    assert again["total_cents"] == 0


def test_payroll_skips_terminated_staff(admin, db):
    user_id = admin.get("/api/admin/staff?role=cleaning_staff").get_json()["staff"][0]["id"]
    admin.delete(f"/api/admin/staff/{user_id}")
    db.users.update_one(
        {"email": "booking1@example.com"},
        {"$set": {"staff.minutes_in_period": 60}},
    )
    assert [p["role"] for p in admin.post("/api/admin/payroll/run").get_json()["payouts"]] == ["booking_staff"]


def test_staff_detail_shows_work_metrics(admin, desk, client1, card, clock):
    res = book(client1, clock, card, start=START)
    go(clock, START)
    check_in(desk, res)
    user_id = admin.get("/api/admin/staff?role=booking_staff").get_json()["staff"][0]["id"]
    metrics = admin.get(f"/api/admin/staff/{user_id}").get_json()["staff"]["metrics"]
    assert metrics["checkins_completed"] == 1 and metrics["room_assignments_made"] == 1


def test_settings_round_trip_and_validation(admin):
    assert admin.get("/api/admin/settings").get_json()["settings"]["non_expired_refund_pct"] == 70
    changed = admin.put(
        "/api/admin/settings", {"expired_refund_pct": 40, "check_out_end": "12:00", "dirty_after_days": 5}
    )
    assert changed.status_code == 200 and changed.get_json()["settings"]["check_out_end"] == "12:00"
    assert admin.get("/api/admin/settings").get_json()["settings"]["expired_refund_pct"] == 40
    for bad in (
        {"expired_refund_pct": 101},
        {"expired_refund_pct": -1},
        {"expired_refund_pct": "x"},
        {"dirty_after_days": 0},
        {"check_in_start": "25:00"},
        {"check_in_start": "9:00"},
        {"check_in_start": "23:00", "check_in_end": "22:00"},
        {},
        {"day_open": 700},
    ):
        response = admin.put("/api/admin/settings", bad)
        assert response.status_code == 422, bad


def test_maintenance_job(admin, client1, card, clock):
    from datetime import timedelta

    res = book(client1, clock, card, start=2)
    clock.set(clock.base + timedelta(days=5))
    result = admin.post("/api/admin/maintenance/run").get_json()
    assert result["reservations_updated"] == 1
    assert admin.post("/api/admin/maintenance/run").get_json()["reservations_updated"] == 0
    assert res["id"]
