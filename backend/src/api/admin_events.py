"""Administrative events API (contracts.md §7.1-§7.5, §7.7-§7.9, §7.11; T024, T100, T110).

``GET /v1/admin/events`` and ``POST /v1/admin/events`` are not in contracts.md §7:
they close an SDD gap (the owner must load the initial event from the panel,
data-model.md §3.1 "Base nueva", plan.md, T015) and follow §7 conventions
(session, ``reason``, audit, ``422 INVALID_EVENT_DATA``).
"""

from __future__ import annotations

from datetime import date, datetime, time
from typing import Any, Literal

from fastapi import APIRouter, Depends, Header, Query
from pydantic import BaseModel, ConfigDict, StrictBool
from sqlalchemy.orm import Session

from ..config import Settings
from ..database import get_db
from ..models import PaymentStatus
from ..schemas import Money
from ..services import event_admin
from ..services.audit import list_event_audit
from ..services.buyers import BuyerFilters, list_buyers
from ..services.capacity import capacity_report
from ..services.catalog import (
    admin_event_view,
    format_timestamp,
    get_admin_event,
    list_admin_events,
)
from ..services.refund_queue import refund_summary
from .deps import AdminPrincipal, app_settings, require_admin
from .errors import ApiError

router = APIRouter(prefix="/v1/admin/events", tags=["admin-events"])


class EventFields(BaseModel):
    """Editable fields (contracts.md §7.2). Unknown or protected fields -> 400."""

    model_config = ConfigDict(extra="forbid")

    slug: str | None = None
    name: str | None = None
    short_description: str | None = None
    description: str | None = None
    event_date: date | None = None
    start_time: time | None = None
    timezone: str | None = None
    venue_name: str | None = None
    venue_address: str | None = None
    city: str | None = None
    capacity: int | None = None
    price: Money | None = None
    currency: str | None = None
    max_tickets_per_purchase: int | None = None
    sale_starts_at: datetime | None = None
    sale_ends_at: datetime | None = None
    hero_image_url: str | None = None
    theme_config: dict[str, Any] | None = None
    terms_text: str | None = None
    reason: str | None = None

    def provided(self) -> dict[str, Any]:
        return {name: getattr(self, name) for name in self.model_fields_set if name != "reason"}


class EventCreate(EventFields):
    slug: str  # type: ignore[assignment]


class ReasonBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str | None = None


class SalesBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal["schedule", "open", "pause", "resume", "close", "cancel"]
    reason: str | None = None
    confirm: StrictBool = False


class ValidationBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: StrictBool
    reason: str | None = None


class OccurrenceBody(BaseModel):
    """``event_date``/``start_time`` carry the new schedule of a postponed event."""

    model_config = ConfigDict(extra="forbid")

    occurrence_status: str
    event_date: date | None = None
    start_time: time | None = None
    reason: str | None = None

    def schedule(self) -> dict[str, date | time | None]:
        return {
            name: getattr(self, name)
            for name in ("event_date", "start_time")
            if name in self.model_fields_set
        }


def parse_if_match(value: str | None, *, required: bool) -> int | None:
    """``If-Match: <version>`` (also accepts ``"3"`` and ``W/"3"``)."""
    if value is None:
        if required:
            raise ApiError(
                "BAD_REQUEST", 400, "The If-Match header is required", details={"header": "If-Match"}
            )
        return None
    token = value.strip()
    if token.startswith("W/"):
        token = token[2:]
    token = token.strip('"')
    if not token.isdigit():
        raise ApiError("BAD_REQUEST", 400, "Invalid If-Match header", details={"header": "If-Match"})
    return int(token)


def _state_response(event, changed: bool) -> dict[str, Any]:
    return {**admin_event_view(event), "changed": changed}


@router.get("")
def list_events(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    principal: AdminPrincipal = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    items, total = list_admin_events(db, limit=limit, offset=offset)
    return {
        "items": [admin_event_view(event) for event in items],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.post("", status_code=201)
def create_event(
    body: EventCreate,
    principal: AdminPrincipal = Depends(require_admin),
    db: Session = Depends(get_db),
    settings: Settings = Depends(app_settings),
) -> dict:
    event = event_admin.create_event(
        db,
        fields=body.provided(),
        reason=body.reason,
        actor_label=principal.actor_label,
        default_max_tickets=settings.MAX_TICKETS_PER_PURCHASE,
    )
    db.commit()
    return admin_event_view(event)


@router.get("/{slug}")
def get_event(
    slug: str,
    principal: AdminPrincipal = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    event = get_admin_event(db, slug)
    return {**admin_event_view(event), "refund_summary": refund_summary(db, event.id)}


@router.patch("/{slug}")
def patch_event(
    slug: str,
    body: EventFields,
    if_match: str | None = Header(None, alias="If-Match"),
    principal: AdminPrincipal = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    get_admin_event(db, slug)  # 404 before header/reason checks
    version = parse_if_match(if_match, required=True)
    event = event_admin.update_event(
        db,
        slug,
        if_match=version,  # type: ignore[arg-type]
        fields=body.provided(),
        reason=body.reason,
        actor_label=principal.actor_label,
    )
    db.commit()
    return admin_event_view(event)


@router.post("/{slug}/publish")
def publish_event(
    slug: str,
    body: ReasonBody | None = None,
    if_match: str | None = Header(None, alias="If-Match"),
    principal: AdminPrincipal = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    get_admin_event(db, slug)
    version = parse_if_match(if_match, required=True)
    event, changed = event_admin.publish_event(
        db,
        slug,
        if_match=version,  # type: ignore[arg-type]
        reason=body.reason if body else None,
        actor_label=principal.actor_label,
    )
    db.commit()
    return _state_response(event, changed)


@router.post("/{slug}/unpublish")
def unpublish_event(
    slug: str,
    body: ReasonBody | None = None,
    if_match: str | None = Header(None, alias="If-Match"),
    principal: AdminPrincipal = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    get_admin_event(db, slug)
    version = parse_if_match(if_match, required=True)
    event, changed = event_admin.unpublish_event(
        db,
        slug,
        if_match=version,  # type: ignore[arg-type]
        reason=body.reason if body else None,
        actor_label=principal.actor_label,
    )
    db.commit()
    return _state_response(event, changed)


@router.post("/{slug}/sales")
def change_sales(
    slug: str,
    body: SalesBody,
    if_match: str | None = Header(None, alias="If-Match"),
    principal: AdminPrincipal = Depends(require_admin),
    db: Session = Depends(get_db),
    settings: Settings = Depends(app_settings),
) -> dict:
    event, changed = event_admin.change_sales_status(
        db,
        slug,
        action=body.action,
        reason=body.reason,
        confirm=body.confirm,
        if_match=parse_if_match(if_match, required=False),
        actor_label=principal.actor_label,
        settings=settings,
    )
    db.commit()
    return _state_response(event, changed)


@router.post("/{slug}/validation")
def change_validation(
    slug: str,
    body: ValidationBody,
    if_match: str | None = Header(None, alias="If-Match"),
    principal: AdminPrincipal = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    event, changed = event_admin.set_validation_enabled(
        db,
        slug,
        enabled=body.enabled,
        reason=body.reason,
        if_match=parse_if_match(if_match, required=False),
        actor_label=principal.actor_label,
    )
    db.commit()
    return _state_response(event, changed)


@router.post("/{slug}/occurrence")
def change_occurrence(
    slug: str,
    body: OccurrenceBody,
    if_match: str | None = Header(None, alias="If-Match"),
    principal: AdminPrincipal = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    get_admin_event(db, slug)
    version = parse_if_match(if_match, required=True)
    event, changed = event_admin.set_occurrence_status(
        db,
        slug,
        target=body.occurrence_status,
        schedule=body.schedule(),
        reason=body.reason,
        if_match=version,  # type: ignore[arg-type]
        actor_label=principal.actor_label,
    )
    db.commit()
    return _state_response(event, changed)


@router.get("/{slug}/audit")
def event_audit(
    slug: str,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    action: str | None = Query(None, max_length=60),
    created_from: datetime | None = Query(None, alias="from"),
    created_to: datetime | None = Query(None, alias="to"),
    principal: AdminPrincipal = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    event = get_admin_event(db, slug)
    items, total = list_event_audit(
        db,
        event.id,
        limit=limit,
        offset=offset,
        action=action,
        created_from=created_from,
        created_to=created_to,
    )
    return {
        "items": [
            {
                "id": str(item.id),
                "actor_label": item.actor_label,
                "action": item.action,
                "before": item.before,
                "after": item.after,
                "reason": item.reason,
                "created_at": format_timestamp(item.created_at),
            }
            for item in items
        ],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/{slug}/buyers")
def event_buyers(
    slug: str,
    limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0),
    payment_status: PaymentStatus | None = Query(None),
    q: str | None = Query(None, max_length=254),
    reveal_email: bool = Query(False),
    reason: str | None = Query(None),
    principal: AdminPrincipal = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    event = get_admin_event(db, slug)
    items, total = list_buyers(
        db,
        event,
        BuyerFilters(
            payment_status=payment_status.value if payment_status else None,
            query=q,
            reveal_email=reveal_email,
            reason=reason,
        ),
        actor_label=principal.actor_label,
        limit=limit,
        offset=offset,
    )
    db.commit()
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.get("/{slug}/capacity")
def event_capacity(
    slug: str,
    principal: AdminPrincipal = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    return capacity_report(db, get_admin_event(db, slug))
