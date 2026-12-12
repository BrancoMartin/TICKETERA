"""Builders shared by the refund tests (S1, S2). Every value here is TEST DATA."""

from __future__ import annotations

import uuid
from contextlib import nullcontext
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session
from test_payment_flow import RecordingSender, deliver
from test_reconciliation import expire_now

from src.jobs.worker import Worker
from src.models import EmailOutbox, Event, Payment, PaymentEvent, Refund, Ticket

TOTAL = "2000.00"
OWNER = "owner@example.com"
BUYER = "ana@example.com"


def buy(shop, event, *, email: str = BUYER, quantity: int = 2) -> uuid.UUID:
    response = shop.post(
        "/v1/payments/start",
        json={
            "event_slug": event.slug,
            "buyer_name": "Ana",
            "buyer_lastname": "Test",
            "buyer_email": email,
            "quantity": quantity,
        },
        headers={"Idempotency-Key": str(uuid.uuid4())},
    )
    assert response.status_code == 200, response.text
    return uuid.UUID(response.json()["payment_id"])


def paid(shop, event, provider, charge: str, *, email: str = BUYER, quantity: int = 2) -> uuid.UUID:
    """An approved purchase with its tickets, through the webhook."""
    payment_id = buy(shop, event, email=email, quantity=quantity)
    provider.set_payment(charge, "approved", payment_id, f"{quantity * 1000}.00")
    assert deliver(shop, charge).status_code == 200
    return payment_id


def partially_refunded(shop, event, provider, charge: str, refunded: str = "500.00") -> uuid.UUID:
    payment_id = paid(shop, event, provider, charge)
    provider.set_payment(charge, "approved", payment_id, TOTAL, refunded=refunded)
    assert deliver(shop, charge).status_code == 200
    return payment_id


def late_approved(shop, db: Session, event, provider, charge: str) -> uuid.UUID:
    payment_id = buy(shop, event)
    expire_now(db, payment_id)
    provider.set_payment(charge, "approved", payment_id, TOTAL)
    assert deliver(shop, charge).status_code == 200
    return payment_id


def disputed(shop, event, provider, charge: str, status: str) -> uuid.UUID:
    payment_id = paid(shop, event, provider, charge, quantity=1)
    provider.set_payment(charge, status, payment_id, "1000.00")
    assert deliver(shop, charge).status_code == 200
    return payment_id


def cancel(shop, event, **extra):
    return shop.post(
        f"/v1/admin/events/{event.slug}/sales",
        json={"action": "cancel", "reason": "Suspendido por lluvia", "confirm": True, **extra},
    )


def payment(db: Session, payment_id: uuid.UUID) -> Payment:
    db.expire_all()
    return db.get(Payment, payment_id)


def refund_of(db: Session, payment_id: uuid.UUID) -> Refund | None:
    db.expire_all()
    return db.scalars(select(Refund).where(Refund.payment_id == payment_id)).first()


def refunds(db: Session) -> list[Refund]:
    db.expire_all()
    return list(db.scalars(select(Refund).order_by(Refund.created_at, Refund.id)))


def outbox(db: Session, template: str) -> list[EmailOutbox]:
    db.expire_all()
    return list(db.scalars(select(EmailOutbox).where(EmailOutbox.template == template)))


def sold(db: Session, event) -> tuple[int, int]:
    db.expire_all()
    return tuple(
        db.execute(select(Event.reserved_quantity, Event.sold_quantity).where(Event.id == event.id)).one()
    )


def ticket_statuses(db: Session, payment_id: uuid.UUID) -> list[str]:
    db.expire_all()
    return list(
        db.scalars(select(Ticket.status).where(Ticket.payment_id == payment_id).order_by(Ticket.ticket_sequence))
    )


def history(db: Session, payment_id: uuid.UUID, reason: str) -> int:
    return db.scalar(
        select(func.count())
        .select_from(PaymentEvent)
        .where(PaymentEvent.payment_id == payment_id, PaymentEvent.reason == reason)
    )


def make_due(db: Session, refund_id: uuid.UUID) -> None:
    """Move the next attempt of a refund to the past (time travel for the backoff)."""
    db.execute(
        update(Refund)
        .where(Refund.id == refund_id)
        .values(next_attempt_at=datetime.now(UTC) - timedelta(days=1))
        .execution_options(synchronize_session=False)
    )
    db.commit()


def worker_for(db: Session, settings, provider) -> Worker:
    worker = Worker(lambda: nullcontext(db), settings, provider=provider, sender=RecordingSender())
    return worker
