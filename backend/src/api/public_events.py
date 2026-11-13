"""Public event detail (contracts.md §2.2; T026). The listing (§2.1) is T080.

Unpublished and missing events both answer ``404 NOT_FOUND`` (FR-122, SC-023);
internal fields (capacity counters, ``version``, ``validation_enabled``, ``id``)
are never exposed.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_db
from ..services.catalog import get_public_event, public_event_view

router = APIRouter(prefix="/v1/events", tags=["events"])


@router.get("/{slug}")
def event_detail(slug: str, db: Session = Depends(get_db)) -> dict:
    return public_event_view(get_public_event(db, slug))
