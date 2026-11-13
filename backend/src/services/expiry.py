"""Reservation expiry (T022, data-model.md §4.4; FR-020, FR-022).

* ``expire_payment`` applies the expiry of one payment inside the caller's
  transaction (reused by the purchase start, T033, and provider processing, T039).
* ``expire_due_reservations`` is the idempotent cleanup command: each due payment is
  expired in its own transaction with ``FOR UPDATE SKIP LOCKED``, so parallel runs
  release a reservation only once. Expiry never issues tickets.
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Payment
from ..models.payment import HELD_STATUSES
from .capacity import CapacityCounterIncident, release_reservation

logger = logging.getLogger(__name__)

EXPIRY_REASON = "RESERVATION_EXPIRED"
DEFAULT_BATCH_LIMIT = 500


@dataclass(frozen=True)
class ExpiryResult:
    expired: int
    incidents: int


def expire_payment(db: Session, payment_id: uuid.UUID, *, now: datetime | None = None) -> bool:
    """Expire one due ``held`` payment and release its reservation; ``False`` if not due."""
    return release_reservation(
        db,
        payment_id,
        to_status="expired",
        source="expiration",
        reason=EXPIRY_REASON,
        now=now,
        require_due=True,
    )


def due_payment_ids(db: Session, *, now: datetime, limit: int) -> list[uuid.UUID]:
    return list(
        db.scalars(
            select(Payment.id)
            .where(
                Payment.reservation_status == "held",
                Payment.status.in_(HELD_STATUSES),
                Payment.expires_at < now,
            )
            .order_by(Payment.expires_at)
            .limit(limit)
        ).all()
    )


def expire_due_reservations(
    session_factory: Callable[[], Session] | None = None,
    *,
    now: datetime | None = None,
    limit: int = DEFAULT_BATCH_LIMIT,
) -> ExpiryResult:
    """Expire every due reservation (one transaction per payment)."""
    if session_factory is None:
        from ..database import get_sessionmaker

        session_factory = get_sessionmaker()
    now = now if now is not None else datetime.now(UTC)
    with session_factory() as db:
        candidates = due_payment_ids(db, now=now, limit=limit)
    expired = incidents = 0
    for payment_id in candidates:
        with session_factory() as db:
            try:
                if expire_payment(db, payment_id, now=now):
                    expired += 1
                db.commit()
            except CapacityCounterIncident:
                db.rollback()
                incidents += 1
    if expired or incidents:
        logger.info("Reservation expiry: expired=%d incidents=%d", expired, incidents)
    return ExpiryResult(expired=expired, incidents=incidents)
