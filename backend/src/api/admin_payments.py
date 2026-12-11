"""Administrative payment operations (contracts.md §3.3-§3.6; T041, T042, T048).

* ``POST /{payment_id}/reconcile`` accepts a purchase in any state (FR-101): no
  ``409`` by state. Order: session (``401``) -> ``reason`` (``400``) -> purchase
  (``404``) -> provider (``502``).
* ``POST /{payment_id}/resend-email`` requeues the existing outbox row (§3.4).
* ``POST /{payment_id}/review`` applies one review action (§3.5); ``issue_tickets``
  always answers ``409 PAYMENT_STATE_CONFLICT`` (B-08).
* ``GET ?review_required=true`` lists purchases without personal data (§3.6).
"""

from __future__ import annotations

import uuid
from typing import Any, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, StrictBool
from sqlalchemy.orm import Session

from ..config import Settings
from ..database import get_db
from ..models import Payment
from ..schemas import format_money
from ..services.audit import validate_reason
from ..services.catalog import format_timestamp
from ..services.mercadopago import ProviderError
from ..services.payment_admin import list_payments, resend_email, resolve_review
from ..services.reconciliation import ADMIN_SOURCE, PaymentNotFound, reconcile_payment
from .deps import AdminPrincipal, app_settings, payment_provider_factory, require_admin
from .errors import ApiError

router = APIRouter(prefix="/v1/admin/payments", tags=["admin-payments"])


class ResendBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str | None = None
    force: StrictBool = False


class ReviewBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal["annotate", "mark_refund_requested", "issue_tickets", "close_review"]
    reason: str | None = None


def review_view(payment: Payment, event_slug: str) -> dict[str, Any]:
    """§3.6 item: no email, name or tokens."""
    return {
        "payment_id": str(payment.id),
        "event_slug": event_slug,
        "status": payment.status,
        "provider_status": payment.provider_status,
        "review_required": payment.review_required,
        "review_reason": payment.review_reason,
        "review_flags": payment.review_flags or [],
        "review_resolution": payment.review_resolution,
        "review_opened_at": format_timestamp(payment.review_opened_at),
        "review_resolved_at": format_timestamp(payment.review_resolved_at),
        "quantity": payment.quantity,
        "amount": format_money(payment.amount),
        "refunded_amount": format_money(payment.refunded_amount),
        "refunded_at": format_timestamp(payment.refunded_at),
        "charged_back_at": format_timestamp(payment.charged_back_at),
    }


@router.get("")
def list_reviews(
    review_required: bool | None = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    principal: AdminPrincipal = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    rows, total = list_payments(db, review_required=review_required, limit=limit, offset=offset)
    return {
        "items": [review_view(payment, slug) for payment, slug in rows],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.post("/{payment_id}/resend-email")
def resend(
    payment_id: uuid.UUID,
    body: ResendBody,
    principal: AdminPrincipal = Depends(require_admin),
    db: Session = Depends(get_db),
    settings: Settings = Depends(app_settings),
) -> dict:
    reason = validate_reason(body.reason)
    result = resend_email(
        db,
        settings,
        payment_id,
        actor_label=principal.actor_label,
        reason=reason,
        force=body.force,
    )
    db.commit()
    response: dict[str, Any] = {
        "payment_id": str(result.payment_id),
        "email_status": result.email_status,
        "changed": result.changed,
    }
    if result.requeued_at is not None:
        response["requeued_at"] = format_timestamp(result.requeued_at)
    return response


@router.post("/{payment_id}/review")
def review(
    payment_id: uuid.UUID,
    body: ReviewBody,
    principal: AdminPrincipal = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    reason = validate_reason(body.reason)
    result = resolve_review(db, payment_id, action=body.action, actor_label=principal.actor_label, reason=reason)
    db.commit()
    payment = result.payment
    return {
        "payment_id": str(payment.id),
        "action": result.action,
        "changed": result.changed,
        "status": payment.status,
        "review_required": payment.review_required,
        "review_reason": payment.review_reason,
        "review_resolution": payment.review_resolution,
        "review_resolved_at": format_timestamp(payment.review_resolved_at),
    }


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
