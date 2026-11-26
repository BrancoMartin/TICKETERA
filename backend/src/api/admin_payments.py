"""Administrative payment operations (contracts.md §3.3; T041).

``POST /v1/admin/payments/{payment_id}/reconcile`` accepts a purchase in any state
(FR-101): no ``409`` by state. Order: session (``401``) -> ``reason`` (``400``) ->
purchase (``404``) -> provider (``502``).
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from ..config import Settings
from ..database import get_db
from ..services.audit import validate_reason
from ..services.catalog import format_timestamp
from ..services.mercadopago import ProviderError
from ..services.reconciliation import ADMIN_SOURCE, PaymentNotFound, reconcile_payment
from .deps import AdminPrincipal, app_settings, payment_provider_factory, require_admin
from .errors import ApiError

router = APIRouter(prefix="/v1/admin/payments", tags=["admin-payments"])


class ReconcileBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str | None = None


@router.post("/{payment_id}/reconcile")
def reconcile(
    payment_id: uuid.UUID,
    body: ReconcileBody,
    principal: AdminPrincipal = Depends(require_admin),
    db: Session = Depends(get_db),
    settings: Settings = Depends(app_settings),
    provider_factory=Depends(payment_provider_factory),
) -> dict:
    reason = validate_reason(body.reason)
    try:
        result = reconcile_payment(
            db,
            settings,
            provider_factory(),
            payment_id,
            source=ADMIN_SOURCE,
            actor_label=principal.actor_label,
            reason=reason,
        )
    except PaymentNotFound:
        raise ApiError("NOT_FOUND", 404, "Payment not found") from None
    except ProviderError:
        raise ApiError("PAYMENT_PROVIDER_ERROR", 502, "The payment provider did not answer") from None
    return {
        "payment_id": str(result.payment_id),
        "status": result.status,
        "provider_status": result.provider_status,
        "review_required": result.review_required,
        "review_reason": result.review_reason,
        "tickets_issued": result.tickets_issued,
        "changed": result.changed,
        "reconciled_at": format_timestamp(result.reconciled_at),
    }
