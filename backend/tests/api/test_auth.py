"""FR-1 to FR-3 and ST-1 / ST-2 (TC-001 to TC-008, TC-022 a, TC-023)."""

from datetime import timedelta

import pytest

from src.db import hash_token

from .conftest import PASSWORDS


def register(anon, email="newuser@example.com", password="ValidPass123", **extra):
    return anon.post("/api/auth/register", {"email": email, "password": password, **extra})


def test_register_creates_a_hashed_account_and_logs_in(anon, db):
    response = register(anon, first_name="New", last_name="User", phone={"country_code": "+52", "number": "5511112222"})
    assert response.status_code == 201
    body = response.get_json()
    assert body["user"]["role"] == "user" and body["token"]
    stored = db.users.find_one({"email": "newuser@example.com"})
    assert stored["password_hash"].startswith("$2")
    assert "ValidPass123" not in str(stored)
    assert anon.post("/api/auth/login", {"email": "newuser@example.com", "password": "ValidPass123"}).status_code == 200


@pytest.mark.parametrize(
    ("email", "code"),
    [
        ("userexample.com", "invalid_email_format"),
        ("user@", "invalid_email_format"),
        ("user name@example.com", "invalid_email_format"),
        ("", "email_required"),
        (None, "email_required"),
        (["a@b.co"], "invalid_email_format"),
    ],
)
def test_register_rejects_bad_emails(anon, email, code):
    response = anon.post("/api/auth/register", {"email": email, "password": "ValidPass123"})
    assert response.status_code == 422
    assert response.get_json()["code"] == code


@pytest.mark.parametrize(
    ("password", "ok"),
    [("Abcde12", False), ("Abcdef12", True), ("A" + "a" * 62 + "1", True), ("A" + "a" * 63 + "1", False)],
)
def test_password_length_boundaries(anon, password, ok):
    response = register(anon, email=f"bva{len(password)}@example.com", password=password)
    assert (response.status_code == 201) is ok
    if not ok:
        assert response.get_json()["code"] == "password_length"


@pytest.mark.parametrize(
    ("password", "code"),
    [
        ("OnlyLetters", "password_weak"),
        ("12345678", "password_weak"),
        ("", "password_required"),
        (12345678, "invalid_password"),
    ],
)
def test_password_policy(anon, password, code):
    response = register(anon, password=password)
    assert response.status_code == 422 and response.get_json()["code"] == code


@pytest.mark.parametrize("email", ["client1@example.com", "CLIENT1@Example.com"])
def test_duplicate_email_is_rejected_case_insensitively(anon, db, email):
    response = register(anon, email=email)
    assert response.status_code == 409
    assert response.get_json()["code"] == "email_already_registered"
    assert db.users.count_documents({"email": "client1@example.com"}) == 1


def test_registration_needs_a_json_object(anon):
    assert anon.http.post("/api/auth/register", data="nope", content_type="text/plain").status_code == 400
    assert anon.post("/api/auth/register", []).status_code == 400


def test_login_logout_and_token_reuse(anon):
    token = anon.post("/api/auth/login", {"email": "client1@example.com", "password": "Client1Pass"}).get_json()[
        "token"
    ]
    anon.token = token
    assert anon.get("/api/auth/me").get_json()["user"]["email"] == "client1@example.com"
    assert anon.post("/api/auth/logout").status_code == 200
    assert anon.get("/api/auth/me").status_code == 401


def test_session_expires(anon, clock, app):
    app.config["APP_CONFIG"].session_ttl_minutes = 480
    anon.login("client1@example.com")
    clock.current += timedelta(hours=7)
    assert anon.get("/api/auth/me").status_code == 200
    clock.current += timedelta(hours=2)
    assert anon.get("/api/auth/me").status_code == 401


def test_session_survives_a_new_app_instance(app, db, clock, outbox):
    from src.config import Config
    from src.main import create_app
    from .conftest import Client

    first = Client(app.test_client()).login("client1@example.com")
    second_app = create_app(
        Config(jwt_secret="test-secret-test-secret-test-secret-1"), DB=db, CLOCK=clock, OUTBOX=outbox
    )
    other = Client(second_app.test_client())
    other.token = first.token
    assert other.get("/api/auth/me").status_code == 200


@pytest.mark.parametrize(
    "body",
    [
        {"email": "client1@example.com", "password": "WrongPass999"},
        {"email": "nobody@example.com", "password": "Client1Pass"},
        {"email": "client1@example.com", "password": {"$ne": None}},
        {"email": {"$ne": None}, "password": "Client1Pass"},
    ],
)
def test_invalid_login_gives_the_same_answer(anon, body):
    response = anon.post("/api/auth/login", body)
    assert response.status_code == 401
    assert response.get_json() == {"error": "Invalid email or password", "code": "invalid_credentials"}


def test_login_needs_both_fields(anon):
    response = anon.post("/api/auth/login", {"email": "", "password": ""})
    assert response.status_code == 422 and response.get_json()["code"] == "credentials_required"


def test_terminated_user_cannot_log_in_or_use_a_token(anon, db):
    anon.login("booking1@example.com")
    db.users.update_one({"email": "booking1@example.com"}, {"$set": {"status": "terminated"}})
    assert anon.get("/api/auth/me").status_code == 401
    assert (
        anon.post("/api/auth/login", {"email": "booking1@example.com", "password": "Booking1Pass"}).status_code == 401
    )


def test_tampered_and_missing_tokens(anon):
    assert anon.get("/api/auth/me").status_code == 401
    anon.login("client1@example.com")
    anon.token = anon.token[:-2] + ("AA" if not anon.token.endswith("AA") else "BB")
    assert anon.get("/api/auth/me").status_code == 401
    anon.token = "garbage"
    assert anon.get("/api/auth/me").status_code == 401


def reset_token(outbox):
    body = outbox[-1]["body"]
    return body.split("token=")[1].strip()


def test_password_reset_flow(anon, outbox):
    response = anon.post("/api/auth/password-reset/request", {"email": "client2@example.com"})
    assert response.get_json()["message"] == "If the email exists, we sent a reset link"
    token = reset_token(outbox)
    assert anon.post("/api/auth/password-reset/confirm", {"token": token, "password": "NewPass2024"}).status_code == 200
    assert anon.post("/api/auth/login", {"email": "client2@example.com", "password": "Client2Pass"}).status_code == 401
    assert anon.post("/api/auth/login", {"email": "client2@example.com", "password": "NewPass2024"}).status_code == 200
    again = anon.post("/api/auth/password-reset/confirm", {"token": token, "password": "Another2024"})
    assert again.status_code == 422 and again.get_json()["error"] == "This link is invalid or has expired"


def test_reset_closes_open_sessions(anon, outbox):
    anon.login("client2@example.com")
    anon.post("/api/auth/password-reset/request", {"email": "client2@example.com"})
    anon.post("/api/auth/password-reset/confirm", {"token": reset_token(outbox), "password": "NewPass2024"})
    assert anon.get("/api/auth/me").status_code == 401


def test_reset_link_expires_after_ten_minutes(anon, outbox, clock):
    anon.post("/api/auth/password-reset/request", {"email": "client2@example.com"})
    clock.current += timedelta(minutes=10, seconds=1)
    response = anon.post("/api/auth/password-reset/confirm", {"token": reset_token(outbox), "password": "NewPass2024"})
    assert response.status_code == 422


def test_new_request_supersedes_the_old_link(anon, outbox, db):
    anon.post("/api/auth/password-reset/request", {"email": "client2@example.com"})
    first = reset_token(outbox)
    anon.post("/api/auth/password-reset/request", {"email": "client2@example.com"})
    second = reset_token(outbox)
    assert anon.post("/api/auth/password-reset/confirm", {"token": first, "password": "NewPass2024"}).status_code == 422
    assert (
        anon.post("/api/auth/password-reset/confirm", {"token": second, "password": "NewPass2024"}).status_code == 200
    )
    statuses = sorted(t["status"] for t in db.password_reset_tokens.find())
    assert statuses == ["superseded", "used"]


def test_reset_for_unknown_email_is_neutral_and_sends_nothing(anon, outbox):
    response = anon.post("/api/auth/password-reset/request", {"email": "nobody@example.com"})
    assert response.status_code == 200
    assert response.get_json()["message"] == "If the email exists, we sent a reset link"
    assert outbox == []


def test_reset_stores_only_the_token_hash(anon, outbox, db):
    anon.post("/api/auth/password-reset/request", {"email": "client2@example.com"})
    token = reset_token(outbox)
    assert db.password_reset_tokens.find_one({"token_hash": hash_token(token)})
    assert db.password_reset_tokens.find_one({"token_hash": token}) is None


def test_reset_confirm_validates_input(anon):
    assert (
        anon.post("/api/auth/password-reset/confirm", {"token": {"$ne": None}, "password": "NewPass2024"}).status_code
        == 422
    )
    assert anon.post("/api/auth/password-reset/confirm", {"token": "x", "password": "short"}).status_code == 422
    assert anon.post("/api/auth/password-reset/request", {"email": ""}).status_code == 422


def test_known_passwords_table_matches_seed():
    assert set(PASSWORDS) >= {"client1@example.com"}
