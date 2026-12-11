"""Scanner API (contracts.md §6; T060, T061).

Authenticated with ``Authorization: Bearer <SCANNER_SECRET>``; the administrative
session does not open these routes. Every validation needs the event in the path.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from ..config import Settings
from ..database import get_db
from ..services import admin_auth
from ..services.entry import MESSAGES, EntryResult, ticket_ref, validate_entry
from .deps import app_settings, enforce_limit
from .errors import ApiError

router = APIRouter(tags=["scanner"])

NO_STORE = {"Cache-Control": "no-store", "Pragma": "no-cache"}


def require_scanner(request: Request, settings: Settings = Depends(app_settings)) -> None:
    if not admin_auth.is_scanner_credential(settings, request.headers.get("authorization")):
        raise ApiError("UNAUTHORIZED", 401, "Authentication required")
    enforce_limit(request, "scanner", "scanner", settings.RATE_LIMIT_SCANNER)


def _view(result: EntryResult) -> dict[str, Any]:
    view: dict[str, Any] = {
        "valid": result.valid,
        "reason": result.reason,
        "event": {"slug": result.event_slug, "name": result.event_name},
        "message": MESSAGES[result.reason],
    }
    if result.ticket_id is not None:
        view["ticket_status"] = result.ticket_status
        view["ticket_ref"] = ticket_ref(result.ticket_id)
    return view


@router.post("/v1/events/{event_slug}/tickets/{qr_token}/validate", dependencies=[Depends(require_scanner)])
def validate_ticket(event_slug: str, qr_token: str, db: Session = Depends(get_db)) -> JSONResponse:
    result = validate_entry(db, event_slug, qr_token)
    db.commit()
    status_code = 404 if result.reason == "NOT_FOUND" else 200
    return JSONResponse(status_code=status_code, content=_view(result), headers=NO_STORE)


@router.post("/v1/tickets/{qr_token}/validate")
def refuse_validation_without_event(qr_token: str) -> None:  # noqa: ARG001
    """Contract §6.2: this route never reads nor consumes a ticket."""
    raise ApiError("EVENT_CONTEXT_REQUIRED", 409, "The validation requires the event in the route")
