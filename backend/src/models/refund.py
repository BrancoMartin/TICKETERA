"""``refunds`` and ``refund_links`` tables (S1, S2; A1, A8; migration 0004).

* ``refunds``: one row per payment (``UNIQUE (payment_id)``), the queue the worker uses to
  ask Mercado Pago for the money back. ``pending -> submitted -> completed | failed``;
  ``attempts``/``next_attempt_at`` hold the backoff and ``locked_until`` the lease. The row
  ``id`` is the ``X-Idempotency-Key`` of the provider call.
* ``refund_links``: the latest confirmation link of a purchase (``UNIQUE (payment_id)``).
  Only the SHA-256 of the token is stored; the token itself only travels in the email.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import (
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
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base
from ._types import MONEY, sql_in


class RefundStatus(StrEnum):
    PENDING = "pending"
    SUBMITTED = "submitted"
    COMPLETED = "completed"
    FAILED = "failed"


class RefundOrigin(StrEnum):
    EVENT_CANCELLED = "event_cancelled"
    BUYER_REQUEST = "buyer_request"


class Refund(Base):
    __tablename__ = "refunds"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    payment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("payments.id", ondelete="RESTRICT"), nullable=False
    )
    event_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("events.id", ondelete="RESTRICT"), nullable=False
    )
    origin: Mapped[str] = mapped_column(String(20), nullable=False)
    amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'pending'"))
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    provider_refund_id: Mapped[str | None] = mapped_column(String(64))
    last_error_code: Mapped[str | None] = mapped_column(String(60))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        UniqueConstraint("payment_id", name="uq_refunds_payment_id"),
        CheckConstraint(
            sql_in("origin", [origin.value for origin in RefundOrigin]), name="ck_refunds_origin_valid"
        ),
        CheckConstraint(
            sql_in("status", [status.value for status in RefundStatus]), name="ck_refunds_status_valid"
        ),
        CheckConstraint("amount > 0", name="ck_refunds_amount_positive"),
        CheckConstraint("attempts >= 0", name="ck_refunds_attempts"),
        Index("ix_refunds_status_next_attempt_at", "status", "next_attempt_at"),
        Index("ix_refunds_event_id_status", "event_id", "status"),
    )


class RefundLink(Base):
    __tablename__ = "refund_links"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    payment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("payments.id", ondelete="RESTRICT"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        UniqueConstraint("payment_id", name="uq_refund_links_payment_id"),
        UniqueConstraint("token_hash", name="uq_refund_links_token_hash"),
        CheckConstraint("token_hash ~ '^[0-9a-f]{64}$'", name="ck_refund_links_token_hash_format"),
    )
