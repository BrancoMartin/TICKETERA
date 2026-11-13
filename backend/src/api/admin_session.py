"""Administrative session endpoints (contracts.md §7.10, D-11).

Login and logout are audited as ``admin.login``/``admin.logout`` with ``event_id``
null and reason ``authentication``. Failed logins are not audited (no actor) and are
logged without any credential material.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from ..config import Settings
from ..database import get_db
from ..services import admin_auth
from ..services.audit import record_auth_event
from ..services.catalog import format_timestamp
from .deps import (
    AdminPrincipal,
    app_settings,
    clear_session_cookie,
    forbid_scanner_credential,
    require_admin,
    set_session_cookie,
)
from .errors import ApiError

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1/admin/session", tags=["admin-session"])


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str = Field(min_length=1, max_length=256)
    password: str = Field(min_length=1, max_length=1024)


@router.post("")
def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(app_settings),
) -> dict:
    forbid_scanner_credential(request, settings)
    actor = admin_auth.authenticate(settings, body.username, body.password)
    if actor is None:
        logger.info("Administrative login rejected")
        raise ApiError("INVALID_CREDENTIALS", 401, "Invalid credentials")
    now = datetime.now(UTC)
    claims = admin_auth.new_claims(settings, now)
    record_auth_event(db, actor_label=actor, action="admin.login")
    db.commit()
    set_session_cookie(
        response, admin_auth.sign_claims(settings, claims), admin_auth.cookie_max_age(claims, now)
    )
    return {"actor": actor, "expires_at": format_timestamp(admin_auth.expires_at(claims))}


@router.get("")
def session_status(principal: AdminPrincipal = Depends(require_admin)) -> dict:
    return {
        "authenticated": True,
        "expires_at": format_timestamp(admin_auth.expires_at(principal.claims)),
    }


@router.delete("", status_code=204)
def logout(
    principal: AdminPrincipal = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Response:
    record_auth_event(db, actor_label=principal.actor_label, action="admin.logout")
    db.commit()
    response = Response(status_code=204)
    clear_session_cookie(response)
    return response
