"""One JSON error format for the whole API: ``{"error": message, "code": code}``.

Unexpected failures never leak internals (TC-021): the client only gets a
generic message and the details go to the log.
"""

from __future__ import annotations

import logging

from flask import Flask, jsonify
from pymongo.errors import PyMongoError, ServerSelectionTimeoutError
from werkzeug.exceptions import HTTPException

LOGGER = logging.getLogger(__name__)
GENERIC_MESSAGE = "Something went wrong on our side. Please try again."


class ApiError(Exception):
    """An error the client caused or can act on."""

    def __init__(self, status: int, code: str, message: str | None = None, **extra):
        super().__init__(message or code)
        self.status = status
        self.code = code
        self.message = message or code.replace("_", " ").capitalize()
        self.extra = extra

    def body(self) -> dict:
        """JSON body of the response."""
        return {"error": self.message, "code": self.code, **self.extra}


def invalid(code: str, message: str | None = None, **extra) -> ApiError:
    """422: the input is well formed JSON but breaks a rule."""
    return ApiError(422, code, message, **extra)


def conflict(code: str, message: str | None = None, **extra) -> ApiError:
    """409: the request conflicts with the current state."""
    return ApiError(409, code, message, **extra)


def not_found(code: str = "not_found", message: str | None = None) -> ApiError:
    """404."""
    return ApiError(404, code, message or "Not found")


def register_error_handlers(app: Flask) -> None:
    """Install the JSON handlers."""

    @app.errorhandler(ApiError)
    def _api_error(error: ApiError):
        return jsonify(error.body()), error.status

    @app.errorhandler(HTTPException)
    def _http_error(error: HTTPException):
        code = (error.name or "error").lower().replace(" ", "_")
        message = error.description or error.name
        if error.code == 413:
            code, message = "payload_too_large", "The uploaded file is too large"
        return jsonify({"error": message, "code": code}), error.code or 500

    @app.errorhandler(ServerSelectionTimeoutError)
    def _db_down(error):
        LOGGER.error("database unavailable: %s", error)
        return jsonify({"error": GENERIC_MESSAGE, "code": "service_unavailable"}), 503

    @app.errorhandler(PyMongoError)
    def _db_error(error):
        LOGGER.exception("database error: %s", error)
        return jsonify({"error": GENERIC_MESSAGE, "code": "internal_error"}), 500

    @app.errorhandler(Exception)
    def _unexpected(error):
        LOGGER.exception("unexpected error: %s", error)
        return jsonify({"error": GENERIC_MESSAGE, "code": "internal_error"}), 500
