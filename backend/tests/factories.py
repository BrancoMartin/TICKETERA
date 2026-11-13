"""Synthetic test data builders. Every value here is TEST DATA, not commercial data."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Any

from src.models import (
    EmailOutbox,
    Event,
    EventAuditLog,
    Payment,
    PaymentEvent,
    Ticket,
    WebhookEvent,
)


def make_event(**overrides: Any) -> Event:
    values: dict[str, Any] = {
        "id": uuid.uuid4(),
        "slug": f"test-event-{uuid.uuid4().hex[:8]}",
        "name": "Synthetic Test Event",
        "event_date": date(2030, 1, 15),
        "start_time": time(20, 0),
        "venue_name": "Test Venue",
        "capacity": 100,
        "price": Decimal("1000.00"),
    }
    values.update(overrides)
    return Event(**values)


def make_payment(event: Event, **overrides: Any) -> Payment:
    quantity = overrides.pop("quantity", 2)
    unit_price = overrides.pop("unit_price", Decimal("1000.00"))
    total = unit_price * quantity
    values: dict[str, Any] = {
        "id": uuid.uuid4(),
        "event_id": event.id,
        "buyer_name": "Test",
        "buyer_lastname": "Buyer",
        "buyer_email": "buyer@test.invalid",
        "quantity": quantity,
        "unit_price": unit_price,
        "subtotal_amount": total,
        "amount": total,
        "pricing_snapshot": {"unit_price": str(unit_price), "quantity": quantity},
        "idempotency_key": uuid.uuid4(),
        "idempotency_payload_hash": "0" * 64,
        "expires_at": datetime.now(UTC) + timedelta(minutes=15),
    }
    values.update(overrides)
    return Payment(**values)


def make_ticket(payment: Payment, **overrides: Any) -> Ticket:
    values: dict[str, Any] = {
        "id": uuid.uuid4(),
        "payment_id": payment.id,
        "event_id": payment.event_id,
        "ticket_sequence": 1,
        "access_token": uuid.uuid4(),
        "qr_token": uuid.uuid4(),
        "buyer_name": payment.buyer_name,
        "buyer_lastname": payment.buyer_lastname,
        "buyer_email": payment.buyer_email,
    }
    values.update(overrides)
    return Ticket(**values)


def make_webhook_event(**overrides: Any) -> WebhookEvent:
    values: dict[str, Any] = {
        "id": uuid.uuid4(),
        "dedupe_key": f"id:{uuid.uuid4()}",
        "payload_hash": "a" * 64,
    }
    values.update(overrides)
    return WebhookEvent(**values)


def make_email_outbox(payment: Payment, **overrides: Any) -> EmailOutbox:
    values: dict[str, Any] = {
        "id": uuid.uuid4(),
        "payment_id": payment.id,
        "event_id": payment.event_id,
        "recipient": payment.buyer_email,
        "payload": {"tickets": []},
    }
    values.update(overrides)
    return EmailOutbox(**values)


def make_payment_event(payment: Payment, **overrides: Any) -> PaymentEvent:
    values: dict[str, Any] = {
        "id": uuid.uuid4(),
        "payment_id": payment.id,
        "from_status": None,
        "to_status": "pending",
        "source": "system",
    }
    values.update(overrides)
    return PaymentEvent(**values)


def make_audit_log(event: Event | None, **overrides: Any) -> EventAuditLog:
    values: dict[str, Any] = {
        "id": uuid.uuid4(),
        "event_id": event.id if event is not None else None,
        "actor_label": "admin",
        "action": "event.update",
        "reason": "test reason",
    }
    values.update(overrides)
    return EventAuditLog(**values)
