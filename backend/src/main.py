"""Flask application factory."""

from __future__ import annotations

import logging

from flask import Flask, request
from pymongo.errors import PyMongoError

from .config import Config
from .core.db import db
from .core.errors import register_error_handlers
from .db.seed import load_seed
from .routes import register


def create_app(config: Config | None = None, **overrides) -> Flask:
    """Build the app. ``overrides`` land in ``app.config`` (tests pass ``DB``,
    ``CLOCK`` and ``OUTBOX``)."""
    config = config or Config()
    config.validate()
    flask_app = Flask(__name__)
    flask_app.json.sort_keys = False
    flask_app.config.update(config.as_flask())
    flask_app.config["APP_CONFIG"] = config
    flask_app.config.update(overrides)
    logging.basicConfig(level=logging.INFO)

    register_error_handlers(flask_app)
    register(flask_app)

    @flask_app.after_request
    def _cors(response):
        origins = [o.strip() for o in config.cors_origins.split(",") if o.strip()]
        origin = request.headers.get("Origin")
        if origin and ("*" in origins or origin in origins):
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Vary"] = "Origin"
            response.headers["Access-Control-Allow-Headers"] = "Authorization, Content-Type"
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
            if origin in origins and "*" not in origins:
                response.headers["Access-Control-Allow-Credentials"] = "true"
        return response

    if config.auto_setup_db:
        _prepare_database(flask_app)
    return flask_app


def _prepare_database(flask_app: Flask) -> None:
    """Create collections, validators, indexes and the base data (rooms, policies,
    demo users) the first time the container starts. Existing data is never changed."""
    with flask_app.app_context():
        try:
            load_seed(db())
        except PyMongoError as error:
            logging.getLogger(__name__).error("could not prepare the database: %s", error)


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
