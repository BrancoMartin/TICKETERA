"""Administrative event configuration (T024; contracts.md §7.1-§7.5; data-model.md §3.1).

Every change requires a valid ``reason``, increments ``version`` in the same
transaction and writes ``event_audit_log`` rows (FR-008, FR-009, FR-112, SC-015).
The caller (API layer) commits.

* ``PATCH``: conditional ``UPDATE ... WHERE version = :if_match`` (and, when
  ``capacity`` changes, ``AND :new >= reserved_quantity + sold_quantity``); a zero
  row count is classified by a read (``VERSION_CONFLICT`` vs
  ``CAPACITY_BELOW_COMMITTED``). Constraint violations raised concurrently are
  translated by ``guarded_event_update``.
* ``publish`` never opens sales (FR-003); ``cancel`` never cancels tickets or
  releases capacity (contracts.md §7.4).
* Repeating an already applied state change returns ``changed = False`` without
  incrementing the version or auditing (contracts.md §7.4, §10.5).
"""

from __future__ import annotations

import re
import uuid
from datetime import UTC, date, datetime, time
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError, ResourceClosedError
from sqlalchemy.orm import Session
from sqlalchemy.sql.dml import Update

from ..api.errors import ApiError
from ..config import Settings
from ..models import Event
from ..models.event import SLUG_PATTERN, OccurrenceStatus
from .audit import record_event_change, validate_reason
from .catalog import THEME_COLOR_RE, THEME_KEYS, get_admin_event
from .refund_queue import lock_cancellable_payments, refund_cancelled_event

EDITABLE_FIELDS: tuple[str, ...] = (
    "slug",
    "name",
    "short_description",
    "description",
    "event_date",
    "start_time",
    "timezone",
    "venue_name",
    "venue_address",
    "city",
    "capacity",
    "price",
    "max_tickets_per_purchase",
    "sale_starts_at",
    "sale_ends_at",
    "hero_image_url",
    "theme_config",
    "terms_text",
)
# contracts.md §7.3 / ck_events_published_requires_data, in this order.
PUBLISH_REQUIRED: tuple[str, ...] = (
    "name",
    "slug",
    "venue_name",
    "event_date",
    "start_time",
    "capacity",
    "price",
)
FIXED_CURRENCY = "ARS"
_SLUG_RE = re.compile(SLUG_PATTERN)
_MAX_LENGTHS = {
    "slug": 80,
    "name": 160,
    "short_description": 280,
    "venue_name": 255,
    "venue_address": 255,
    "city": 120,
    "timezone": 64,
    "hero_image_url": 2048,
}
_REQUIRED_NON_BLANK = ("name", "venue_name")

# contracts.md §7.4: action -> (allowed sources, target).
SALES_TRANSITIONS: dict[str, tuple[frozenset[str], str]] = {
    "schedule": (frozenset({"draft"}), "scheduled"),
    "open": (frozenset({"draft", "scheduled", "paused"}), "on_sale"),
    "pause": (frozenset({"on_sale"}), "paused"),
    "resume": (frozenset({"paused"}), "on_sale"),
    "close": (frozenset({"on_sale", "paused"}), "closed"),
    "cancel": (frozenset({"draft", "scheduled", "on_sale", "paused", "closed"}), "cancelled"),
}
UNPUBLISHABLE_STATUSES = frozenset({"draft", "closed", "cancelled"})


# --- Errors ------------------------------------------------------------------------


def _invalid(field: str, reason: str | None = None) -> ApiError:
    details: dict[str, Any] = {"field": field}
    if reason:
        details["reason"] = reason
    return ApiError("INVALID_EVENT_DATA", 422, "Invalid event data", details=details)


def _version_conflict(current: int) -> ApiError:
    return ApiError(
        "VERSION_CONFLICT",
        409,
        "The event was modified by another change",
        details={"current_version": current},
    )


def _sales_conflict(details: dict[str, Any]) -> ApiError:
    return ApiError(
        "SALES_STATUS_CONFLICT",
        409,
        "The action is not allowed for the current sales status",
        details=details,
    )


_CONSTRAINT_ERRORS = {
    "ck_events_capacity_invariant": lambda: ApiError(
        "CAPACITY_BELOW_COMMITTED", 409, "Capacity is below the committed units"
    ),
    "uq_events_slug": lambda: _invalid("slug", "SLUG_TAKEN"),
    "ck_events_published_requires_data": lambda: ApiError(
        "INVALID_EVENT_DATA", 422, "Invalid event data", details={"reason": "REQUIRED_WHEN_PUBLISHED"}
    ),
    "ck_events_on_sale_requires_published": lambda: _sales_conflict({"reason": "NOT_PUBLISHED"}),
    "ck_events_sale_window": lambda: _invalid("sale_ends_at"),
}


def translate_integrity_error(exc: IntegrityError) -> ApiError:
    """Map an ``events`` constraint violation to its contract error."""
    constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
    factory = _CONSTRAINT_ERRORS.get(constraint or "")
    if factory is not None:
        return factory()
    return ApiError("INVALID_EVENT_DATA", 422, "Invalid event data")


def guarded_event_update(db: Session, statement: Update) -> Any:
    """Execute an ``events`` UPDATE in a savepoint; translate constraint violations.

    Returns the first RETURNING row (or ``None``).
    """
    try:
        with db.begin_nested():
            result = db.execute(statement.execution_options(synchronize_session=False))
            try:
                return result.first()
            except ResourceClosedError:  # statement without RETURNING
                return None
    except IntegrityError as exc:
        raise translate_integrity_error(exc) from None


# --- Field validation (422 INVALID_EVENT_DATA) --------------------------------------


def _aware(field: str, value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None or value.utcoffset() is None:
        raise _invalid(field, "TIMEZONE_REQUIRED")
    return value.astimezone(UTC)


def validate_event_fields(fields: dict[str, Any], current: Event | None) -> dict[str, Any]:
    """Validate editable fields; return cleaned values. ``current`` is None on create."""
    cleaned: dict[str, Any] = {}
    for field, value in fields.items():
        if field not in EDITABLE_FIELDS:
            raise _invalid(field)
        if isinstance(value, str) and field in _MAX_LENGTHS and len(value.strip()) > _MAX_LENGTHS[field]:
            raise _invalid(field, "TOO_LONG")
        if field == "slug":
            if not isinstance(value, str) or not _SLUG_RE.match(value) or len(value) > 80:
                raise _invalid("slug")
        elif field in _REQUIRED_NON_BLANK:
            if value is not None:
                value = value.strip()
                if not value:
                    raise _invalid(field, "BLANK")
        elif field == "timezone":
            if value is None:
                raise _invalid(field)
            try:
                ZoneInfo(value)
            except (ZoneInfoNotFoundError, ValueError):
                raise _invalid(field) from None
        elif field == "capacity":
            if value is not None and value <= 0:
                raise _invalid(field)
        elif field == "price":
            if value is not None and value <= Decimal("0"):
                raise _invalid(field)
        elif field == "max_tickets_per_purchase":
            if value is None or not 1 <= value <= 20:
                raise _invalid(field)
        elif field in ("sale_starts_at", "sale_ends_at"):
            value = _aware(field, value)
        elif field == "theme_config" and value is not None:
            if not isinstance(value, dict) or any(
                key not in THEME_KEYS or not isinstance(color, str) or not THEME_COLOR_RE.match(color)
                for key, color in value.items()
            ):
                raise _invalid(field)
        cleaned[field] = value

    starts = cleaned.get("sale_starts_at", current.sale_starts_at if current else None)
    ends = cleaned.get("sale_ends_at", current.sale_ends_at if current else None)
    if starts is not None and ends is not None and not starts < ends:
        raise _invalid("sale_ends_at", "BEFORE_START")
    return cleaned


def _check_currency(fields: dict[str, Any]) -> dict[str, Any]:
    fields = dict(fields)
    if "currency" in fields:
        if fields.pop("currency") != FIXED_CURRENCY:
            raise _invalid("currency", "FIXED_CURRENCY")
    return fields


def _ensure_slug_free(db: Session, slug: str, own_id: uuid.UUID | None) -> None:
    query = select(Event.id).where(Event.slug == slug)
    if own_id is not None:
        query = query.where(Event.id != own_id)
    if db.scalar(query) is not None:
        raise _invalid("slug", "SLUG_TAKEN")


def _apply(db: Session, event: Event, expected_version: int, values: dict[str, Any]) -> None:
    row = guarded_event_update(
        db,
        update(Event)
        .where(Event.id == event.id, Event.version == expected_version)
        .values(**values, version=Event.version + 1, updated_at=func.now())
        .returning(Event.version),
    )
    if row is None:
        db.refresh(event)
        raise _version_conflict(event.version)
    db.refresh(event)


def _check_version(event: Event, if_match: int | None) -> None:
    if if_match is not None and event.version != if_match:
        raise _version_conflict(event.version)


# --- Operations ------------------------------------------------------------------------


def create_event(
    db: Session,
    *,
    fields: dict[str, Any],
    reason: Any,
    actor_label: str,
    default_max_tickets: int,
) -> Event:
    """Create a draft event (``is_published = false``, ``sales_status = 'draft'``)."""
    reason = validate_reason(reason)
    values = validate_event_fields(_check_currency(fields), current=None)
    if "slug" not in values:
        raise _invalid("slug")
    _ensure_slug_free(db, values["slug"], None)
    values.setdefault("max_tickets_per_purchase", default_max_tickets)
    event = Event(id=uuid.uuid4(), **values)
    try:
        with db.begin_nested():
            db.add(event)
            db.flush()
    except IntegrityError as exc:
        raise translate_integrity_error(exc) from None
    db.refresh(event)
    record_event_change(
        db,
        event_id=event.id,
        actor_label=actor_label,
        action="event.create",
        reason=reason,
        before=None,
        after=values,
    )
    return event


def update_event(
    db: Session,
    slug: str,
    *,
    if_match: int,
    fields: dict[str, Any],
    reason: Any,
    actor_label: str,
) -> Event:
    """``PATCH`` (contracts.md §7.2)."""
    reason = validate_reason(reason)
    event = get_admin_event(db, slug)
    changes = validate_event_fields(_check_currency(fields), current=event)
    if not changes:
        raise ApiError("BAD_REQUEST", 400, "No editable field was provided")
    _check_version(event, if_match)
    if event.is_published:
        for field in PUBLISH_REQUIRED:
            if field in changes and changes[field] is None:
                raise _invalid(field, "REQUIRED_WHEN_PUBLISHED")
    if "slug" in changes and changes["slug"] != event.slug:
        _ensure_slug_free(db, changes["slug"], event.id)

    before = {field: getattr(event, field) for field in changes}
    committed = Event.reserved_quantity + Event.sold_quantity
    statement = update(Event).where(Event.id == event.id, Event.version == if_match)
    if "capacity" in changes:
        new_capacity = changes["capacity"]
        statement = statement.where(
            committed == 0 if new_capacity is None else committed <= new_capacity
        )
    row = guarded_event_update(
        db,
        statement.values(**changes, version=Event.version + 1, updated_at=func.now()).returning(
            Event.version
        ),
    )
    if row is None:
        current = db.execute(
            select(Event.version, committed.label("committed")).where(Event.id == event.id)
        ).one()
        if current.version != if_match:
            raise _version_conflict(current.version)
        raise ApiError(
            "CAPACITY_BELOW_COMMITTED",
            409,
            "Capacity is below the committed units",
            details={"capacity": changes.get("capacity"), "committed": current.committed},
        )
    db.refresh(event)

    other = {f: v for f, v in changes.items() if f != "capacity"}
    if other:
        record_event_change(
            db,
            event_id=event.id,
            actor_label=actor_label,
            action="event.update",
            reason=reason,
            before={f: before[f] for f in other},
            after=other,
        )
    if "capacity" in changes:
        record_event_change(
            db,
            event_id=event.id,
            actor_label=actor_label,
            action="event.capacity",
            reason=reason,
            before={"capacity": before["capacity"]},
            after={"capacity": changes["capacity"]},
        )
    return event


def missing_publish_data(event: Event) -> list[str]:
    missing = []
    for field in PUBLISH_REQUIRED:
        value = getattr(event, field)
        if value is None or (isinstance(value, str) and not value.strip()):
            missing.append(field)
    if "price" not in missing and event.price <= 0:
        missing.append("price")
    return missing


def publish_event(
    db: Session, slug: str, *, if_match: int, reason: Any, actor_label: str
) -> tuple[Event, bool]:
    """``publish`` (contracts.md §7.3). Never opens sales."""
    reason = validate_reason(reason)
    event = get_admin_event(db, slug, for_update=True)
    _check_version(event, if_match)
    if event.is_published:
        return event, False
    missing = missing_publish_data(event)
    if missing:
        raise ApiError(
            "MISSING_EVENT_DATA",
            422,
            "The event is missing required data",
            details={"missing": missing},
        )
    _apply(db, event, if_match, {"is_published": True})
    record_event_change(
        db,
        event_id=event.id,
        actor_label=actor_label,
        action="event.publish",
        reason=reason,
        before={"is_published": False},
        after={"is_published": True},
    )
    return event, True


def unpublish_event(
    db: Session, slug: str, *, if_match: int, reason: Any, actor_label: str
) -> tuple[Event, bool]:
    """``unpublish`` (contracts.md §7.3): only from ``draft``, ``closed`` or ``cancelled``."""
    reason = validate_reason(reason)
    event = get_admin_event(db, slug, for_update=True)
    _check_version(event, if_match)
    if not event.is_published:
        return event, False
    if event.sales_status not in UNPUBLISHABLE_STATUSES:
        raise _sales_conflict({"sales_status": event.sales_status, "action": "unpublish"})
    _apply(db, event, if_match, {"is_published": False})
    record_event_change(
        db,
        event_id=event.id,
        actor_label=actor_label,
        action="event.unpublish",
        reason=reason,
        before={"is_published": True},
        after={"is_published": False},
    )
    return event, True


def change_sales_status(
    db: Session,
    slug: str,
    *,
    action: str,
    reason: Any,
    confirm: bool,
    if_match: int | None,
    actor_label: str,
    settings: Settings,
    now: datetime | None = None,
) -> tuple[Event, bool]:
    """Sales transitions (contracts.md §7.4).

    ``cancel`` keeps tickets and capacity and, in the same transaction, queues the refund
    of every charged purchase (S1, D-29). The purchases are locked before the event row
    (lock order: payment, tickets, event).
    """
    reason = validate_reason(reason)
    if action not in SALES_TRANSITIONS:
        raise ApiError("BAD_REQUEST", 400, "Unknown sales action")
    if action == "cancel" and confirm is not True:
        raise ApiError(
            "BAD_REQUEST", 400, "Cancelling sales requires confirmation", details={"field": "confirm"}
        )
    now = now if now is not None else datetime.now(UTC)
    payments = lock_cancellable_payments(db, get_admin_event(db, slug).id) if action == "cancel" else []
    event = get_admin_event(db, slug, for_update=True)
    _check_version(event, if_match)
    sources, target = SALES_TRANSITIONS[action]
    current = event.sales_status
    if current == target:
        return event, False
    if current not in sources:
        raise _sales_conflict({"sales_status": current, "action": action})
    if target in ("scheduled", "on_sale") and not event.is_published:
        raise _sales_conflict({"sales_status": current, "action": action, "reason": "NOT_PUBLISHED"})
    if action == "schedule" and event.sale_starts_at is None:
        raise ApiError(
            "MISSING_EVENT_DATA",
            422,
            "The event is missing required data",
            details={"missing": ["sale_starts_at"]},
        )
    if action == "open":
        missing = missing_publish_data(event)
        if missing:
            raise ApiError(
                "MISSING_EVENT_DATA",
                422,
                "The event is missing required data",
                details={"missing": missing},
            )
        if event.sale_ends_at is not None and event.sale_ends_at <= now:
            raise _sales_conflict({"sales_status": current, "action": action, "reason": "SALE_ENDED"})
        if event.sale_starts_at is not None and event.sale_starts_at > now:
            raise _sales_conflict(
                {"sales_status": current, "action": action, "reason": "SALE_NOT_STARTED"}
            )
    _apply(db, event, event.version, {"sales_status": target})
    record_event_change(
        db,
        event_id=event.id,
        actor_label=actor_label,
        action="event.sales",
        reason=reason,
        before={"sales_status": current},
        after={"sales_status": target},
    )
    if action == "cancel":
        refund_cancelled_event(
            db, settings, payments, actor_label=actor_label, source="admin", now=now
        )
    return event, True


def _occurrence_changes(
    event: Event, target: str, schedule: dict[str, date | time | None], now: datetime
) -> dict[str, Any]:
    """Columns that change when ``event`` moves to ``target`` (empty when nothing changes).

    ``schedule`` only holds the fields the operator sent. Moving to ``postponed`` without
    a date leaves it to be confirmed (P-05); repeating the current status without sending
    a field changes nothing.
    """
    if target != OccurrenceStatus.POSTPONED:
        for field in schedule:
            raise _invalid(field, "ONLY_WHEN_POSTPONED")
    elif target != event.occurrence_status:
        schedule = {"event_date": None, **schedule}

    new_date = schedule.get("event_date")
    if new_date is not None and new_date < now.astimezone(ZoneInfo(event.timezone)).date():
        raise _invalid("event_date", "PAST_DATE")
    if event.is_published and "start_time" in schedule and schedule["start_time"] is None:
        raise _invalid("start_time", "REQUIRED_WHEN_PUBLISHED")
    if target == OccurrenceStatus.SCHEDULED and event.is_published and event.event_date is None:
        raise ApiError(
            "MISSING_EVENT_DATA",
            422,
            "The event is missing required data",
            details={"missing": ["event_date"]},
        )
    wanted = {"occurrence_status": target, **schedule}
    return {field: value for field, value in wanted.items() if getattr(event, field) != value}


def set_occurrence_status(
    db: Session,
    slug: str,
    *,
    target: str,
    schedule: dict[str, date | time | None],
    reason: Any,
    if_match: int,
    actor_label: str,
    now: datetime | None = None,
) -> tuple[Event, bool]:
    """Mark the event scheduled, suspended or postponed (contracts.md §7.11; D-06, FR-131).

    Never cancels tickets, starts refunds nor releases capacity.
    """
    reason = validate_reason(reason)
    if target not in {status.value for status in OccurrenceStatus}:
        raise _invalid("occurrence_status")
    event = get_admin_event(db, slug, for_update=True)
    _check_version(event, if_match)
    changes = _occurrence_changes(event, target, schedule, now or datetime.now(UTC))
    if not changes:
        return event, False
    before = {field: getattr(event, field) for field in changes}
    _apply(db, event, if_match, changes)
    record_event_change(
        db,
        event_id=event.id,
        actor_label=actor_label,
        action="event.occurrence",
        reason=reason,
        before=before,
        after=changes,
    )
    return event, True


def set_validation_enabled(
    db: Session,
    slug: str,
    *,
    enabled: bool,
    reason: Any,
    if_match: int | None,
    actor_label: str,
) -> tuple[Event, bool]:
    """Toggle ``validation_enabled`` independently of sales (contracts.md §7.5, FR-121)."""
    reason = validate_reason(reason)
    event = get_admin_event(db, slug, for_update=True)
    _check_version(event, if_match)
    if event.validation_enabled == enabled:
        return event, False
    previous = event.validation_enabled
    _apply(db, event, event.version, {"validation_enabled": enabled})
    record_event_change(
        db,
        event_id=event.id,
        actor_label=actor_label,
        action="event.validation",
        reason=reason,
        before={"validation_enabled": previous},
        after={"validation_enabled": enabled},
    )
    return event, True


__all__ = [
    "EDITABLE_FIELDS",
    "PUBLISH_REQUIRED",
    "SALES_TRANSITIONS",
    "change_sales_status",
    "create_event",
    "guarded_event_update",
    "missing_publish_data",
    "publish_event",
    "set_occurrence_status",
    "set_validation_enabled",
    "translate_integrity_error",
    "unpublish_event",
    "update_event",
    "validate_event_fields",
]
