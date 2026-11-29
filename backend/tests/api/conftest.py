"""Fixtures for the API tests: the Flask app on a seeded mongomock database,
a movable clock and small helpers to log in and call the API."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import os
import uuid

import mongomock
import pytest
from pymongo import MongoClient

from src.config import Config
from src.db.seed import load_seed
from src.main import create_app

MEXICO = ZoneInfo("America/Mexico_City")
PASSWORDS = {
    "client1@example.com": "Client1Pass",
    "client2@example.com": "Client2Pass",
    "admin@example.com": "AdminPass123",
    "booking1@example.com": "Booking1Pass",
    "cleaning1@example.com": "Cleaning1Pass",
}


def local(day: date, hhmm: str) -> datetime:
    """A moment in the hotel's zone, as UTC."""
    hour, minute = map(int, hhmm.split(":"))
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=MEXICO).astimezone(timezone.utc)


class Clock:
    """Controls ``now()`` for the app under test."""

    def __init__(self):
        self.base = date(2026, 11, 17)
        self.current = local(self.base, "12:00")

    def __call__(self):
        return self.current

    def set(self, day: date, hhmm: str = "12:00"):
        self.current = local(day, hhmm)

    @property
    def today(self) -> date:
        return self.current.astimezone(MEXICO).date()


class Client:
    """Thin wrapper over the Flask test client that remembers a token."""

    def __init__(self, flask_client):
        self.http = flask_client
        self.token = None

    def call(self, method, path, body=None, **kwargs):
        headers = kwargs.pop("headers", {})
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        if body is not None:
            kwargs["json"] = body
        return getattr(self.http, method)(path, headers=headers, **kwargs)

    def get(self, path, **kw):
        return self.call("get", path, **kw)

    def post(self, path, body=None, **kw):
        return self.call("post", path, {} if body is None and "data" not in kw else body, **kw)

    def put(self, path, body=None, **kw):
        return self.call("put", path, body, **kw)

    def patch(self, path, body=None, **kw):
        return self.call("patch", path, body, **kw)

    def delete(self, path, **kw):
        return self.call("delete", path, **kw)

    def login(self, email):
        response = self.http.post("/api/auth/login", json={"email": email, "password": PASSWORDS[email]})
        assert response.status_code == 200, response.get_json()
        self.token = response.get_json()["token"]
        return self


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def outbox():
    return []


@pytest.fixture
def db():
    """mongomock by default. With ``API_TEST_MONGO_URI`` set, the same tests run on a
    real MongoDB, with the ``$jsonSchema`` validators switched on."""
    uri = os.environ.get("API_TEST_MONGO_URI")
    if uri:
        client = MongoClient(uri, tz_aware=True, serverSelectionTimeoutMS=2000)
        database = client[f"hoteltrivago_{uuid.uuid4().hex[:8]}_test"]
        load_seed(database, rounds=4)
    else:
        client = mongomock.MongoClient(tz_aware=True)
        database = client["hoteltrivago_test"]
        load_seed(database, validators=False, rounds=4)
    # TTL indexes purge by the real clock; the tests move their own.
    database.sessions.drop_index("expires_at_ttl")
    database.password_reset_tokens.drop_index("expires_at_ttl")
    yield database
    if uri:
        client.drop_database(database.name)
    client.close()


@pytest.fixture
def app(db, clock, outbox, tmp_path):
    config = Config(
        jwt_secret="test-secret-test-secret-test-secret-1",
        upload_dir=str(tmp_path / "uploads"),
        session_ttl_minutes=60 * 24 * 60,
    )
    application = create_app(config, DB=db, CLOCK=clock, OUTBOX=outbox, TESTING=False)
    return application


@pytest.fixture
def anon(app):
    return Client(app.test_client())


def make_client(app, email):
    return Client(app.test_client()).login(email)


@pytest.fixture
def client1(app):
    return make_client(app, "client1@example.com")


@pytest.fixture
def client2(app):
    return make_client(app, "client2@example.com")


@pytest.fixture
def admin(app):
    return make_client(app, "admin@example.com")


@pytest.fixture
def desk(app):
    return make_client(app, "booking1@example.com")


@pytest.fixture
def cleaner(app):
    return make_client(app, "cleaning1@example.com")


@pytest.fixture
def card(client1, clock):
    """A saved card for client 1."""
    response = client1.post(
        "/api/payment-cards",
        {
            "holder_name": "Client One",
            "card_number": "4111 1111 1111 1111",
            "cvv": "123",
            "exp_month": 12,
            "exp_year": 2030,
        },
    )
    assert response.status_code == 201
    return response.get_json()["card"]["id"]


def days(clock_, offset):
    return (clock_.today + timedelta(days=offset)).isoformat()
