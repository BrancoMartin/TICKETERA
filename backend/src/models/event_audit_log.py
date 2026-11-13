"""``event_audit_log`` table (data-model.md §3.8). Insert-only audit trail.

``event_id`` is nullable only for authentication actions (``admin.login``,
``admin.logout``), which do not belong to an event.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base

AUTHENTICATION_ACTIONS = ("admin.login", "admin.logout")


class EventAuditLog(Base):
    __tablename__ = "event_audit_log"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("events.id", ondelete="RESTRICT")
    )
    actor_label: Mapped[str] = mapped_column(String(80), nullable=False)
    action: Mapped[str] = mapped_column(String(60), nullable=False)
    before: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    after: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    reason: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint(
            "event_id IS NOT NULL OR action IN ('admin.login', 'admin.logout')",
            name="ck_event_audit_log_event_required",
        ),
        Index("ix_event_audit_log_event_id_created_at", "event_id", "created_at"),
    )
