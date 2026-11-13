"""``payment_events`` table (data-model.md §3.7). Insert-only history."""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, ForeignKey, Index, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base


class PaymentEventSource(StrEnum):
    WEBHOOK = "webhook"
    RECONCILIATION = "reconciliation"
    RECONCILIATION_SWEEP = "reconciliation_sweep"
    EXPIRATION = "expiration"
    ADMIN = "admin"
    SYSTEM = "system"


class PaymentEvent(Base):
    __tablename__ = "payment_events"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    payment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("payments.id", ondelete="RESTRICT"), nullable=False
    )
    from_status: Mapped[str | None] = mapped_column(String(24))
    to_status: Mapped[str] = mapped_column(String(24), nullable=False)
    provider_status: Mapped[str | None] = mapped_column(String(30))
    merchant_payment_id: Mapped[str | None] = mapped_column(String(255))
    source: Mapped[str] = mapped_column(String(30), nullable=False)
    actor_label: Mapped[str | None] = mapped_column(String(80))
    reason: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        Index("ix_payment_events_payment_id_created_at", "payment_id", "created_at"),
    )
