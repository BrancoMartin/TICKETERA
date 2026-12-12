"""Refunds requested by the buyer while the event is suspended or postponed (S2; A1-A3, A6, A7; D-30).

1. ``request_refund_links``: the buyer gives an email; each eligible purchase of that
   email for the event gets a single-use link valid ``REFUND_LINK_TTL_HOURS``. The answer
   never says whether the email bought anything. Only the SHA-256 of the token is stored;
   the plain token lives in the queued email until it is sent (A1).
2. ``refund_link_view``: what the link shows. No buyer data.
3. ``confirm_refund_link``: queues the automatic refund (the worker asks Mercado Pago)
   and alerts the owner (A2, A3). Tickets stay valid until Mercado Pago confirms the
   refund (D-06).

Eligibility, in this order of precedence: no used ticket, the event is still suspended or
postponed and not cancelled, access has not ended, and the purchase is ``approved``.

Lock order: the payment first; the event and tickets are only read. The caller commits.
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import exists, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..api.errors import ApiError
from ..config import Settings
from ..models import Event, Payment, Refund, RefundLink, Ticket
from ..schemas import format_money
from .catalog import get_public_event, not_found
from .event_access import REFUND_REQUEST_OCCURRENCES, access_ended, refund_requests_open
from .outbox import enqueue_refund_alert, enqueue_refund_link
from .refund_queue import ORIGIN_BUYER_REQUEST, queue_refund

TOKEN_BYTES = 32  # 43 URL-safe characters
MAX_TOKEN_LENGTH = 128
BUYER_ACTOR = "buyer"
SYSTEM_SOURCE = "system"

AWAITING_CONFIRMATION = "awaiting_confirmation"
REQUESTED = "requested"
REFUNDED = "refunded"
NOT_ELIGIBLE = "not_eligible"


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def refusal_reason(db: Session, payment: Payment, event: Event, now: datetime) -> str | None:
    """Why the purchase cannot be refunded on request, or ``None`` when it can."""
    used = db.scalar(select(exists().where(Ticket.payment_id == payment.id, Ticket.status == "used")))
    if used:
        return "TICKETS_USED"
    if event.occurrence_status not in REFUND_REQUEST_OCCURRENCES or event.sales_status == "cancelled":
        return "EVENT_NOT_ELIGIBLE"
    if access_ended(event, now):
        return "ACCESS_ENDED"
    if payment.status != "approved":
        return "PAYMENT_NOT_REFUNDABLE"
    return None


def _refund_of(db: Session, payment_id) -> Refund | None:
    return db.scalars(
        select(Refund).where(Refund.payment_id == payment_id).execution_options(populate_existing=True)
    ).first()


def _refund_status(refund: Refund) -> str:
    return REFUNDED if refund.status == "completed" else REQUESTED


def request_refund_links(
    db: Session, settings: Settings, slug: str, email: str, *, now: datetime | None = None
) -> int:
    """Queue one link per eligible purchase of ``email``; returns how many (never shown)."""
    now = now or datetime.now(UTC)
    event = get_public_event(db, slug)
    if not refund_requests_open(event, now):
        raise ApiError("REFUNDS_NOT_OPEN", 409, "Refund requests are not open for this event")
    payments = db.scalars(
        select(Payment)
        .where(Payment.event_id == event.id, Payment.buyer_email == email, Payment.status == "approved")
        .order_by(Payment.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).all()
    sent = 0
    for payment in payments:
        if refusal_reason(db, payment, event, now) is not None or _refund_of(db, payment.id) is not None:
            continue
        token = secrets.token_urlsafe(TOKEN_BYTES)
        values = {
            "token_hash": hash_token(token),
            "expires_at": now + timedelta(hours=settings.REFUND_LINK_TTL_HOURS),
            "used_at": None,
        }
        db.execute(
            insert(RefundLink)
            .values(payment_id=payment.id, **values)
            .on_conflict_do_update(index_elements=["payment_id"], set_={**values, "updated_at": now})
        )
        enqueue_refund_link(db, settings, payment, event, token, settings.REFUND_LINK_TTL_HOURS)
        sent += 1
    return sent


def _find_link(db: Session, token: str) -> RefundLink:
    if not token or len(token) > MAX_TOKEN_LENGTH:
        raise not_found()
    link = db.scalars(
        select(RefundLink)
        .where(RefundLink.token_hash == hash_token(token))
        .execution_options(populate_existing=True)
    ).first()
    if link is None:
        raise not_found()
    return link


def _expired() -> ApiError:
    return ApiError("REFUND_LINK_EXPIRED", 410, "The refund link expired")


def _not_eligible(reason: str) -> ApiError:
    return ApiError(
        "REFUND_NOT_ELIGIBLE", 409, "The purchase cannot be refunded on request", details={"reason": reason}
    )


def _iso(value: Any) -> str | None:
    return value.isoformat() if value is not None else None


def refund_link_view(db: Session, token: str, *, now: datetime | None = None) -> dict[str, Any]:
    """What the link shows (A7). A link whose refund was asked for keeps showing its state."""
    now = now or datetime.now(UTC)
    link = _find_link(db, token)
    payment = db.get_one(Payment, link.payment_id)
    event = db.get_one(Event, payment.event_id)
    refund = _refund_of(db, payment.id)
    reason = None
    if refund is not None:
        status = _refund_status(refund)
    elif link.expires_at <= now:
        raise _expired()
    else:
        reason = refusal_reason(db, payment, event, now)
        status = NOT_ELIGIBLE if reason else AWAITING_CONFIRMATION
    body: dict[str, Any] = {
        "event": {
            "slug": event.slug,
            "name": event.name,
            "event_date": _iso(event.event_date),
            "start_time": _iso(event.start_time),
            "timezone": event.timezone,
        },
        "quantity": payment.quantity,
        "amount": format_money(payment.amount),
        "currency": payment.currency,
        "status": status,
    }
    if reason:
        body["reason"] = reason
    return body


def confirm_refund_link(
    db: Session, settings: Settings, token: str, *, now: datetime | None = None
) -> tuple[int, str]:
    """``(202, "requested")`` the first time; ``(200, current status)`` once a refund exists."""
    now = now or datetime.now(UTC)
    link = _find_link(db, token)
    payment = db.scalars(
        select(Payment)
        .where(Payment.id == link.payment_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).one()
    link = _find_link(db, token)  # a new request may have replaced it while we waited
    refund = _refund_of(db, payment.id)
    if refund is not None:
        return 200, _refund_status(refund)
    if link.expires_at <= now:
        raise _expired()
    event = db.scalars(
        select(Event).where(Event.id == payment.event_id).execution_options(populate_existing=True)
    ).one()
    reason = refusal_reason(db, payment, event, now)
    if reason:
        raise _not_eligible(reason)
    queue_refund(db, payment, origin=ORIGIN_BUYER_REQUEST, source=SYSTEM_SOURCE, actor_label=BUYER_ACTOR)
    link.used_at = now
    enqueue_refund_alert(db, settings, payment, "BUYER_REFUND_REQUESTED")
    return 202, REQUESTED
