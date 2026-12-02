"""Outgoing email. With ``SMTP_HOST`` set it sends through that server (a mail
catcher in development, TC-007); otherwise the message is only logged."""

from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage

from flask import current_app

LOGGER = logging.getLogger(__name__)


def send_mail(to: str, subject: str, body: str) -> None:
    """Send a plain text email; failures are logged, never raised, so the
    password reset response stays identical for every address (BR-08)."""
    config = current_app.config["APP_CONFIG"]
    outbox = current_app.config.get("OUTBOX")
    if outbox is not None:  # tests
        outbox.append({"to": to, "subject": subject, "body": body})
        return
    if not config.smtp_host:
        LOGGER.info("email to %s: %s\n%s", to, subject, body)
        return
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = config.mail_from, to, subject
    message.set_content(body)
    try:
        with smtplib.SMTP(config.smtp_host, config.smtp_port, timeout=5) as smtp:
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as error:
        LOGGER.error("could not send email to %s: %s", to, error)
