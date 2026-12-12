"""The queue of refunds the system asks Mercado Pago for (S1, S2; A4, A7, A8; D-29, D-30).

* ``queue_refund`` inserts the single ``refunds`` row of a payment (``ON CONFLICT DO
  NOTHING``) and records ``REFUND_REQUESTED`` only when it inserted it. The provider
  processor pairs that row with ``REFUND_DETECTED`` and, while the refund is expected,
  a confirmed refund opens no review.
* ``lock_cancellable_payments`` + ``refund_cancelled_event`` run in the transaction that
  cancels the sales of an event. Every charged purchase gets its refund; a purchase in a
  dispute cannot be refunded (Mercado Pago holds that money), so it opens a review and
  alerts the owner instead (D-29).

Lock order (as everywhere): payment, then tickets, then event. A cancellation locks the
purchases *before* the event row, held reservations included, so an approval that
arrives meanwhile waits and then sees the cancelled event.

The caller holds the payment locks and commits.
"""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import exists, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..config import Settings
from ..models import Payment, Refund
from .audit import record_payment_event
from .outbox import enqueue_review_alert

logger = logging.getLogger(__name__)

REFUND_REQUESTED = "REFUND_REQUESTED"
ORIGIN_EVENT_CANCELLED = "event_cancelled"
ORIGIN_BUYER_REQUEST = "buyer_request"
# Purchases whose money the seller holds and can return.
REFUNDABLE_STATUSES = ("approved", "partially_refunded", "late_approved")
# The money is held by Mercado Pago while the dispute lasts: no refund can be asked.
DISPUTED_STATUSES = ("in_mediation", "charged_back")
HELD_STATUSES = ("pending", "in_process")
# A refund in one of these states was asked for by the system: its confirmation is expected.
EXPECTED_REFUND_STATUSES = ("pending", "submitted", "completed")
REFUND_STATUSES = ("pending", "submitted", "completed", "failed")


def remaining_amount(payment: Payment) -> Decimal:
    return Decimal(payment.amount) - Decimal(payment.refunded_amount or 0)


def queue_refund(
    db: Session,
    payment: Payment,
    *,
    origin: str,
    source: str,
    actor_label: str | None = None,
) -> bool:
    """Queue the refund of a locked payment once. ``False`` when it already had one."""
    amount = remaining_amount(payment)
    if amount <= 0:
        return False
    inserted = db.execute(
        insert(Refund)
        .values(
            id=uuid.uuid4(),
            payment_id=payment.id,
            event_id=payment.event_id,
            origin=origin,
            amount=amount,
        )
        .on_conflict_do_nothing(index_elements=["payment_id"])
        .returning(Refund.id)
    ).first()
    if inserted is None:
        return False
    record_payment_event(
        db,
        payment_id=payment.id,
        from_status=payment.status,
        to_status=payment.status,
        source=source,
        reason=REFUND_REQUESTED,
        actor_label=actor_label,
        merchant_payment_id=payment.merchant_payment_id,
    )
    logger.info("Refund queued: payment_id=%s origin=%s", payment.id, origin)
    return True


def refund_expected(db: Session, payment_id: uuid.UUID) -> bool:
    """``True`` while a refund the system asked for is pending, submitted or completed."""
    return bool(
        db.scalar(
            select(
                exists().where(
                    Refund.payment_id == payment_id, Refund.status.in_(EXPECTED_REFUND_STATUSES)
                )
            )
        )
    )


def open_review(
    db: Session,
    settings: Settings,
    payment: Payment,
    reason: str,
    *,
    flag: dict[str, Any],
    source: str,
    actor_label: str | None = None,
    now: datetime | None = None,
) -> None:
    """Open (or re-open) the review of a locked payment with ``reason`` and alert the owner."""
    now = now or datetime.now(UTC)
    flags = list(payment.review_flags or [])
    if flag not in flags:
        flags.append(flag)
    db.execute(
        update(Payment)
        .where(Payment.id == payment.id)
        .values(
            review_required=True,
            review_reason=reason,
            review_flags=flags,
            review_opened_at=payment.review_opened_at or now,
            review_resolved_at=None,
            review_resolution=None,
            version=Payment.version + 1,
            updated_at=func.now(),
        )
        .execution_options(synchronize_session=False)
    )
    record_payment_event(
        db,
        payment_id=payment.id,
        from_status=payment.status,
        to_status=payment.status,
        source=source,
        reason=reason,
        actor_label=actor_label,
        merchant_payment_id=payment.merchant_payment_id,
    )
    enqueue_review_alert(db, settings, payment, reason)
    logger.warning("Payment review opened: payment_id=%s reason=%s", payment.id, reason)


def lock_cancellable_payments(db: Session, event_id: uuid.UUID) -> list[Payment]:
    """Lock, in id order, every purchase of the event a cancellation may affect."""
    return list(
        db.scalars(
            select(Payment)
            .where(
                Payment.event_id == event_id,
                Payment.status.in_((*HELD_STATUSES, *REFUNDABLE_STATUSES, *DISPUTED_STATUSES)),
            )
            .order_by(Payment.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    )


def refund_cancelled_event(
    db: Session,
    settings: Settings,
    payments: list[Payment],
    *,
    actor_label: str | None,
    source: str,
    now: datetime | None = None,
) -> int:
    """Queue the refunds of a cancelled event (S1). Returns how many were queued.

    Held reservations get nothing here: if they are approved later, the provider
    processor releases them without tickets and queues their refund.
    """
    queued = 0
    for payment in payments:
        if payment.status in REFUNDABLE_STATUSES:
            queued += queue_refund(
                db, payment, origin=ORIGIN_EVENT_CANCELLED, source=source, actor_label=actor_label
            )
        elif payment.status in DISPUTED_STATUSES:
            open_review(
                db,
                settings,
                payment,
                "DISPUTE_NOT_REFUNDED",
                flag={"code": "DISPUTE_NOT_REFUNDED"},
                source=source,
                actor_label=actor_label,
                now=now,
            )
    if queued:
        logger.info("Event cancellation queued refunds: count=%d", queued)
    return queued


def refund_summary(db: Session, event_id: uuid.UUID) -> dict[str, int]:
    """Refunds of an event by state, for the administration panel (A7)."""
    counts = dict(
        db.execute(
            select(Refund.status, func.count()).where(Refund.event_id == event_id).group_by(Refund.status)
        ).all()
    )
    return {status: int(counts.get(status, 0)) for status in REFUND_STATUSES}
