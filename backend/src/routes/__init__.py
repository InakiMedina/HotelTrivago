"""HTTP layer: one blueprint per area, all under ``/api`` except ``/health``."""

from flask import Flask

from . import admin_rooms, admin_staff, auth, cards, health, housekeeping, reservations, rooms, staff

BLUEPRINTS = (health, auth, rooms, cards, reservations, staff, housekeeping, admin_rooms, admin_staff)


def register(app: Flask) -> None:
    """Attach every blueprint."""
    for module in BLUEPRINTS:
        app.register_blueprint(module.bp)
