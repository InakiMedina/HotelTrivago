"""Error handling, CORS and configuration (TC-020, TC-021, NFR-SEC)."""

import mongomock
import pytest
from pymongo.errors import ServerSelectionTimeoutError

from src.config import Config
from src.main import create_app


def test_health_needs_no_database(clock):
    app = create_app(Config(jwt_secret="x" * 40), DB=None)
    response = app.test_client().get("/health")
    assert response.status_code == 200 and response.get_json() == {"status": "ok"}


class BrokenDb:
    """A database whose every operation fails like a stopped MongoDB."""

    def __getattr__(self, name):
        raise ServerSelectionTimeoutError("localhost:27017: connection refused (secret detail)")


def test_database_down_gives_a_generic_error_without_internals():
    app = create_app(Config(jwt_secret="x" * 40), DB=BrokenDb())
    response = app.test_client().get("/api/rooms")
    assert response.status_code == 503
    body = response.get_json()
    assert body == {"error": "Something went wrong on our side. Please try again.", "code": "service_unavailable"}
    assert "secret detail" not in response.get_data(as_text=True)


def test_unexpected_errors_are_generic(app):
    @app.get("/boom")
    def boom():
        raise RuntimeError("do not leak this")

    response = app.test_client().get("/boom")
    assert response.status_code == 500
    assert "leak" not in response.get_data(as_text=True) and response.get_json()["code"] == "internal_error"


def test_cors_allows_configured_origins(db, clock):
    app = create_app(Config(jwt_secret="x" * 40, cors_origins="http://localhost:5173"), DB=db, CLOCK=clock)
    client = app.test_client()
    ok = client.options("/api/rooms", headers={"Origin": "http://localhost:5173"})
    assert ok.headers["Access-Control-Allow-Origin"] == "http://localhost:5173"
    assert ok.headers["Access-Control-Allow-Credentials"] == "true"
    assert "Authorization" in ok.headers["Access-Control-Allow-Headers"]
    other = client.get("/api/rooms", headers={"Origin": "http://evil.example"})
    assert "Access-Control-Allow-Origin" not in other.headers
    assert "Access-Control-Allow-Credentials" not in other.headers


def test_cors_wildcard_does_not_allow_credentials():
    app = create_app(Config(jwt_secret="x" * 40, cors_origins="*"), DB=None)
    response = app.test_client().get("/health", headers={"Origin": "https://demo.example"})
    assert response.headers["Access-Control-Allow-Origin"] == "https://demo.example"
    assert "Access-Control-Allow-Credentials" not in response.headers


def test_production_requires_a_real_secret():
    with pytest.raises(RuntimeError):
        create_app(Config(env="production", jwt_secret="short"), DB=mongomock.MongoClient()["x"])
    assert create_app(Config(env="production", jwt_secret="s" * 40), DB=mongomock.MongoClient()["x"])


def test_oversized_uploads_are_rejected(db, clock, tmp_path):
    import io

    app = create_app(Config(jwt_secret="x" * 40, max_upload_bytes=100, upload_dir=str(tmp_path)), DB=db, CLOCK=clock)
    client = app.test_client()
    token = client.post("/api/auth/login", json={"email": "admin@example.com", "password": "AdminPass123"}).get_json()[
        "token"
    ]
    response = client.post(
        "/api/admin/rooms/R-001/photos",
        data={"photo": (io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"0" * 500), "a.png")},
        headers={"Authorization": f"Bearer {token}"},
        content_type="multipart/form-data",
    )
    assert response.status_code == 413 and response.get_json()["code"] == "payload_too_large"
