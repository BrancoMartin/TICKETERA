"""Delivery guarantees of the outbox (T059; SC-016, SC-022). Every value is TEST DATA."""

from __future__ import annotations

import smtplib
import uuid
from collections import Counter
from datetime import UTC, datetime, timedelta

import pytest
from concurrency import run_in_threads
from factories import make_email_outbox, make_event, make_payment
from sqlalchemy import select
from test_payment_flow import RecordingSender

from src.models import EmailOutbox
from src.services.outbox import (
    MAX_ATTEMPTS,
    PermanentEmailError,
    SmtpSender,
    TransientEmailError,
    claim_next,
    send_pending,
)


@pytest.fixture
def queue(committed):
    """``(session factory, outbox id)`` with one pending message."""
    factory, event_ids = committed
    with factory() as db:
        event = make_event()
        db.add(event)
        db.flush()
        event_ids.append(event.id)
        payment = make_payment(event)
        db.add(payment)
        db.flush()
        row = make_email_outbox(payment, payload={"event": {"name": "Test"}, "tickets": []})
        db.add(row)
        db.commit()
    return factory, row.id


class Failing:
    def __init__(self, error: Exception) -> None:
        self.error = error

    def send(self, message) -> None:
        raise self.error


def row_of(factory, row_id: uuid.UUID) -> EmailOutbox:
    with factory() as db:
        return db.get_one(EmailOutbox, row_id)


def make_due(factory, row_id, **values) -> None:
    with factory() as db:
        row = db.get_one(EmailOutbox, row_id)
        for key, value in {"next_attempt_at": None, **values}.items():
            setattr(row, key, value)
        db.commit()


def test_an_outage_is_retried_until_it_recovers(queue, shop_settings):
    factory, row_id = queue
    for attempt in (1, 2):
        result = send_pending(factory, shop_settings, Failing(TransientEmailError("SMTP_421")))
        assert result.failed == 1
        row = row_of(factory, row_id)
        assert (row.status, row.attempts, row.last_error_code) == ("failed", attempt, "SMTP_421")
        assert row.next_attempt_at > datetime.now(UTC)
        # Before its next attempt is due, the message is not taken.
        assert send_pending(factory, shop_settings, RecordingSender()).sent == 0
        make_due(factory, row_id)
    sender = RecordingSender()
    assert send_pending(factory, shop_settings, sender).sent == 1
    assert send_pending(factory, shop_settings, sender).sent == 0
    assert len(sender.messages) == 1
    assert row_of(factory, row_id).status == "sent"


def test_a_permanent_error_is_not_retried(queue, shop_settings):
    factory, row_id = queue
    result = send_pending(factory, shop_settings, Failing(PermanentEmailError("RECIPIENT_REFUSED")))
    assert result.failed_permanent == 1
    row = row_of(factory, row_id)
    assert (row.status, row.last_error_code) == ("failed_permanent", "RECIPIENT_REFUSED")
    assert send_pending(factory, shop_settings, RecordingSender()).sent == 0


def test_an_endless_outage_stops_at_the_attempt_limit(queue, shop_settings):
    factory, row_id = queue
    make_due(factory, row_id, attempts=MAX_ATTEMPTS - 1)
    send_pending(factory, shop_settings, Failing(OSError("no route")))
    assert row_of(factory, row_id).status == "failed_permanent"


def test_a_sender_that_died_releases_the_message_when_its_lease_ends(queue, shop_settings):
    factory, row_id = queue
    with factory() as db:
        assert claim_next(db) == row_id
        db.commit()
    assert send_pending(factory, shop_settings, RecordingSender()).sent == 0  # the lease is alive
    make_due(factory, row_id, locked_until=datetime.now(UTC) - timedelta(seconds=1))
    sender = RecordingSender()
    assert send_pending(factory, shop_settings, sender).sent == 1
    assert len(sender.messages) == 1


def test_simultaneous_senders_deliver_once(queue, shop_settings):
    factory, row_id = queue
    sender = RecordingSender()
    results = run_in_threads(8, lambda: send_pending(factory, shop_settings, sender).sent)
    assert Counter(results) == {0: 7, 1: 1}
    assert len(sender.messages) == 1
    with factory() as db:
        assert db.scalars(select(EmailOutbox.status).where(EmailOutbox.id == row_id)).one() == "sent"


@pytest.mark.parametrize(
    ("error", "expected", "code"),
    [
        (smtplib.SMTPRecipientsRefused({"x": (550, b"no")}), PermanentEmailError, "RECIPIENT_REFUSED"),
        (smtplib.SMTPRecipientsRefused({"x": (451, b"greylisted")}), TransientEmailError, "RECIPIENT_DEFERRED"),
        (smtplib.SMTPSenderRefused(530, b"auth", "x"), TransientEmailError, "SMTP_530"),
        (smtplib.SMTPDataError(554, b"rejected"), PermanentEmailError, "SMTP_554"),
        (smtplib.SMTPDataError(451, b"later"), TransientEmailError, "SMTP_451"),
        (smtplib.SMTPServerDisconnected("closed"), TransientEmailError, "SMTPServerDisconnected"),
        (TimeoutError("slow"), TransientEmailError, "TimeoutError"),
    ],
)
def test_smtp_errors_are_classified(monkeypatch, shop_settings, error, expected, code):
    class Server:
        def __init__(self, *args, **kwargs) -> None: ...
        def __enter__(self):
            return self

        def __exit__(self, *args) -> None: ...
        def starttls(self, context) -> None: ...
        def send_message(self, message) -> None:
            raise error

    monkeypatch.setattr(smtplib, "SMTP", Server)
    shop_settings.SMTP_HOST = "smtp.test.invalid"
    with pytest.raises(expected) as raised:
        SmtpSender(shop_settings).send(None)
    assert str(raised.value) == code


def test_wrong_smtp_credentials_are_retried(monkeypatch, shop_settings):
    """The account, not the message, is broken: the tickets must survive the repair."""

    class Server:
        def __init__(self, *args, **kwargs) -> None: ...
        def __enter__(self):
            return self

        def __exit__(self, *args) -> None: ...
        def starttls(self, context) -> None: ...
        def login(self, user, password) -> None:
            raise smtplib.SMTPAuthenticationError(535, b"bad credentials")

    from pydantic import SecretStr

    monkeypatch.setattr(smtplib, "SMTP", Server)
    shop_settings.SMTP_HOST, shop_settings.SMTP_USER = "smtp.test.invalid", "sender"
    shop_settings.SMTP_PASSWORD = SecretStr("synthetic")
    with pytest.raises(TransientEmailError):
        SmtpSender(shop_settings).send(None)
