"""Public event catalog: listing (contracts.md §2.1; T080) and detail (§2.2; T026).

Unpublished and missing events both answer ``404 NOT_FOUND`` (FR-122, SC-023);
internal fields (capacity counters, ``version``, ``validation_enabled``, ``id``)
are never exposed.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..services.catalog import (
    get_public_event,
    list_public_events,
    public_event_summary,
    public_event_view,
)

router = APIRouter(prefix="/v1/events", tags=["events"])


@router.get("")
def event_listing(
    limit: int = Query(20, ge=1, le=50),
    offset: int = Query(0, ge=0),
    sales_status: Literal["on_sale", "paused", "closed"] | None = Query(None),
    db: Session = Depends(get_db),
) -> dict:
    items, total = list_public_events(db, limit=limit, offset=offset, sales_status=sales_status)
    return {
        "items": [public_event_summary(event) for event in items],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/{slug}")
def event_detail(slug: str, db: Session = Depends(get_db)) -> dict:
    return public_event_view(get_public_event(db, slug))
