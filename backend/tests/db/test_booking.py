"""Reservation builder and virtual-day ledger (BR-25)."""

from datetime import date, datetime, timedelta, timezone

from bson import ObjectId

from src.db.booking import Item, build_reservation, stay_nights, utc_midnight
from .conftest import SEED_TIME

NIGHT = datetime(2026, 12, 1, tzinfo=timezone.utc)


def test_utc_midnight():
    expected = datetime(2026, 12, 1, tzinfo=timezone.utc)
    assert utc_midnight(date(2026, 12, 1)) == expected
    assert utc_midnight(datetime(2026, 12, 1, 18, 30, tzinfo=timezone.utc)) == expected


def test_stay_nights_exclude_check_out():
    nights = stay_nights(date(2026, 12, 1), date(2026, 12, 4))
    assert nights == [NIGHT, NIGHT + timedelta(days=1), NIGHT + timedelta(days=2)]
    assert not stay_nights(date(2026, 12, 1), date(2026, 12, 1))


def test_build_reservation():
    user, card = ObjectId(), ObjectId()
    doc = build_reservation(
        user_id=user,
        card_id=card,
        items=[Item("R-002", 1, 150000)],
        guests=2,
        check_in=date(2026, 12, 1),
        check_out=date(2026, 12, 5),
        now=SEED_TIME,
    )
    assert doc["total_cents"] == 600000
    assert doc["nights"] == 4
    assert doc["status"] == "reserved"
    assert doc["check_in"] == NIGHT
    assert len(doc["virtual_rooms"]) == 1
    assert doc["virtual_rooms"][0]["virtual_reserved"] == [
        "2026-12-01",
        "2026-12-02",
        "2026-12-03",
        "2026-12-04",
    ]
    assert [day["date"] for day in doc["virtual_days"]] == stay_nights(NIGHT, doc["check_out"])
    assert {day["status"] for day in doc["virtual_days"]} == {"reserved"}
    assert {day["virtual_room_index"] for day in doc["virtual_days"]} == {0}
    assert doc["items"] == [{"room_type_id": "R-002", "rooms": 1, "price_cents": 150000}]
    assert (doc["user_id"], doc["card_id"]) == (user, card)
    assert doc["terms_accepted_at"] == SEED_TIME


def test_build_reservation_with_several_rooms_and_types():
    doc = build_reservation(
        user_id=ObjectId(),
        card_id=ObjectId(),
        items=[("R-001", 2, 100000), ("R-005", 1, 45000)],
        guests=5,
        check_in=NIGHT,
        check_out=NIGHT + timedelta(days=2),
        now=SEED_TIME,
    )
    assert len(doc["virtual_days"]) == 6
    assert len(doc["virtual_rooms"]) == 3
    assert doc["total_cents"] == 2 * (2 * 100000 + 45000)
    per_type = [day["room_type_id"] for day in doc["virtual_days"]]
    assert per_type.count("R-001") == 4 and per_type.count("R-005") == 2


def test_reservation_documents_can_be_saved(seeded_mock_db):
    doc = build_reservation(
        user_id=ObjectId("000000000000000000000001"),
        card_id=ObjectId(),
        items=[Item("R-001", 1, 100000)],
        guests=2,
        check_in=NIGHT,
        check_out=NIGHT + timedelta(days=1),
        now=SEED_TIME,
    )
    seeded_mock_db.reservations.insert_one(doc)
    found = seeded_mock_db.reservations.find_one({"user_id": doc["user_id"]})
    assert found["virtual_days"][0]["status"] == "reserved"
