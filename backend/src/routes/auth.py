"""Registration, login, logout and password reset (FR-1 to FR-3)."""

from __future__ import annotations

import secrets
from datetime import timedelta

from flask import Blueprint, current_app, g, jsonify
from pymongo.errors import DuplicateKeyError

from ..core import auth, clock, validation
from ..core.db import db
from ..core.errors import ApiError, conflict, invalid
from ..core.serialize import user_public
from ..db import hash_password, hash_token, normalize_email, verify_password
from ..services import mailer

bp = Blueprint("auth", __name__, url_prefix="/api/auth")
NEUTRAL_RESET = "If the email exists, we sent a reset link"
INVALID_LINK = "This link is invalid or has expired"
# Compared when the email is unknown so both failures take about the same time (BR-08).
_DUMMY_HASH = hash_password("dummy-password-1", rounds=4)


@bp.post("/register")
def register():
    """FR-1: create a client account (BR-01, BR-07)."""
    data = validation.json_body()
    address = validation.email(data.get("email"))
    password = validation.password(data.get("password"))
    now = clock.now()
    user = {
        "email": normalize_email(address),
        "password_hash": hash_password(password),
        "role": "user",
        "status": "active",
        **validation.person_names(data),
        "created_at": now,
        "updated_at": now,
    }
    try:
        user["_id"] = db().users.insert_one(user).inserted_id
    except DuplicateKeyError as error:
        raise conflict("email_already_registered", "This email is already registered") from error
    token, expires = auth.create_session(user)
    return jsonify(token=token, expires_at=expires.isoformat(), user=user_public(user)), 201


@bp.post("/login")
def login():
    """FR-2: log in. Every failure gives the same answer (BR-08)."""
    data = validation.json_body()
    email, password = data.get("email"), data.get("password")
    if email in (None, "") or password in (None, ""):
        raise invalid("credentials_required", "Email and password are required")
    if not isinstance(email, str) or not isinstance(password, str):
        raise ApiError(401, "invalid_credentials", "Invalid email or password")
    user = db().users.find_one({"email": normalize_email(email), "status": "active"})
    ok = verify_password(password, user["password_hash"] if user else _DUMMY_HASH)
    if not user or not ok:
        raise ApiError(401, "invalid_credentials", "Invalid email or password")
    token, expires = auth.create_session(user)
    return jsonify(token=token, expires_at=expires.isoformat(), user=user_public(user))


@bp.post("/logout")
@auth.login_required()
def logout():
    """End the current session; the token stops working."""
    db().sessions.delete_one({"_id": g.session["_id"]})
    return jsonify(message="Logged out")


@bp.get("/me")
@auth.login_required()
def me():
    """The logged-in user."""
    return jsonify(user=user_public(g.user))


@bp.post("/password-reset/request")
def reset_request():
    """FR-3: send a reset link. The answer never reveals whether the email exists."""
    data = validation.json_body()
    address = data.get("email")
    if address in (None, ""):
        raise invalid("email_required", "Email is required")
    if isinstance(address, str):
        user = db().users.find_one({"email": normalize_email(address), "status": "active"})
        if user:
            now = clock.now()
            db().password_reset_tokens.update_many(
                {"user_id": user["_id"], "status": "issued"}, {"$set": {"status": "superseded", "superseded_at": now}}
            )
            raw = secrets.token_urlsafe(32)
            ttl = current_app.config["APP_CONFIG"].reset_token_ttl_minutes
            db().password_reset_tokens.insert_one(
                {
                    "user_id": user["_id"],
                    "token_hash": hash_token(raw),
                    "status": "issued",
                    "created_at": now,
                    "expires_at": now + timedelta(minutes=ttl),
                }
            )
            link = f"{current_app.config['APP_CONFIG'].frontend_url}/client/#reset-password?token={raw}"
            mailer.send_mail(
                user["email"], "Reset your HotelTrivago password", f"Use this link within {ttl} minutes:\n{link}"
            )
    return jsonify(message=NEUTRAL_RESET)


@bp.post("/password-reset/confirm")
def reset_confirm():
    """FR-3: set a new password with a single-use token (BR-06)."""
    data = validation.json_body()
    token, password = data.get("token"), data.get("password")
    if not isinstance(token, str) or not token.strip():
        raise invalid("invalid_reset_token", INVALID_LINK)
    new_password = validation.password(password)
    now = clock.now()
    record = db().password_reset_tokens.find_one({"token_hash": hash_token(token.strip()), "status": "issued"})
    if record is None or record["expires_at"] <= now:
        raise invalid("invalid_reset_token", INVALID_LINK)
    claimed = db().password_reset_tokens.update_one(
        {"_id": record["_id"], "status": "issued"}, {"$set": {"status": "used", "used_at": now}}
    )
    if claimed.modified_count != 1:
        raise invalid("invalid_reset_token", INVALID_LINK)
    db().users.update_one(
        {"_id": record["user_id"]}, {"$set": {"password_hash": hash_password(new_password), "updated_at": now}}
    )
    auth.end_sessions(record["user_id"])
    return jsonify(message="Password updated")
