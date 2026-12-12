"""Capacity service: atomic reservation and conditional release (T021).

* ``reserve_capacity`` implements data-model.md §4.2: a single conditional
  ``UPDATE ... WHERE ... RETURNING``; there is no read-then-write. When no row is
  updated, one later read classifies the failure (``NOT_FOUND`` for unpublished,
  ``EVENT_NOT_ON_SALE``, ``SOLD_OUT`` or ``CAPACITY_EXCEEDED``). The caller inserts
  the ``payments`` row (``reservation_status = 'held'``) in the same transaction.
  A suspended event, a postponed event without a date and an event that already took
  place never sell, whatever ``sales_status`` says (owner decisions of 2026-12-11).
* ``release_reservation`` moves a reservation ``held -> released`` exactly once
  (invariant 5); it is conditioned on ``reservation_status = 'held'`` and never
  touches a ``converted`` reservation. The counter decrement is guarded
  (``reserved_quantity >= quantity``); a drift rolls back the savepoint and raises
  ``CapacityCounterIncident`` so a payment is never released with broken counters.
* Conversion of a reservation into a sale belongs to the provider processing (T039).
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from ..api.errors import ApiError
from ..models import Event, Payment, Ticket
from ..models.payment import HELD_STATUSES
from .audit import record_payment_event
from .catalog import available_quantity, not_found
from .event_access import access_ended, sellable_date_condition

logger = logging.getLogger(__name__)

RELEASE_TARGET_STATUSES = {"expired": "expired_at", "rejected": "rejected_at"}
_NOT_ON_SALE_REASON = {
    "paused": "PAUSED",
    "closed": "CLOSED",
    "cancelled": "CANCELLED",
    "draft": "SALE_NOT_STARTED",
    "scheduled": "SALE_NOT_STARTED",
}


class CapacityCounterIncident(RuntimeError):
    """Critical incident: event counters do not cover a held reservation."""


def _utcnow(now: datetime | None) -> datetime:
    return now if now is not None else datetime.now(UTC)


def _not_on_sale(reason: str) -> ApiError:
    return ApiError(
        "EVENT_NOT_ON_SALE", 409, "The event is not on sale", details={"reason": reason}
    )


def reserve_capacity(
    db: Session, event_id: uuid.UUID, quantity: int, *, now: datetime | None = None
) -> None:
    """Atomically reserve ``quantity`` units (data-model.md §4.2). Raises ``ApiError``."""
    if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity < 1:
        raise ApiError("INVALID_QUANTITY", 400, "The quantity is outside the allowed range")
    now = _utcnow(now)
    reserved = db.execute(
        update(Event)
        .where(
            Event.id == event_id,
            Event.is_published.is_(True),
            Event.sales_status == "on_sale",
            Event.occurrence_status != "suspended",
            sellable_date_condition(now),
            Event.capacity.is_not(None),
            or_(Event.sale_starts_at.is_(None), Event.sale_starts_at <= now),
            or_(Event.sale_ends_at.is_(None), Event.sale_ends_at > now),
            Event.reserved_quantity + Event.sold_quantity + quantity <= Event.capacity,
        )
        .values(reserved_quantity=Event.reserved_quantity + quantity, updated_at=func.now())
        .returning(Event.id)
        .execution_options(synchronize_session=False)
    ).first()
    if reserved is not None:
        return
    _raise_reservation_failure(db, event_id, now)


def _raise_reservation_failure(db: Session, event_id: uuid.UUID, now: datetime) -> None:
    # One statement reads the sale state and the committed units (READ COMMITTED).
    row = db.execute(
        select(
            Event.is_published,
            Event.sales_status,
            Event.occurrence_status,
            Event.event_date,
            Event.timezone,
            Event.capacity,
            Event.sale_starts_at,
            Event.sale_ends_at,
            (Event.reserved_quantity + Event.sold_quantity).label("committed"),
        ).where(Event.id == event_id)
    ).first()
    if row is None or not row.is_published:
        raise not_found()
    if row.occurrence_status == "suspended":
        raise _not_on_sale("SUSPENDED")
    if row.sales_status != "on_sale":
        raise _not_on_sale(_NOT_ON_SALE_REASON.get(row.sales_status, "CLOSED"))
    if row.sale_starts_at is not None and row.sale_starts_at > now:
        raise _not_on_sale("SALE_NOT_STARTED")
    if row.sale_ends_at is not None and row.sale_ends_at <= now:
        raise _not_on_sale("SALE_ENDED")
    if row.event_date is None:
        raise _not_on_sale("POSTPONED")
    if access_ended(row, now):
        raise _not_on_sale("SALE_ENDED")
    if row.capacity is None:  # unreachable: published events always have capacity
        raise _not_on_sale("CLOSED")
    available = row.capacity - row.committed
    if available <= 0:
        raise ApiError("SOLD_OUT", 409, "The event is sold out")
    raise ApiError(
        "CAPACITY_EXCEEDED",
        409,
        "Not enough tickets available",
        details={"available": available},
    )


def release_reservation(
    db: Session,
    payment_id: uuid.UUID,
    *,
    to_status: str,
    source: str,
    reason: str,
    now: datetime | None = None,
    require_due: bool = False,
    actor_label: str | None = None,
) -> bool:
    """Release a ``held`` reservation once. Returns ``False`` when there is nothing to do.

    Runs inside a savepoint of the caller's transaction; the caller commits.
    """
    if to_status not in RELEASE_TARGET_STATUSES:
        raise ValueError(f"cannot release a reservation into status {to_status!r}")
    now = _utcnow(now)
    with db.begin_nested():
        locked = db.execute(
            select(Payment.status, Payment.event_id, Payment.quantity)
            .where(Payment.id == payment_id)
            .with_for_update(skip_locked=True)
        ).first()
        if locked is None:
            return False
        conditions: list[Any] = [
            Payment.id == payment_id,
            Payment.reservation_status == "held",
            Payment.status.in_(HELD_STATUSES),
        ]
        if require_due:
            conditions.append(Payment.expires_at < now)
        released = db.execute(
            update(Payment)
            .where(*conditions)
            .values(
                {
                    "status": to_status,
                    "reservation_status": "released",
                    RELEASE_TARGET_STATUSES[to_status]: now,
                    "version": Payment.version + 1,
                    "updated_at": func.now(),
                }
            )
            .returning(Payment.id)
            .execution_options(synchronize_session=False)
        ).first()
        if released is None:
            return False
        counter = db.execute(
            update(Event)
            .where(Event.id == locked.event_id, Event.reserved_quantity >= locked.quantity)
            .values(
                reserved_quantity=Event.reserved_quantity - locked.quantity,
                updated_at=func.now(),
            )
            .returning(Event.id)
            .execution_options(synchronize_session=False)
        ).first()
        if counter is None:
            logger.critical(
                "Capacity counter incident: event_id=%s payment_id=%s", locked.event_id, payment_id
            )
            raise CapacityCounterIncident(
                f"reserved_quantity does not cover payment {payment_id}"
            )
        record_payment_event(
            db,
            payment_id=payment_id,
            from_status=locked.status,
            to_status=to_status,
            source=source,
            reason=reason,
            actor_label=actor_label,
        )
    return True


def count_capacity_mismatches(session_factory: Callable[[], AbstractContextManager[Session]]) -> int:
    """Check the counters of every event; each mismatch is logged as an error (T057)."""
    with session_factory() as db:
        event_ids = db.scalars(select(Event.id).where(Event.capacity.is_not(None))).all()
        db.rollback()
    mismatches = 0
    for event_id in event_ids:
        with session_factory() as db:
            # The lock stops purchases for an instant, so the counters and the rows that
            # explain them belong to the same moment.
            event = db.scalars(
                select(Event)
                .where(Event.id == event_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            ).one()
            mismatches += not capacity_report(db, event)["consistent"]
            db.rollback()
    return mismatches


def capacity_report(db: Session, event: Event) -> dict[str, Any]:
    """Counters and reconciliation of data-model.md §7 (contracts.md §7.8)."""
    held_units = db.scalar(
        select(func.coalesce(func.sum(Payment.quantity), 0)).where(
            Payment.event_id == event.id, Payment.reservation_status == "held"
        )
    )
    sold_units = db.scalar(
        select(func.count())
        .select_from(Ticket)
        .where(
            Ticket.event_id == event.id,
            or_(
                Ticket.status.in_(("active", "used")),
                (Ticket.status == "cancelled") & Ticket.capacity_released.is_(False),
            ),
        )
    )
    used_tickets = db.scalar(
        select(func.count())
        .select_from(Ticket)
        .where(Ticket.event_id == event.id, Ticket.status == "used")
    )
    open_reviews = db.scalar(
        select(func.count())
        .select_from(Payment)
        .where(Payment.event_id == event.id, Payment.review_required.is_(True))
    )
    consistent = event.reserved_quantity == held_units and event.sold_quantity == sold_units
    if not consistent:
        logger.error("Capacity reconciliation mismatch: event_id=%s", event.id)
    return {
        "capacity": event.capacity,
        "reserved_quantity": event.reserved_quantity,
        "sold_quantity": event.sold_quantity,
        "available": available_quantity(event),
        "held_units": int(held_units or 0),
        "sold_units": int(sold_units or 0),
        "open_reviews": int(open_reviews or 0),
        "used_quantity": int(used_tickets or 0),
        "consistent": consistent,
    }
