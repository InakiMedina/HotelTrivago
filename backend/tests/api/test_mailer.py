"""Outgoing email: SMTP when configured, a log line otherwise; never raises."""

import smtplib

from src.config import Config
from src.main import create_app
from src.services import mailer


def make_app(db, **config):
    return create_app(Config(jwt_secret="x" * 40, **config), DB=db)


def test_sends_through_smtp_when_configured(db, monkeypatch):
    sent = []

    class FakeSmtp:
        def __init__(self, host, port, timeout):
            sent.append((host, port))

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def send_message(self, message):
            sent.append((message["To"], message["Subject"]))

    monkeypatch.setattr(smtplib, "SMTP", FakeSmtp)
    app = make_app(db, smtp_host="mailcatcher", smtp_port=1025)
    with app.app_context():
        mailer.send_mail("a@example.com", "Hi", "Body")
    assert sent == [("mailcatcher", 1025), ("a@example.com", "Hi")]


def test_smtp_failure_is_swallowed(db, monkeypatch):
    def broken(*args, **kwargs):
        raise OSError("down")

    monkeypatch.setattr(smtplib, "SMTP", broken)
    app = make_app(db, smtp_host="mailcatcher")
    with app.app_context():
        mailer.send_mail("a@example.com", "Hi", "Body")  # must not raise


def test_without_smtp_the_message_is_logged(db, caplog):
    app = make_app(db)
    with caplog.at_level("INFO"), app.app_context():
        mailer.send_mail("a@example.com", "Subject line", "Body text")
    assert "Subject line" in caplog.text
