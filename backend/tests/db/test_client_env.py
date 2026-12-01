"""Compose-style environment variables build the connection settings."""

from src.db import client


def test_uri_from_compose_variables(monkeypatch):
    for name in ("MONGO_URI", "MONGO_DB_NAME"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("MONGO_HOST", "mongodb")
    monkeypatch.setenv("MONGO_PORT", "27017")
    monkeypatch.setenv("MONGO_USERNAME", "hotel admin")
    monkeypatch.setenv("MONGO_PASSWORD", "p@ss/word")
    monkeypatch.setenv("MONGO_AUTH_SOURCE", "admin")
    monkeypatch.setenv("MONGO_DB", "hoteltrivago")
    assert client.mongo_uri() == "mongodb://hotel+admin:p%40ss%2Fword@mongodb:27017/?authSource=admin"
    assert client.db_name() == "hoteltrivago"


def test_uri_wins_over_host(monkeypatch):
    monkeypatch.setenv("MONGO_URI", "mongodb://elsewhere:1")
    monkeypatch.setenv("MONGO_HOST", "mongodb")
    monkeypatch.setenv("MONGO_DB_NAME", "chosen")
    monkeypatch.setenv("MONGO_DB", "ignored")
    assert client.mongo_uri() == "mongodb://elsewhere:1" and client.db_name() == "chosen"


def test_host_without_credentials(monkeypatch):
    monkeypatch.delenv("MONGO_URI", raising=False)
    monkeypatch.delenv("MONGO_USERNAME", raising=False)
    monkeypatch.setenv("MONGO_HOST", "db")
    assert client.mongo_uri() == "mongodb://db:27017"
