"""Until when a ticket of an event gives access (D-16, P-04).

The owner decided (2026-12-11) that the private link works until the *end of the day
after* ``event_date`` in the event time zone, so a night event never loses its QR after
midnight. An event without a date (postponed, to be confirmed) never ends. Purchases use
the same instant: a ticket whose link is already dead is never sold.
"""

from __future__ import annotations

from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import ColumnElement, DateTime, and_, cast, func

from ..models import Event

# First day without access, counted from ``event_date``.
DAYS_UNTIL_ACCESS_ENDS = 2


def access_ends_at(event: Event) -> datetime | None:
    """First instant (UTC) without access, or ``None`` while the date is to be confirmed."""
    if event.event_date is None:
        return None
    last = event.event_date + timedelta(days=DAYS_UNTIL_ACCESS_ENDS)
    return datetime.combine(last, time.min, tzinfo=ZoneInfo(event.timezone)).astimezone(UTC)


def access_ended(event: Event, now: datetime) -> bool:
    ends_at = access_ends_at(event)
    return ends_at is not None and now >= ends_at


def sellable_date_condition(now: datetime) -> ColumnElement[bool]:
    """SQL twin of ``access_ends_at`` for the atomic reservation: dated and not ended."""
    ends_at = func.timezone(
        Event.timezone, cast(Event.event_date + DAYS_UNTIL_ACCESS_ENDS, DateTime(timezone=False))
    )
    return and_(Event.event_date.is_not(None), ends_at > now)
