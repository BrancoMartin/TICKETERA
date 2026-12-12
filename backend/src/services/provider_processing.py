"""Processing of a verified provider state (T039; data-model.md §4.3 and §3.3.2).

One algorithm shared by the webhook (T040), the administrative reconciliation (T041)
and the reconciliation sweep (T049) — FR-101, FR-119:

1. Lock the payment row (``SELECT ... FOR UPDATE``); unknown reference -> ``ignored``.
2. Always record the observed provider state in ``payment_events``.
3. Apply the matching row of the §3.3.2 transition table with *conditional*
   updates (correctness never depends on the previous read).

The caller fetched the provider payment beforehand (no HTTP while the lock is held)
and owns the commit. Review flags are always objects ``{"code": ...}``.

Clarifications applied (logged in odd/tasks/multi-evento-mvp.md):

* ``refunded_amount`` stores the provider's *cumulative* refunded total
  (``transaction_amount_refunded``), so a redelivered notification never counts the
  same refund twice.
* A status about a *different* provider payment than the one that determined the
  local state (an earlier rejected attempt, the refund of a duplicate charge) never
  changes the purchase; only a second ``approved`` charge opens ``DUPLICATE_CHARGE``.
* Non-approval states (``pending``/``rejected``...) reported for a payment that was
  released without tickets (``expired``/``rejected``) are recorded without review:
  they carry no money and the buyer may still be on the checkout page.
* A confirmed full refund of a purchase with tickets cancels its ``active`` tickets and
  releases their capacity, exactly once (T058, data-model.md §4.5), also when it ends a
  mediation or a chargeback (FR-116). Used tickets are never touched (P-06) and a late
  approval never had tickets nor capacity.
* An approval that arrives after the sales of the event were cancelled issues no
  tickets: a held reservation is released, the purchase becomes ``late_approved`` with
  the review ``EVENT_CANCELLED`` and its refund is queued (S1, D-29).
* A full refund the system asked for (a ``refunds`` row pending, submitted or completed)
  is expected and opens no review; any other full refund still does.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import exists, func, select, update
from sqlalchemy.orm import Session

from ..config import Settings
from ..models import Event, Payment, PaymentEvent, Ticket
from .audit import record_payment_event
from .capacity import CapacityCounterIncident
from .expiry import expire_payment
from .issuance import issue_tickets, payment_tickets, ticket_count
from .mercadopago import ProviderPayment
from .outbox import enqueue_purchase_email, enqueue_review_alert
from .refund_queue import ORIGIN_EVENT_CANCELLED, queue_refund, refund_expected

logger = logging.getLogger(__name__)

IN_PROGRESS = frozenset({"pending", "in_process", "authorized"})
FAILED_ATTEMPT = frozenset({"rejected", "cancelled"})
KNOWN_PROVIDER_STATUSES = IN_PROGRESS | FAILED_ATTEMPT | {
    "approved",
    "refunded",
    "in_mediation",
    "charged_back",
}
HELD = ("pending", "in_process")
RELEASED_NO_TICKETS = ("expired", "rejected")
WITH_TICKETS = ("approved", "partially_refunded", "refunded", "in_mediation", "charged_back")
REFUND_CONFIRMED = "REFUND_CONFIRMED"  # tickets.cancellation_reason of a confirmed refund
MISMATCH_PRECEDENCE = ("REFERENCE_MISMATCH", "AMOUNT_MISMATCH", "CURRENCY_MISMATCH")
PARTIAL_REFUND = "partial_refund"  # pseudo provider status: approved with a partial refund


@dataclass(frozen=True)
class ProcessingResult:
    outcome: str  # "processed" | "ignored"
    changed: bool
    status: str | None = None
    tickets_issued: int = 0


def verify_against_snapshot(payment: Payment, provider: ProviderPayment) -> list[str]:
    """FR-051: reference, amount and currency must match the purchase snapshot (T036).

    Returns the failed checks ordered by precedence (empty list = verification OK).
    Installment interest is charged on top by the provider; ``transaction_amount`` is
    the amount the merchant asked for, so it must equal ``payments.amount`` exactly.
    """
    failures = []
    if provider.external_reference != str(payment.id):
        failures.append("REFERENCE_MISMATCH")
    if provider.transaction_amount is None or provider.transaction_amount.quantize(
        Decimal("0.01")
    ) != Decimal(payment.amount).quantize(Decimal("0.01")):
        failures.append("AMOUNT_MISMATCH")
    if (provider.currency_id or "").upper() != payment.currency:
        failures.append("CURRENCY_MISMATCH")
    return [code for code in MISMATCH_PRECEDENCE if code in failures]


def _flags(codes: list[str]) -> list[dict[str, Any]]:
    return [{"code": code} for code in codes]


def _add_flags(existing: list[dict[str, Any]] | None, new: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result = list(existing or [])
    for flag in new:
        if flag not in result:
            result.append(flag)
    return result


def _open_review(reason: str, *, now: datetime, payment: Payment, keep_reason: bool = False) -> dict[str, Any]:
    return {
        "review_required": True,
        "review_reason": payment.review_reason if keep_reason and payment.review_reason else reason,
        "review_opened_at": payment.review_opened_at or now,
        "review_resolved_at": None,
        "review_resolution": None,
    }


def _effective_status(provider: ProviderPayment, payment: Payment) -> str:
    status = provider.status
    refunded = provider.transaction_amount_refunded or Decimal(0)
    if status == "approved" and Decimal(0) < refunded < Decimal(payment.amount):
        return PARTIAL_REFUND
    return status


def _apply(db: Session, payment: Payment, values: dict[str, Any], *, where: list[Any] | None = None) -> bool:
    values = {**values, "version": Payment.version + 1, "updated_at": func.now()}
    statement = (
        update(Payment)
        .where(Payment.id == payment.id, *(where or []))
        .values(values)
        .returning(Payment.id)
        .execution_options(synchronize_session=False)
    )
    return db.execute(statement).first() is not None


def _transition(
    db: Session,
    payment: Payment,
    to_status: str,
    values: dict[str, Any],
    *,
    provider: ProviderPayment,
    source: str,
    reason: str,
    actor_label: str | None,
    where: list[Any] | None = None,
) -> bool:
    changed = _apply(db, payment, {"status": to_status, **values}, where=[Payment.status == payment.status, *(where or [])])
    if changed:
        record_payment_event(
            db,
            payment_id=payment.id,
            from_status=payment.status,
            to_status=to_status,
            source=source,
            reason=reason,
            actor_label=actor_label,
            provider_status=provider.status,
            merchant_payment_id=provider.id,
        )
    return changed


def _lock(db: Session, payment_id: uuid.UUID) -> Payment | None:
    return db.scalars(
        select(Payment)
        .where(Payment.id == payment_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).first()


def _parse_reference(reference: str | None) -> uuid.UUID | None:
    if not reference:
        return None
    try:
        return uuid.UUID(reference)
    except ValueError:
        return None


def _open_duplicate_exists(db: Session, payment_id: uuid.UUID, merchant_id: str) -> bool:
    """A ``DUPLICATE_CHARGE`` for ``merchant_id`` without a later ``DUPLICATE_CHARGE_RESOLVED``."""
    duplicate = db.execute(
        select(func.max(PaymentEvent.created_at)).where(
            PaymentEvent.payment_id == payment_id,
            PaymentEvent.merchant_payment_id == merchant_id,
            PaymentEvent.reason == "DUPLICATE_CHARGE",
        )
    ).scalar()
    if duplicate is None:
        return False
    resolved = db.execute(
        select(
            exists().where(
                PaymentEvent.payment_id == payment_id,
                PaymentEvent.merchant_payment_id == merchant_id,
                PaymentEvent.reason == "DUPLICATE_CHARGE_RESOLVED",
                PaymentEvent.created_at > duplicate,
            )
        )
    ).scalar()
    return not resolved


def has_pending_duplicate(db: Session, payment_id: uuid.UUID) -> bool:
    """Any duplicate charge of this purchase still unresolved (used by ``close_review``)."""
    merchant_ids = db.scalars(
        select(PaymentEvent.merchant_payment_id)
        .where(PaymentEvent.payment_id == payment_id, PaymentEvent.reason == "DUPLICATE_CHARGE")
        .distinct()
    ).all()
    return any(mid and _open_duplicate_exists(db, payment_id, mid) for mid in merchant_ids)


def process_provider_payment(
    db: Session,
    settings: Settings,
    provider: ProviderPayment,
    *,
    source: str,
    actor_label: str | None = None,
    reason: str | None = None,
    now: datetime | None = None,
) -> ProcessingResult:
    """Apply one verified provider payment to its local purchase (caller commits)."""
    now = now or datetime.now(UTC)
    payment_id = _parse_reference(provider.external_reference)
    payment = _lock(db, payment_id) if payment_id else None
    if payment is None:
        return ProcessingResult(outcome="ignored", changed=False)

    record_payment_event(
        db,
        payment_id=payment.id,
        from_status=payment.status,
        to_status=payment.status,
        source=source,
        reason=reason or "PROVIDER_STATUS_OBSERVED",
        actor_label=actor_label,
        provider_status=provider.status[:30],
        merchant_payment_id=provider.id,
    )
    review_was_open = payment.review_required
    ctx = _Context(db, settings, payment, provider, source, actor_label, now)
    changed = ctx.run()
    db.flush()
    current = db.execute(
        select(Payment.status, Payment.review_required, Payment.review_reason).where(Payment.id == payment.id)
    ).one()
    if current.review_required and not review_was_open:
        enqueue_review_alert(db, settings, payment, current.review_reason)
    return ProcessingResult(
        outcome="processed", changed=changed, status=current.status, tickets_issued=ctx.tickets_issued
    )


class _Context:
    def __init__(
        self,
        db: Session,
        settings: Settings,
        payment: Payment,
        provider: ProviderPayment,
        source: str,
        actor_label: str | None,
        now: datetime,
    ) -> None:
        self.db = db
        self.settings = settings
        self.payment = payment
        self.provider = provider
        self.source = source
        self.actor_label = actor_label
        self.now = now
        self.tickets_issued = 0

    # -- helpers -------------------------------------------------------------------------
    def transition(self, to_status: str, values: dict[str, Any], reason: str, where=None) -> bool:
        return _transition(
            self.db,
            self.payment,
            to_status,
            {"provider_status": self.provider.status[:30], **values},
            provider=self.provider,
            source=self.source,
            reason=reason,
            actor_label=self.actor_label,
            where=where,
        )

    def update_provider_status(self) -> bool:
        if self.payment.provider_status == self.provider.status:
            return False
        return _apply(
            self.db,
            self.payment,
            {
                "provider_status": self.provider.status[:30],
                "provider_status_detail": self.provider.status_detail,
            },
        )

    def review(self, reason: str, *, extra_flags: list[dict[str, Any]] | None = None, keep_reason=False, provider_status: bool = True) -> bool:
        values = _open_review(reason, now=self.now, payment=self.payment, keep_reason=keep_reason)
        if extra_flags:
            values["review_flags"] = _add_flags(self.payment.review_flags, extra_flags)
        if provider_status:
            values["provider_status"] = self.provider.status[:30]
        logger.warning("Payment review opened: payment_id=%s reason=%s", self.payment.id, reason)
        return _apply(self.db, self.payment, values)

    def event_cancelled(self) -> bool:
        return self.db.scalar(select(Event.sales_status).where(Event.id == self.payment.event_id)) == "cancelled"

    def queue_cancellation_refund(self) -> None:
        self.payment = _lock(self.db, self.payment.id)
        queue_refund(
            self.db,
            self.payment,
            origin=ORIGIN_EVENT_CANCELLED,
            source=self.source,
            actor_label=self.actor_label,
        )

    def same_charge(self) -> bool:
        mid = self.payment.merchant_payment_id
        return mid is None or mid == self.provider.id

    # -- dispatcher ------------------------------------------------------------------------
    def run(self) -> bool:
        provider_status = self.provider.status
        local = self.payment.status
        if provider_status not in KNOWN_PROVIDER_STATUSES:
            return self.review("UNKNOWN_PROVIDER_STATUS")

        if not self.same_charge():
            return self.other_charge()

        effective = _effective_status(self.provider, self.payment)
        if effective == "approved":
            return self.approved()
        if effective == PARTIAL_REFUND:
            return self.partial_refund()
        if effective == "refunded":
            return self.refunded()
        if effective == "in_mediation":
            return self.mediation()
        if effective == "charged_back":
            return self.chargeback()
        # pending / in_process / authorized / rejected / cancelled
        if local in HELD:
            if effective in IN_PROGRESS and local == "pending":
                return self.transition("in_process", {}, "PROVIDER_IN_PROCESS")
            return self.update_provider_status()
        if local in WITH_TICKETS:
            # FR-055: never move backwards; flag the regression, keep tickets and capacity.
            return self.review("PROVIDER_REGRESSION", provider_status=False)
        if local in RELEASED_NO_TICKETS:
            return self.update_provider_status()
        return self.unmapped(effective)

    # -- rows of §3.3.2 -------------------------------------------------------------------
    def other_charge(self) -> bool:
        """The notification is about another provider payment of the same purchase."""
        status = self.provider.status
        if status == "approved" and self.payment.status in (*WITH_TICKETS, "late_approved"):
            return self.duplicate_charge()
        if status == "refunded" and _open_duplicate_exists(self.db, self.payment.id, self.provider.id):
            record_payment_event(
                self.db,
                payment_id=self.payment.id,
                from_status=self.payment.status,
                to_status=self.payment.status,
                source=self.source,
                reason="DUPLICATE_CHARGE_RESOLVED",
                actor_label=self.actor_label,
                provider_status=status,
                merchant_payment_id=self.provider.id,
            )
            return True
        return False

    def duplicate_charge(self) -> bool:
        already = self.db.execute(
            select(
                exists().where(
                    PaymentEvent.payment_id == self.payment.id,
                    PaymentEvent.merchant_payment_id == self.provider.id,
                    PaymentEvent.reason == "DUPLICATE_CHARGE",
                )
            )
        ).scalar()
        if not already:
            record_payment_event(
                self.db,
                payment_id=self.payment.id,
                from_status=self.payment.status,
                to_status=self.payment.status,
                source=self.source,
                reason="DUPLICATE_CHARGE",
                actor_label=self.actor_label,
                provider_status="approved",
                merchant_payment_id=self.provider.id,
            )
        logger.warning("Duplicate charge detected: payment_id=%s", self.payment.id)
        return self.review(
            "DUPLICATE_CHARGE",
            extra_flags=[{"code": "DUPLICATE_CHARGE"}],
            keep_reason=True,
            provider_status=False,
        )

    def approved(self) -> bool:
        local = self.payment.status
        if local in HELD:
            if self.event_cancelled():
                return self.cancelled_approval()
            if self.payment.expires_at <= self.now:
                # Expiry first, in this same transaction (§4.3), then the late path.
                expire_payment(self.db, self.payment.id, now=self.now)
                self.payment = _lock(self.db, self.payment.id)
                if self.payment.status in HELD:  # could not expire (not due by DB clock)
                    return self.convert()
                return self.late_approval()
            return self.convert()
        if local in RELEASED_NO_TICKETS:
            return self.late_approval()
        if local == "in_mediation":
            if self.payment.reservation_status == "converted" and ticket_count(self.db, self.payment.id):
                return self.transition(
                    "approved",
                    {"review_required": False, "review_resolved_at": self.now, "review_resolution": "CLOSED"},
                    "MEDIATION_RESOLVED",
                )
            return self.transition(
                "late_approved",
                {**_open_review("LATE_APPROVAL", now=self.now, payment=self.payment), "review_reason": "LATE_APPROVAL"},
                "MEDIATION_RESOLVED",
            )
        if local in ("approved", "late_approved"):
            return self.update_provider_status()
        # approved after refunded / charged_back / partially_refunded with no refund left.
        return self.unmapped("approved")

    def convert(self) -> bool:
        failures = verify_against_snapshot(self.payment, self.provider)
        if failures:
            return self.review(failures[0], extra_flags=_flags(failures))
        converted = _apply(
            self.db,
            self.payment,
            {
                "status": "approved",
                "reservation_status": "converted",
                "merchant_payment_id": self.provider.id,
                "approved_at": self.now,
                "provider_status": "approved",
                "provider_status_detail": self.provider.status_detail,
            },
            where=[Payment.reservation_status == "held"],
        )
        if not converted:
            return False  # another process won the race
        counters = self.db.execute(
            update(Event)
            .where(Event.id == self.payment.event_id, Event.reserved_quantity >= self.payment.quantity)
            .values(
                reserved_quantity=Event.reserved_quantity - self.payment.quantity,
                sold_quantity=Event.sold_quantity + self.payment.quantity,
                updated_at=func.now(),
            )
            .returning(Event.id)
            .execution_options(synchronize_session=False)
        ).first()
        if counters is None:
            logger.critical("Capacity counter incident on approval: payment_id=%s", self.payment.id)
            raise CapacityCounterIncident(f"reserved_quantity does not cover payment {self.payment.id}")
        record_payment_event(
            self.db,
            payment_id=self.payment.id,
            from_status=self.payment.status,
            to_status="approved",
            source=self.source,
            reason="APPROVED",
            actor_label=self.actor_label,
            provider_status="approved",
            merchant_payment_id=self.provider.id,
        )
        self.tickets_issued = issue_tickets(self.db, self.payment)
        event = self.db.get(Event, self.payment.event_id)
        enqueue_purchase_email(
            self.db, self.settings, self.payment, event, payment_tickets(self.db, self.payment.id)
        )
        return True

    def cancelled_approval(self) -> bool:
        """A held reservation approved after the cancellation: no tickets, units back, refund."""
        failures = verify_against_snapshot(self.payment, self.provider)
        released = _apply(
            self.db,
            self.payment,
            {
                "status": "late_approved",
                "reservation_status": "released",
                "late_approved_at": self.now,
                "merchant_payment_id": self.provider.id,
                "provider_status": self.provider.status[:30],
                "provider_status_detail": self.provider.status_detail,
                **_open_review("EVENT_CANCELLED", now=self.now, payment=self.payment),
                "review_flags": _add_flags(self.payment.review_flags, _flags(failures)),
            },
            where=[Payment.status == self.payment.status, Payment.reservation_status == "held"],
        )
        if not released:
            return False  # another process won the race
        counters = self.db.execute(
            update(Event)
            .where(Event.id == self.payment.event_id, Event.reserved_quantity >= self.payment.quantity)
            .values(reserved_quantity=Event.reserved_quantity - self.payment.quantity, updated_at=func.now())
            .returning(Event.id)
            .execution_options(synchronize_session=False)
        ).first()
        if counters is None:
            logger.critical("Capacity counter incident on cancelled approval: payment_id=%s", self.payment.id)
            raise CapacityCounterIncident(f"reserved_quantity does not cover payment {self.payment.id}")
        record_payment_event(
            self.db,
            payment_id=self.payment.id,
            from_status=self.payment.status,
            to_status="late_approved",
            source=self.source,
            reason="EVENT_CANCELLED",
            actor_label=self.actor_label,
            provider_status=self.provider.status[:30],
            merchant_payment_id=self.provider.id,
        )
        logger.warning("Approval after the event was cancelled: payment_id=%s", self.payment.id)
        self.queue_cancellation_refund()
        return True

    def late_approval(self) -> bool:
        failures = verify_against_snapshot(self.payment, self.provider)
        cancelled = self.event_cancelled()
        logger.warning("Late approval: payment_id=%s", self.payment.id)
        changed = self.transition(
            "late_approved",
            {
                "late_approved_at": self.now,
                "merchant_payment_id": self.provider.id,
                "review_required": True,
                "review_reason": "EVENT_CANCELLED" if cancelled else "LATE_APPROVAL",
                "review_flags": _add_flags(self.payment.review_flags, _flags(failures)),
                "review_opened_at": self.payment.review_opened_at or self.now,
                "review_resolved_at": None,
                "review_resolution": None,
            },
            "LATE_APPROVAL",
            where=[Payment.status.in_(RELEASED_NO_TICKETS)],
        )
        if changed and cancelled:
            self.queue_cancellation_refund()
        return changed

    def _refund_total(self) -> Decimal:
        refunded = self.provider.transaction_amount_refunded or Decimal(0)
        return min(max(refunded, Decimal(self.payment.refunded_amount)), Decimal(self.payment.amount))

    def partial_refund(self) -> bool:
        local = self.payment.status
        total = self._refund_total()
        if local not in ("approved", "partially_refunded", "late_approved"):
            return self.unmapped("partially_refunded")
        if local == "partially_refunded" and total == Decimal(self.payment.refunded_amount):
            return False
        values = {
            "refunded_amount": total,
            "refunded_at": self.now,
            **_open_review("PARTIAL_REFUND", now=self.now, payment=self.payment),
        }
        values["review_flags"] = _add_flags(self.payment.review_flags, [{"code": "PARTIAL_REFUND"}])
        if local == "partially_refunded":
            return _apply(self.db, self.payment, {**values, "provider_status": "approved"})
        return self.transition("partially_refunded", values, "PARTIAL_REFUND")

    def refunded(self) -> bool:
        local = self.payment.status
        base = {"refunded_amount": self.payment.amount, "refunded_at": self.now}
        self._mark_refund_detected()
        if local == "late_approved":
            return self.transition(
                "refunded",
                {**base, "review_required": False, "review_resolved_at": self.now, "review_resolution": "LATE_REFUNDED"},
                "LATE_REFUNDED",
            )
        if local in ("approved", "partially_refunded", "in_mediation", "charged_back"):
            values = dict(base)
            if not refund_expected(self.db, self.payment.id):
                values.update(_open_review("FULL_REFUND", now=self.now, payment=self.payment))
            changed = self.transition("refunded", values, "FULL_REFUND")
            # Only the transition applies the effects, so they run once; a purchase that was
            # never converted (late approval) has neither tickets nor capacity.
            if changed and self.payment.reservation_status == "converted":
                self._apply_refund_effects()
            return changed
        if local == "refunded":
            return self.update_provider_status()
        return self.unmapped("refunded")

    def _apply_refund_effects(self) -> None:
        """Cancel the active tickets and release their units (data-model.md §4.5)."""
        cancelled = self.db.execute(
            update(Ticket)
            .where(Ticket.payment_id == self.payment.id, Ticket.status == "active")
            .values(
                status="cancelled",
                cancellation_reason=REFUND_CONFIRMED,
                cancelled_at=self.now,
                capacity_released=True,
                updated_at=func.now(),
            )
            .returning(Ticket.id)
            .execution_options(synchronize_session=False)
        ).all()
        units = len(cancelled)
        if units:
            released = self.db.execute(
                update(Event)
                .where(Event.id == self.payment.event_id, Event.sold_quantity >= units)
                .values(sold_quantity=Event.sold_quantity - units, updated_at=func.now())
                .returning(Event.id)
                .execution_options(synchronize_session=False)
            ).first()
            if released is None:
                logger.critical("Capacity counter incident on refund: payment_id=%s", self.payment.id)
                raise CapacityCounterIncident(f"sold_quantity does not cover payment {self.payment.id}")
        record_payment_event(
            self.db,
            payment_id=self.payment.id,
            from_status="refunded",
            to_status="refunded",
            source=self.source,
            reason="REFUND_EFFECTS_APPLIED",
            actor_label=self.actor_label,
            provider_status=self.provider.status,
            merchant_payment_id=self.provider.id,
        )

    def _mark_refund_detected(self) -> None:
        requested = self.db.execute(
            select(func.max(PaymentEvent.created_at)).where(
                PaymentEvent.payment_id == self.payment.id, PaymentEvent.reason == "REFUND_REQUESTED"
            )
        ).scalar()
        if requested is None:
            return
        detected = self.db.execute(
            select(
                exists().where(
                    PaymentEvent.payment_id == self.payment.id,
                    PaymentEvent.reason == "REFUND_DETECTED",
                    PaymentEvent.created_at > requested,
                )
            )
        ).scalar()
        if not detected:
            record_payment_event(
                self.db,
                payment_id=self.payment.id,
                from_status=self.payment.status,
                to_status=self.payment.status,
                source=self.source,
                reason="REFUND_DETECTED",
                actor_label=self.actor_label,
                provider_status=self.provider.status,
                merchant_payment_id=self.provider.id,
            )

    def mediation(self) -> bool:
        local = self.payment.status
        if local in ("approved", "partially_refunded", "late_approved"):
            values = _open_review("IN_MEDIATION", now=self.now, payment=self.payment)
            return self.transition("in_mediation", values, "IN_MEDIATION")
        if local == "in_mediation":
            return self.update_provider_status()
        return self.unmapped("in_mediation")

    def chargeback(self) -> bool:
        local = self.payment.status
        if local in ("approved", "partially_refunded", "in_mediation", "late_approved"):
            values = {"charged_back_at": self.now, **_open_review("CHARGEBACK", now=self.now, payment=self.payment)}
            return self.transition("charged_back", values, "CHARGEBACK")
        if local == "charged_back":
            return self.update_provider_status()
        return self.unmapped("charged_back")

    def unmapped(self, target: str) -> bool:
        flag = {"code": "UNMAPPED_TRANSITION", "from": self.payment.status, "to": target}
        logger.warning("Unmapped payment transition: payment_id=%s", self.payment.id)
        return self.review("UNMAPPED_TRANSITION", extra_flags=[flag])
