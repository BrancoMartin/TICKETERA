"""Ticket issuance (T037, T102; data-model.md §3.4, invariants 7-9).

``issue_tickets`` creates ``payment.quantity`` tickets numbered 1..N. It is idempotent
by ``UNIQUE (payment_id, ticket_sequence)`` (``ON CONFLICT DO NOTHING``), so a second
call never duplicates tickets. It does not decide *when* to issue: callers are the
provider processor (§4.3) and the administrative ``issue_tickets`` action (§4.8).
"""

from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..models import Payment, Ticket


def companion_for(payment: Payment, sequence: int) -> str | None:
    names = payment.companion_names or []
    if 1 <= sequence <= len(names):
        return names[sequence - 1]
    return None


def issue_tickets(db: Session, payment: Payment) -> int:
    """Insert the missing tickets of ``payment``; return how many were created now."""
    rows = [
        {
            "id": uuid.uuid4(),
            "payment_id": payment.id,
            "event_id": payment.event_id,
            "ticket_sequence": sequence,
            "access_token": uuid.uuid4(),
            "qr_token": uuid.uuid4(),
            "buyer_name": payment.buyer_name,
            "buyer_lastname": payment.buyer_lastname,
            "buyer_email": payment.buyer_email,
            "companion_name": companion_for(payment, sequence),
        }
        for sequence in range(1, payment.quantity + 1)
    ]
    result = db.execute(
        insert(Ticket)
        .values(rows)
        .on_conflict_do_nothing(index_elements=["payment_id", "ticket_sequence"])
        .returning(Ticket.id)
    )
    return len(result.fetchall())


def ticket_count(db: Session, payment_id: uuid.UUID) -> int:
    return int(
        db.scalar(select(func.count()).select_from(Ticket).where(Ticket.payment_id == payment_id))
        or 0
    )


def payment_tickets(db: Session, payment_id: uuid.UUID) -> list[Ticket]:
    return list(
        db.scalars(
            select(Ticket).where(Ticket.payment_id == payment_id).order_by(Ticket.ticket_sequence)
        ).all()
    )
