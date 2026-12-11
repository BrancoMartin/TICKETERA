"""Public purchase routes (contracts.md §3.1, §3.2; T033, T034, T046)."""

from __future__ import annotations

import json
import uuid

from fastapi import APIRouter, Depends, Header, Request
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from ..config import Settings
from ..database import get_db
from ..models import Payment
from ..services.catalog import not_found
from ..services.payment_status import status_view
from ..services.purchase import start_purchase
from .deps import (
    app_settings,
    enforce_limit,
    limit_payment_status,
    limit_purchase_ip,
    payment_provider_factory,
)
from .errors import ApiError

router = APIRouter(prefix="/v1/payments", tags=["payments"])


@router.post("/start", dependencies=[Depends(limit_purchase_ip)])
async def start(
    request: Request,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    settings: Settings = Depends(app_settings),
    provider_factory=Depends(payment_provider_factory),
) -> dict:
    raw = await request.body()
    try:
        body = json.loads(raw or b"null")
    except ValueError:
        raise ApiError("BAD_REQUEST", 400, "The request body is not valid JSON") from None
    email = body.get("buyer_email") if isinstance(body, dict) else None
    if isinstance(email, str) and email.strip():
        enforce_limit(
            request, "purchase_email", email.strip().lower()[:254], settings.RATE_LIMIT_PURCHASE_EMAIL
        )
    # Database and provider calls are blocking: keep them out of the event loop.
    return await run_in_threadpool(
        start_purchase,
        db,
        settings,
        _LazyProvider(provider_factory),
        body=body,
        idempotency_key=idempotency_key,
    )


class _LazyProvider:
    """Resolve the provider only when a preference is actually needed."""

    def __init__(self, factory) -> None:
        self._factory = factory

    def __getattr__(self, name: str):
        return getattr(self._factory(), name)


@router.get("/{payment_id}/status", dependencies=[Depends(limit_payment_status)])
def payment_status(payment_id: str, db: Session = Depends(get_db)) -> dict:
    try:
        parsed = uuid.UUID(payment_id)
    except ValueError:
        raise ApiError("BAD_REQUEST", 400, "Invalid payment id") from None
    payment = db.scalars(
        select(Payment).where(Payment.id == parsed).execution_options(populate_existing=True)
    ).first()
    if payment is None:
        raise not_found()
    return status_view(db, payment)
