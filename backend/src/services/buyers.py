"""Buyer listing of one event (T100; contracts.md §7.9, FR-127, FR-128, D-21).

Read only. Emails are masked by default; revealing them, or searching by the exact
email, requires a reason and leaves one ``buyer_email_revealed`` audit row per
response, which never repeats personal data. Tokens and provider identifiers are
never part of the result.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..api.errors import ApiError
from ..models import Event, Payment, Ticket
from .audit import record_event_change, validate_reason
from .catalog import format_timestamp

REVEAL_ACTION = "buyer_email_revealed"
TICKET_STATUSES = ("active", "used", "cancelled")


def mask_email(email: str) -> str:
    local, _, domain = email.partition("@")
    return f"{local[:1]}***@{domain}"


@dataclass(frozen=True)
class BuyerFilters:
    payment_status: str | None = None
    query: str | None = None
    reveal_email: bool = False
    reason: str | None = None


def _normalized(column: Any) -> Any:
    """Same expression as the GIN trigram indexes of ``payments``."""
    return func.lower(func.immutable_unaccent(column))


def _search_conditions(query: str, *, reveal_email: bool) -> list[Any]:
    if "@" in query:
        if not reveal_email:
            raise ApiError(
                "MISSING_REASON", 400, "Searching by email requires reveal_email=true and a reason"
            )
        return [Payment.buyer_email == query.lower()]
    # Every word must appear in the name or in the last name ("ana perez").
    return [
        or_(
            _normalized(Payment.buyer_name).contains(_normalized(_escape(word)), escape="\\"),
            _normalized(Payment.buyer_lastname).contains(_normalized(_escape(word)), escape="\\"),
        )
        for word in query.split()
    ]


def _escape(word: str) -> str:
    return word.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def list_buyers(
    db: Session, event: Event, filters: BuyerFilters, *, actor_label: str, limit: int, offset: int
) -> tuple[list[dict[str, Any]], int]:
    """Purchases of ``event``, newest first. The caller commits (the reveal is audited)."""
    reason = validate_reason(filters.reason) if filters.reveal_email else None
    conditions = [Payment.event_id == event.id]
    if filters.payment_status is not None:
        conditions.append(Payment.status == filters.payment_status)
    query = (filters.query or "").strip()
    if query:
        conditions.extend(_search_conditions(query, reveal_email=filters.reveal_email))

    total = db.scalar(select(func.count()).select_from(Payment).where(*conditions)) or 0
    page = (
        select(Payment.id)
        .where(*conditions)
        .order_by(Payment.created_at.desc(), Payment.id)
        .limit(limit)
        .offset(offset)
        .subquery()
    )
    counts = [
        func.count(Ticket.id).filter(Ticket.status == status).label(f"{status}_tickets")
        for status in TICKET_STATUSES
    ]
    rows = db.execute(
        select(
            Payment.id,
            Payment.buyer_name,
            Payment.buyer_lastname,
            Payment.buyer_email,
            Payment.created_at,
            Payment.quantity,
            Payment.status,
            *counts,
        )
        .join(page, page.c.id == Payment.id)
        .outerjoin(Ticket, Ticket.payment_id == Payment.id)
        .group_by(Payment.id)
        .order_by(Payment.created_at.desc(), Payment.id)
    ).all()
    items = [_buyer_view(row, reveal_email=filters.reveal_email) for row in rows]
    if reason is not None:
        record_event_change(
            db,
            event_id=event.id,
            actor_label=actor_label,
            action=REVEAL_ACTION,
            reason=reason,
            after={
                "items": len(items),
                "limit": limit,
                "offset": offset,
                "payment_status": filters.payment_status,
                "searched_by_email": "@" in query,
            },
        )
    return items, total


def _buyer_view(row: Any, *, reveal_email: bool) -> dict[str, Any]:
    view = {
        "payment_id": str(row.id),
        "buyer_name": row.buyer_name,
        "buyer_lastname": row.buyer_lastname,
        "buyer_email_masked": mask_email(row.buyer_email),
        "created_at": format_timestamp(row.created_at),
        "quantity": row.quantity,
        "payment_status": row.status,
        **{f"{status}_tickets": getattr(row, f"{status}_tickets") for status in TICKET_STATUSES},
    }
    if reveal_email:
        view["buyer_email"] = row.buyer_email
    return view
