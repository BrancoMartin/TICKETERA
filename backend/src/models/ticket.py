"""``tickets`` table (data-model.md §3.4).

``ticket.event_id = payment.event_id`` is enforced by the trigger
``trg_tickets_event_matches_payment`` created in the initial migration (PostgreSQL
has no cross-table CHECK); it fails with constraint name
``ck_tickets_event_matches_payment``.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base
from ._types import sql_in


class TicketStatus(StrEnum):
    ACTIVE = "active"
    USED = "used"
    CANCELLED = "cancelled"


class Ticket(Base):
    __tablename__ = "tickets"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    payment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("payments.id", ondelete="RESTRICT"), nullable=False
    )
    event_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("events.id", ondelete="RESTRICT"), nullable=False
    )
    ticket_sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    access_token: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False, default=uuid.uuid4
    )
    qr_token: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, default=uuid.uuid4)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'active'"))
    capacity_released: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    cancellation_reason: Mapped[str | None] = mapped_column(String(255))
    buyer_name: Mapped[str] = mapped_column(String(100), nullable=False)
    buyer_lastname: Mapped[str] = mapped_column(String(100), nullable=False)
    buyer_email: Mapped[str] = mapped_column(String(254), nullable=False)
    companion_name: Mapped[str | None] = mapped_column(String(100))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        UniqueConstraint("payment_id", "ticket_sequence", name="uq_tickets_payment_id_ticket_sequence"),
        UniqueConstraint("access_token", name="uq_tickets_access_token"),
        UniqueConstraint("qr_token", name="uq_tickets_qr_token"),
        CheckConstraint(
            sql_in("status", [status.value for status in TicketStatus]),
            name="ck_tickets_status_valid",
        ),
        CheckConstraint("ticket_sequence > 0", name="ck_tickets_sequence_positive"),
        CheckConstraint(
            "used_at IS NULL OR status IN ('used', 'cancelled')", name="ck_tickets_used_at"
        ),
        CheckConstraint(
            "cancelled_at IS NULL OR status = 'cancelled'", name="ck_tickets_cancelled_at"
        ),
        CheckConstraint(
            "capacity_released = false OR status = 'cancelled'", name="ck_tickets_capacity_released"
        ),
    )
