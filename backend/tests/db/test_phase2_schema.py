"""Phase 2 collections: seed contents (mongomock) and validators (real MongoDB)."""

from datetime import datetime, timezone

import pytest
from bson import ObjectId
from pymongo.errors import DuplicateKeyError, WriteError

NOW = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
CLIENT = ObjectId("000000000000000000000001")
BOOKER = ObjectId("000000000000000000000004")


def virtual_room(**changes):
    doc = {
        "index": 0,
        "room_type_id": "R-002",
        "price_cents": 150000,
        "state": "reserved",
        "virtual_reserved": ["2026-12-10", "2026-12-11"],
        "converted": [],
        "expired": [],
        "refunded": [],
        "unit_id": None,
    }
    doc.update(changes)
    return doc


def reservation(**changes):
    doc = {
        "_id": ObjectId(),
        "user_id": CLIENT,
        "status": "reserved",
        "check_in": "2026-12-10",
        "check_out": "2026-12-12",
        "nights": 2,
        "guests": 2,
        "rooms_count": 1,
        "virtual_rooms": [virtual_room()],
        "total_cents": 300000,
        "paid_cents": 0,
        "refunded_cents": 0,
        "payment_status": "authorized",
        "card_id": ObjectId(),
        "capture_on": "2026-12-09",
        "created_at": NOW,
        "updated_at": NOW,
    }
    doc.update(changes)
    return doc


def payment(**changes):
    doc = {
        "_id": ObjectId(),
        "reservation_id": ObjectId(),
        "user_id": CLIENT,
        "type": "authorization",
        "amount_cents": 300000,
        "created_at": NOW,
    }
    doc.update(changes)
    return doc


def metrics(**changes):
    doc = {
        "checkins_completed": 0,
        "checkouts_completed": 0,
        "room_assignments_made": 0,
        "collisions_resolved": 0,
        "rooms_cleaned": 0,
        "active_cleaning_tasks": 0,
    }
    doc.update(changes)
    return doc


def staff_profile(**changes):
    doc = {
        "_id": ObjectId(),
        "user_id": ObjectId(),
        "role": "booking_staff",
        "hourly_rate_cents": 12000,
        "tied_to_base": True,
        "hours_worked_in_period": 0,
        "total_lifetime_hours": 0,
        "metrics": metrics(),
        "created_at": NOW,
        "updated_at": NOW,
    }
    doc.update(changes)
    return doc


def role_config(**changes):
    doc = {
        "_id": "booking_staff",
        "base_hourly_rate_cents": 12000,
        "min_hourly_rate_cents": 8000,
        "updated_at": NOW,
    }
    doc.update(changes)
    return doc


def settings(**changes):
    doc = {
        "_id": "hotel",
        "non_expired_refund_pct": 70,
        "expired_refund_pct": 50,
        "early_departure_refund_pct": 50,
        "dirty_after_days": 10,
        "check_in_start": "15:00",
        "check_in_end": "22:00",
        "check_out_start": "07:00",
        "check_out_end": "13:00",
        "day_open": "07:00",
        "day_close": "22:00",
        "updated_at": NOW,
    }
    doc.update(changes)
    return doc


def payout(**changes):
    doc = {
        "_id": ObjectId(),
        "user_id": BOOKER,
        "role": "booking_staff",
        "hours_worked": 37.5,
        "hourly_rate_cents": 12000,
        "amount_cents": 450000,
        "status": "paid",
        "created_at": NOW,
    }
    doc.update(changes)
    return doc


def without(doc, field):
    doc.pop(field)
    return doc


VALID = [
    ("reservations", reservation()),
    (
        "reservations",
        reservation(
            status="checked_in",
            payment_status="captured",
            paid_cents=300000,
            virtual_rooms=[
                virtual_room(
                    state="checked_in",
                    unit_id="401",
                    converted=["2026-12-10"],
                    virtual_reserved=["2026-12-11"],
                    checked_in_at=NOW,
                )
            ],
        ),
    ),
    ("reservations", reservation(nights=30, check_out="2027-01-09")),
    ("reservations", reservation(status="cancelled", payment_status="voided", cancelled_at=NOW)),
    ("payments", payment()),
    ("payments", payment(type="refund", amount_cents=105000, card_id=None, reason="Early departure")),
    ("staff_profiles", staff_profile()),
    ("staff_profiles", staff_profile(role="cleaning_staff", hours_worked_in_period=7.5)),
    ("role_configs", role_config()),
    ("role_configs", role_config(_id="cleaning_staff", min_hourly_rate_cents=12000)),
    ("settings", settings()),
    ("payroll_history", payout()),
]

INVALID = {
    "31 nights (BR-03)": ("reservations", reservation(nights=31)),
    "check-out before check-in": ("reservations", reservation(check_out="2026-12-09")),
    "check-out equal to check-in": ("reservations", reservation(check_out="2026-12-10")),
    "date as a BSON date": ("reservations", reservation(check_in=NOW)),
    "11 guests (BR-04)": ("reservations", reservation(guests=11)),
    "six rooms (BR-04)": ("reservations", reservation(rooms_count=6)),
    "no virtual rooms": ("reservations", reservation(virtual_rooms=[])),
    "unknown reservation status": ("reservations", reservation(status="pending")),
    "unknown payment status": ("reservations", reservation(payment_status="charged")),
    "no card (BR-15)": ("reservations", without(reservation(), "card_id")),
    "bad day in a virtual room": (
        "reservations",
        reservation(virtual_rooms=[virtual_room(virtual_reserved=["10/12/2026"])]),
    ),
    "unknown payment type": ("payments", payment(type="chargeback")),
    "negative amount": ("payments", payment(amount_cents=-1)),
    "staff role admin": ("staff_profiles", staff_profile(role="admin")),
    "staff rate of zero": ("staff_profiles", staff_profile(hourly_rate_cents=0)),
    "negative hours": ("staff_profiles", staff_profile(total_lifetime_hours=-1)),
    "metric missing": ("staff_profiles", staff_profile(metrics={"rooms_cleaned": 0})),
    "floor over base (BR-20B)": ("role_configs", role_config(min_hourly_rate_cents=12001)),
    "unknown role config": ("role_configs", role_config(_id="admin")),
    "refund over 100%": ("settings", settings(non_expired_refund_pct=101)),
    "bad window time": ("settings", settings(check_in_start="3 PM")),
    "second settings document": ("settings", settings(_id="other")),
    "unknown payout status": ("payroll_history", payout(status="pending")),
    "negative payout": ("payroll_history", payout(amount_cents=-1)),
}


# --- seed (mongomock) -------------------------------------------------------


def test_phase2_seed(seeded_mock_db):
    profiles = {p["user_id"]: p for p in seeded_mock_db.staff_profiles.find()}
    assert set(profiles) == {ObjectId("000000000000000000000004"), ObjectId("000000000000000000000005")}
    for user_id, profile in profiles.items():
        user = seeded_mock_db.users.find_one({"_id": user_id})
        role = seeded_mock_db.role_configs.find_one({"_id": user["role"]})
        assert profile["role"] == user["role"]
        assert profile["hourly_rate_cents"] == role["base_hourly_rate_cents"]  # BR-19
        assert role["min_hourly_rate_cents"] <= role["base_hourly_rate_cents"]
    hotel = seeded_mock_db.settings.find_one({"_id": "hotel"})
    assert (hotel["non_expired_refund_pct"], hotel["expired_refund_pct"]) == (70, 50)
    assert hotel["dirty_after_days"] == 10
    assert (hotel["check_in_start"], hotel["check_in_end"]) == ("15:00", "22:00")
    assert (hotel["check_out_start"], hotel["check_out_end"]) == ("07:00", "13:00")
    for name in ("reservations", "payments", "payroll_history"):
        assert seeded_mock_db[name].count_documents({}) == 0


# --- validators (real MongoDB) ----------------------------------------------


@pytest.mark.mongo
@pytest.mark.parametrize(("collection", "doc"), VALID)
def test_valid_phase2_documents(seeded_mongo_db, collection, doc):
    # role_configs and settings have fixed _id values that the seed already uses.
    seeded_mongo_db[collection].delete_one({"_id": doc["_id"]})
    seeded_mongo_db[collection].insert_one(doc)


@pytest.mark.mongo
@pytest.mark.parametrize(("collection", "doc"), INVALID.values(), ids=INVALID.keys())
def test_invalid_phase2_documents(seeded_mongo_db, collection, doc):
    seeded_mongo_db[collection].delete_one({"_id": doc["_id"]})
    with pytest.raises(WriteError) as error:
        seeded_mongo_db[collection].insert_one(doc)
    assert error.value.code == 121  # DocumentValidationFailure


@pytest.mark.mongo
def test_one_staff_profile_per_user(seeded_mongo_db):
    with pytest.raises(DuplicateKeyError):
        seeded_mongo_db.staff_profiles.insert_one(
            staff_profile(user_id=ObjectId("000000000000000000000004"))
        )
