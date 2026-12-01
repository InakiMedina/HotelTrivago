"""MongoDB connection.

The backend gets the database with ``get_db()``. The connection is configured
with environment variables:

- ``MONGO_URI``: full server address. When it is not set, the address is built
  from the variables ``docker-compose.yml`` passes to the backend:
  ``MONGO_HOST`` (default ``localhost``), ``MONGO_PORT`` (default ``27017``)
  and, when the server needs a login, ``MONGO_USERNAME``, ``MONGO_PASSWORD``
  and ``MONGO_AUTH_SOURCE`` (default ``admin``).
- ``MONGO_DB_NAME`` or ``MONGO_DB``: database name (default
  ``hoteltrivago_dev``). ``MONGO_DB_NAME`` wins when both are set.
- ``MONGO_TIMEOUT_MS``: how long to wait for the server before failing
  (default 5000), so a stopped database gives a quick error (TC-021)
  instead of hanging for 30 seconds.
"""

from __future__ import annotations

import os
from urllib.parse import quote_plus

from pymongo import MongoClient
from pymongo.database import Database
from pymongo.errors import PyMongoError

DEFAULT_HOST = "localhost"
DEFAULT_PORT = "27017"
DEFAULT_AUTH_SOURCE = "admin"
DEFAULT_URI = f"mongodb://{DEFAULT_HOST}:{DEFAULT_PORT}"
DEFAULT_DB_NAME = "hoteltrivago_dev"
DEFAULT_TIMEOUT_MS = 5000

_client: MongoClient | None = None  # pylint: disable=invalid-name


def mongo_uri() -> str:
    """Server address: ``MONGO_URI``, or one built from the Compose variables."""
    uri = os.environ.get("MONGO_URI")
    if uri:
        return uri
    host = os.environ.get("MONGO_HOST") or DEFAULT_HOST
    port = os.environ.get("MONGO_PORT") or DEFAULT_PORT
    username = os.environ.get("MONGO_USERNAME")
    if not username:
        return f"mongodb://{host}:{port}"
    # quote_plus keeps characters such as @ : / in the password from
    # breaking the address.
    password = quote_plus(os.environ.get("MONGO_PASSWORD", ""))
    auth_source = os.environ.get("MONGO_AUTH_SOURCE") or DEFAULT_AUTH_SOURCE
    return (
        f"mongodb://{quote_plus(username)}:{password}@{host}:{port}/"
        f"?authSource={quote_plus(auth_source)}"
    )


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


def check_connection(client: MongoClient | None = None) -> bool:
    """Return True when MongoDB answers a ping (and the login works).

    Never raises: a stopped or unreachable server returns False after
    ``MONGO_TIMEOUT_MS``, so ``/health`` or an error handler can answer with a
    generic message (TC-021) instead of a stack trace.
    """
    try:
        (client or get_client()).admin.command("ping")
    except PyMongoError:
        return False
    return True


def close_client() -> None:
    """Close the shared client; the next ``get_client()`` opens a new one."""
    global _client  # pylint: disable=global-statement
    if _client is not None:
        _client.close()
        _client = None
