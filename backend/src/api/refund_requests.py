"""Buyer refund requests (S2; A1-A3, A6, A7; D-30).

* ``POST /v1/events/{slug}/refund-requests`` -> ``202 {"status": "accepted"}`` whether or
  not the email bought anything; each eligible purchase gets a link by email.
* ``GET /v1/refund-requests/{token}`` shows the purchase behind a link, without buyer data.
* ``POST /v1/refund-requests/{token}/confirm`` queues the automatic refund.

The token is a credential: every answer of the link routes, errors included, is private
(``no-store``, ``no-referrer``) and the access log only records the route template.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from ..config import Settings
from ..database import get_db
from ..services.purchase import normalize_email
from ..services.refund_requests import (
    confirm_refund_link,
    refund_link_view,
    request_refund_links,
)
from .deps import (
    app_settings,
    limit_refund_link,
    limit_refund_request_email,
    limit_refund_request_ip,
)
from .errors import ApiError

router = APIRouter(tags=["refunds"])

PRIVATE_HEADERS = {
    "Cache-Control": "no-store",
    "Pragma": "no-cache",
    "Referrer-Policy": "no-referrer",
}


@router.post(
    "/v1/events/{slug}/refund-requests", status_code=202, dependencies=[Depends(limit_refund_request_ip)]
)
def request_refund(
    slug: str,
    request: Request,
    payload: Any = Body(default=None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(app_settings),
) -> JSONResponse:
    email = normalize_email(payload.get("email") if isinstance(payload, dict) else None)
    limit_refund_request_email(request, settings, email)
    request_refund_links(db, settings, slug, email)
    db.commit()
    return JSONResponse({"status": "accepted"}, status_code=202, headers={"Cache-Control": "no-store"})


def _private(error: ApiError) -> ApiError:
    error.headers = {**(error.headers or {}), **PRIVATE_HEADERS}
    return error


@router.get("/v1/refund-requests/{token}", dependencies=[Depends(limit_refund_link)])
def view_refund_link(token: str, db: Session = Depends(get_db)) -> JSONResponse:
    try:
        body = refund_link_view(db, token)
    except ApiError as error:
        raise _private(error) from None
    return JSONResponse(body, headers=PRIVATE_HEADERS)


@router.post("/v1/refund-requests/{token}/confirm", dependencies=[Depends(limit_refund_link)])
def confirm_refund(
    token: str, db: Session = Depends(get_db), settings: Settings = Depends(app_settings)
) -> JSONResponse:
    try:
        status_code, status = confirm_refund_link(db, settings, token)
    except ApiError as error:
        db.rollback()
        raise _private(error) from None
    db.commit()
    return JSONResponse({"status": status}, status_code=status_code, headers=PRIVATE_HEADERS)
