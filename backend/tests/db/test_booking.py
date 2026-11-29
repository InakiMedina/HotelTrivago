"""Reservation builder and overbooking counter (BR-10, BR-25)."""

from datetime import date, datetime, timedelta, timezone

import pytest
from bson import ObjectId

from src.db.booking import (
    Item,
    build_reservation,
    overbooking_limit,
    physical_rooms,
    release_inventory,
    reserve_inventory,
    stay_nights,
    utc_midnight,
)

from .conftest import SEED_TIME

NIGHT = datetime(2026, 12, 1, tzinfo=timezone.utc)


def _reserved(db, room_type_id="R-001", night=NIGHT):
    doc = db.inventory_days.find_one({"room_type_id": room_type_id, "date": night})
    return doc["reserved"] if doc else 0


# --- dates and limits -------------------------------------------------------


def test_utc_midnight():
    expected = datetime(2026, 12, 1, tzinfo=timezone.utc)
    assert utc_midnight(date(2026, 12, 1)) == expected
    assert utc_midnight(datetime(2026, 12, 1, 18, 30, tzinfo=timezone.utc)) == expected


def test_stay_nights_exclude_check_out():
    nights = stay_nights(date(2026, 12, 1), date(2026, 12, 4))
    assert nights == [NIGHT, NIGHT + timedelta(days=1), NIGHT + timedelta(days=2)]
    assert not stay_nights(date(2026, 12, 1), date(2026, 12, 1))


@pytest.mark.parametrize(
    ("rooms", "limit"),
    [(20, 22), (10, 11), (9, 9), (1, 1), (0, 0)],  # rooms-and-pricing.md section 1
)
def test_overbooking_limit(rooms, limit):
    assert overbooking_limit(rooms) == limit


def test_physical_rooms_skip_out_of_order(seeded_mock_db):
    assert physical_rooms(seeded_mock_db, "R-001") == 20
    seeded_mock_db.room_units.update_one({"_id": "201"}, {"$set": {"out_of_order": True}})
    assert physical_rooms(seeded_mock_db, "R-001") == 19
    assert overbooking_limit(physical_rooms(seeded_mock_db, "R-001")) == 20


# --- reservation documents --------------------------------------------------


def test_build_reservation():
    user, card = ObjectId(), ObjectId()
    doc = build_reservation(
        user_id=user,
        payment_card_id=card,
        items=[Item("R-002", 1, 150000)],
        guests=2,
        check_in=date(2026, 12, 1),
        check_out=date(2026, 12, 5),
        now=SEED_TIME,
    )
    # rooms-and-pricing.md 4.3: 4 nights of R-002 at 1,500 MXN = 6,000 MXN
    assert doc["total_cents"] == 600000
    assert doc["nights"] == 4
    assert doc["status"] == "reserved"
    assert doc["check_in"] == NIGHT
    assert [day["date"] for day in doc["virtual_days"]] == stay_nights(NIGHT, doc["check_out"])
    assert {day["status"] for day in doc["virtual_days"]} == {"reserved"}
    assert doc["items"] == [{"room_type_id": "R-002", "rooms": 1, "price_cents": 150000}]
    assert (doc["user_id"], doc["payment_card_id"]) == (user, card)
    assert doc["terms_accepted_at"] == SEED_TIME


def test_build_reservation_with_several_rooms_and_types():
    doc = build_reservation(
        user_id=ObjectId(),
        payment_card_id=ObjectId(),
        items=[("R-001", 2, 100000), ("R-005", 1, 45000)],
        guests=5,
        check_in=NIGHT,
        check_out=NIGHT + timedelta(days=2),
        now=SEED_TIME,
    )
    assert len(doc["virtual_days"]) == 6  # 3 rooms x 2 nights
    assert doc["total_cents"] == 2 * (2 * 100000 + 45000)
    per_type = [day["room_type_id"] for day in doc["virtual_days"]]
    assert per_type.count("R-001") == 4 and per_type.count("R-005") == 2


def test_reservation_documents_can_be_saved(seeded_mock_db):
    doc = build_reservation(
        user_id=ObjectId("000000000000000000000001"),
        payment_card_id=ObjectId(),
        items=[Item("R-001", 1, 100000)],
        guests=2,
        check_in=NIGHT,
        check_out=NIGHT + timedelta(days=1),
        now=SEED_TIME,
    )
    seeded_mock_db.reservations.insert_one(doc)
    found = seeded_mock_db.reservations.find_one({"user_id": doc["user_id"]})
    assert found["virtual_days"][0]["status"] == "reserved"


# --- overbooking counter ----------------------------------------------------


def test_reserve_until_the_limit(seeded_mock_db):
    # booking.feature @BR-10: R-001 (20 rooms, limit 22)
    limit = overbooking_limit(physical_rooms(seeded_mock_db, "R-001"))
    for _ in range(21):
        assert reserve_inventory(seeded_mock_db, "R-001", [NIGHT], 1, limit, now=SEED_TIME)
    assert reserve_inventory(seeded_mock_db, "R-001", [NIGHT], 1, limit, now=SEED_TIME)  # 22nd
    assert not reserve_inventory(seeded_mock_db, "R-001", [NIGHT], 1, limit, now=SEED_TIME)
    assert _reserved(seeded_mock_db) == 22
    assert seeded_mock_db.inventory_days.count_documents({}) == 1


def test_several_rooms_at_once(seeded_mock_db):
    assert reserve_inventory(seeded_mock_db, "R-002", [NIGHT], 5, 11, now=SEED_TIME)
    assert reserve_inventory(seeded_mock_db, "R-002", [NIGHT], 5, 11, now=SEED_TIME)
    assert not reserve_inventory(seeded_mock_db, "R-002", [NIGHT], 2, 11, now=SEED_TIME)
    assert reserve_inventory(seeded_mock_db, "R-002", [NIGHT], 1, 11, now=SEED_TIME)
    assert _reserved(seeded_mock_db, "R-002") == 11


def test_more_rooms_than_the_limit(seeded_mock_db):
    assert not reserve_inventory(seeded_mock_db, "R-005", [NIGHT], 2, 1, now=SEED_TIME)
    assert seeded_mock_db.inventory_days.count_documents({}) == 0


def test_a_full_night_undoes_the_others(seeded_mock_db):
    nights = stay_nights(NIGHT, NIGHT + timedelta(days=3))
    assert reserve_inventory(seeded_mock_db, "R-001", [nights[2]], 2, 2, now=SEED_TIME)
    assert not reserve_inventory(seeded_mock_db, "R-001", nights, 1, 2, now=SEED_TIME)
    assert [_reserved(seeded_mock_db, night=night) for night in nights] == [0, 0, 2]
    assert reserve_inventory(seeded_mock_db, "R-001", nights[:2], 1, 2, now=SEED_TIME)
    assert [_reserved(seeded_mock_db, night=night) for night in nights] == [1, 1, 2]


def test_release_gives_rooms_back(seeded_mock_db):
    nights = stay_nights(NIGHT, NIGHT + timedelta(days=2))
    reserve_inventory(seeded_mock_db, "R-003", nights, 2, 11, now=SEED_TIME)
    release_inventory(seeded_mock_db, "R-003", nights, 1, now=SEED_TIME)
    assert [_reserved(seeded_mock_db, "R-003", night) for night in nights] == [1, 1]
    release_inventory(seeded_mock_db, "R-003", nights, 5, now=SEED_TIME)  # never below 0
    assert [_reserved(seeded_mock_db, "R-003", night) for night in nights] == [1, 1]


@pytest.mark.mongo
def test_counter_on_a_real_server(seeded_mongo_db):
    # The unique index and the validator are real here, not mongomock's.
    for _ in range(11):
        assert reserve_inventory(seeded_mongo_db, "R-002", [NIGHT], 1, 11, now=SEED_TIME)
    assert not reserve_inventory(seeded_mongo_db, "R-002", [NIGHT], 1, 11, now=SEED_TIME)
    assert _reserved(seeded_mongo_db, "R-002") == 11


@pytest.mark.mongo
def test_simultaneous_bookings_never_pass_the_limit(seeded_mongo_db, mongo_client):
    from concurrent.futures import ThreadPoolExecutor  # pylint: disable=import-outside-toplevel

    db = mongo_client[seeded_mongo_db.name]

    def book(_):
        return reserve_inventory(db, "R-001", [NIGHT], 1, 22, now=SEED_TIME)

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(book, range(40)))
    assert results.count(True) == 22
    assert _reserved(seeded_mongo_db) == 22
