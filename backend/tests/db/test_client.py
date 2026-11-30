from types import SimpleNamespace

import pytest
from pymongo.errors import ServerSelectionTimeoutError

from src.db import client as db_client

MONGO_VARS = (
    "MONGO_URI",
    "MONGO_HOST",
    "MONGO_PORT",
    "MONGO_USERNAME",
    "MONGO_PASSWORD",
    "MONGO_AUTH_SOURCE",
    "MONGO_DB_NAME",
    "MONGO_DB",
    "MONGO_TIMEOUT_MS",
)


@pytest.fixture(autouse=True)
def fresh_client():
    db_client.close_client()
    yield
    db_client.close_client()


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for name in MONGO_VARS:
        monkeypatch.delenv(name, raising=False)


def test_defaults():
    assert db_client.mongo_uri() == "mongodb://localhost:27017"
    assert db_client.db_name() == "hoteltrivago_dev"
    assert db_client.timeout_ms() == 5000


def test_get_db_reads_the_environment(monkeypatch):
    monkeypatch.setenv("MONGO_URI", "mongodb://mongo:27017")
    monkeypatch.setenv("MONGO_DB_NAME", "hoteltrivago_test")
    monkeypatch.setenv("MONGO_TIMEOUT_MS", "1000")
    db = db_client.get_db()
    assert db.name == "hoteltrivago_test"
    assert db.client.options.server_selection_timeout == 1.0
    assert db.client.codec_options.tz_aware is True
    assert db_client.get_db("other_test").name == "other_test"


def test_client_is_shared_until_closed(monkeypatch):
    monkeypatch.setenv("MONGO_URI", "mongodb://mongo:27017")
    first = db_client.get_client()
    assert db_client.get_client() is first
    db_client.close_client()
    assert db_client.get_client() is not first


def test_uri_from_the_compose_variables(monkeypatch):
    # The variables docker-compose.yml passes to the backend service.
    monkeypatch.setenv("MONGO_HOST", "mongodb")
    monkeypatch.setenv("MONGO_PORT", "27017")
    monkeypatch.setenv("MONGO_USERNAME", "hotel_admin")
    monkeypatch.setenv("MONGO_PASSWORD", "p@ss:w/rd")
    monkeypatch.setenv("MONGO_AUTH_SOURCE", "admin")
    assert db_client.mongo_uri() == (
        "mongodb://hotel_admin:p%40ss%3Aw%2Frd@mongodb:27017/?authSource=admin"
    )


def test_uri_login_defaults(monkeypatch):
    monkeypatch.setenv("MONGO_USERNAME", "hotel_admin")
    assert db_client.mongo_uri() == "mongodb://hotel_admin:@localhost:27017/?authSource=admin"


def test_uri_without_login(monkeypatch):
    monkeypatch.setenv("MONGO_HOST", "mongodb")
    assert db_client.mongo_uri() == "mongodb://mongodb:27017"


def test_mongo_uri_wins_over_the_parts(monkeypatch):
    monkeypatch.setenv("MONGO_URI", "mongodb://elsewhere:27018")
    monkeypatch.setenv("MONGO_HOST", "mongodb")
    monkeypatch.setenv("MONGO_USERNAME", "hotel_admin")
    assert db_client.mongo_uri() == "mongodb://elsewhere:27018"


def test_db_name_from_compose(monkeypatch):
    monkeypatch.setenv("MONGO_DB", "hoteltrivago")
    assert db_client.db_name() == "hoteltrivago"
    monkeypatch.setenv("MONGO_DB_NAME", "hoteltrivago_test")
    assert db_client.db_name() == "hoteltrivago_test"


def _fake_client(command):
    return SimpleNamespace(admin=SimpleNamespace(command=command))


def test_check_connection_ok():
    assert db_client.check_connection(_fake_client(lambda name: {"ok": 1.0})) is True


def test_check_connection_reports_a_down_server():
    def fail(name):
        raise ServerSelectionTimeoutError("no server")

    assert db_client.check_connection(_fake_client(fail)) is False


def test_check_connection_uses_the_shared_client(monkeypatch):
    monkeypatch.setattr(db_client, "get_client", lambda: _fake_client(lambda name: {"ok": 1}))
    assert db_client.check_connection() is True
