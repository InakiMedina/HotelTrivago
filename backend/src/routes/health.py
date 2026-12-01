"""Liveness probe used by Docker and CI."""

from flask import Blueprint, jsonify

bp = Blueprint("health", __name__)


@bp.get("/health")
def health():
    """``{"status": "ok"}`` without touching the database."""
    return jsonify(status="ok")
