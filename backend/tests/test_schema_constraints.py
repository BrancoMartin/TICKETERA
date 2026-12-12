"""Every CHECK/UNIQUE/FK rule of data-model.md §3 rejects invalid rows (T014)."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from factories import (
    make_audit_log,
    make_email_outbox,
    make_event,
    make_payment,
    make_ticket,
    make_webhook_event,
)
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.models import EmailOutbox, Event, EventAuditLog, Payment, Ticket, WebhookEvent

PAYMENT_STATUSES = {
    "pending": "held",
    "in_process": "held",
    "approved": "converted",
    "expired": "released",
    "rejected": "released",
    "late_approved": "released",
    "partially_refunded": "converted",
    "refunded": "released",
    "in_mediation": "converted",
    "charged_back": "released",
}
REVIEW_REASONS = [
    "LATE_APPROVAL",
    "DUPLICATE_CHARGE",
    "AMOUNT_MISMATCH",
    "CURRENCY_MISMATCH",
    "REFERENCE_MISMATCH",
    "FULL_REFUND",
    "PARTIAL_REFUND",
    "IN_MEDIATION",
    "CHARGEBACK",
    "UNKNOWN_PROVIDER_STATUS",
    "PROVIDER_REGRESSION",
    "UNMAPPED_TRANSITION",
    "CAPACITY_UNAVAILABLE",
    "REFUND_FAILED",
    "EVENT_CANCELLED",
    "DISPUTE_NOT_REFUNDED",
]


def _count(session: Session, model: type) -> int:
    return session.scalar(select(func.count()).select_from(model))


def assert_rejected(
    session: Session, model: type, action: Callable[[], None], constraint: str
) -> None:
    """Run ``action`` in a savepoint; it must fail on ``constraint`` and leave no rows."""
    before = _count(session, model)
    with pytest.raises(IntegrityError) as info:
        with session.begin_nested():
            action()
            session.flush()
    assert info.value.orig.diag.constraint_name == constraint
    assert _count(session, model) == before


def _insert(session: Session, obj: object) -> Callable[[], None]:
    return lambda: session.add(obj)


@pytest.fixture
def event(db_session: Session) -> Event:
    ev = make_event()
    db_session.add(ev)
    db_session.flush()
    return ev


@pytest.fixture
def payment(db_session: Session, event: Event) -> Payment:
    p = make_payment(event, status="approved", reservation_status="converted")
    db_session.add(p)
    db_session.flush()
    return p


# --------------------------------------------------------------------- events


def test_draft_event_with_pending_data_is_accepted(db_session: Session) -> None:
    ev = Event(id=uuid.uuid4(), slug="draft-only")
    db_session.add(ev)
    db_session.flush()
    db_session.refresh(ev)
    assert ev.sales_status == "draft"
    assert ev.is_published is False
    assert ev.validation_enabled is False
    assert ev.capacity is None and ev.price is None
    assert ev.reserved_quantity == 0 and ev.sold_quantity == 0
    assert ev.max_tickets_per_purchase == 5
    assert ev.currency == "ARS"
    assert ev.timezone == "America/Argentina/Buenos_Aires"
    assert ev.version == 1


@pytest.mark.parametrize(
    ("overrides", "constraint"),
    [
        ({"slug": "Bad Slug"}, "ck_events_slug_format"),
        ({"slug": "trailing-"}, "ck_events_slug_format"),
        ({"price": Decimal("0.00")}, "ck_events_price_positive"),
        ({"max_tickets_per_purchase": 0}, "ck_events_max_tickets_range"),
        ({"max_tickets_per_purchase": 21}, "ck_events_max_tickets_range"),
        ({"capacity": 0}, "ck_events_capacity_positive"),
        ({"reserved_quantity": -1}, "ck_events_reserved_non_negative"),
        ({"sold_quantity": -1}, "ck_events_sold_non_negative"),
        (
            {"capacity": 10, "reserved_quantity": 6, "sold_quantity": 5},
            "ck_events_capacity_invariant",
        ),
        ({"sales_status": "sold_out"}, "ck_events_sales_status_valid"),
        ({"occurrence_status": "cancelled"}, "ck_events_occurrence_status_valid"),
        (
            {
                "sale_starts_at": datetime(2030, 1, 2, tzinfo=UTC),
                "sale_ends_at": datetime(2030, 1, 1, tzinfo=UTC),
            },
            "ck_events_sale_window",
        ),
        ({"is_published": True, "venue_name": None}, "ck_events_published_requires_data"),
        ({"is_published": True, "name": "   "}, "ck_events_published_requires_data"),
        ({"is_published": True, "capacity": None}, "ck_events_published_requires_data"),
        ({"is_published": True, "price": None}, "ck_events_published_requires_data"),
        ({"is_published": True, "event_date": None}, "ck_events_published_requires_data"),
        ({"is_published": True, "start_time": None}, "ck_events_published_requires_data"),
        ({"sales_status": "on_sale"}, "ck_events_on_sale_requires_published"),
        ({"sales_status": "scheduled"}, "ck_events_on_sale_requires_published"),
        ({"sales_status": "paused"}, "ck_events_on_sale_requires_published"),
    ],
)
def test_event_checks_reject_invalid_rows(
    db_session: Session, overrides: dict, constraint: str
) -> None:
    assert_rejected(db_session, Event, _insert(db_session, make_event(**overrides)), constraint)


def test_several_events_can_be_published(db_session: Session) -> None:
    db_session.add_all(
        [
            make_event(is_published=True, sales_status="on_sale"),
            make_event(is_published=True, sales_status="paused"),
            make_event(is_published=True),
        ]
    )
    db_session.flush()


def test_event_slug_is_unique(db_session: Session, event: Event) -> None:
    assert_rejected(
        db_session, Event, _insert(db_session, make_event(slug=event.slug)), "uq_events_slug"
    )


# ------------------------------------------------------------------- payments


@pytest.mark.parametrize(("status", "reservation"), sorted(PAYMENT_STATUSES.items()))
def test_every_payment_status_is_accepted(
    db_session: Session, event: Event, status: str, reservation: str
) -> None:
    p = make_payment(event, status=status, reservation_status=reservation)
    db_session.add(p)
    db_session.flush()
    stored = db_session.execute(
        text("SELECT status, reservation_status FROM payments WHERE id = :id"), {"id": p.id}
    ).one()
    assert tuple(stored) == (status, reservation)


def test_payment_defaults(db_session: Session, event: Event) -> None:
    p = make_payment(event)
    db_session.add(p)
    db_session.flush()
    db_session.refresh(p)
    assert (p.status, p.reservation_status) == ("pending", "held")
    assert p.refunded_amount == Decimal("0.00")
    assert p.review_required is False
    assert p.review_flags == []
    assert p.currency == "ARS"
    assert p.version == 1


@pytest.mark.parametrize(
    ("overrides", "constraint"),
    [
        (
            {"quantity": 0, "subtotal_amount": Decimal("1000.00"), "amount": Decimal("1000.00")},
            "ck_payments_quantity",
        ),
        ({"quantity": 21}, "ck_payments_quantity"),
        ({"subtotal_amount": Decimal("1.00")}, "ck_payments_amounts"),
        (
            {
                "unit_price": Decimal("0.00"),
                "subtotal_amount": Decimal("0.00"),
                "amount": Decimal("0.00"),
            },
            "ck_payments_amounts",
        ),
        ({"refunded_amount": Decimal("-0.01")}, "ck_payments_refunded_amount"),
        ({"refunded_amount": Decimal("2000.01")}, "ck_payments_refunded_amount"),
        ({"currency": "USD"}, "ck_payments_currency"),
        ({"status": "cancelled", "reservation_status": "released"}, "ck_payments_status_valid"),
        ({"status": "pending", "reservation_status": "released"}, "ck_payments_reservation_coherence"),
        ({"status": "in_process", "reservation_status": "converted"}, "ck_payments_reservation_coherence"),
        ({"status": "approved", "reservation_status": "held"}, "ck_payments_reservation_coherence"),
        ({"status": "expired", "reservation_status": "held"}, "ck_payments_reservation_coherence"),
        ({"status": "rejected", "reservation_status": "converted"}, "ck_payments_reservation_coherence"),
        ({"status": "late_approved", "reservation_status": "converted"}, "ck_payments_reservation_coherence"),
        ({"status": "refunded", "reservation_status": "held"}, "ck_payments_reservation_coherence"),
        ({"status": "charged_back", "reservation_status": "held"}, "ck_payments_reservation_coherence"),
        ({"review_required": True, "review_reason": None}, "ck_payments_review_reason"),
        ({"review_reason": "SOMETHING_ELSE"}, "ck_payments_review_reason_valid"),
        ({"review_resolution": "REOPENED"}, "ck_payments_review_resolution_valid"),
    ],
)
def test_payment_checks_reject_invalid_rows(
    db_session: Session, event: Event, overrides: dict, constraint: str
) -> None:
    assert_rejected(
        db_session, Payment, _insert(db_session, make_payment(event, **overrides)), constraint
    )


def test_unknown_reservation_status_is_rejected(db_session: Session, event: Event) -> None:
    # Any unknown value also breaks the coherence rule, which PostgreSQL reports first
    # (constraints are checked in name order). Drop the coherence CHECK inside this
    # test's transaction (rolled back on teardown) to observe the value CHECK itself.
    db_session.execute(text("ALTER TABLE payments DROP CONSTRAINT ck_payments_reservation_coherence"))
    assert_rejected(
        db_session,
        Payment,
        _insert(db_session, make_payment(event, reservation_status="void")),
        "ck_payments_reservation_status_valid",
    )


def test_refunded_amount_equal_to_amount_is_accepted(db_session: Session, event: Event) -> None:
    p = make_payment(
        event, status="refunded", reservation_status="converted", refunded_amount=Decimal("2000.00")
    )
    db_session.add(p)
    db_session.flush()


@pytest.mark.parametrize("reason", REVIEW_REASONS)
def test_every_review_reason_is_accepted(db_session: Session, event: Event, reason: str) -> None:
    db_session.add(make_payment(event, review_required=True, review_reason=reason))
    db_session.flush()


@pytest.mark.parametrize("resolution", ["ISSUED", "CLOSED", "LATE_REFUNDED"])
def test_every_review_resolution_is_accepted(
    db_session: Session, event: Event, resolution: str
) -> None:
    db_session.add(make_payment(event, review_reason="LATE_APPROVAL", review_resolution=resolution))
    db_session.flush()


def test_payment_status_update_to_invalid_value_is_rejected(
    db_session: Session, payment: Payment
) -> None:
    def action() -> None:
        payment.status = "unknown"

    assert_rejected(db_session, Payment, action, "ck_payments_status_valid")
    stored = db_session.scalar(text("SELECT status FROM payments WHERE id = :id"), {"id": payment.id})
    assert stored == "approved"


def test_payment_unique_keys(db_session: Session, event: Event, payment: Payment) -> None:
    assert_rejected(
        db_session,
        Payment,
        _insert(db_session, make_payment(event, idempotency_key=payment.idempotency_key)),
        "uq_payments_idempotency_key",
    )
    db_session.add(make_payment(event, status="approved", reservation_status="converted", merchant_payment_id="mp-1"))
    db_session.flush()
    assert_rejected(
        db_session,
        Payment,
        _insert(
            db_session,
            make_payment(event, status="approved", reservation_status="converted", merchant_payment_id="mp-1"),
        ),
        "uq_payments_merchant_payment_id",
    )
    # Several NULL merchant_payment_id values are allowed.
    db_session.add_all([make_payment(event), make_payment(event)])
    db_session.flush()


def test_payment_requires_existing_event(db_session: Session, event: Event) -> None:
    orphan = make_payment(event)
    orphan.event_id = uuid.uuid4()
    assert_rejected(db_session, Payment, _insert(db_session, orphan), "fk_payments_event_id_events")


def test_event_with_payments_cannot_be_deleted(
    db_session: Session, event: Event, payment: Payment
) -> None:
    with pytest.raises(IntegrityError) as info:
        with db_session.begin_nested():
            db_session.execute(text("DELETE FROM events WHERE id = :id"), {"id": event.id})
    assert info.value.orig.diag.constraint_name == "fk_payments_event_id_events"
    assert db_session.scalar(text("SELECT count(*) FROM events WHERE id = :id"), {"id": event.id}) == 1


# -------------------------------------------------------------------- tickets


@pytest.mark.parametrize(
    ("overrides", "constraint"),
    [
        ({"status": "void"}, "ck_tickets_status_valid"),
        ({"ticket_sequence": 0}, "ck_tickets_sequence_positive"),
        ({"used_at": datetime.now(UTC)}, "ck_tickets_used_at"),
        ({"status": "used", "cancelled_at": datetime.now(UTC)}, "ck_tickets_cancelled_at"),
        ({"capacity_released": True}, "ck_tickets_capacity_released"),
        ({"status": "used", "capacity_released": True}, "ck_tickets_capacity_released"),
    ],
)
def test_ticket_checks_reject_invalid_rows(
    db_session: Session, payment: Payment, overrides: dict, constraint: str
) -> None:
    assert_rejected(
        db_session, Ticket, _insert(db_session, make_ticket(payment, **overrides)), constraint
    )


def test_valid_ticket_states_are_accepted(db_session: Session, payment: Payment) -> None:
    now = datetime.now(UTC)
    db_session.add_all(
        [
            make_ticket(payment, ticket_sequence=1),
            make_ticket(payment, ticket_sequence=2, status="used", used_at=now),
            make_ticket(
                payment,
                ticket_sequence=3,
                status="cancelled",
                used_at=now,
                cancelled_at=now,
                capacity_released=True,
            ),
        ]
    )
    db_session.flush()
    first = db_session.scalar(select(Ticket).where(Ticket.ticket_sequence == 1))
    db_session.refresh(first)
    assert first.status == "active" and first.capacity_released is False


def test_ticket_unique_keys(db_session: Session, payment: Payment) -> None:
    ticket = make_ticket(payment)
    db_session.add(ticket)
    db_session.flush()
    assert_rejected(
        db_session,
        Ticket,
        _insert(db_session, make_ticket(payment)),
        "uq_tickets_payment_id_ticket_sequence",
    )
    assert_rejected(
        db_session,
        Ticket,
        _insert(db_session, make_ticket(payment, ticket_sequence=2, access_token=ticket.access_token)),
        "uq_tickets_access_token",
    )
    assert_rejected(
        db_session,
        Ticket,
        _insert(db_session, make_ticket(payment, ticket_sequence=2, qr_token=ticket.qr_token)),
        "uq_tickets_qr_token",
    )


def test_ticket_event_must_match_payment_event(db_session: Session, payment: Payment) -> None:
    other = make_event()
    db_session.add(other)
    db_session.flush()
    assert_rejected(
        db_session,
        Ticket,
        _insert(db_session, make_ticket(payment, event_id=other.id)),
        "ck_tickets_event_matches_payment",
    )


# ------------------------------------------------- outbox, webhooks, audit log


@pytest.mark.parametrize(
    ("overrides", "constraint"),
    [
        ({"attempts": -1}, "ck_email_outbox_attempts"),
        ({"status": "queued"}, "ck_email_outbox_status_valid"),
        ({"status": "sending", "locked_until": None}, "ck_email_outbox_lease"),
    ],
)
def test_email_outbox_checks_reject_invalid_rows(
    db_session: Session, payment: Payment, overrides: dict, constraint: str
) -> None:
    assert_rejected(
        db_session, EmailOutbox, _insert(db_session, make_email_outbox(payment, **overrides)), constraint
    )


def test_email_outbox_is_unique_per_payment_and_template(
    db_session: Session, payment: Payment
) -> None:
    row = make_email_outbox(payment)
    db_session.add(row)
    db_session.flush()
    db_session.refresh(row)
    assert (row.template, row.status, row.attempts, row.resent_count) == (
        "ticket_purchase",
        "pending",
        0,
        0,
    )
    db_session.add(
        make_email_outbox(
            payment, template="other", status="sending", locked_until=datetime.now(UTC) + timedelta(seconds=60)
        )
    )
    db_session.flush()
    assert_rejected(
        db_session,
        EmailOutbox,
        _insert(db_session, make_email_outbox(payment)),
        "uq_email_outbox_payment_id_template",
    )


def test_webhook_events_are_unique_per_provider_and_dedupe_key(db_session: Session) -> None:
    row = make_webhook_event(dedupe_key="id:123")
    db_session.add(row)
    db_session.flush()
    db_session.refresh(row)
    assert (row.provider, row.result, row.attempts) == ("mercadopago", "received", 1)
    assert row.received_at is not None and row.last_attempt_at is not None
    db_session.add(make_webhook_event(dedupe_key="id:123", provider="other"))
    db_session.flush()
    assert_rejected(
        db_session,
        WebhookEvent,
        _insert(db_session, make_webhook_event(dedupe_key="id:123")),
        "uq_webhook_events_provider_dedupe_key",
    )


def test_audit_log_without_event_only_for_authentication(
    db_session: Session, event: Event
) -> None:
    db_session.add_all(
        [
            make_audit_log(event),
            make_audit_log(None, action="admin.login", reason="authentication"),
            make_audit_log(None, action="admin.logout", reason="authentication"),
        ]
    )
    db_session.flush()
    assert_rejected(
        db_session,
        EventAuditLog,
        _insert(db_session, make_audit_log(None, action="event.update")),
        "ck_event_audit_log_event_required",
    )
