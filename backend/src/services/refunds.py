"""Refund engine: the worker asks Mercado Pago for every queued refund (S1, S2; A5, A8; D-29).

``process_refunds`` claims one due refund at a time with a lease (``FOR UPDATE SKIP
LOCKED``), calls the provider without holding any lock and records the outcome in its own
transaction. Several workers can run at once.

* The refund id is the ``X-Idempotency-Key``: a retry after a crash, a timeout or an
  expired lease never refunds twice.
* Full refund: no amount. A partially refunded purchase is refunded by what is left.
* ``pending -> submitted`` once Mercado Pago accepts the request, ``-> completed`` only when
  Mercado Pago reports the payment ``refunded``. That state goes through the shared provider
  processor, which cancels the tickets and releases the capacity exactly once.
* Errors that never succeed on retry fail at once; any other error is retried with backoff
  up to ``MAX_ATTEMPTS``. A failed refund opens the review ``REFUND_FAILED`` and alerts the
  owner, who returns the money by hand (180-day limit, seller balance; L3).
* A purchase in a dispute is never sent: Mercado Pago holds that money.
* ``queue_missing_cancellation_refunds`` is the safety net: a purchase of a cancelled event
  that holds money and has no refund (a mediation resolved for the seller after the
  cancellation, a race with the cancellation) gets one.
"""

from __future__ import annotations

import logging
import uuid
from collections import Counter
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import exists, func, select, text, update
from sqlalchemy.orm import Session

from ..config import Settings
from ..models import Event, Payment, Refund
from .mercadopago import (
    PaymentProvider,
    ProviderError,
    ProviderHTTPError,
    ProviderNotFound,
)
from .outbox import backoff_seconds
from .provider_processing import process_provider_payment
from .refund_queue import (
    ORIGIN_EVENT_CANCELLED,
    REFUNDABLE_STATUSES,
    open_review,
    queue_refund,
    remaining_amount,
)

logger = logging.getLogger(__name__)

SessionFactory = Callable[[], AbstractContextManager[Session]]

SYSTEM_SOURCE = "system"
REFUND_FAILED = "REFUND_FAILED"
MAX_ATTEMPTS = 10  # with the outbox backoff (1 min doubling up to 1 h): about 6 hours
LEASE_SECONDS = 120
BATCH_LIMIT = 20
POLL_MIN_SECONDS = 60
POLL_MAX_SECONDS = 3600
# Without confirmation after this long, the owner checks the refund by hand.
CONFIRMATION_DEADLINE = timedelta(days=7)
# Mercado Pago answers that never succeed on retry (L3): invalid or too old payment,
# refund not allowed for the payment method.
PERMANENT_CODES = frozenset({"2063", "2024", "15016", "3024", "4293"})
# "The payment was already refunded": wait for the provider state instead of failing.
ALREADY_REFUNDED_CODE = "4296"
REJECTED_REFUND_STATUSES = frozenset({"rejected", "cancelled"})

_CLAIM_SQL = text(
    """
    UPDATE refunds
    SET locked_until = now() + make_interval(secs => :lease_seconds), updated_at = now()
    WHERE id = (
      SELECT id FROM refunds
      WHERE status IN ('pending', 'submitted')
        AND (next_attempt_at IS NULL OR next_attempt_at <= now())
        AND (locked_until IS NULL OR locked_until < now())
      ORDER BY created_at, id
      FOR UPDATE SKIP LOCKED
      LIMIT 1
    )
    RETURNING id
    """
)


@dataclass(frozen=True)
class _Claimed:
    id: uuid.UUID
    payment_id: uuid.UUID
    status: str
    attempts: int
    submitted_at: datetime | None
    payment_status: str
    merchant_payment_id: str | None
    refunded_before: bool
    remaining: Decimal


@dataclass(frozen=True)
class RefundRunResult:
    completed: int = 0
    submitted: int = 0
    retried: int = 0
    failed: int = 0


def process_refunds(
    session_factory: SessionFactory,
    settings: Settings,
    provider: PaymentProvider,
    *,
    limit: int = BATCH_LIMIT,
) -> RefundRunResult:
    """Process up to ``limit`` due refunds; each step is its own transaction."""
    counts: Counter[str] = Counter()
    for _ in range(limit):
        claimed = _claim(session_factory)
        if claimed is None:
            break
        counts[_process(session_factory, settings, provider, claimed)] += 1
    if counts:
        logger.info(
            "Refunds: completed=%d submitted=%d retried=%d failed=%d",
            counts["completed"],
            counts["submitted"],
            counts["retried"],
            counts["failed"],
        )
    return RefundRunResult(**{key: counts[key] for key in ("completed", "submitted", "retried", "failed")})


def _claim(session_factory: SessionFactory) -> _Claimed | None:
    with session_factory() as db:
        row = db.execute(_CLAIM_SQL, {"lease_seconds": LEASE_SECONDS}).first()
        if row is None:
            db.commit()
            return None
        refund = db.scalars(
            select(Refund).where(Refund.id == row.id).execution_options(populate_existing=True)
        ).one()
        payment = db.scalars(
            select(Payment).where(Payment.id == refund.payment_id).execution_options(populate_existing=True)
        ).one()
        claimed = _Claimed(
            id=refund.id,
            payment_id=payment.id,
            status=refund.status,
            attempts=refund.attempts,
            submitted_at=refund.submitted_at,
            payment_status=payment.status,
            merchant_payment_id=payment.merchant_payment_id,
            refunded_before=Decimal(payment.refunded_amount or 0) > 0,
            remaining=remaining_amount(payment),
        )
        db.commit()
        return claimed


def _process(
    session_factory: SessionFactory, settings: Settings, provider: PaymentProvider, claimed: _Claimed
) -> str:
    if claimed.status == "submitted":
        return _poll(session_factory, settings, provider, claimed)
    if claimed.payment_status == "refunded":
        _complete(session_factory, claimed)  # refunded by other means meanwhile
        return "completed"
    if (
        claimed.payment_status not in REFUNDABLE_STATUSES
        or claimed.merchant_payment_id is None
        or claimed.remaining <= 0
    ):
        _fail(session_factory, settings, claimed, "PAYMENT_NOT_REFUNDABLE", claimed.attempts)
        return "failed"

    attempts = claimed.attempts + 1
    amount = claimed.remaining if claimed.refunded_before else None
    try:
        answer = provider.create_refund(claimed.merchant_payment_id, amount, str(claimed.id))
    except ProviderNotFound:
        _fail(session_factory, settings, claimed, "PAYMENT_NOT_FOUND", attempts)
        return "failed"
    except ProviderHTTPError as exc:
        if ALREADY_REFUNDED_CODE in exc.codes:
            _mark_submitted(session_factory, claimed, attempts, None, ALREADY_REFUNDED_CODE)
            return _poll(session_factory, settings, provider, claimed, submitted_now=True)
        permanent = next((code for code in exc.codes if code in PERMANENT_CODES), None)
        if permanent:
            _fail(session_factory, settings, claimed, permanent, attempts)
            return "failed"
        code = exc.codes[0] if exc.codes else f"HTTP_{exc.status_code}"
        return _retry(session_factory, settings, claimed, attempts, code)
    except ProviderError:
        return _retry(session_factory, settings, claimed, attempts, "PROVIDER_UNREACHABLE")
    except Exception as exc:  # noqa: BLE001 - the same idempotency key makes the retry safe
        logger.error("Unexpected refund error: refund_id=%s error=%s", claimed.id, type(exc).__name__)
        return _retry(session_factory, settings, claimed, attempts, type(exc).__name__[:60])
    if answer.status in REJECTED_REFUND_STATUSES:
        return _retry(session_factory, settings, claimed, attempts, "REFUND_REJECTED")
    _mark_submitted(session_factory, claimed, attempts, answer.id, None)
    return _poll(session_factory, settings, provider, claimed, submitted_now=True)


def _open(refund_id: uuid.UUID):
    return update(Refund).where(Refund.id == refund_id, Refund.status.in_(("pending", "submitted")))


def _mark_submitted(
    session_factory: SessionFactory,
    claimed: _Claimed,
    attempts: int,
    provider_refund_id: str | None,
    code: str | None,
) -> None:
    with session_factory() as db:
        db.execute(
            _open(claimed.id)
            .values(
                status="submitted",
                attempts=attempts,
                provider_refund_id=provider_refund_id,
                last_error_code=code,
                submitted_at=func.now(),
                next_attempt_at=None,
                updated_at=func.now(),
            )
            .execution_options(synchronize_session=False)
        )
        db.commit()
    logger.info("Refund submitted: refund_id=%s", claimed.id)


def _poll(
    session_factory: SessionFactory,
    settings: Settings,
    provider: PaymentProvider,
    claimed: _Claimed,
    *,
    submitted_now: bool = False,
) -> str:
    """Ask Mercado Pago for the payment and let the shared processor apply what it reports."""
    now = datetime.now(UTC)
    submitted_at = now if submitted_now or claimed.submitted_at is None else claimed.submitted_at
    try:
        provider_payment = provider.get_payment(claimed.merchant_payment_id)
    except ProviderError:
        _reschedule_poll(session_factory, claimed, now, submitted_at)
        return "submitted"
    with session_factory() as db:
        try:
            process_provider_payment(db, settings, provider_payment, source=SYSTEM_SOURCE, now=now)
            status = db.scalar(select(Payment.status).where(Payment.id == claimed.payment_id))
            if status == "refunded":
                _complete_in(db, claimed.id)
                db.commit()
                logger.info("Refund completed: refund_id=%s", claimed.id)
                return "completed"
            db.commit()
        except Exception as exc:  # noqa: BLE001 - the next poll tries again
            db.rollback()
            logger.error("Refund check failed: refund_id=%s error=%s", claimed.id, type(exc).__name__)
    if now - submitted_at > CONFIRMATION_DEADLINE:
        _fail(session_factory, settings, claimed, "REFUND_NOT_CONFIRMED", claimed.attempts)
        return "failed"
    _reschedule_poll(session_factory, claimed, now, submitted_at)
    return "submitted"


def _reschedule_poll(session_factory: SessionFactory, claimed: _Claimed, now: datetime, submitted_at: datetime) -> None:
    elapsed = (now - submitted_at).total_seconds()
    delay = min(max(elapsed, POLL_MIN_SECONDS), POLL_MAX_SECONDS)
    with session_factory() as db:
        db.execute(
            _open(claimed.id)
            .values(next_attempt_at=now + timedelta(seconds=delay), locked_until=None, updated_at=func.now())
            .execution_options(synchronize_session=False)
        )
        db.commit()


def _complete_in(db: Session, refund_id: uuid.UUID) -> None:
    db.execute(
        _open(refund_id)
        .values(
            status="completed",
            completed_at=func.now(),
            next_attempt_at=None,
            locked_until=None,
            updated_at=func.now(),
        )
        .execution_options(synchronize_session=False)
    )


def _complete(session_factory: SessionFactory, claimed: _Claimed) -> None:
    with session_factory() as db:
        _complete_in(db, claimed.id)
        db.commit()


def _retry(
    session_factory: SessionFactory, settings: Settings, claimed: _Claimed, attempts: int, code: str
) -> str:
    if attempts >= MAX_ATTEMPTS:
        _fail(session_factory, settings, claimed, code, attempts)
        return "failed"
    with session_factory() as db:
        db.execute(
            _open(claimed.id)
            .values(
                status="pending",
                attempts=attempts,
                last_error_code=code,
                next_attempt_at=datetime.now(UTC) + timedelta(seconds=backoff_seconds(attempts)),
                locked_until=None,
                updated_at=func.now(),
            )
            .execution_options(synchronize_session=False)
        )
        db.commit()
    logger.warning("Refund will be retried: refund_id=%s attempts=%d error=%s", claimed.id, attempts, code)
    return "retried"


def _fail(
    session_factory: SessionFactory, settings: Settings, claimed: _Claimed, code: str, attempts: int
) -> None:
    """Fail the refund and open the review ``REFUND_FAILED`` (lock order: payment first)."""
    with session_factory() as db:
        payment = db.scalars(
            select(Payment)
            .where(Payment.id == claimed.payment_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        ).one()
        failed = db.execute(
            _open(claimed.id)
            .values(
                status="failed",
                attempts=attempts,
                last_error_code=code,
                next_attempt_at=None,
                locked_until=None,
                updated_at=func.now(),
            )
            .returning(Refund.id)
            .execution_options(synchronize_session=False)
        ).first()
        if failed is not None:
            open_review(
                db,
                settings,
                payment,
                REFUND_FAILED,
                flag={"code": REFUND_FAILED, "error": code},
                source=SYSTEM_SOURCE,
            )
        db.commit()
    logger.error("Refund failed: refund_id=%s error=%s", claimed.id, code)


def queue_missing_cancellation_refunds(session_factory: SessionFactory, *, limit: int = 100) -> int:
    """Safety net: queue the refund of every charged purchase of a cancelled event without one."""
    with session_factory() as db:
        candidates = list(
            db.scalars(
                select(Payment.id)
                .join(Event, Event.id == Payment.event_id)
                .where(
                    Event.sales_status == "cancelled",
                    Payment.status.in_(REFUNDABLE_STATUSES),
                    ~exists().where(Refund.payment_id == Payment.id),
                )
                .order_by(Payment.created_at)
                .limit(limit)
            )
        )
        db.commit()
    queued = 0
    for payment_id in candidates:
        with session_factory() as db:
            payment = db.scalars(
                select(Payment)
                .where(Payment.id == payment_id)
                .with_for_update()
                .execution_options(populate_existing=True)
            ).one()
            cancelled = db.scalar(select(Event.sales_status).where(Event.id == payment.event_id)) == "cancelled"
            if cancelled and payment.status in REFUNDABLE_STATUSES:
                queued += queue_refund(db, payment, origin=ORIGIN_EVENT_CANCELLED, source=SYSTEM_SOURCE)
            db.commit()
    if queued:
        logger.warning("Refunds queued by the safety net: count=%d", queued)
    return queued
