"""Front desk: check-in, stay, check-out and overrides (BR-11 to BR-14, BR-17, BR-26,
BR-27, BR-33, BR-35 to BR-38)."""

from datetime import timedelta

import pytest

from .conftest import days
from .test_reservations import book, ledger

START = 7


@pytest.fixture
def stay(client1, card, clock):
    """A 4 night R-002 booking that starts in a week."""
    return book(client1, clock, card, start=START, nights=4)


def go(clock, offset, hhmm="16:00"):
    clock.set(clock.base + timedelta(days=offset), hhmm)


def check_in(desk, res, unit="301", **extra):
    return desk.post(f"/api/staff/reservations/{res['id']}/check-in", {"room_unit_id": unit, **extra})


def unit(db, number):
    return db.room_units.find_one({"_id": number})


def metrics(db, email):
    user = db.users.find_one({"email": email})
    return db.users.find_one({"_id": user["_id"]})["staff"]["metrics"]


def test_check_in_assigns_a_room_and_consumes_the_first_day(desk, stay, clock, db):
    go(clock, START)
    response = check_in(desk, stay)
    assert response.status_code == 200, response.get_json()
    res = response.get_json()["reservation"]
    room = res["virtual_rooms"][0]
    assert res["status"] == "checked_in" and room["unit_id"] == "301" and room["state"] == "checked_in"
    assert room["converted"] == [days(clock, 0)] and len(room["virtual_reserved"]) == 3
    assert room["virtual_status"] == "partially_converted"
    assert unit(db, "301")["occupancy"] == "occupied" and unit(db, "301")["cleanliness"] == "dirty"
    assert str(unit(db, "301")["current_reservation_id"]) == res["id"]
    assert metrics(db, "booking1@example.com")["checkins_completed"] == 1
    assert metrics(db, "booking1@example.com")["room_assignments_made"] == 1


def test_each_stay_day_converts_one_entry(desk, stay, clock):
    go(clock, START)
    check_in(desk, stay)
    go(clock, START + 2)
    res = desk.get(f"/api/staff/reservations/{stay['id']}").get_json()["reservation"]
    assert len(res["virtual_rooms"][0]["converted"]) == 3 and len(res["virtual_rooms"][0]["virtual_reserved"]) == 1
    assert res["virtual_rooms"][0]["expired"] == []  # days never expire after check-in


def test_admin_can_check_in_too(admin, stay, clock):
    go(clock, START)
    assert check_in(admin, stay).status_code == 200


@pytest.mark.parametrize(
    ("offset", "hhmm", "code"),
    [
        (START - 1, "16:00", "too_early"),
        (START, "10:00", "outside_check_in_window"),
        (START, "22:30", "outside_check_in_window"),
    ],
)
def test_check_in_timing(desk, stay, clock, offset, hhmm, code):
    go(clock, offset, hhmm)
    response = check_in(desk, stay)
    assert response.status_code == 409 and response.get_json()["code"] == code


def test_check_in_window_is_configurable(desk, admin, stay, clock):
    admin.put("/api/admin/settings", {"check_in_start": "09:00"})
    go(clock, START, "10:00")
    assert check_in(desk, stay).status_code == 200


@pytest.mark.parametrize(
    ("number", "status", "code"),
    [("999", 404, "room_unit_not_found"), (None, 422, "room_unit_required"), ({"$ne": 1}, 422, "room_unit_required")],
)
def test_check_in_needs_a_real_room(desk, stay, clock, number, status, code):
    go(clock, START)
    response = desk.post(f"/api/staff/reservations/{stay['id']}/check-in", {"room_unit_id": number})
    assert response.status_code == status and response.get_json()["code"] == code


@pytest.mark.parametrize(
    "change",
    [
        {"occupancy": "occupied", "cleanliness": "dirty"},
        {"cleanliness": "dirty"},
        {"cleanliness": "cleaning"},
        {"out_of_order": True},
    ],
)
def test_only_vacant_clean_rooms_in_service_are_assignable(desk, stay, clock, db, change):
    db.room_units.update_one({"_id": "301"}, {"$set": change})
    go(clock, START)
    response = check_in(desk, stay)
    assert response.status_code == 409 and response.get_json()["code"] == "room_not_assignable"


def test_a_lower_tier_room_is_never_allowed(desk, stay, clock):
    go(clock, START)
    response = check_in(desk, stay, "201")
    assert response.status_code == 409 and response.get_json()["code"] == "room_type_mismatch"


def test_upgrade_only_when_the_booked_type_has_no_room(desk, stay, clock, db):
    go(clock, START)
    assert check_in(desk, stay, "401").status_code == 409  # 301-310 are all free
    db.room_units.update_many({"room_type_id": "R-002"}, {"$set": {"occupancy": "occupied", "cleanliness": "dirty"}})
    response = check_in(desk, stay, "401")
    assert response.status_code == 200, response.get_json()
    assert response.get_json()["reservation"]["total_cents"] == 600000  # price protection
    assert metrics(db, "booking1@example.com")["collisions_resolved"] == 1


def test_late_arrival_refunds_lost_days_at_half(desk, stay, clock, db):
    go(clock, START + 2)
    res = check_in(desk, stay).get_json()["reservation"]
    room = res["virtual_rooms"][0]
    assert room["refunded"] == [days(clock, -2), days(clock, -1)] and room["expired"] == []
    assert res["refunded_cents"] == 2 * 150000 * 50 // 100 and res["paid_cents"] == 600000
    assert room["converted"] == [days(clock, 0)] and len(room["virtual_reserved"]) == 1


def test_cannot_check_in_after_the_stay_or_twice(desk, stay, clock):
    go(clock, START)
    check_in(desk, stay)
    response = check_in(desk, stay, "302", virtual_room=0)
    assert response.status_code == 409 and response.get_json()["code"] == "already_checked_in"
    go(clock, START + 5)
    other = desk.post(f"/api/staff/reservations/{stay['id']}/check-in", {"room_unit_id": "303"})
    assert other.status_code == 409


def test_normal_check_out(desk, stay, clock, db):
    go(clock, START)
    check_in(desk, stay)
    go(clock, START + 4, "09:00")
    res = desk.post(f"/api/staff/reservations/{stay['id']}/check-out", {}).get_json()["reservation"]
    assert res["status"] == "checked_out" and res["refunded_cents"] == 0
    assert res["virtual_rooms"][0]["virtual_status"] == "converted" and len(res["virtual_rooms"][0]["converted"]) == 4
    freed = unit(db, "301")
    assert (
        freed["occupancy"] == "vacant"
        and freed["cleanliness"] == "dirty"
        and freed["current_reservation_id"] is None
    )
    assert metrics(db, "booking1@example.com")["checkouts_completed"] == 1


def test_a_checked_out_dirty_room_is_not_assignable_until_cleaned(desk, cleaner, client1, card, stay, clock):
    go(clock, START)
    check_in(desk, stay)
    go(clock, START + 4, "09:00")
    desk.post(f"/api/staff/reservations/{stay['id']}/check-out", {})
    assert "301" not in [
        r["id"] for r in desk.get("/api/staff/rooms?assignable=true&room_type_id=R-002").get_json()["rooms"]
    ]
    cleaner.post("/api/housekeeping/rooms/301/start")
    cleaner.post("/api/housekeeping/rooms/301/finish")
    assert "301" in [
        r["id"] for r in desk.get("/api/staff/rooms?assignable=true&room_type_id=R-002").get_json()["rooms"]
    ]


def test_early_departure_refunds_unused_days_at_half_without_expiring_them(desk, stay, clock):
    go(clock, START)
    check_in(desk, stay)
    go(clock, START + 2, "09:00")
    res = desk.post(f"/api/staff/reservations/{stay['id']}/check-out", {}).get_json()["reservation"]
    room = res["virtual_rooms"][0]
    assert res["status"] == "early_departure" and room["state"] == "early_departure"
    assert res["refunded_cents"] == 1 * 150000 * 50 // 100
    assert room["refunded"] == [days(clock, 1)] and room["expired"] == [] and len(room["converted"]) == 3


def test_check_out_window_and_late_check_out_charge(desk, stay, clock, db):
    go(clock, START)
    check_in(desk, stay)
    go(clock, START + 4, "06:00")
    response = desk.post(f"/api/staff/reservations/{stay['id']}/check-out", {})
    assert response.status_code == 409 and response.get_json()["code"] == "outside_check_out_window"
    go(clock, START + 4, "09:00")
    early = desk.post(f"/api/staff/reservations/{stay['id']}/check-out", {"charge_extra_night": True})
    assert early.status_code == 409 and early.get_json()["code"] == "late_checkout_not_applicable"
    go(clock, START + 4, "14:00")
    res = desk.post(f"/api/staff/reservations/{stay['id']}/check-out", {"charge_extra_night": True}).get_json()[
        "reservation"
    ]
    assert res["total_cents"] == 750000 and res["paid_cents"] == 750000
    assert ("extra_charge", 150000) in ledger(db, res)


def test_late_check_out_is_never_charged_automatically(desk, stay, clock):
    go(clock, START)
    check_in(desk, stay)
    go(clock, START + 4, "15:00")
    res = desk.post(f"/api/staff/reservations/{stay['id']}/check-out", {}).get_json()["reservation"]
    assert res["total_cents"] == 600000


def test_check_out_of_a_room_not_checked_in(desk, stay):
    response = desk.post(f"/api/staff/reservations/{stay['id']}/check-out", {})
    assert response.status_code == 409 and response.get_json()["code"] == "not_checked_in"


def test_evict(desk, stay, clock, db):
    go(clock, START)
    check_in(desk, stay)
    res = desk.post(f"/api/staff/reservations/{stay['id']}/evict", {}).get_json()["reservation"]
    room = res["virtual_rooms"][0]
    assert res["status"] == "evicted" and len(room["forfeited"]) == 3 and res["refunded_cents"] == 0
    assert unit(db, "301")["occupancy"] == "vacant"


def test_switch_room_same_and_other_category(desk, stay, clock, db):
    go(clock, START)
    check_in(desk, stay)
    res = desk.post(f"/api/staff/reservations/{stay['id']}/switch-room", {"room_unit_id": "302"}).get_json()[
        "reservation"
    ]
    assert res["virtual_rooms"][0]["unit_id"] == "302" and res["virtual_rooms"][0]["room_type_id"] == "R-002"
    assert unit(db, "301")["occupancy"] == "vacant" and unit(db, "301")["cleanliness"] == "dirty"
    assert unit(db, "302")["occupancy"] == "occupied"
    res = desk.post(f"/api/staff/reservations/{stay['id']}/switch-room", {"room_unit_id": "401"}).get_json()[
        "reservation"
    ]
    assert res["virtual_rooms"][0]["room_type_id"] == "R-003" and res["virtual_rooms"][0]["price_cents"] == 150000
    assert desk.post(f"/api/staff/reservations/{stay['id']}/switch-room", {"room_unit_id": "302"}).status_code == 409


def test_extend_a_stay(desk, stay, clock, db):
    go(clock, START)
    check_in(desk, stay)
    res = desk.post(f"/api/staff/reservations/{stay['id']}/extend", {"extra_nights": 2}).get_json()["reservation"]
    assert res["check_out"] == days(clock, 6) and res["nights"] == 6
    assert res["total_cents"] == 900000 and res["paid_cents"] == 900000
    assert ("extra_charge", 300000) in ledger(db, res)
    for bad, code in (
        (0, "invalid_extra_nights"),
        (31, "invalid_extra_nights"),
        (25, "stay_too_long"),
        ("x", "invalid_extra_nights"),
    ):
        response = desk.post(f"/api/staff/reservations/{stay['id']}/extend", {"extra_nights": bad})
        assert response.status_code == 422 and response.get_json()["code"] == code


def test_extend_needs_a_stay_in_progress(desk, stay):
    assert desk.post(f"/api/staff/reservations/{stay['id']}/extend", {"extra_nights": 1}).status_code == 409


def test_bundle_rooms_check_in_one_by_one(desk, client1, card, clock):
    res = book(client1, clock, card, start=START, nights=2, guests=2, rooms=[{"room_type_id": "R-001", "quantity": 2}])
    go(clock, START)
    first = check_in(desk, res, "201").get_json()["reservation"]
    assert first["status"] == "checked_in"
    second = check_in(desk, res, "202", virtual_room=1).get_json()["reservation"]
    assert [r["unit_id"] for r in second["virtual_rooms"]] == ["201", "202"]
    go(clock, START + 2, "09:00")
    one = desk.post(f"/api/staff/reservations/{res['id']}/check-out", {"virtual_room": 0}).get_json()["reservation"]
    assert one["status"] == "checked_in"
    done = desk.post(f"/api/staff/reservations/{res['id']}/check-out", {"virtual_room": 1}).get_json()["reservation"]
    assert done["status"] == "checked_out"


def test_staff_list_filters_and_detail(desk, stay, client2, card, clock):
    listed = desk.get("/api/staff/reservations").get_json()["reservations"]
    assert [r["id"] for r in listed] == [stay["id"]]
    assert desk.get("/api/staff/reservations?status=cancelled").get_json()["reservations"] == []
    assert len(desk.get(f"/api/staff/reservations?date={days(clock, START + 1)}").get_json()["reservations"]) == 1
    assert desk.get(f"/api/staff/reservations?date={days(clock, START + 4)}").get_json()["reservations"] == []
    assert desk.get("/api/staff/reservations?status=bogus").status_code == 422
    assert desk.get("/api/staff/reservations?user_id=zzz").status_code == 422
    detail = desk.get(f"/api/staff/reservations/{stay['id']}").get_json()
    assert detail["guest"]["email"] == "client1@example.com"
    assert desk.get("/api/staff/reservations/nope").status_code == 404


def test_staff_routes_are_role_protected(client1, cleaner, anon, stay):
    for who in (client1, cleaner):
        assert who.get("/api/staff/reservations").status_code == 403
        assert who.post(f"/api/staff/reservations/{stay['id']}/check-in", {"room_unit_id": "301"}).status_code == 403
    assert anon.get("/api/staff/reservations").status_code == 401


def test_staff_can_change_dates_and_rebook_for_a_client(desk, stay, clock):
    moved = desk.post(
        f"/api/staff/reservations/{stay['id']}/change-dates",
        {"check_in": days(clock, 10), "check_out": days(clock, 14)},
    )
    assert moved.status_code == 200 and moved.get_json()["reservation"]["check_in"] == days(clock, 10)
    go(clock, 13)
    res = desk.get(f"/api/staff/reservations/{stay['id']}").get_json()["reservation"]
    expired = res["virtual_rooms"][0]["expired"][0]
    rebooked = desk.post(
        f"/api/staff/reservations/{stay['id']}/rebook-expired", {"from_date": expired, "to_date": days(clock, 20)}
    )
    assert rebooked.status_code == 200
