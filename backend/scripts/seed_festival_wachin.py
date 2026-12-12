"""Seed the "Festival Wachín" event with its definitive data (idempotent).

The multi-event schema ships without seed data (migration 0001). This script creates
and publishes the Festival Wachín event so it appears in the public catalog and on its
festival page. Definitive data given by the owner on 2026-12-12: 27 February 2027,
capacity 100, price 8000 ARS, and sales opened by hand from the admin panel (the event
is published with ``sales_status = 'scheduled'`` and no sale window).

Usage (from the repository root, so the root ``.env`` is loaded)::

    $env:PYTHONPATH = "backend"
    .venv\\Scripts\\python.exe backend\\scripts\\seed_festival_wachin.py

Running it again is safe. An existing event without buyers is moved to the definitive
data (audited as ``event.update``); an event that already sold or reserved tickets is
never rewritten: change it from the admin panel instead.
"""

from __future__ import annotations

import sys
from datetime import date, time
from decimal import Decimal
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import func, select, update  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from src.database import get_sessionmaker  # noqa: E402
from src.models import Event  # noqa: E402
from src.services.audit import record_event_change  # noqa: E402

SLUG = "festival-wachin"
ACTOR = "seed"
REASON = "Seed Festival Wachín event"
UPDATE_REASON = "Definitive event data (owner, 2026-12-12)"

DEFINITIVE: dict[str, Any] = {
    "event_date": date(2027, 2, 27),
    "capacity": 100,
    "price": Decimal("8000.00"),
    "sales_status": "scheduled",
    "sale_starts_at": None,
    "sale_ends_at": None,
}


class SeedRefused(RuntimeError):
    """The event already has buyers, so the seed must not rewrite it."""


def seed(db: Session) -> str:
    """Create or align the event; returns ``created``, ``updated`` or ``unchanged``."""
    existing = db.scalar(select(Event).where(Event.slug == SLUG).with_for_update())
    if existing is None:
        _create(db)
        return "created"
    before = {field: getattr(existing, field) for field in DEFINITIVE}
    if before == DEFINITIVE and existing.is_published:
        return "unchanged"
    if existing.sold_quantity or existing.reserved_quantity:
        raise SeedRefused(
            f"Event '{SLUG}' already has {existing.sold_quantity} sold and "
            f"{existing.reserved_quantity} reserved tickets; change it from the admin panel."
        )
    changes = {**DEFINITIVE, "is_published": True}
    db.execute(
        update(Event)
        .where(Event.id == existing.id)
        .values(**changes, version=Event.version + 1, updated_at=func.now())
    )
    record_event_change(
        db,
        event_id=existing.id,
        actor_label=ACTOR,
        action="event.update",
        reason=UPDATE_REASON,
        before={**before, "is_published": existing.is_published},
        after=changes,
    )
    db.expire(existing)
    return "updated"


def _create(db: Session) -> None:
    event = Event(
        slug=SLUG,
        name="Festival Wachín",
        short_description="Paz · Amor · Buena música",
        description="Paz · Amor · Buena música. El festival de tu corazón, bebé.",
        start_time=time(16, 0),
        venue_name="Villa Amelia",
        max_tickets_per_purchase=5,
        is_published=True,
        **DEFINITIVE,
    )
    db.add(event)
    db.flush()
    record_event_change(
        db,
        event_id=event.id,
        actor_label=ACTOR,
        action="event.create",
        reason=REASON,
        before=None,
        after={
            "slug": event.slug,
            "name": event.name,
            "start_time": event.start_time,
            "venue_name": event.venue_name,
            "is_published": event.is_published,
            **DEFINITIVE,
        },
    )


def main() -> int:
    with get_sessionmaker()() as db:
        try:
            outcome = seed(db)
        except SeedRefused as exc:
            print(str(exc))
            return 1
        db.commit()
    messages = {
        "created": f"Created and published event '{SLUG}' (sales opened by hand from the panel).",
        "updated": f"Moved event '{SLUG}' to the definitive data (sales opened by hand from the panel).",
        "unchanged": f"Event '{SLUG}' already has the definitive data; nothing to do.",
    }
    print(messages[outcome])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
