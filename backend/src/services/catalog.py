"""Event catalog service (T019; contracts.md §1.8, §2.2, §7.1; FR-014, FR-022, FR-122).

* Public reads only return published events; a draft and a missing event are both
  ``404 NOT_FOUND`` without distinction (FR-122, SC-023).
* Administrative reads return every event, drafts included, with column names.
* ``available = capacity - reserved_quantity - sold_quantity`` (B-04); "sold out" is
  derived (``available = 0``) and never persisted.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..api.errors import ApiError
from ..models import Event
from ..schemas import format_money
from .event_access import refund_requests_open

# Visual theme keys that may be configured and exposed publicly (contracts.md §1.8
# "subconjunto permitido"). Values are hex colours ``#RRGGBB``.
THEME_KEYS: tuple[str, ...] = ("primary_color", "accent_color", "background_color", "text_color")
THEME_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def not_found() -> ApiError:
    return ApiError("NOT_FOUND", 404, "Resource not found")


def available_quantity(event: Event) -> int | None:
    if event.capacity is None:
        return None
    return event.capacity - (event.reserved_quantity or 0) - (event.sold_quantity or 0)


def get_public_event(db: Session, slug: str) -> Event:
    event = db.scalars(
        select(Event)
        .where(Event.slug == slug, Event.is_published.is_(True))
        .execution_options(populate_existing=True)
    ).first()
    if event is None:
        raise not_found()
    return event


def list_public_events(
    db: Session, *, limit: int, offset: int, sales_status: str | None = None
) -> tuple[list[Event], int]:
    """Published events ordered by date (contracts.md §2.1; T080)."""
    conditions = [Event.is_published.is_(True)]
    if sales_status is not None:
        conditions.append(Event.sales_status == sales_status)
    total = db.scalar(select(func.count()).select_from(Event).where(*conditions)) or 0
    items = db.scalars(
        select(Event)
        .where(*conditions)
        .order_by(Event.event_date.asc().nulls_last(), Event.start_time.asc().nulls_last(), Event.slug)
        .limit(limit)
        .offset(offset)
        .execution_options(populate_existing=True)
    ).all()
    return list(items), total


def get_admin_event(db: Session, slug: str, *, for_update: bool = False) -> Event:
    # populate_existing: counters change through conditional UPDATEs outside the ORM.
    query = select(Event).where(Event.slug == slug).execution_options(populate_existing=True)
    if for_update:
        query = query.with_for_update()
    event = db.scalars(query).first()
    if event is None:
        raise not_found()
    return event


def list_admin_events(db: Session, *, limit: int, offset: int) -> tuple[list[Event], int]:
    total = db.scalar(select(func.count()).select_from(Event)) or 0
    items = db.scalars(
        select(Event)
        .order_by(Event.created_at.desc(), Event.slug)
        .limit(limit)
        .offset(offset)
        .execution_options(populate_existing=True)
    ).all()
    return list(items), total


# --- Serialization ----------------------------------------------------------------


def format_timestamp(value: datetime | None) -> str | None:
    """Technical timestamps: ISO 8601 UTC with ``Z`` suffix (contracts.md §1.1)."""
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _iso(value: Any) -> str | None:
    return value.isoformat() if value is not None else None


def public_theme(theme_config: dict[str, Any] | None) -> dict[str, Any] | None:
    if not theme_config:
        return None
    theme = {key: theme_config[key] for key in THEME_KEYS if key in theme_config}
    return theme or None


def public_event_summary(event: Event) -> dict[str, Any]:
    """Listing fields of contracts.md §2.1 (no description, theme nor terms)."""
    view = public_event_view(event)
    for key in ("description", "theme", "terms_text"):
        view.pop(key)
    return view


def public_event_view(event: Event) -> dict[str, Any]:
    """Fields of contracts.md §2.1 plus ``description``, ``theme`` and ``terms_text``."""
    available = available_quantity(event)
    return {
        "slug": event.slug,
        "name": event.name,
        "short_description": event.short_description,
        "description": event.description,
        "event_date": _iso(event.event_date),
        "start_time": _iso(event.start_time),
        "timezone": event.timezone,
        "venue": {"name": event.venue_name, "address": event.venue_address, "city": event.city},
        "price": format_money(event.price) if event.price is not None else None,
        "currency": event.currency,
        "available": available,
        "sold_out": available == 0,
        "max_tickets_per_purchase": event.max_tickets_per_purchase,
        "sales_status": event.sales_status,
        "occurrence_status": event.occurrence_status,
        "sale_starts_at": format_timestamp(event.sale_starts_at),
        "sale_ends_at": format_timestamp(event.sale_ends_at),
        "hero_image_url": event.hero_image_url,
        "theme": public_theme(event.theme_config),
        "terms_text": event.terms_text,
        "refund_requests_open": refund_requests_open(event, datetime.now(UTC)),
    }


def admin_event_view(event: Event) -> dict[str, Any]:
    """Complete event with column names (contracts.md §7.1) plus derived ``available``."""
    return {
        "id": str(event.id),
        "slug": event.slug,
        "name": event.name,
        "short_description": event.short_description,
        "description": event.description,
        "event_date": _iso(event.event_date),
        "start_time": _iso(event.start_time),
        "timezone": event.timezone,
        "venue_name": event.venue_name,
        "venue_address": event.venue_address,
        "city": event.city,
        "capacity": event.capacity,
        "reserved_quantity": event.reserved_quantity,
        "sold_quantity": event.sold_quantity,
        "available": available_quantity(event),
        "price": format_money(event.price) if event.price is not None else None,
        "currency": event.currency,
        "max_tickets_per_purchase": event.max_tickets_per_purchase,
        "sales_status": event.sales_status,
        "occurrence_status": event.occurrence_status,
        "is_published": event.is_published,
        "validation_enabled": event.validation_enabled,
        "sale_starts_at": format_timestamp(event.sale_starts_at),
        "sale_ends_at": format_timestamp(event.sale_ends_at),
        "hero_image_url": event.hero_image_url,
        "theme_config": event.theme_config,
        "terms_text": event.terms_text,
        "version": event.version,
        "created_at": format_timestamp(event.created_at),
        "updated_at": format_timestamp(event.updated_at),
    }
