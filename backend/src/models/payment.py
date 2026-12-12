"""``payments`` table (data-model.md §3.3).

``status`` and ``reservation_status`` are plain ``VARCHAR`` columns guarded by CHECK
constraints (single representation in model, schema and migration; invariant 16).
The ``StrEnum`` classes below are code-level constants only, never a DB enum type.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    CHAR,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base
from ._types import MONEY, sql_in


class PaymentStatus(StrEnum):
    PENDING = "pending"
    IN_PROCESS = "in_process"
    APPROVED = "approved"
    EXPIRED = "expired"
    REJECTED = "rejected"
    LATE_APPROVED = "late_approved"
    PARTIALLY_REFUNDED = "partially_refunded"
    REFUNDED = "refunded"
    IN_MEDIATION = "in_mediation"
    CHARGED_BACK = "charged_back"


class ReservationStatus(StrEnum):
    HELD = "held"
    CONVERTED = "converted"
    RELEASED = "released"


class ReviewReason(StrEnum):
    LATE_APPROVAL = "LATE_APPROVAL"
    DUPLICATE_CHARGE = "DUPLICATE_CHARGE"
    AMOUNT_MISMATCH = "AMOUNT_MISMATCH"
    CURRENCY_MISMATCH = "CURRENCY_MISMATCH"
    REFERENCE_MISMATCH = "REFERENCE_MISMATCH"
    FULL_REFUND = "FULL_REFUND"
    PARTIAL_REFUND = "PARTIAL_REFUND"
    IN_MEDIATION = "IN_MEDIATION"
    CHARGEBACK = "CHARGEBACK"
    UNKNOWN_PROVIDER_STATUS = "UNKNOWN_PROVIDER_STATUS"
    PROVIDER_REGRESSION = "PROVIDER_REGRESSION"
    UNMAPPED_TRANSITION = "UNMAPPED_TRANSITION"
    CAPACITY_UNAVAILABLE = "CAPACITY_UNAVAILABLE"
    # Refunds (S1, A5): the automatic refund failed, a charge arrived after the event was
    # cancelled, or a cancelled purchase is disputed and the system does not refund it.
    REFUND_FAILED = "REFUND_FAILED"
    EVENT_CANCELLED = "EVENT_CANCELLED"
    DISPUTE_NOT_REFUNDED = "DISPUTE_NOT_REFUNDED"


class ReviewResolution(StrEnum):
    ISSUED = "ISSUED"
    CLOSED = "CLOSED"
    LATE_REFUNDED = "LATE_REFUNDED"


HELD_STATUSES = ("pending", "in_process")
RELEASED_ONLY_STATUSES = ("expired", "rejected", "late_approved")
POST_APPROVAL_STATUSES = ("approved", "partially_refunded", "refunded", "in_mediation", "charged_back")

RESERVATION_COHERENCE_SQL = (
    f"(({sql_in('status', HELD_STATUSES)}) = (reservation_status = 'held')) "
    f"AND (NOT ({sql_in('status', RELEASED_ONLY_STATUSES)}) OR reservation_status = 'released') "
    f"AND (NOT ({sql_in('status', POST_APPROVAL_STATUSES)}) "
    f"OR {sql_in('reservation_status', ('converted', 'released'))})"
)


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("events.id", ondelete="RESTRICT"), nullable=False
    )
    buyer_name: Mapped[str] = mapped_column(String(100), nullable=False)
    buyer_lastname: Mapped[str] = mapped_column(String(100), nullable=False)
    buyer_email: Mapped[str] = mapped_column(String(254), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    companion_names: Mapped[list[str | None] | None] = mapped_column(JSONB)
    unit_price: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    subtotal_amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    currency: Mapped[str] = mapped_column(CHAR(3), nullable=False, server_default=text("'ARS'"))
    pricing_snapshot: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, server_default=text("'pending'"))
    reservation_status: Mapped[str] = mapped_column(
        String(10), nullable=False, server_default=text("'held'")
    )
    provider_status: Mapped[str | None] = mapped_column(String(30))
    provider_status_detail: Mapped[str | None] = mapped_column(String(120))
    merchant_payment_id: Mapped[str | None] = mapped_column(String(255))
    refunded_amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False, server_default=text("0"))
    review_required: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    review_reason: Mapped[str | None] = mapped_column(String(40))
    review_flags: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, server_default=text("'[]'::jsonb")
    )
    review_opened_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_resolution: Mapped[str | None] = mapped_column(String(40))
    preference_id: Mapped[str | None] = mapped_column(String(255))
    preference_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    idempotency_key: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    idempotency_payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    rejected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    refunded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    charged_back_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    late_approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_reconciled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))

    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_payments_idempotency_key"),
        UniqueConstraint("merchant_payment_id", name="uq_payments_merchant_payment_id"),
        CheckConstraint("quantity BETWEEN 1 AND 20", name="ck_payments_quantity"),
        CheckConstraint(
            "unit_price > 0 AND subtotal_amount > 0 AND amount > 0 AND subtotal_amount = amount",
            name="ck_payments_amounts",
        ),
        CheckConstraint(
            "refunded_amount >= 0 AND refunded_amount <= amount", name="ck_payments_refunded_amount"
        ),
        CheckConstraint("currency = 'ARS'", name="ck_payments_currency"),
        CheckConstraint(
            sql_in("status", [status.value for status in PaymentStatus]),
            name="ck_payments_status_valid",
        ),
        CheckConstraint(
            sql_in("reservation_status", [status.value for status in ReservationStatus]),
            name="ck_payments_reservation_status_valid",
        ),
        CheckConstraint(RESERVATION_COHERENCE_SQL, name="ck_payments_reservation_coherence"),
        CheckConstraint(
            "review_required = false OR review_reason IS NOT NULL", name="ck_payments_review_reason"
        ),
        CheckConstraint(
            "review_reason IS NULL OR "
            + sql_in("review_reason", [reason.value for reason in ReviewReason]),
            name="ck_payments_review_reason_valid",
        ),
        CheckConstraint(
            "review_resolution IS NULL OR "
            + sql_in("review_resolution", [resolution.value for resolution in ReviewResolution]),
            name="ck_payments_review_resolution_valid",
        ),
        Index("ix_payments_event_id_status_created_at", "event_id", "status", "created_at"),
        Index("ix_payments_reservation_status_expires_at", "reservation_status", "expires_at"),
        Index("ix_payments_review_required_review_opened_at", "review_required", "review_opened_at"),
        # Accent/case-insensitive partial search `q` (contracts.md §7.9).
        Index(
            "ix_payments_buyer_name_trgm",
            func.lower(func.immutable_unaccent(text("buyer_name"))).label("buyer_name_search"),
            postgresql_using="gin",
            postgresql_ops={"buyer_name_search": "gin_trgm_ops"},
        ),
        Index(
            "ix_payments_buyer_lastname_trgm",
            func.lower(func.immutable_unaccent(text("buyer_lastname"))).label("buyer_lastname_search"),
            postgresql_using="gin",
            postgresql_ops={"buyer_lastname_search": "gin_trgm_ops"},
        ),
    )
