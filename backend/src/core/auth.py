"""Sessions: a signed JWT whose ``jti`` points to a document in ``sessions``.

A token works only while its session exists and has not expired, so logout,
firing a user and restarts behave as ST-2 requires (TC-005, TC-023).
"""

from __future__ import annotations

import secrets
from datetime import timedelta
from functools import wraps

import jwt
from flask import current_app, g, request

from . import clock
from .db import db
from .errors import ApiError

STAFF_ROLES = ("booking_staff", "cleaning_staff", "admin")


def _config():
    return current_app.config["APP_CONFIG"]


def create_session(user: dict) -> tuple[str, object]:
    """Store a session for ``user`` and return ``(token, expires_at)``."""
    config = _config()
    issued = clock.now()
    expires = issued + timedelta(minutes=config.session_ttl_minutes)
    jti = secrets.token_urlsafe(24)
    db().sessions.insert_one({"token_id": jti, "user_id": user["_id"], "created_at": issued, "expires_at": expires})
    token = jwt.encode(
        {
            "sub": str(user["_id"]),
            "jti": jti,
            "role": user["role"],
            "iat": int(issued.timestamp()),
            "exp": int(expires.timestamp()),
        },
        config.jwt_secret,
        algorithm="HS256",
    )
    return token, expires


def _bearer() -> str:
    header = request.headers.get("Authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise ApiError(401, "unauthorized", "Authentication required")
    return token.strip()


def authenticate() -> dict:
    """Return the user of the request's token, or raise 401."""
    token = _bearer()
    try:
        # Expiry is checked below against the app clock and the session document.
        claims = jwt.decode(token, _config().jwt_secret, algorithms=["HS256"], options={"verify_exp": False})
    except jwt.PyJWTError as error:
        raise ApiError(401, "unauthorized", "Invalid or expired token") from error
    jti = claims.get("jti")
    if not isinstance(jti, str):
        raise ApiError(401, "unauthorized", "Invalid or expired token")
    session = db().sessions.find_one({"token_id": jti})
    if session is None or session["expires_at"] <= clock.now():
        raise ApiError(401, "unauthorized", "Invalid or expired token")
    user = db().users.find_one({"_id": session["user_id"], "status": "active"})
    if user is None:
        raise ApiError(401, "unauthorized", "Invalid or expired token")
    g.session = session
    g.user = user
    return user


def login_required(*roles: str):
    """Decorator: valid session and, when given, one of ``roles``."""

    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            user = authenticate()
            if roles and user["role"] not in roles:
                raise ApiError(403, "forbidden", "You do not have access to this resource")
            return view(*args, **kwargs)

        return wrapper

    return decorator


def end_sessions(user_id) -> int:
    """Delete every session of a user (firing, password reset)."""
    return db().sessions.delete_many({"user_id": user_id}).deleted_count
