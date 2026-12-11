"""``events`` table (data-model.md §3.1)."""

from __future__ import annotations

import uuid
from datetime import date, datetime, time
from decimal import Decimal
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    CHAR,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Index,
    Integer,
    String,
    Text,
    Time,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base
from ._types import MONEY, sql_in


class SalesStatus(StrEnum):
    DRAFT = "draft"
    SCHEDULED = "scheduled"
    ON_SALE = "on_sale"
    PAUSED = "paused"
    CLOSED = "closed"
    CANCELLED = "cancelled"


class OccurrenceStatus(StrEnum):
    """Whether the event takes place (D-06); independent from ``SalesStatus``."""

    SCHEDULED = "scheduled"
    SUSPENDED = "suspended"
    POSTPONED = "postponed"


SLUG_PATTERN = r"^[a-z0-9]+(-[a-z0-9]+)*$"
DEFAULT_TIMEZONE = "America/Argentina/Buenos_Aires"


class Event(Base):
    __tablename__ = "events"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(80), nullable=False)
    name: Mapped[str | None] = mapped_column(String(160))
    short_description: Mapped[str | None] = mapped_column(String(280))
    description: Mapped[str | None] = mapped_column(Text)
    event_date: Mapped[date | None] = mapped_column(Date)
    start_time: Mapped[time | None] = mapped_column(Time)
    timezone: Mapped[str] = mapped_column(
        String(64), nullable=False, server_default=text(f"'{DEFAULT_TIMEZONE}'")
    )
    venue_name: Mapped[str | None] = mapped_column(String(255))
    venue_address: Mapped[str | None] = mapped_column(String(255))
    city: Mapped[str | None] = mapped_column(String(120))
    capacity: Mapped[int | None] = mapped_column(Integer)
    reserved_quantity: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    sold_quantity: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    price: Mapped[Decimal | None] = mapped_column(MONEY)
    currency: Mapped[str] = mapped_column(CHAR(3), nullable=False, server_default=text("'ARS'"))
    max_tickets_per_purchase: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("5")
    )
    sales_status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=text("'draft'")
    )
    occurrence_status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=text("'scheduled'")
    )
    is_published: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    validation_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    sale_starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sale_ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    hero_image_url: Mapped[str | None] = mapped_column(Text)
    theme_config: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    terms_text: Mapped[str | None] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        UniqueConstraint("slug", name="uq_events_slug"),
        CheckConstraint(f"slug ~ '{SLUG_PATTERN}'", name="ck_events_slug_format"),
        CheckConstraint("price IS NULL OR price > 0", name="ck_events_price_positive"),
        CheckConstraint(
            "max_tickets_per_purchase BETWEEN 1 AND 20", name="ck_events_max_tickets_range"
        ),
        CheckConstraint("capacity IS NULL OR capacity > 0", name="ck_events_capacity_positive"),
        CheckConstraint("reserved_quantity >= 0", name="ck_events_reserved_non_negative"),
        CheckConstraint("sold_quantity >= 0", name="ck_events_sold_non_negative"),
        CheckConstraint(
            "capacity IS NULL OR reserved_quantity + sold_quantity <= capacity",
            name="ck_events_capacity_invariant",
        ),
        CheckConstraint(
            sql_in("sales_status", [status.value for status in SalesStatus]),
            name="ck_events_sales_status_valid",
        ),
        CheckConstraint(
            sql_in("occurrence_status", [status.value for status in OccurrenceStatus]),
            name="ck_events_occurrence_status_valid",
        ),
        CheckConstraint(
            "sale_starts_at IS NULL OR sale_ends_at IS NULL OR sale_starts_at < sale_ends_at",
            name="ck_events_sale_window",
        ),
        CheckConstraint(
            "NOT is_published OR ("
            "name IS NOT NULL AND btrim(name) <> '' "
            "AND btrim(slug) <> '' "
            "AND venue_name IS NOT NULL AND btrim(venue_name) <> '' "
            "AND (event_date IS NOT NULL OR occurrence_status <> 'scheduled') "
            "AND start_time IS NOT NULL "
            "AND capacity IS NOT NULL AND price IS NOT NULL AND price > 0)",
            name="ck_events_published_requires_data",
        ),
        CheckConstraint(
            "sales_status NOT IN ('scheduled', 'on_sale', 'paused') OR is_published",
            name="ck_events_on_sale_requires_published",
        ),
        Index("ix_events_is_published_sales_status", "is_published", "sales_status"),
        Index("ix_events_event_date", "event_date"),
    )
