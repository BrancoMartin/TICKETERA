"""Reservation expiry (T022, data-model.md §4.4, FR-020, FR-022)."""

from __future__ import annotations

import os
import re
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from conftest import TEST_DATABASE_URL
from factories import make_event, make_payment
from sqlalchemy import func, select

from src.api.errors import ApiError
from src.models import Event, Payment, PaymentEvent, Ticket
from src.services.capacity import reserve_capacity
from src.services.expiry import expire_payment

BACKEND_DIR = Path(__file__).resolve().parents[1]
NOW = datetime(2030, 1, 1, 12, 0, tzinfo=UTC)


def _setup(db, *, quantity=2, expires_at=NOW - timedelta(seconds=1), **payment_overrides):
    event = make_event(is_published=True, sales_status="on_sale", capacity=10)
    db.add(event)
    db.flush()
    reserve_capacity(db, event.id, quantity, now=NOW)
    payment = make_payment(event, quantity=quantity, expires_at=expires_at, **payment_overrides)
    db.add(payment)
    db.flush()
    return event, payment


def _reserved(db, event) -> int:
    db.expire_all()
    return db.scalar(select(Event.reserved_quantity).where(Event.id == event.id))


def _history(db, payment):
    return db.execute(
        select(PaymentEvent.from_status, PaymentEvent.to_status, PaymentEvent.source, PaymentEvent.reason)
        .where(PaymentEvent.payment_id == payment.id)
    ).all()


def test_due_held_payment_expires_and_releases_its_reservation(db_session):
    event, payment = _setup(db_session)

    assert expire_payment(db_session, payment.id, now=NOW) is True

    assert _reserved(db_session, event) == 0
    db_session.refresh(payment)
    assert (payment.status, payment.reservation_status) == ("expired", "released")
    assert payment.expired_at == NOW
    assert _history(db_session, payment) == [
        ("pending", "expired", "expiration", "RESERVATION_EXPIRED")
    ]


def test_in_process_payment_also_expires(db_session):
    event, payment = _setup(db_session, status="in_process")

    assert expire_payment(db_session, payment.id, now=NOW) is True

    assert _reserved(db_session, event) == 0
    assert _history(db_session, payment) == [
        ("in_process", "expired", "expiration", "RESERVATION_EXPIRED")
    ]


def test_expiry_is_idempotent(db_session):
    event, payment = _setup(db_session)

    first = expire_payment(db_session, payment.id, now=NOW)
    second = expire_payment(db_session, payment.id, now=NOW)

    assert (first, second) == (True, False)
    assert _reserved(db_session, event) == 0
    assert len(_history(db_session, payment)) == 1


def test_payment_not_yet_due_is_untouched(db_session):
    event, payment = _setup(db_session, expires_at=NOW + timedelta(seconds=1))

    assert expire_payment(db_session, payment.id, now=NOW) is False

    assert _reserved(db_session, event) == 2
    db_session.refresh(payment)
    assert (payment.status, payment.reservation_status) == ("pending", "held")
    assert _history(db_session, payment) == []


def test_converted_payment_is_never_expired_and_never_issues(db_session):
    event = make_event(is_published=True, sales_status="on_sale", capacity=10, sold_quantity=2)
    db_session.add(event)
    db_session.flush()
    payment = make_payment(
        event,
        quantity=2,
        status="approved",
        reservation_status="converted",
        expires_at=NOW - timedelta(hours=1),
    )
    db_session.add(payment)
    db_session.flush()

    assert expire_payment(db_session, payment.id, now=NOW) is False

    db_session.refresh(payment)
    assert (payment.status, payment.reservation_status) == ("approved", "converted")
    assert db_session.scalar(select(Event.sold_quantity).where(Event.id == event.id)) == 2


def test_expiry_never_creates_tickets(db_session):
    _, payment = _setup(db_session)

    expire_payment(db_session, payment.id, now=NOW)

    assert db_session.scalar(
        select(func.count()).select_from(Ticket).where(Ticket.payment_id == payment.id)
    ) == 0


def test_sold_out_event_sells_again_after_expiry_without_admin_action(db_session):
    """FR-022: sold out is derived; released capacity is sellable again."""
    event = make_event(is_published=True, sales_status="on_sale", capacity=2)
    db_session.add(event)
    db_session.flush()
    reserve_capacity(db_session, event.id, 2, now=NOW)
    payment = make_payment(event, quantity=2, expires_at=NOW - timedelta(seconds=1))
    db_session.add(payment)
    db_session.flush()
    with pytest.raises(ApiError) as exc:
        reserve_capacity(db_session, event.id, 1, now=NOW)
    assert exc.value.code == "SOLD_OUT"

    expire_payment(db_session, payment.id, now=NOW)
    reserve_capacity(db_session, event.id, 1, now=NOW)

    assert _reserved(db_session, event) == 1


def test_expiry_cli_runs_and_reports_counts(migrated_engine, tmp_path):
    from src.config import Settings

    # Full OS environment (Windows needs SYSTEMDRIVE etc.) minus application variables;
    # cwd is a temp dir so no developer .env file is read.
    env = {key: value for key, value in os.environ.items() if key not in Settings.model_fields}
    env.update(
        {"APP_ENV": "test", "DATABASE_URL": TEST_DATABASE_URL, "PYTHONPATH": str(BACKEND_DIR)}
    )

    result = subprocess.run(
        [sys.executable, "-m", "src.jobs.expire_reservations"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )

    assert result.returncode == 0, result.stderr
    assert re.fullmatch(r"expired=\d+ incidents=\d+\n", result.stdout)
