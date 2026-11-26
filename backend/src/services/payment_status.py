"""Public payment status (T046 backend; contracts.md §3.2).

Reads the *local* state only; it never queries the provider nor approves anything.
Evaluation order: ``under_review`` -> ``error`` -> ``refunded`` -> ``approved`` ->
``processing`` -> ``pending`` (plus the terminal ``expired`` and legacy ``rejected``).
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from ..models import Payment, PaymentEvent, WebhookEvent
from ..schemas import format_money
from .catalog import format_timestamp
from .issuance import ticket_count

REFUNDED_FAMILY = ("partially_refunded", "refunded", "in_mediation", "charged_back")


def _has_retryable_error(db: Session, payment: Payment) -> bool:
    last = db.execute(
        select(WebhookEvent.result, WebhookEvent.last_attempt_at)
        .where(
            WebhookEvent.external_reference.is_not(None),
            WebhookEvent.external_reference == str(payment.id),
        )
        .order_by(WebhookEvent.last_attempt_at.desc())
        .limit(1)
    ).first()
    if last is None or last.result != "error":
        return False
    later = db.execute(
        select(
            exists().where(
                PaymentEvent.payment_id == payment.id,
                PaymentEvent.created_at > last.last_attempt_at,
            )
        )
    ).scalar()
    return not later


def public_status(db: Session, payment: Payment) -> str:
    status = payment.status
    tickets = ticket_count(db, payment.id)
    if status == "late_approved" or (payment.review_required and tickets == 0):
        return "under_review"
    if status in ("pending", "in_process") and _has_retryable_error(db, payment):
        return "error"
    if status in REFUNDED_FAMILY:
        return "refunded"
    if status == "approved":
        return "approved"
    if status == "in_process":
        return "processing"
    if status in ("expired", "rejected"):
        return status
    return "pending"


def status_view(db: Session, payment: Payment) -> dict[str, Any]:
    return {
        "payment_id": str(payment.id),
        "status": public_status(db, payment),
        "quantity": payment.quantity,
        "total": format_money(payment.amount),
        "currency": payment.currency,
        "created_at": format_timestamp(payment.created_at),
        "expires_at": format_timestamp(payment.expires_at),
        "approved_at": format_timestamp(payment.approved_at),
    }
