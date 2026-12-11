"""Mercado Pago webhook route (contracts.md §4.1; T035, T040)."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from ..config import Settings
from ..database import get_db
from ..services.webhooks import (
    InvalidSignature,
    extract_notification,
    handle_webhook,
    log_invalid_signature,
    verify_signature,
)
from .deps import app_settings, payment_provider_factory

ROUTE = "/v1/webhooks/mercado-pago"
router = APIRouter(tags=["webhooks"])


@router.post(ROUTE)
async def mercado_pago_webhook(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(app_settings),
    provider_factory=Depends(payment_provider_factory),
) -> JSONResponse:
    raw = await request.body()
    try:
        body = json.loads(raw or b"{}")
    except ValueError:
        body = {}
    if not isinstance(body, dict):
        body = {}
    query = dict(request.query_params)
    _, _, data_id = extract_notification(body, query)
    try:
        verify_signature(
            settings,
            signature_header=request.headers.get("x-signature"),
            request_id=request.headers.get("x-request-id"),
            data_id=data_id,
        )
    except InvalidSignature as exc:
        client_ip = request.client.host if request.client else None
        log_invalid_signature(ROUTE, client_ip, str(exc))
        return JSONResponse(
            status_code=400, content={"error": "Firma inválida", "code": "INVALID_SIGNATURE"}
        )
    # Database and provider calls are blocking: keep them out of the event loop.
    outcome = await run_in_threadpool(
        handle_webhook, db, settings, provider_factory, raw_body=raw, body=body, query=query
    )
    return JSONResponse(status_code=outcome.http_status, content=outcome.body)
