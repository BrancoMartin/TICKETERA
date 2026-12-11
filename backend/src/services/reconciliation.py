"""Payment reconciliation: administrative (T041) and sweep (T049).

Both paths query the provider for the real state and apply exactly the algorithm of
the webhook (``process_provider_payment``, T039; data-model.md §4.3 and §4.7,
FR-101, FR-119). The browser state is never used. Because the processor is
idempotent under the payment row lock, repeating a reconciliation never duplicates
tickets nor releases capacity twice, and an expired purchase is never approved
normally: an approved charge on it becomes ``late_approved`` (B-08).

Clarifications (logged in odd/tasks/multi-evento-mvp.md):

* ``tickets_issued`` in the administrative response counts the tickets issued by
  *this* reconciliation (``0`` when nothing changed), matching ``changed``.
* The administrative path always leaves a ``payment_events`` row with the actor and
  the operator's reason, even when the provider knows no payment for the purchase.
  The sweep does not add that extra row for purchases without provider payments, so
  repeated sweeps do not flood the history of abandoned purchases.
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from ..config import Settings
from ..models import Payment, WebhookEvent
from .audit import record_payment_event
from .capacity import CapacityCounterIncident
from .mercadopago import (
    PaymentProvider,
    ProviderError,
    ProviderNotFound,
    ProviderPayment,
)
from .provider_processing import process_provider_payment
from .webhooks import mark_processing, process_notification

logger = logging.getLogger(__name__)

ADMIN_SOURCE = "reconciliation"
SWEEP_SOURCE = "reconciliation_sweep"
SWEEP_ACTOR = "reconciliation_sweep"
SWEEP_REASON = "RECONCILIATION_SWEEP"
SWEEP_STATUSES = ("pending", "in_process", "expired")
DEFAULT_BATCH_LIMIT = 500
LAST_CHECK_SECONDS = 60


class PaymentNotFound(LookupError):
    """The local purchase does not exist."""


@dataclass(frozen=True)
class ReconcileResult:
    payment_id: uuid.UUID
    status: str
    provider_status: str | None
    review_required: bool
    review_reason: str | None
    tickets_issued: int
    changed: bool
    reconciled_at: datetime


@dataclass(frozen=True)
class BatchResult:
    reconciled: int = 0
    changed: int = 0
    provider_errors: int = 0
    incidents: int = 0


@dataclass(frozen=True)
class SweepResult:
    webhooks_reprocessed: int
    webhooks_failed: int
    payments_reconciled: int
    payments_changed: int
    provider_errors: int
    incidents: int


def _load(db: Session, payment_id: uuid.UUID) -> Payment | None:
    return db.scalars(
        select(Payment).where(Payment.id == payment_id).execution_options(populate_existing=True)
    ).first()


def provider_payments_for(provider: PaymentProvider, payment: Payment) -> list[ProviderPayment]:
    """Provider payments of the purchase (V-05: search by ``external_reference``).

    The known ``merchant_payment_id`` is looked up directly when the search does not
    return it, so a purchase whose charge is already known is always re-verified.
    """
    reference = str(payment.id)
    found = [item for item in provider.search_payments(reference) if item.external_reference == reference]
    known = payment.merchant_payment_id
    if known and known not in {item.id for item in found}:
        try:
            item = provider.get_payment(known)
        except ProviderNotFound:
            item = None
        if item is not None and item.external_reference == reference:
            found.append(item)
    return found


def _touch(db: Session, payment_id: uuid.UUID, now: datetime) -> None:
    db.execute(
        update(Payment)
        .where(Payment.id == payment_id)
        .values(last_reconciled_at=now)
        .execution_options(synchronize_session=False)
    )


def reconcile_payment(
    db: Session,
    settings: Settings,
    provider: PaymentProvider,
    payment_id: uuid.UUID,
    *,
    source: str,
    actor_label: str,
    reason: str,
    now: datetime | None = None,
    record_without_provider: bool = True,
) -> ReconcileResult:
    """Reconcile one purchase in any state (data-model.md §4.7). Commits per provider payment.

    Raises ``PaymentNotFound`` and ``ProviderError`` (nothing is written in that case).
    """
    now = now or datetime.now(UTC)
    payment = _load(db, payment_id)
    if payment is None:
        raise PaymentNotFound(str(payment_id))

    provider_payments = provider_payments_for(provider, payment)  # no lock held (§4.3)

    changed = False
    issued = 0
    for provider_payment in provider_payments:
        try:
            result = process_provider_payment(
                db, settings, provider_payment, source=source, actor_label=actor_label, reason=reason, now=now
            )
            _touch(db, payment.id, now)
            db.commit()
        except Exception:
            db.rollback()
            raise
        changed = changed or result.changed
        issued += result.tickets_issued

    if not provider_payments:
        if record_without_provider:
            record_payment_event(
                db,
                payment_id=payment.id,
                from_status=payment.status,
                to_status=payment.status,
                source=source,
                reason=reason,
                actor_label=actor_label,
            )
        _touch(db, payment.id, now)
        db.commit()

    payment = _load(db, payment_id)
    return ReconcileResult(
        payment_id=payment.id,
        status=payment.status,
        provider_status=payment.provider_status,
        review_required=payment.review_required,
        review_reason=payment.review_reason,
        tickets_issued=issued,
        changed=changed,
        reconciled_at=now,
    )


def _lazy_provider(settings: Settings, provider: PaymentProvider | None) -> Callable[[], PaymentProvider]:
    cache: list[PaymentProvider] = [provider] if provider is not None else []

    def factory() -> PaymentProvider:
        if not cache:
            from .mercadopago import provider_from_settings

            cache.append(provider_from_settings(settings))
        return cache[0]

    return factory


def _reconcile_batch(
    session_factory: Callable[[], AbstractContextManager[Session]],
    provider_factory: Callable[[], PaymentProvider],
    settings: Settings,
    payment_ids: list[uuid.UUID],
    now: datetime,
) -> BatchResult:
    """Reconcile each purchase in its own transaction; one failure never stops the rest."""
    reconciled = changed = provider_errors = incidents = 0
    for payment_id in payment_ids:
        with session_factory() as db:
            try:
                result = reconcile_payment(
                    db,
                    settings,
                    provider_factory(),
                    payment_id,
                    source=SWEEP_SOURCE,
                    actor_label=SWEEP_ACTOR,
                    reason=SWEEP_REASON,
                    now=now,
                    record_without_provider=False,
                )
            except ProviderError:
                db.rollback()
                provider_errors += 1
                continue
            except CapacityCounterIncident:
                db.rollback()
                incidents += 1
                continue
            except PaymentNotFound:
                continue
        reconciled += 1
        changed += int(result.changed)
    return BatchResult(reconciled, changed, provider_errors, incidents)


def reconcile_expiring(
    session_factory: Callable[[], AbstractContextManager[Session]],
    *,
    provider: PaymentProvider,
    settings: Settings,
    limit: int = DEFAULT_BATCH_LIMIT,
) -> BatchResult:
    """Ask the provider once about each reservation that ends within ``LAST_CHECK_SECONDS``.

    The provider retries a lost notification after 15 minutes, when the reservation is
    already released: without this check a purchase paid in time would become
    ``late_approved`` and the buyer would get no tickets (FR-115, FR-119).
    """
    now = datetime.now(UTC)
    window = timedelta(seconds=LAST_CHECK_SECONDS)
    with session_factory() as db:
        payment_ids = list(
            db.scalars(
                select(Payment.id)
                .where(
                    Payment.reservation_status == "held",
                    Payment.expires_at > now,
                    Payment.expires_at <= now + window,
                    or_(
                        Payment.last_reconciled_at.is_(None),
                        Payment.last_reconciled_at < Payment.expires_at - window,
                    ),
                )
                .order_by(Payment.expires_at)
                .limit(limit)
            ).all()
        )
    return _reconcile_batch(session_factory, lambda: provider, settings, payment_ids, now)


def sweep(
    session_factory: Callable[[], AbstractContextManager[Session]] | None = None,
    *,
    provider: PaymentProvider | None = None,
    settings: Settings | None = None,
    now: datetime | None = None,
    window_hours: int | None = None,
    limit: int = DEFAULT_BATCH_LIMIT,
) -> SweepResult:
    """Idempotent reconciliation sweep (FR-119): one transaction per item.

    1. Notifications in ``error`` received inside the window are reprocessed with the
       webhook algorithm (FR-117).
    2. Purchases ``pending``/``in_process``/``expired`` created inside the window are
       reconciled against the provider. A provider failure on one purchase is counted
       and the sweep continues with the next one.
    """
    if settings is None:
        from ..config import get_settings

        settings = get_settings()
    if session_factory is None:
        from ..database import get_sessionmaker

        session_factory = get_sessionmaker()
    now = now if now is not None else datetime.now(UTC)
    since = now - timedelta(hours=window_hours or settings.RECONCILIATION_WINDOW_HOURS)
    provider_factory = _lazy_provider(settings, provider)

    reprocessed = failed = 0
    with session_factory() as db:
        notifications = db.execute(
            select(WebhookEvent.id, WebhookEvent.data_id)
            .where(
                WebhookEvent.result == "error",
                WebhookEvent.data_id.is_not(None),
                WebhookEvent.received_at >= since,
            )
            .order_by(WebhookEvent.received_at)
            .limit(limit)
        ).all()
    for webhook_id, data_id in notifications:
        with session_factory() as db:
            mark_processing(db, webhook_id)
            db.commit()
            outcome = process_notification(
                db, settings, provider_factory, webhook_id=webhook_id, data_id=data_id, source=SWEEP_SOURCE
            )
        if outcome.http_status == 200:
            reprocessed += 1
        else:
            failed += 1

    with session_factory() as db:
        candidates = list(
            db.scalars(
                select(Payment.id)
                .where(Payment.status.in_(SWEEP_STATUSES), Payment.created_at >= since)
                # What was never checked goes first, so a full batch never starves the rest.
                .order_by(Payment.last_reconciled_at.asc().nulls_first(), Payment.created_at)
                .limit(limit)
            ).all()
        )
    batch = _reconcile_batch(session_factory, provider_factory, settings, candidates, now)

    result = SweepResult(
        webhooks_reprocessed=reprocessed,
        webhooks_failed=failed,
        payments_reconciled=batch.reconciled,
        payments_changed=batch.changed,
        provider_errors=batch.provider_errors,
        incidents=batch.incidents,
    )
    if failed or batch.provider_errors or batch.incidents:
        logger.warning("Reconciliation sweep with problems: %s", result)
    elif reprocessed or batch.changed:
        logger.info("Reconciliation sweep: %s", result)
    return result
