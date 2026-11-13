"""Insert-only audit trail (T025, data-model.md Â§3.7, Â§3.8; FR-008, FR-104, SC-015).

This module only *inserts* rows into ``event_audit_log`` and ``payment_events``; it
offers no update or delete operation. The ORM listeners registered at import time
refuse any attempt to flush an update or delete of those rows (bulk SQL statements
are outside the ORM and must never be written against these tables).

Values stored in ``before``/``after`` are converted to JSON-safe primitives
(``Decimal`` -> ``"10.50"``, dates/times -> ISO strings, UUID -> string). Callers
must never pass secrets, passwords, hashes or cookie values.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

from sqlalchemy import event as sa_event
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..api.errors import ApiError
from ..models import EventAuditLog, PaymentEvent, PaymentEventSource
from ..models.event_audit_log import AUTHENTICATION_ACTIONS
from ..schemas import format_money

AUTHENTICATION_REASON = "authentication"
MAX_REASON_LENGTH = 255
MAX_ACTOR_LENGTH = 80


class AuditImmutableError(RuntimeError):
    """Raised when code tries to update or delete an audit row."""


def validate_reason(reason: Any) -> str:
    """Contract rule for ``reason`` (contracts.md Â§1.3): required, 1..255 chars after trim."""
    if reason is None:
        raise ApiError("MISSING_REASON", 400, "A reason is required for this operation")
    if not isinstance(reason, str):
        raise ApiError("INVALID_REASON", 400, "The reason must be a non-empty text")
    cleaned = reason.strip()
    if not cleaned or len(cleaned) > MAX_REASON_LENGTH:
        raise ApiError(
            "INVALID_REASON",
            400,
            "The reason must be between 1 and 255 characters",
            details={"max_length": MAX_REASON_LENGTH},
        )
    return cleaned


def to_json_value(value: Any) -> Any:
    """Convert domain values to JSON-safe primitives for audit snapshots."""
    if value is None or isinstance(value, (bool, int, str)):
        return value
    if isinstance(value, Decimal):
        return format_money(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, (date, time)):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, dict):
        return {str(k): to_json_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_json_value(v) for v in value]
    if isinstance(value, float):
        raise TypeError("floating point values are not allowed in audit snapshots")
    return str(value)


def _snapshot(values: dict[str, Any] | None) -> dict[str, Any] | None:
    if values is None:
        return None
    return {key: to_json_value(value) for key, value in values.items()}


def _actor(actor_label: str) -> str:
    if not actor_label or not actor_label.strip():
        raise ValueError("actor_label is required")
    return actor_label.strip()[:MAX_ACTOR_LENGTH]


def record_event_change(
    db: Session,
    *,
    event_id: uuid.UUID,
    actor_label: str,
    action: str,
    reason: Any,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
) -> EventAuditLog:
    """Insert one ``event_audit_log`` row for an event change (same transaction)."""
    if action in AUTHENTICATION_ACTIONS:
        raise ValueError("authentication actions must use record_auth_event")
    entry = EventAuditLog(
        id=uuid.uuid4(),
        event_id=event_id,
        actor_label=_actor(actor_label),
        action=action,
        before=_snapshot(before),
        after=_snapshot(after),
        reason=validate_reason(reason),
        created_at=func.clock_timestamp(),
    )
    db.add(entry)
    db.flush()
    return entry


def record_auth_event(db: Session, *, actor_label: str, action: str) -> EventAuditLog:
    """Insert ``admin.login``/``admin.logout`` without event and with reason ``authentication``."""
    if action not in AUTHENTICATION_ACTIONS:
        raise ValueError(f"not an authentication action: {action}")
    entry = EventAuditLog(
        id=uuid.uuid4(),
        event_id=None,
        actor_label=_actor(actor_label),
        action=action,
        before=None,
        after=None,
        reason=AUTHENTICATION_REASON,
        created_at=func.clock_timestamp(),
    )
    db.add(entry)
    db.flush()
    return entry


def record_payment_event(
    db: Session,
    *,
    payment_id: uuid.UUID,
    from_status: str | None,
    to_status: str,
    source: str,
    reason: str | None = None,
    actor_label: str | None = None,
    provider_status: str | None = None,
    merchant_payment_id: str | None = None,
) -> PaymentEvent:
    """Insert one ``payment_events`` history row (same transaction as the change)."""
    if source not in {item.value for item in PaymentEventSource}:
        raise ValueError(f"unknown payment event source: {source}")
    entry = PaymentEvent(
        id=uuid.uuid4(),
        payment_id=payment_id,
        from_status=from_status,
        to_status=to_status,
        provider_status=provider_status,
        merchant_payment_id=merchant_payment_id,
        source=source,
        actor_label=_actor(actor_label) if actor_label is not None else None,
        reason=reason[:MAX_REASON_LENGTH] if reason is not None else None,
        created_at=func.clock_timestamp(),
    )
    db.add(entry)
    db.flush()
    return entry


def list_event_audit(
    db: Session,
    event_id: uuid.UUID,
    *,
    limit: int,
    offset: int,
    action: str | None = None,
    created_from: datetime | None = None,
    created_to: datetime | None = None,
) -> tuple[list[EventAuditLog], int]:
    """Read the audit trail of one event, newest first (contracts.md §7.7)."""
    conditions = [EventAuditLog.event_id == event_id]
    if action:
        conditions.append(EventAuditLog.action == action)
    if created_from is not None:
        conditions.append(EventAuditLog.created_at >= created_from)
    if created_to is not None:
        conditions.append(EventAuditLog.created_at <= created_to)
    total = db.scalar(select(func.count()).select_from(EventAuditLog).where(*conditions)) or 0
    items = db.scalars(
        select(EventAuditLog)
        .where(*conditions)
        .order_by(EventAuditLog.created_at.desc(), EventAuditLog.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return list(items), total


def _refuse_mutation(mapper, connection, target) -> None:  # noqa: ARG001
    raise AuditImmutableError(f"{type(target).__name__} rows are insert-only")


for _model in (EventAuditLog, PaymentEvent):
    sa_event.listen(_model, "before_update", _refuse_mutation)
    sa_event.listen(_model, "before_delete", _refuse_mutation)
