"""Application settings read from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def _env_int(name: str, default: int) -> int:
    return int(os.environ.get(name, default))


@dataclass
class Config:  # pylint: disable=too-many-instance-attributes
    """Runtime configuration. Every field has a safe development default."""

    env: str = field(default_factory=lambda: os.environ.get("APP_ENV", "development"))
    jwt_secret: str = field(default_factory=lambda: os.environ.get("JWT_SECRET", ""))
    session_ttl_minutes: int = field(default_factory=lambda: _env_int("SESSION_TTL_MINUTES", 8 * 60))
    reset_token_ttl_minutes: int = 10  # BR-06
    hotel_timezone: str = field(default_factory=lambda: os.environ.get("HOTEL_TIMEZONE", "America/Mexico_City"))
    cors_origins: str = field(default_factory=lambda: os.environ.get("CORS_ORIGINS", "*"))
    frontend_url: str = field(default_factory=lambda: os.environ.get("FRONTEND_URL", "http://localhost:5173"))
    upload_dir: str = field(default_factory=lambda: os.environ.get("UPLOAD_DIR", "uploads"))
    max_upload_bytes: int = field(default_factory=lambda: _env_int("MAX_UPLOAD_BYTES", 5 * 1024 * 1024))
    smtp_host: str = field(default_factory=lambda: os.environ.get("SMTP_HOST", ""))
    smtp_port: int = field(default_factory=lambda: _env_int("SMTP_PORT", 1025))
    mail_from: str = field(default_factory=lambda: os.environ.get("MAIL_FROM", "no-reply@hoteltrivago.example"))
    auto_setup_db: bool = field(default_factory=lambda: os.environ.get("AUTO_SETUP_DB", "0") == "1")

    def as_flask(self) -> dict:
        """Settings Flask itself understands."""
        return {"MAX_CONTENT_LENGTH": self.max_upload_bytes}

    def validate(self) -> None:
        """Refuse to start in production without a real JWT secret."""
        if self.env == "production" and len(self.jwt_secret) < 32:
            raise RuntimeError("JWT_SECRET must be set (32+ characters) in production")
        if not self.jwt_secret:
            # Development / tests only: a fixed secret keeps tokens valid across reloads.
            self.jwt_secret = "dev-only-secret-change-me-dev-only-secret"
