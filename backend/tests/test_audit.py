"""Audit service (T025, data-model.md §3.7, §3.8; FR-008, SC-015): insert-only records."""

from __future__ import annotations

import inspect
from datetime import date
from decimal import Decimal

import pytest
from factories import make_event, make_payment
from sqlalchemy import select

from src.api.errors import ApiError
from src.models import EventAuditLog, PaymentEvent
from src.services import audit
from src.services.audit import (
    AuditImmutableError,
    record_auth_event,
    record_event_change,
    record_payment_event,
)


def _event(db):
    event = make_event()
    db.add(event)
    db.flush()
    return event


def test_event_change_is_recorded_with_actor_reason_and_json_values(db_session):
    event = _event(db_session)

    entry = record_event_change(
        db_session,
        event_id=event.id,
        actor_label="owner",
        action="event.update",
        reason="  confirmed by owner  ",
        before={"price": None, "event_date": None},
        after={"price": Decimal("10.50"), "event_date": date(2030, 1, 2)},
    )

    db_session.expire_all()
    stored = db_session.get(EventAuditLog, entry.id)
    assert stored.event_id == event.id
    assert stored.actor_label == "owner"
    assert stored.reason == "confirmed by owner"
    assert stored.before == {"price": None, "event_date": None}
    assert stored.after == {"price": "10.50", "event_date": "2030-01-02"}
    assert stored.created_at is not None


@pytest.mark.parametrize(("reason", "code"), [(None, "MISSING_REASON"), ("", "INVALID_REASON"), ("x" * 256, "INVALID_REASON")])
def test_event_change_requires_a_valid_reason(db_session, reason, code):
    event = _event(db_session)

    with pytest.raises(ApiError) as exc:
        record_event_change(
            db_session, event_id=event.id, actor_label="owner", action="event.update", reason=reason
        )

    assert exc.value.code == code
    assert db_session.scalars(select(EventAuditLog)).all() == []


def test_auth_event_has_no_event_and_fixed_reason(db_session):
    entry = record_auth_event(db_session, actor_label="owner", action="admin.login")

    assert (entry.event_id, entry.reason, entry.before, entry.after) == (
        None,
        "authentication",
        None,
        None,
    )
    with pytest.raises(ValueError):
        record_auth_event(db_session, actor_label="owner", action="event.update")


def test_payment_event_is_recorded(db_session):
    payment = make_payment(_event(db_session))
    db_session.add(payment)
    db_session.flush()

    entry = record_payment_event(
        db_session,
        payment_id=payment.id,
        from_status="pending",
        to_status="expired",
        source="expiration",
        reason="RESERVATION_EXPIRED",
    )

    stored = db_session.get(PaymentEvent, entry.id)
    assert (stored.from_status, stored.to_status, stored.source, stored.reason, stored.actor_label) == (
        "pending",
        "expired",
        "expiration",
        "RESERVATION_EXPIRED",
        None,
    )
    with pytest.raises(ValueError):
        record_payment_event(
            db_session, payment_id=payment.id, from_status=None, to_status="x", source="nowhere"
        )


def test_audit_rows_cannot_be_updated_or_deleted_through_the_orm(db_session):
    event = _event(db_session)
    entry = record_event_change(
        db_session, event_id=event.id, actor_label="owner", action="event.update", reason="r"
    )
    db_session.flush()

    entry.reason = "tampered"
    with pytest.raises(AuditImmutableError):
        db_session.flush()
    db_session.rollback()

    entry = record_auth_event(db_session, actor_label="owner", action="admin.login")
    db_session.flush()
    db_session.delete(entry)
    with pytest.raises(AuditImmutableError):
        db_session.flush()


def test_audit_service_exposes_no_update_or_delete_operation():
    public = [name for name, _ in inspect.getmembers(audit, inspect.isfunction) if not name.startswith("_")]

    assert not [name for name in public if "update" in name or "delete" in name or "remove" in name]
