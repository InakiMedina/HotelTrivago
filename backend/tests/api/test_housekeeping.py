"""Housekeeping queue and the dirty-room timing (BR-23, BR-33, BR-34, ST-4)."""

from datetime import timedelta

from .conftest import days
from .test_reservations import book
from .test_staff_flow import check_in, go, metrics, unit


def numbers(response):
    return [room["id"] for room in response.get_json()["rooms"]]


def test_queue_is_empty_on_a_clean_hotel(cleaner):
    assert cleaner.get("/api/housekeeping/rooms").get_json()["count"] == 0
    assert cleaner.get("/api/housekeeping/rooms?status=all").get_json()["count"] == 60
    assert cleaner.get("/api/housekeeping/rooms?status=bogus").status_code == 422


def test_cleaning_an_occupied_room_leaves_it_dirty(desk, cleaner, client1, card, clock, db):
    res = book(client1, clock, card, start=7)
    go(clock, 7)
    check_in(desk, res)
    assert numbers(cleaner.get("/api/housekeeping/rooms")) == ["301"]
    started = cleaner.post("/api/housekeeping/rooms/301/start").get_json()["room"]
    assert started["status"] == "occupied_currently_cleaning"
    finished = cleaner.post("/api/housekeeping/rooms/301/finish").get_json()["room"]
    assert finished["status"] == "occupied_dirty" and unit(db, "301")["cleanliness"] == "dirty"
    assert metrics(db, "cleaning1@example.com")["rooms_cleaned"] == 1


def test_checkout_while_cleaning_keeps_cleaning_and_finishing_makes_it_available(
    desk, cleaner, client1, card, clock, db
):
    res = book(client1, clock, card, start=7, nights=1)
    go(clock, 7)
    check_in(desk, res)
    cleaner.post("/api/housekeeping/rooms/301/start")
    go(clock, 8, "09:00")
    desk.post(f"/api/staff/reservations/{res['id']}/check-out", {})
    assert unit(db, "301")["cleanliness"] == "cleaning" and unit(db, "301")["occupancy"] == "vacant"
    done = cleaner.post("/api/housekeeping/rooms/301/finish").get_json()["room"]
    assert done["status"] == "available_clean" and unit(db, "301")["clean_since"] is not None
    assert metrics(db, "cleaning1@example.com")["active_cleaning_tasks"] == 0


def test_invalid_transitions(cleaner):
    assert cleaner.post("/api/housekeeping/rooms/301/start").status_code == 409
    assert cleaner.post("/api/housekeeping/rooms/301/finish").status_code == 409
    assert cleaner.post("/api/housekeeping/rooms/999/start").status_code == 404


def test_roles(desk, cleaner, admin, client1, anon):
    assert desk.get("/api/housekeeping/rooms").status_code == 200
    assert desk.post("/api/housekeeping/rooms/301/start").status_code == 403
    assert client1.get("/api/housekeeping/rooms").status_code == 403
    assert anon.get("/api/housekeeping/rooms").status_code == 401


def test_vacant_rooms_get_dirty_after_the_threshold(cleaner, clock, db):
    clock.current = db.room_units.find_one({"_id": "101"})["clean_since"] + timedelta(days=9)
    assert cleaner.get("/api/housekeeping/rooms").get_json()["count"] == 0
    clock.current += timedelta(days=2)
    assert cleaner.get("/api/housekeeping/rooms").get_json()["count"] == 60


def test_the_threshold_is_configurable(admin, cleaner, clock, db):
    admin.put("/api/admin/settings", {"dirty_after_days": 3})
    clock.current = db.room_units.find_one({"_id": "101"})["clean_since"] + timedelta(days=4)
    assert cleaner.get("/api/housekeeping/rooms").get_json()["count"] == 60


def test_day_helper_is_used(clock):
    assert days(clock, 1) > days(clock, 0)
