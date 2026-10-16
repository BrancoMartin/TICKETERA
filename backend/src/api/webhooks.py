import logging
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, Request
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Event, Payment
from ..services import mercadopago
from ..services.email import send_ticket_email
from ..services.events import get_single_event
from ..services.mercadopago import MercadoPagoError
from ..services.tickets import create_tickets_for_payment
from .errors import APIError

logger = logging.getLogger(__name__)

router = APIRouter()


def _as_naive(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is not None:
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    return value


def _decrement_reservation(db: Session, event_id: uuid.UUID, quantity: int) -> None:
    db.execute(
        update(Event)
        .where(
            Event.id == event_id,
            Event.reserved_quantity >= quantity,
        )
        .values(reserved_quantity=Event.reserved_quantity - quantity)
    )


@router.post("/webhooks/mercado-pago")
async def mercado_pago_webhook(
    request: Request,
    db: Session = Depends(get_db),
    x_signature: str | None = Header(None, alias="x-signature"),
    x_request_id: str | None = Header(None, alias="x-request-id"),
) -> dict:
    try:
        body = await request.json()
    except Exception:
        body = {}

    query = request.query_params
    body_data = body.get("data") or {}
    data_id = (
        query.get("data.id")
        or str(body_data.get("id") or body.get("id") or "")
    )

    if not mercadopago.verify_webhook_signature(
        x_signature=x_signature,
        x_request_id=x_request_id,
        data_id=data_id or None,
    ):
        raise APIError(400, "BAD_REQUEST", "Firma inválida")

    merchant_payment_id = data_id
    if not merchant_payment_id:
        return {"status": "ignored"}

    try:
        mp_payment = await mercadopago.get_payment(merchant_payment_id)
    except MercadoPagoError:
        raise APIError(500, "INTERNAL_ERROR", "Error al procesar")

    external_reference = mp_payment.get("external_reference") or body.get(
        "external_reference"
    )
    if not external_reference:
        return {"status": "ignored"}

    try:
        payment_id = uuid.UUID(str(external_reference))
    except (ValueError, TypeError):
        return {"status": "ignored"}

    payment = db.execute(
        select(Payment).where(Payment.id == payment_id)
    ).scalar_one_or_none()
    if payment is None:
        return {"status": "ignored"}

    event = get_single_event(db)
    mp_status = mp_payment.get("status")
    now = datetime.now(timezone.utc)

    tickets_to_notify = []

    if payment.status == "pending":
        expired = (
            payment.expires_at is not None
            and _as_naive(now) > _as_naive(payment.expires_at)
        )
        if expired:
            payment.status = "rejected"
            if event is not None:
                _decrement_reservation(db, event.id, payment.quantity)
        elif mp_status == "approved":
            payment.status = "approved"
            payment.merchant_payment_id = merchant_payment_id
            if event is not None:
                tickets_to_notify = create_tickets_for_payment(
                    db, payment, event.id
                )
                _decrement_reservation(db, event.id, payment.quantity)
        elif mp_status in ("rejected", "cancelled", "refunded", "charged_back"):
            payment.status = "rejected"
            if event is not None:
                _decrement_reservation(db, event.id, payment.quantity)

    payment.updated_at = now
    db.commit()

    if tickets_to_notify and event is not None:
        for ticket in tickets_to_notify:
            send_ticket_email(ticket, event)

    return {"status": "success"}
