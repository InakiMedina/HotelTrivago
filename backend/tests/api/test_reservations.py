"""Booking, cancellation, refunds and date changes (BR-02 to BR-17, BR-25 to BR-32)."""

from datetime import timedelta

import pytest

from .conftest import days


def booking(clock, card, start=7, nights=4, rooms=None, guests=2):
    return {
        "check_in": days(clock, start),
        "check_out": days(clock, start + nights),
        "guests": guests,
        "rooms": rooms or [{"room_type_id": "R-002", "quantity": 1}],
        "card_id": card,
    }


def book(client, clock, card, **kw):
    response = client.post("/api/reservations", booking(clock, card, **kw))
    assert response.status_code == 201, response.get_json()
    return response.get_json()["reservation"]


def ledger(db, reservation):
    from bson import ObjectId

    return [(p["type"], p["amount_cents"]) for p in db.payments.find({"reservation_id": ObjectId(reservation["id"])})]


def test_booking_creates_a_virtual_room_with_one_entry_per_day(client1, card, clock, db):
    res = book(client1, clock, card)
    assert res["status"] == "reserved" and res["total_cents"] == 600000 and res["nights"] == 4
    room = res["virtual_rooms"][0]
    assert room["virtual_reserved"] == [days(clock, 7 + i) for i in range(4)]
    assert room["virtual_status"] == "active" and room["unit_id"] is None
    assert res["payment_status"] == "authorized" and res["paid_cents"] == 0
    assert res["capture_on"] == days(clock, 6)
    assert ledger(db, res) == [("authorization", 600000)]


def test_booking_a_bundle_of_rooms(client1, card, clock):
    res = book(
        client1,
        clock,
        card,
        guests=5,
        rooms=[{"room_type_id": "R-001", "quantity": 2}, {"room_type_id": "R-005", "quantity": 1}],
    )
    assert res["rooms_count"] == 3 and len(res["virtual_rooms"]) == 3
    assert res["total_cents"] == (100000 * 2 + 45000) * 4


def test_unlinked_virtual_days_are_normalized_when_cancelling(client1, card, clock, db):
    from bson import ObjectId

    res = book(client1, clock, card)
    doc = db.reservations.find_one({"_id": ObjectId(res["id"])})
    for day in doc["virtual_days"]:
        day.pop("virtual_room_index")
        day["date"] = day["date"].replace(tzinfo=None)
    db.reservations.replace_one({"_id": doc["_id"]}, doc)

    response = client1.post(f"/api/reservations/{res['id']}/cancel")
    assert response.status_code == 200
    persisted = db.reservations.find_one({"_id": doc["_id"]})
    assert len(persisted["virtual_days"]) == 4
    assert {day["virtual_room_index"] for day in persisted["virtual_days"]} == {0}
    assert {day["status"] for day in persisted["virtual_days"]} == {"refunded"}


def test_booking_close_to_check_in_charges_immediately(client1, card, clock, db):
    res = book(client1, clock, card, start=1)
    assert res["payment_status"] == "captured" and res["paid_cents"] == 600000
    assert [t for t, _ in ledger(db, res)] == ["authorization", "capture"]


@pytest.mark.parametrize(
    ("change", "status", "code"),
    [
        ({"check_in": "{-1}"}, 422, "checkin_in_past"),
        ({"check_out": "{+7}"}, 422, "checkout_not_after_checkin"),
        ({"guests": 11}, 422, "guests_out_of_range"),
        ({"guests": 5}, 422, "rooms_too_few"),
        ({"guests": 0}, 422, "guests_out_of_range"),
        ({"rooms": []}, 422, "rooms_required"),
        ({"rooms": [{"room_type_id": "R-999"}]}, 404, "room_not_found"),
        ({"rooms": [{"room_type_id": {"$ne": None}}]}, 422, "invalid_rooms"),
        ({"rooms": [{"room_type_id": "R-002", "quantity": 6}]}, 422, "invalid_rooms"),
        ({"rooms": [{"room_type_id": "R-005", "quantity": 1}], "guests": 2}, 422, "capacity_exceeded"),
        ({"card_id": None}, 422, "card_required"),
        ({"card_id": "000000000000000000000999"}, 422, "card_not_found"),
    ],
)
def test_booking_validation(client1, card, clock, change, status, code):
    body = booking(clock, card)
    for key, value in change.items():
        if isinstance(value, str) and value.startswith("{"):
            value = days(clock, int(value[1:-1]))
        body[key] = value
    response = client1.post("/api/reservations", body)
    assert response.status_code == status and response.get_json()["code"] == code


def test_only_clients_can_book(desk, admin, anon, card, clock):
    for who in (desk, admin):
        assert who.post("/api/reservations", booking(clock, card)).status_code == 403
    assert anon.post("/api/reservations", booking(clock, card)).status_code == 401


def test_cannot_use_someone_elses_card(client2, card, clock):
    response = client2.post("/api/reservations", booking(clock, card))
    assert response.status_code == 422 and response.get_json()["code"] == "card_not_found"


def test_overbooking_cap_blocks_the_next_booking(client1, card, clock, db):
    from src.services import availability

    with client1.http.application.app_context():
        assert availability.capacity("R-004") == 11
    for _ in range(11):
        book(client1, clock, card, rooms=[{"room_type_id": "R-004", "quantity": 1}], nights=1)
    response = client1.post(
        "/api/reservations", booking(clock, card, nights=1, rooms=[{"room_type_id": "R-004", "quantity": 1}])
    )
    assert response.status_code == 409 and response.get_json()["code"] == "room_unavailable"
    assert (
        client1.post(
            "/api/reservations", booking(clock, card, start=8, nights=1, rooms=[{"room_type_id": "R-004"}])
        ).status_code
        == 201
    )


def test_history_and_privacy(client1, client2, card, clock):
    res = book(client1, clock, card)
    assert [r["id"] for r in client1.get("/api/reservations").get_json()["reservations"]] == [res["id"]]
    assert client2.get("/api/reservations").get_json()["reservations"] == []
    assert client2.get(f"/api/reservations/{res['id']}").status_code == 404
    assert client1.get(f"/api/reservations/{res['id']}").status_code == 200
    assert client1.get("/api/reservations/nope").status_code == 404


# ---------------------------------------------------------------- cancellation
def test_cancel_a_day_before_check_in_is_free_and_voids_the_authorization(client1, card, clock, db):
    res = book(client1, clock, card)
    clock.set(clock.today + timedelta(days=5))  # check_in - 2 days
    done = client1.post(f"/api/reservations/{res['id']}/cancel").get_json()["reservation"]
    assert done["status"] == "cancelled" and done["payment_status"] == "voided"
    assert done["paid_cents"] == 0 and done["refunded_cents"] == 0
    assert done["virtual_rooms"][0]["state"] == "cancelled" and done["virtual_rooms"][0]["virtual_reserved"] == []
    assert ("void", 600000) in ledger(db, done)


def test_cancel_exactly_one_day_before_check_in_refunds_everything(client1, card, clock):
    res = book(client1, clock, card)
    clock.set(clock.today + timedelta(days=6), "23:00")  # check_in - 1 day: captured, still free
    done = client1.post(f"/api/reservations/{res['id']}/cancel").get_json()["reservation"]
    assert done["paid_cents"] == 600000 and done["refunded_cents"] == 600000


def test_late_cancellation_refunds_unused_days_at_the_configured_percentage(client1, card, clock, admin):
    res = book(client1, clock, card)
    clock.set(clock.today + timedelta(days=7), "10:00")  # check-in day
    done = client1.post(f"/api/reservations/{res['id']}/cancel").get_json()["reservation"]
    assert done["refunded_cents"] == 4 * 150000 * 70 // 100


def test_late_cancellation_splits_expired_and_unused_days(client1, card, clock):
    res = book(client1, clock, card)
    clock.set(clock.today + timedelta(days=9), "10:00")  # two days expired, two left
    done = client1.post(f"/api/reservations/{res['id']}/cancel").get_json()["reservation"]
    assert done["refunded_cents"] == 2 * 150000 * 70 // 100 + 2 * 150000 * 50 // 100


def test_refund_percentages_are_configurable(client1, card, clock, admin):
    assert admin.put("/api/admin/settings", {"non_expired_refund_pct": 80}).status_code == 200
    res = book(client1, clock, card)
    clock.set(clock.today + timedelta(days=7), "10:00")
    done = client1.post(f"/api/reservations/{res['id']}/cancel").get_json()["reservation"]
    assert done["refunded_cents"] == 480000


def test_cannot_cancel_twice_or_someone_elses(client1, client2, card, clock):
    res = book(client1, clock, card)
    assert client2.post(f"/api/reservations/{res['id']}/cancel").status_code == 404
    assert client1.post(f"/api/reservations/{res['id']}/cancel").status_code == 200
    response = client1.post(f"/api/reservations/{res['id']}/cancel")
    assert response.status_code == 409 and response.get_json()["code"] == "not_cancellable"


def test_cancelled_booking_frees_capacity(client1, card, clock, anon):
    for _ in range(11):
        res = book(client1, clock, card, rooms=[{"room_type_id": "R-004"}], nights=1)
    assert client1.post(f"/api/reservations/{res['id']}/cancel").status_code == 200
    assert (
        client1.post("/api/reservations", booking(clock, card, nights=1, rooms=[{"room_type_id": "R-004"}])).status_code
        == 201
    )


# ---------------------------------------------------------------- the daily sync
def test_payment_is_captured_when_the_day_before_check_in_arrives(client1, card, clock):
    res = book(client1, clock, card)
    clock.set(clock.today + timedelta(days=6))
    seen = client1.get(f"/api/reservations/{res['id']}").get_json()["reservation"]
    assert seen["payment_status"] == "captured" and seen["paid_cents"] == 600000


def test_days_that_pass_before_check_in_expire_one_by_one(client1, card, clock):
    res = book(client1, clock, card)
    clock.set(clock.today + timedelta(days=9))
    room = client1.get(f"/api/reservations/{res['id']}").get_json()["reservation"]["virtual_rooms"][0]
    assert room["expired"] == [days(clock, -2), days(clock, -1)] and len(room["virtual_reserved"]) == 2


# ---------------------------------------------------------------- date changes
def test_free_date_change_a_day_or_more_before_check_in(client1, card, clock):
    res = book(client1, clock, card)
    moved = client1.post(
        f"/api/reservations/{res['id']}/change-dates", {"check_in": days(clock, 10), "check_out": days(clock, 14)}
    ).get_json()["reservation"]
    assert (
        moved["check_in"] == days(clock, 10)
        and moved["total_cents"] == 600000
        and moved["capture_on"] == days(clock, 9)
    )
    assert moved["virtual_rooms"][0]["virtual_reserved"][0] == days(clock, 10)


def test_date_change_rules(client1, card, clock):
    res = book(client1, clock, card)
    url = f"/api/reservations/{res['id']}/change-dates"
    response = client1.post(url, {"check_in": days(clock, 10), "check_out": days(clock, 13)})
    assert response.status_code == 422 and response.get_json()["code"] == "nights_must_match"
    assert client1.post(url, {"check_in": days(clock, -1), "check_out": days(clock, 3)}).status_code == 422
    clock.set(clock.today + timedelta(days=7), "10:00")
    response = client1.post(url, {"check_in": days(clock, 3), "check_out": days(clock, 7)})
    assert response.status_code == 409 and response.get_json()["code"] == "date_change_not_allowed"


def test_rebooking_an_expired_day_costs_a_twenty_percent_premium(client1, card, clock, db):
    res = book(client1, clock, card)
    clock.set(clock.today + timedelta(days=8))
    expired = client1.get(f"/api/reservations/{res['id']}").get_json()["reservation"]["virtual_rooms"][0]["expired"][0]
    url = f"/api/reservations/{res['id']}/rebook-expired"
    moved = client1.post(url, {"virtual_room": 0, "from_date": expired, "to_date": days(clock, 20)})
    assert moved.status_code == 200, moved.get_json()
    body = moved.get_json()["reservation"]
    assert body["paid_cents"] == 600000 + 30000 and body["total_cents"] == 630000
    assert expired not in body["virtual_rooms"][0]["expired"]
    assert days(clock, 20) in body["virtual_rooms"][0]["virtual_reserved"]
    assert body["check_out"] == days(clock, 21)


def test_only_expired_days_can_be_rebooked(client1, card, clock):
    res = book(client1, clock, card)
    url = f"/api/reservations/{res['id']}/rebook-expired"
    response = client1.post(url, {"from_date": days(clock, 8), "to_date": days(clock, 20)})
    assert response.status_code == 409 and response.get_json()["code"] == "day_not_expired"
    assert client1.post(url, {"from_date": "nope", "to_date": days(clock, 20)}).status_code == 422
