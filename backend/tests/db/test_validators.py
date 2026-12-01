"""Validators and indexes on a real MongoDB (mongomock ignores both)."""

from datetime import datetime, timedelta, timezone

import pytest
from bson import ObjectId
from pymongo.errors import DuplicateKeyError, WriteError

from src.db.booking import Item, build_reservation
from src.db.client import check_connection
from src.db.fields import hash_password, hash_token
from src.db.seed import load_seed, reset_database
from src.db.setup import COLLECTIONS, INDEXES, load_schema, setup_database

from .conftest import FAST_ROUNDS

pytestmark = pytest.mark.mongo

NOW = datetime(2026, 11, 17, 12, 0, tzinfo=timezone.utc)
HASH = hash_password("ValidPass123", rounds=FAST_ROUNDS)


def user(**changes):
    doc = {
        "_id": ObjectId(),
        "email": "newuser@example.com",
        "password_hash": HASH,
        "role": "user",
        "status": "active",
        "created_at": NOW,
        "updated_at": NOW,
    }
    doc.update(changes)
    return doc


def token(**changes):
    doc = {
        "_id": ObjectId(),
        "user_id": ObjectId("000000000000000000000002"),
        "token_hash": hash_token(str(ObjectId())),
        "status": "issued",
        "created_at": NOW,
        "expires_at": NOW + timedelta(minutes=10),
    }
    doc.update(changes)
    return doc


def session(**changes):
    doc = {
        "_id": ObjectId(),
        "token_id": "6f1d2c3b-4a5e-4f60-8a7b-9c0d1e2f3a4b",
        "user_id": ObjectId("000000000000000000000001"),
        "created_at": NOW,
        "expires_at": NOW + timedelta(hours=1),
    }
    doc.update(changes)
    return doc


def room_type(**changes):
    # The room TC-018 (a) creates: name, type, price and one photo.
    doc = {
        "_id": "R-006",
        "name": "QA Test Room",
        "room_type": "double",
        "price_cents": 120000,
        "max_guests": 2,
        "amenities": [],
        "photos": [{"url": "/media/rooms/qa-test-room.jpg"}],
        "active": True,
        "created_at": NOW,
        "updated_at": NOW,
    }
    doc.update(changes)
    return doc


def room_unit(**changes):
    doc = {
        "_id": "999",
        "floor": 9,
        "room_type_id": "R-001",
        "occupancy": "vacant",
        "cleanliness": "clean",
        "out_of_order": False,
        "updated_at": NOW,
    }
    doc.update(changes)
    return doc


def card(**changes):
    # Never a full card number or a CVV, not even in tests.
    doc = {
        "_id": ObjectId(),
        "user_id": ObjectId("000000000000000000000004"),
        "holder_name": "Booking Staff One",
        "brand": "visa",
        "last4": "0004",
        "exp_month": 12,
        "exp_year": 2030,
        "created_at": NOW,
        "updated_at": NOW,
    }
    doc.update(changes)
    return doc


PHONE = {"country_code": "+52", "number": "5500000009"}


DAY = datetime(2026, 12, 1, tzinfo=timezone.utc)
CLIENT = ObjectId("000000000000000000000001")
BOOKER = ObjectId("000000000000000000000004")


def reservation(**changes):
    doc = build_reservation(
        user_id=CLIENT,
        card_id=ObjectId(),
        items=[Item("R-002", 1, 150000)],
        guests=2,
        check_in=DAY,
        check_out=DAY + timedelta(days=4),
        now=NOW,
    )
    doc.update(changes)
    return doc


def payment(**changes):
    doc = {
        "_id": ObjectId(),
        "reservation_id": ObjectId(),
        "user_id": CLIENT,
        "card_id": ObjectId(),
        "kind": "capture",
        "amount_cents": 600000,
        "status": "scheduled",
        "scheduled_for": DAY - timedelta(days=1),
        "processed_at": None,
        "rate_bp": None,
        "days": [],
        "created_at": NOW,
        "updated_at": NOW,
    }
    doc.update(changes)
    return doc


def settings(**changes):
    doc = {
        "_id": "app",
        "unused_day_refund_rate_bp": 7000,
        "expired_day_refund_rate_bp": 5000,
        "expired_day_rebooking_rate_bp": 12000,
        "dirty_after_days": 10,
        "check_in_window": {"start": "15:00", "end": "22:00"},
        "check_out_window": {"start": "07:00", "end": "13:00"},
        "timezone": "America/Mexico_City",
        "updated_at": NOW,
        "updated_by": None,
    }
    doc.update(changes)
    return doc


def role_config(**changes):
    doc = {
        "_id": "booking_staff",
        "base_hourly_rate_cents": 12000,
        "min_hourly_rate_cents": 10000,
        "payroll_type": "automated",
        "updated_at": NOW,
    }
    doc.update(changes)
    return doc


def work_log(**changes):
    doc = {
        "_id": ObjectId(),
        "user_id": BOOKER,
        "started_at": NOW,
        "ended_at": NOW + timedelta(hours=8),
        "minutes": 480,
        "payroll_id": None,
        "created_at": NOW,
    }
    doc.update(changes)
    return doc


def payroll(**changes):
    doc = {
        "_id": ObjectId(),
        "user_id": BOOKER,
        "period_start": DAY,
        "period_end": DAY + timedelta(days=14),
        "minutes": 4800,
        "hourly_rate_cents": 12000,
        "gross_cents": 960000,
        "status": "paid",
        "paid_at": DAY + timedelta(days=14),
        "card_id": ObjectId("000000000000000000000101"),
        "created_at": NOW,
    }
    doc.update(changes)
    return doc


def legacy_reservation():
    return {
        "_id": ObjectId(),
        "user_id": CLIENT,
        "status": "reserved",
        "check_in": "2026-12-01",
        "check_out": "2026-12-05",
        "nights": 4,
        "guests": 2,
        "rooms_count": 1,
        "virtual_rooms": [
            {
                "index": 0,
                "room_type_id": "R-002",
                "price_cents": 150000,
                "state": "reserved",
                "virtual_reserved": ["2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04"],
                "converted": [],
                "expired": [],
                "refunded": [],
                "unit_id": None,
            }
        ],
        "total_cents": 600000,
        "paid_cents": 0,
        "refunded_cents": 0,
        "payment_status": "authorized",
        "card_id": ObjectId(),
        "capture_on": "2026-11-30",
        "created_at": NOW,
        "updated_at": NOW,
    }


def staff(**changes):
    doc = {
        "hourly_rate_cents": 12000,
        "tied_to_base": True,
        "hired_at": NOW,
        "terminated_at": None,
        "minutes_in_period": 0,
        "lifetime_minutes": 0,
        "metrics": {
            "checkins_completed": 0,
            "checkouts_completed": 0,
            "room_assignments_made": 0,
            "collisions_resolved": 0,
            "rooms_cleaned": 0,
            "active_cleaning_tasks": 0,
        },
    }
    doc.update(changes)
    return doc


def day(status="reserved", **changes):
    doc = {
        "date": DAY,
        "virtual_room_index": 0,
        "room_type_id": "R-002",
        "price_cents": 150000,
        "status": status,
    }
    doc.update(changes)
    return doc


def without(doc, field):
    doc.pop(field)
    return doc


VALID = [
    ("users", user()),
    ("users", user(role="cleaning_staff", status="terminated")),
    ("users", user(first_name="María José", last_name="Pérez de la Rosa", phone=PHONE)),
    ("users", user(first_name=None, last_name=None, phone=None)),
    ("users", user(phone={"country_code": "+1", "number": "2025550100"})),
    ("password_reset_tokens", token()),
    ("password_reset_tokens", token(status="used", used_at=NOW)),
    ("password_reset_tokens", token(status="superseded", superseded_at=NOW)),
    ("sessions", session()),
    ("room_types", room_type()),
    ("room_types", room_type(description="<script>alert('xss')</script> Quiet room")),
    ("room_types", room_type(upgrade_rank=None, max_guests=10)),
    ("room_units", room_unit()),
    ("room_units", room_unit(occupancy="occupied", cleanliness="dirty")),
    ("room_units", room_unit(occupancy="occupied", cleanliness="cleaning")),
    ("room_units", room_unit(cleanliness="dirty", clean_since=None, current_reservation_id=None)),
    ("payment_cards", card()),
    ("payment_cards", card(brand="amex", exp_month=1, exp_year=2031)),
    ("users", user(role="booking_staff", staff=staff())),
    (
        "users",
        user(
            role="cleaning_staff",
            staff=staff(
                metrics={
                    "checkins_completed": 0,
                    "checkouts_completed": 0,
                    "room_assignments_made": 0,
                    "collisions_resolved": 0,
                    "rooms_cleaned": 0,
                }
            ),
        ),
    ),
    ("users", user(staff=None)),
    ("users", user(role="cleaning_staff", status="terminated", staff=staff(terminated_at=NOW))),
    ("reservations", reservation()),
    ("reservations", legacy_reservation()),
    (
        "reservations",
        reservation(
            items=[Item("R-001", 2, 100000)._asdict(), Item("R-005", 1, 45000)._asdict()],
            guests=5,
        ),
    ),
    ("reservations", reservation(status="cancelled", cancelled_at=NOW)),
    ("reservations", reservation(status="checked_in", checked_in_at=NOW, late_arrival=True)),
    (
        "reservations",
        reservation(
            status="early_departure",
            checked_in_at=NOW,
            checked_out_at=NOW + timedelta(days=3),
            virtual_days=[day("converted", room_unit_id="401"), day("refunded")],
            assignments=[
                {
                    "room_unit_id": "401",
                    "room_type_id": "R-003",
                    "from": DAY,
                    "to": DAY + timedelta(days=3),
                    "upgraded": True,
                }
            ],
        ),
    ),
    ("reservations", reservation(virtual_days=[day("expired"), day("rebooked")])),
    ("payments", payment()),
    (
        "payments",
        {
            "_id": ObjectId(),
            "reservation_id": ObjectId(),
            "user_id": CLIENT,
            "card_id": ObjectId(),
            "type": "authorization",
            "amount_cents": 600000,
            "reason": "Legacy authorization",
            "created_at": NOW,
        },
    ),
    (
        "payments",
        payment(
            kind="refund",
            status="succeeded",
            processed_at=NOW,
            rate_bp=7000,
            days=[DAY + timedelta(days=3)],
            scheduled_for=None,
        ),
    ),
    ("payments", payment(kind="void", status="cancelled", scheduled_for=None, amount_cents=0)),
    ("settings", settings()),
    (
        "settings",
        {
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
        },
    ),
    (
        "settings",
        settings(
            updated_by=ObjectId("000000000000000000000003"),
            unused_day_refund_rate_bp=10000,
            expired_day_rebooking_rate_bp=0,
        ),
    ),
    ("role_configs", role_config()),
    (
        "role_configs",
        {
            "_id": "cleaning_staff",
            "base_hourly_rate_cents": 9000,
            "min_hourly_rate_cents": 6000,
            "updated_at": NOW,
        },
    ),
    ("role_configs", role_config(_id="admin", min_hourly_rate_cents=12000, payroll_type="exempt")),
    ("work_logs", work_log()),
    ("work_logs", work_log(ended_at=None, minutes=None)),
    ("payroll_history", payroll()),
    (
        "payroll_history",
        {
            "_id": ObjectId(),
            "user_id": BOOKER,
            "role": "booking_staff",
            "hours_worked": 8.0,
            "hourly_rate_cents": 12000,
            "amount_cents": 96000,
            "status": "paid",
            "created_at": NOW,
        },
    ),
    ("payroll_history", payroll(card_id=None, minutes=0, gross_cents=0)),
]

INVALID = {
    "email with capitals (BR-07)": ("users", user(email="NewUser@Example.com")),
    "email without domain": ("users", user(email="user@")),
    "email with spaces": ("users", user(email="user name@example.com")),
    "plain-text password (TC-001)": ("users", user(password_hash="ValidPass123")),
    "unknown role": ("users", user(role="manager")),
    "unknown status": ("users", user(status="deleted")),
    "missing status": ("users", without(user(), "status")),
    "unknown field": ("users", user(password="ValidPass123")),
    "date as text": ("users", user(created_at="2026-11-17")),
    "full_name was replaced": ("users", user(full_name="New User")),
    "empty first name": ("users", user(first_name="")),
    "blank last name": ("users", user(last_name="   ")),
    "first name too long": ("users", user(first_name="a" * 61)),
    "phone as text": ("users", user(phone="+525500000009")),
    "phone without number": ("users", user(phone={"country_code": "+52"})),
    "phone without country code": ("users", user(phone={"number": "5500000009"})),
    "country code without plus": ("users", user(phone={**PHONE, "country_code": "52"})),
    "phone with letters": ("users", user(phone={**PHONE, "number": "55-0000-0009"})),
    "phone too short": ("users", user(phone={**PHONE, "number": "123"})),
    "phone with extra field": ("users", user(phone={**PHONE, "ext": "12"})),
    "used token without used_at": ("password_reset_tokens", token(status="used")),
    "superseded token without date": ("password_reset_tokens", token(status="superseded")),
    "raw token stored": ("password_reset_tokens", token(token_hash="raw-token")),
    "unknown token status": ("password_reset_tokens", token(status="expired")),
    "session without expiry": ("sessions", without(session(), "expires_at")),
    "short session token id": ("sessions", session(token_id="abc")),
    "price of zero (TC-018 d)": ("room_types", room_type(price_cents=0)),
    "negative price (TC-018 d)": ("room_types", room_type(price_cents=-100)),
    "price as decimal": ("room_types", room_type(price_cents=1200.5)),
    "missing name (TC-018 b)": ("room_types", without(room_type(), "name")),
    "blank name": ("room_types", room_type(name="   ")),
    "missing room type (TC-018 c)": ("room_types", without(room_type(), "room_type")),
    "unknown room type": ("room_types", room_type(room_type="penthouse")),
    "unknown amenity": ("room_types", room_type(amenities=["pool"])),
    "repeated amenity": ("room_types", room_type(amenities=["wifi", "wifi"])),
    "malformed id": ("room_types", room_type(_id="abc")),
    "photo without url": ("room_types", room_type(photos=[{"alt": "no url"}])),
    "too many guests": ("room_types", room_type(max_guests=11)),
    "zero guests": ("room_types", room_type(max_guests=0)),
    "occupied and clean (BR-33)": ("room_units", room_unit(occupancy="occupied")),
    "unknown cleanliness": ("room_units", room_unit(cleanliness="cleaned")),
    "room number as int": ("room_units", room_unit(_id=999)),
    "card number field": ("payment_cards", card(card_number=None)),
    "cvv field": ("payment_cards", card(cvv=None)),
    "more than 4 digits": ("payment_cards", card(last4="00004")),
    "last4 with letters": ("payment_cards", card(last4="abcd")),
    "unknown brand": ("payment_cards", card(brand="discover")),
    "month 13": ("payment_cards", card(exp_month=13)),
    "month 0": ("payment_cards", card(exp_month=0)),
    "year as text": ("payment_cards", card(exp_year="2030")),
    "blank holder name": ("payment_cards", card(holder_name=" ")),
    "card without owner": ("payment_cards", without(card(), "user_id")),
    "staff with an unknown field": ("users", user(staff=staff(salary=1))),
    "staff without rate": ("users", user(staff=without(staff(), "hourly_rate_cents"))),
    "staff rate of zero": ("users", user(staff=staff(hourly_rate_cents=0))),
    "negative minutes": ("users", user(staff=staff(minutes_in_period=-1))),
    "minutes as decimal": ("users", user(staff=staff(lifetime_minutes=1.5))),
    "metric missing": ("users", user(staff=staff(metrics={"rooms_cleaned": 0}))),
    "no items": ("reservations", reservation(items=[])),
    "six room types": (
        "reservations",
        reservation(items=[Item(f"R-00{n}", 1, 100)._asdict() for n in range(1, 7)]),
    ),
    "six rooms of a type": ("reservations", reservation(items=[Item("R-001", 6, 100000)._asdict()])),
    "11 guests (BR-04)": ("reservations", reservation(guests=11)),
    "zero guests": ("reservations", reservation(guests=0)),
    "31 nights (BR-03)": ("reservations", reservation(nights=31)),
    "check-out before check-in": ("reservations", reservation(check_out=DAY - timedelta(days=1))),
    "check-out equal to check-in": ("reservations", reservation(check_out=DAY)),
    "unknown reservation status": ("reservations", reservation(status="pending")),
    "cancelled without date": ("reservations", reservation(status="cancelled")),
    "checked in without date": ("reservations", reservation(status="checked_in")),
    "checked out without date": (
        "reservations",
        reservation(status="checked_out", checked_in_at=NOW),
    ),
    "unknown day status": ("reservations", reservation(virtual_days=[day("used")])),
    "no virtual days": ("reservations", reservation(virtual_days=[])),
    "no terms accepted": ("reservations", without(reservation(), "terms_accepted_at")),
    "no card (BR-15)": ("reservations", without(reservation(), "card_id")),
    "item price as decimal": (
        "reservations",
        reservation(items=[{"room_type_id": "R-002", "rooms": 1, "price_cents": 1500.5}]),
    ),
    "unknown payment kind": ("payments", payment(kind="chargeback")),
    "negative amount": ("payments", payment(amount_cents=-100)),
    "scheduled without date": ("payments", payment(scheduled_for=None)),
    "succeeded without date": ("payments", payment(status="succeeded")),
    "rate over 1000%": ("payments", payment(rate_bp=100001)),
    "second settings document": ("settings", settings(_id="other")),
    "refund over 100%": ("settings", settings(unused_day_refund_rate_bp=10001)),
    "rate as decimal": ("settings", settings(expired_day_refund_rate_bp=0.5)),
    "bad window time": ("settings", settings(check_in_window={"start": "3 PM", "end": "22:00"})),
    "zero dirty days": ("settings", settings(dirty_after_days=0)),
    "unknown role config": ("role_configs", role_config(_id="user")),
    "floor over base (BR-20B)": ("role_configs", role_config(min_hourly_rate_cents=12001)),
    "unknown payroll type": ("role_configs", role_config(payroll_type="monthly")),
    "ended shift without minutes": ("work_logs", work_log(minutes=None)),
    "open shift with minutes": ("work_logs", work_log(ended_at=None)),
    "shift ends before it starts": ("work_logs", work_log(ended_at=NOW - timedelta(hours=1))),
    "payout without status": ("payroll_history", without(payroll(), "status")),
    "unknown payout status": ("payroll_history", payroll(status="pending")),
    "period ends before it starts": ("payroll_history", payroll(period_end=DAY)),
    "negative gross": ("payroll_history", payroll(gross_cents=-1)),
}


def test_every_collection_has_a_strict_validator(seeded_mongo_db):
    for name in COLLECTIONS:
        options = seeded_mongo_db[name].options()
        assert options["validator"] == load_schema(name)
        assert options["validationLevel"] == "strict"
        assert options["validationAction"] == "error"


def test_seed_passes_the_validators(seeded_mongo_db):
    assert seeded_mongo_db.users.count_documents({}) == 5
    assert seeded_mongo_db.room_types.count_documents({}) == 5
    assert seeded_mongo_db.room_units.count_documents({}) == 60
    assert seeded_mongo_db.payment_cards.count_documents({}) == 2
    assert seeded_mongo_db.settings.count_documents({}) == 2
    assert seeded_mongo_db.role_configs.count_documents({}) == 3


@pytest.mark.parametrize(("collection", "doc"), VALID)
def test_valid_documents_are_accepted(seeded_mongo_db, collection, doc):
    # settings and role_configs have fixed _id values that the seed already uses.
    seeded_mongo_db[collection].delete_one({"_id": doc["_id"]})
    seeded_mongo_db[collection].insert_one(doc)


@pytest.mark.parametrize(("collection", "doc"), INVALID.values(), ids=INVALID.keys())
def test_invalid_documents_are_rejected(seeded_mongo_db, collection, doc):
    with pytest.raises(WriteError) as error:
        seeded_mongo_db[collection].insert_one(doc)
    assert error.value.code == 121  # DocumentValidationFailure


def test_updates_are_validated_too(seeded_mongo_db):
    with pytest.raises(WriteError):
        seeded_mongo_db.room_units.update_one(
            {"_id": "101"}, {"$set": {"occupancy": "occupied"}}
        )  # would leave an occupied room clean
    seeded_mongo_db.room_units.update_one(
        {"_id": "101"}, {"$set": {"occupancy": "occupied", "cleanliness": "dirty"}}
    )


def test_duplicate_email_is_rejected(seeded_mongo_db):
    with pytest.raises(DuplicateKeyError):
        seeded_mongo_db.users.insert_one(user(email="client1@example.com"))


def test_duplicate_token_hash_is_rejected(seeded_mongo_db):
    first = token()
    seeded_mongo_db.password_reset_tokens.insert_one(first)
    with pytest.raises(DuplicateKeyError):
        seeded_mongo_db.password_reset_tokens.insert_one(token(token_hash=first["token_hash"]))


def test_duplicate_session_token_is_rejected(seeded_mongo_db):
    seeded_mongo_db.sessions.insert_one(session())
    with pytest.raises(DuplicateKeyError):
        seeded_mongo_db.sessions.insert_one(session())


def test_upgrade_rank_is_unique_only_when_set(seeded_mongo_db):
    with pytest.raises(DuplicateKeyError):
        seeded_mongo_db.room_types.insert_one(room_type(upgrade_rank=1))
    seeded_mongo_db.room_types.insert_one(room_type(_id="R-006"))
    seeded_mongo_db.room_types.insert_one(room_type(_id="R-007", upgrade_rank=None))


def test_one_open_shift_per_user(seeded_mongo_db):
    seeded_mongo_db.work_logs.insert_one(work_log(ended_at=None, minutes=None))
    with pytest.raises(DuplicateKeyError):
        seeded_mongo_db.work_logs.insert_one(work_log(ended_at=None, minutes=None))
    seeded_mongo_db.work_logs.insert_one(work_log())  # closed shifts are fine


def test_payroll_period_is_paid_once(seeded_mongo_db):
    seeded_mongo_db.payroll_history.insert_one(payroll())
    with pytest.raises(DuplicateKeyError):
        seeded_mongo_db.payroll_history.insert_one(payroll())


def test_check_connection_on_a_real_server(mongo_client):
    assert check_connection(mongo_client) is True


def test_indexes(seeded_mongo_db):
    for collection, indexes in INDEXES.items():
        info = seeded_mongo_db[collection].index_information()
        for index in indexes:
            assert index.document["name"] in info
    resets = seeded_mongo_db.password_reset_tokens.index_information()
    assert resets["expires_at_ttl"]["expireAfterSeconds"] == 24 * 60 * 60
    sessions = seeded_mongo_db.sessions.index_information()
    assert sessions["expires_at_ttl"]["expireAfterSeconds"] == 0
    assert seeded_mongo_db.users.index_information()["email_unique"]["unique"] is True


def test_setup_adds_validators_to_existing_collections(mongo_db):
    mongo_db.create_collection("users")
    setup_database(mongo_db)
    assert mongo_db.users.options()["validator"] == load_schema("users")
    setup_database(mongo_db)  # running it again changes nothing


def test_reset_on_a_real_server(seeded_mongo_db):
    seeded_mongo_db.users.delete_many({})
    inserted = reset_database(seeded_mongo_db, rounds=FAST_ROUNDS)
    assert inserted == {
        "users": 5,
        "room_types": 5,
        "room_units": 60,
        "payment_cards": 2,
        "role_configs": 3,
        "settings": 2,
    }
    assert set(load_seed(seeded_mongo_db, rounds=FAST_ROUNDS).values()) == {0}
