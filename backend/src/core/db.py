"""Access to the database for the current request."""

from __future__ import annotations

from flask import current_app
from pymongo.database import Database

from ..db import get_db


def db() -> Database:
    """The app database; tests put a mongomock database in ``app.config["DB"]``."""
    database = current_app.config.get("DB")
    return database if database is not None else get_db()
