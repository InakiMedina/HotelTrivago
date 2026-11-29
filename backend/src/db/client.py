"""MongoDB connection.

The backend gets the database with ``get_db()``. The connection is configured
with environment variables:

- ``MONGO_URI``: server address (default ``mongodb://localhost:27017``). When it
  is not set, Docker Compose's ``MONGO_HOST``, ``MONGO_PORT``, ``MONGO_USERNAME``,
  ``MONGO_PASSWORD`` and ``MONGO_AUTH_SOURCE`` build it.
- ``MONGO_DB_NAME`` (or Compose's ``MONGO_DB``): database name (default
  ``hoteltrivago_dev``).
- ``MONGO_TIMEOUT_MS``: how long to wait for the server before failing
  (default 5000), so a stopped database gives a quick error (TC-021)
  instead of hanging for 30 seconds.
"""

from __future__ import annotations

import os
from urllib.parse import quote_plus

from pymongo import MongoClient
from pymongo.database import Database

DEFAULT_URI = "mongodb://localhost:27017"
DEFAULT_DB_NAME = "hoteltrivago_dev"
DEFAULT_TIMEOUT_MS = 5000

_client: MongoClient | None = None  # pylint: disable=invalid-name


def mongo_uri() -> str:
    """Server address from ``MONGO_URI`` or the ``MONGO_HOST`` family."""
    uri = os.environ.get("MONGO_URI")
    if uri:
        return uri
    host = os.environ.get("MONGO_HOST")
    if not host:
        return DEFAULT_URI
    port = os.environ.get("MONGO_PORT", "27017")
    user, password = os.environ.get("MONGO_USERNAME"), os.environ.get("MONGO_PASSWORD")
    credentials = f"{quote_plus(user)}:{quote_plus(password or '')}@" if user else ""
    source = os.environ.get("MONGO_AUTH_SOURCE")
    options = f"/?authSource={quote_plus(source)}" if source and user else ""
    return f"mongodb://{credentials}{host}:{port}{options}"


def db_name() -> str:
    """Database name from ``MONGO_DB_NAME`` or ``MONGO_DB``."""
    return os.environ.get("MONGO_DB_NAME") or os.environ.get("MONGO_DB") or DEFAULT_DB_NAME


def timeout_ms() -> int:
    """Server selection timeout from ``MONGO_TIMEOUT_MS``."""
    return int(os.environ.get("MONGO_TIMEOUT_MS", DEFAULT_TIMEOUT_MS))


def get_client() -> MongoClient:
    """Return the shared client, creating it on first use.

    ``tz_aware=True`` makes every date read from MongoDB a timezone-aware UTC
    ``datetime``, so it compares safely with ``datetime.now(timezone.utc)``.
    """
    global _client  # pylint: disable=global-statement
    if _client is None:
        _client = MongoClient(
            mongo_uri(),
            tz_aware=True,
            serverSelectionTimeoutMS=timeout_ms(),
            appname="hoteltrivago-backend",
        )
    return _client


def get_db(name: str | None = None) -> Database:
    """Return the application database (or ``name`` when given)."""
    return get_client()[name or db_name()]


def close_client() -> None:
    """Close the shared client; the next ``get_client()`` opens a new one."""
    global _client  # pylint: disable=global-statement
    if _client is not None:
        _client.close()
        _client = None
