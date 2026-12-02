"""Seed the "Festival Wachín" event into the database (idempotent).

The multi-event schema ships without seed data (migration 0001). This script creates
and publishes the original Festival Wachín event so it appears in the public catalog
and on its festival page.

Usage (from the repository root, so the root ``.env`` is loaded)::

    $env:PYTHONPATH = "backend"
    .venv\\Scripts\\python.exe backend\\scripts\\seed_festival_wachin.py

Running it again is safe: if the event already exists it does nothing.
"""

from __future__ import annotations

import sys
from datetime import date, time
from decimal import Decimal
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select  # noqa: E402

from src.database import get_sessionmaker  # noqa: E402
from src.models import Event  # noqa: E402
from src.services.audit import record_event_change  # noqa: E402

SLUG = "festival-wachin"
ACTOR = "seed"
REASON = "Seed Festival Wachín event"


def main() -> int:
    with get_sessionmaker()() as db:
        existing = db.scalar(select(Event).where(Event.slug == SLUG))
        if existing is not None:
            print(f"Event '{SLUG}' already exists (version {existing.version}); nothing to do.")
            return 0

        event = Event(
            slug=SLUG,
            name="Festival Wachín",
            short_description="Paz · Amor · Buena música",
            description="Paz · Amor · Buena música. El festival de tu corazón, bebé.",
            event_date=date(2026, 11, 7),
            start_time=time(16, 0),
            venue_name="Villa Amelia",
            capacity=150,
            price=Decimal("7000.00"),
            max_tickets_per_purchase=5,
            sales_status="on_sale",
            is_published=True,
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
                "event_date": event.event_date,
                "start_time": event.start_time,
                "venue_name": event.venue_name,
                "capacity": event.capacity,
                "price": event.price,
                "sales_status": event.sales_status,
                "is_published": event.is_published,
            },
        )
        db.commit()
        print(f"Created and published event '{SLUG}'.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
