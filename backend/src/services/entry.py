"""Ticket validation at the door (T060, T061; contracts.md §6, FR-060, FR-121).

One conditional ``UPDATE ... WHERE status = 'active' RETURNING`` consumes the ticket,
so two simultaneous scans never let two people in. Only when no row changes, a later
read explains why. The event must have ``validation_enabled``; its sale status and its
publication do not matter. Results carry no personal data.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from ..api.errors import ApiError
from ..models import Event, Ticket
from .catalog import not_found

logger = logging.getLogger(__name__)

TICKET_REF_LENGTH = 10
MESSAGES = {
    "OK": "Entrada validada - acceso permitido",
    "ALREADY_USED": "La entrada ya fue utilizada",
    "CANCELLED": "La entrada está cancelada",
    "WRONG_EVENT": "La entrada pertenece a otro evento",
    "NOT_FOUND": "La entrada no existe",
}
_REFUSED = {"used": "ALREADY_USED", "cancelled": "CANCELLED"}


@dataclass(frozen=True)
class EntryResult:
    reason: str
    event_slug: str
    event_name: str
    ticket_id: uuid.UUID | None = None
    ticket_status: str | None = None

    @property
    def valid(self) -> bool:
        return self.reason == "OK"


def _scannable_event(db: Session, slug: str):
    event = db.execute(
        select(Event.id, Event.slug, Event.name, Event.validation_enabled).where(Event.slug == slug)
    ).first()
    if event is None:
        raise not_found()
    if not event.validation_enabled:
        raise ApiError(
            "VALIDATION_NOT_ENABLED", 409, "The ticket validation is not enabled for this event"
        )
    return event


def validate_entry(db: Session, event_slug: str, qr_token: str) -> EntryResult:
    """Consume the ticket when it is valid for the event. Caller commits."""
    event = _scannable_event(db, event_slug)

    def result(reason: str, ticket_id: uuid.UUID | None = None, status: str | None = None) -> EntryResult:
        return EntryResult(reason, event.slug, event.name, ticket_id, status)

    try:
        token = uuid.UUID(qr_token)
    except ValueError:
        return result("NOT_FOUND")
    used = db.execute(
        update(Ticket)
        .where(Ticket.qr_token == token, Ticket.event_id == event.id, Ticket.status == "active")
        .values(status="used", used_at=func.now(), updated_at=func.now())
        .returning(Ticket.id)
        .execution_options(synchronize_session=False)
    ).first()
    if used is not None:
        return result("OK", used.id, "used")

    ticket = db.execute(
        select(Ticket.id, Ticket.event_id, Ticket.status).where(Ticket.qr_token == token)
    ).first()
    if ticket is None:
        return result("NOT_FOUND")
    if ticket.event_id != event.id:
        logger.warning("scan_event_mismatch: event_id=%s ticket_ref=%s", event.id, ticket_ref(ticket.id))
        return result("WRONG_EVENT")
    return result(_REFUSED.get(ticket.status, "CANCELLED"), ticket.id, ticket.status)


def ticket_ref(ticket_id: uuid.UUID) -> str:
    """Short opaque support reference (contracts.md §6.1); never a credential."""
    return ticket_id.hex[:TICKET_REF_LENGTH]
