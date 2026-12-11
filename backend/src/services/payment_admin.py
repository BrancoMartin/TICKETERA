"""Administrative payment actions (T042, T048, T064).

* ``resend_email``: controlled resend of the purchase email (contracts.md §3.4).
* ``resolve_review``: review actions of contracts.md §3.5 / data-model.md §4.8.
* ``cancel_tickets``: audited ticket correction (contracts.md §3.7, data-model.md §4.5).

Owner decisions applied (2026-11-26): ``issue_tickets`` is never enabled (B-08) and a
refund request only records that the owner started a refund in the provider; tickets
and capacity change only when the provider confirms the refund (D-06, T058).

Every action locks the payment row (``FOR UPDATE``) and is recorded with actor and
reason. ``payment_events.reason`` keeps the machine code first (``NOTE: ...``,
``REVIEW_CLOSED: ...``, ``EMAIL_RESENT: ...``); ``REFUND_REQUESTED`` is stored as the
exact code because the provider processor pairs it with ``REFUND_DETECTED``, and the
operator's reason goes to a ``NOTE`` row next to it.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import exists, func, select, update
from sqlalchemy.orm import Session

from ..api.errors import ApiError
from ..config import Settings
from ..models import EmailOutbox, Event, Payment, PaymentEvent, Ticket
from ..models.payment import POST_APPROVAL_STATUSES
from .audit import MAX_REASON_LENGTH, record_event_change, record_payment_event
from .capacity import CapacityCounterIncident
from .issuance import payment_tickets
from .outbox import TEMPLATE_PURCHASE, build_payload
from .provider_processing import has_pending_duplicate

ADMIN_SOURCE = "admin"
REVIEW_ACTIONS = ("annotate", "mark_refund_requested", "issue_tickets", "close_review")
REFUNDABLE_OCCURRENCE = ("suspended", "postponed")


def _code_reason(code: str, reason: str) -> str:
    return f"{code}: {reason}"[:MAX_REASON_LENGTH]


def _state_conflict(message: str, **details: Any) -> ApiError:
    return ApiError("PAYMENT_STATE_CONFLICT", 409, message, details=details or None)


def lock_payment(db: Session, payment_id: uuid.UUID) -> Payment:
    payment = db.scalars(
        select(Payment)
        .where(Payment.id == payment_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).first()
    if payment is None:
        raise ApiError("NOT_FOUND", 404, "Payment not found")
    return payment


def _event(db: Session, payment: Payment, action: str, reason: str, actor_label: str) -> None:
    record_payment_event(
        db,
        payment_id=payment.id,
        from_status=payment.status,
        to_status=payment.status,
        source=ADMIN_SOURCE,
        reason=reason,
        actor_label=actor_label,
    )


# --- T042: resend --------------------------------------------------------------------------


@dataclass(frozen=True)
class ResendResult:
    payment_id: uuid.UUID
    email_status: str
    changed: bool
    requeued_at: datetime | None


def resend_email(
    db: Session,
    settings: Settings,
    payment_id: uuid.UUID,
    *,
    actor_label: str,
    reason: str,
    force: bool,
    now: datetime | None = None,
) -> ResendResult:
    """Requeue the existing outbox row (never creates rows nor tickets). Caller commits.

    The message is rebuilt from the current event data and the tickets that are still
    valid, so a resend after a postponement never repeats the old date.
    """
    now = now or datetime.now(UTC)
    payment = lock_payment(db, payment_id)
    row = None
    tickets = [ticket for ticket in payment_tickets(db, payment.id) if ticket.status != "cancelled"]
    if tickets:
        row = db.scalars(
            select(EmailOutbox)
            .where(EmailOutbox.payment_id == payment.id, EmailOutbox.template == TEMPLATE_PURCHASE)
            .with_for_update()
            .execution_options(populate_existing=True)
        ).first()
    if row is None:
        raise _state_conflict("The payment has no tickets to send")

    status = row.status
    if status == "pending":
        return ResendResult(payment.id, "pending", False, None)
    if status == "sending" and row.locked_until is not None and row.locked_until > now:
        raise ApiError("EMAIL_IN_PROGRESS", 409, "The email is being sent")
    if status == "sent" and not force:
        raise ApiError("EMAIL_ALREADY_SENT", 409, "The email was already sent; use force to send it again")

    # A manual resend counts; recovering an expired lease is not a resend.
    manual = status in ("failed", "failed_permanent", "sent")
    db.execute(
        update(EmailOutbox)
        .where(EmailOutbox.id == row.id, EmailOutbox.status == status)
        .values(
            status="pending",
            locked_until=None,
            next_attempt_at=None,
            attempts=0,
            last_error=None,
            last_error_code=None,
            recipient=payment.buyer_email,
            payload=build_payload(settings, db.get_one(Event, payment.event_id), tickets),
            resent_count=EmailOutbox.resent_count + (1 if manual else 0),
            sent_by=actor_label,
            updated_at=func.now(),
        )
        .execution_options(synchronize_session=False)
    )
    _event(db, payment, "resend", _code_reason("EMAIL_RESENT", reason), actor_label)
    return ResendResult(payment.id, "pending", True, now)


# --- T048: review resolution ---------------------------------------------------------------


@dataclass(frozen=True)
class ReviewResult:
    payment: Payment
    action: str
    changed: bool


def _refund_requested_open(db: Session, payment_id: uuid.UUID) -> bool:
    requested = db.execute(
        select(func.max(PaymentEvent.created_at)).where(
            PaymentEvent.payment_id == payment_id, PaymentEvent.reason == "REFUND_REQUESTED"
        )
    ).scalar()
    if requested is None:
        return False
    detected = db.execute(
        select(
            exists().where(
                PaymentEvent.payment_id == payment_id,
                PaymentEvent.reason == "REFUND_DETECTED",
                PaymentEvent.created_at > requested,
            )
        )
    ).scalar()
    return not detected


def _update_review(db: Session, payment: Payment, values: dict[str, Any]) -> None:
    db.execute(
        update(Payment)
        .where(Payment.id == payment.id)
        .values({**values, "version": Payment.version + 1, "updated_at": func.now()})
        .execution_options(synchronize_session=False)
    )


def resolve_review(
    db: Session,
    payment_id: uuid.UUID,
    *,
    action: str,
    actor_label: str,
    reason: str,
    now: datetime | None = None,
) -> ReviewResult:
    """Apply one review action under the payment lock. Caller commits."""
    now = now or datetime.now(UTC)
    payment = lock_payment(db, payment_id)

    if action == "issue_tickets":
        # B-08 (2026-11-26): late issuance is never enabled; capacity is untouched.
        raise _state_conflict("Issuing tickets from a review is not enabled", action=action)

    if action == "annotate":
        if not payment.review_required:
            raise _state_conflict("The payment has no open review", action=action)
        _event(db, payment, action, _code_reason("NOTE", reason), actor_label)
        return ReviewResult(payment, action, True)

    if action == "close_review":
        if payment.review_resolution == "ISSUED":
            raise _state_conflict("The review was resolved by issuing tickets", action=action)
        if not payment.review_required and payment.review_resolution is not None:
            return ReviewResult(payment, action, False)
        if not payment.review_required:
            raise _state_conflict("The payment has no open review", action=action)
        if has_pending_duplicate(db, payment.id):
            raise ApiError("DUPLICATE_CHARGE_UNRESOLVED", 409, "The duplicate charge is not refunded yet")
        _update_review(
            db,
            payment,
            {"review_required": False, "review_resolved_at": now, "review_resolution": "CLOSED"},
        )
        _event(db, payment, action, _code_reason("REVIEW_CLOSED", reason), actor_label)
        return ReviewResult(_reload(db, payment.id), action, True)

    if action == "mark_refund_requested":
        if _refund_requested_open(db, payment.id):
            return ReviewResult(payment, action, False)
        if payment.status != "late_approved":
            event = db.get(Event, payment.event_id)
            used = db.scalar(
                select(func.count())
                .select_from(Ticket)
                .where(Ticket.payment_id == payment.id, Ticket.status == "used")
            )
            if (
                payment.status not in POST_APPROVAL_STATUSES
                or payment.status == "refunded"
                or event.occurrence_status not in REFUNDABLE_OCCURRENCE
                or used
            ):
                raise _state_conflict(
                    "Refunds require a late approval, or a suspended or postponed event without used tickets",
                    action=action,
                )
        _event(db, payment, action, "REFUND_REQUESTED", actor_label)
        _event(db, payment, action, _code_reason("NOTE", reason), actor_label)
        return ReviewResult(payment, action, True)

    raise ApiError("BAD_REQUEST", 400, "Unknown review action", details={"action": action})


def _reload(db: Session, payment_id: uuid.UUID) -> Payment:
    return db.scalars(
        select(Payment).where(Payment.id == payment_id).execution_options(populate_existing=True)
    ).one()


def list_payments(
    db: Session, *, review_required: bool | None, limit: int, offset: int
) -> tuple[list[tuple[Payment, str]], int]:
    query = select(Payment, Event.slug).join(Event, Event.id == Payment.event_id)
    count = select(func.count()).select_from(Payment)
    if review_required is not None:
        query = query.where(Payment.review_required.is_(review_required))
        count = count.where(Payment.review_required.is_(review_required))
    query = query.order_by(Payment.review_opened_at.asc().nulls_last(), Payment.created_at.asc())
    rows = [(payment, slug) for payment, slug in db.execute(query.limit(limit).offset(offset)).all()]
    return rows, int(db.scalar(count) or 0)


# --- T064: ticket correction ---------------------------------------------------------------


@dataclass(frozen=True)
class CancelledTicket:
    ticket_id: uuid.UUID
    ticket_sequence: int
    capacity_released: bool


@dataclass(frozen=True)
class CancelResult:
    payment_id: uuid.UUID
    cancelled: list[CancelledTicket]
    released_units: int
    cancelled_at: datetime | None
    cancellation_reason: str


def cancel_tickets(
    db: Session,
    payment_id: uuid.UUID,
    decisions: list[tuple[uuid.UUID, bool]],
    *,
    actor_label: str,
    reason: str,
    now: datetime | None = None,
) -> CancelResult:
    """Cancel tickets of one purchase with an explicit capacity decision per ticket.

    One transaction (the caller commits; on ``ApiError`` or ``CapacityCounterIncident``
    the caller rolls back). Already cancelled tickets are ignored without error.
    """
    now = now or datetime.now(UTC)
    payment = lock_payment(db, payment_id)
    ids = [ticket_id for ticket_id, _ in decisions]
    if len(set(ids)) != len(ids):
        raise ApiError("BAD_REQUEST", 400, "Each ticket can appear only once")
    owned = {
        row.id: row
        for row in db.scalars(
            select(Ticket).where(Ticket.id.in_(ids)).with_for_update().execution_options(populate_existing=True)
        )
    }
    foreign = [str(ticket_id) for ticket_id in ids if ticket_id not in owned or owned[ticket_id].payment_id != payment.id]
    if foreign:
        raise ApiError(
            "BAD_REQUEST", 400, "Every ticket must belong to the payment", details={"ticket_ids": foreign}
        )

    cancelled: list[CancelledTicket] = []
    released = 0
    for ticket_id, release in decisions:
        changed = db.execute(
            update(Ticket)
            .where(Ticket.id == ticket_id, Ticket.payment_id == payment.id, Ticket.status != "cancelled")
            .values(
                status="cancelled",
                cancellation_reason=reason,
                cancelled_at=now,
                capacity_released=release,
                updated_at=func.now(),
            )
            .returning(Ticket.event_id, Ticket.ticket_sequence)
            .execution_options(synchronize_session=False)
        ).first()
        if changed is None:
            continue
        if release:
            counters = db.execute(
                update(Event)
                .where(Event.id == changed.event_id, Event.sold_quantity >= 1)
                .values(sold_quantity=Event.sold_quantity - 1, updated_at=func.now())
                .returning(Event.id)
                .execution_options(synchronize_session=False)
            ).first()
            if counters is None:
                raise CapacityCounterIncident(f"sold_quantity does not cover ticket {ticket_id}")
            released += 1
        cancelled.append(CancelledTicket(ticket_id, changed.ticket_sequence, release))

    if cancelled:
        record_event_change(
            db,
            event_id=payment.event_id,
            actor_label=actor_label,
            action="tickets.cancel",
            reason=reason,
            after={
                "payment_id": payment.id,
                "tickets": [
                    {"ticket_id": item.ticket_id, "ticket_sequence": item.ticket_sequence,
                     "capacity_released": item.capacity_released}
                    for item in cancelled
                ],
                "released_units": released,
            },
        )
    return CancelResult(
        payment_id=payment.id,
        cancelled=cancelled,
        released_units=released,
        cancelled_at=now if cancelled else None,
        cancellation_reason=reason,
    )
