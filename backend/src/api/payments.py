import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Header
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import Event, Payment
from ..schemas import PaymentStartRequest, PaymentStartResponse
from ..services import mercadopago
from ..services.events import get_single_event
from ..services.mercadopago import MercadoPagoError
from .errors import APIError
import logging
from sqlalchemy.exc import SQLAlchemyError

logger = logging.getLogger(__name__)

router = APIRouter()


def _same_payload(payment: Payment, body: PaymentStartRequest) -> bool:
    return (
        payment.buyer_name == body.buyer_name
        and payment.buyer_lastname == body.buyer_lastname
        and payment.buyer_email == body.buyer_email
        and payment.quantity == body.quantity
    )


async def _build_start_response(
    payment: Payment, event: Event
) -> PaymentStartResponse:
    try:
        preference = await mercadopago.create_preference(
            payment_id=str(payment.id),
            title=event.name,
            quantity=payment.quantity,
            unit_price=float(event.price),
            buyer_email=payment.buyer_email,
            frontend_url=settings.FRONTEND_PUBLIC_URL,
            notification_url=f"{settings.BACKEND_PUBLIC_URL}/v1/webhooks/mercado-pago",
        )
    except MercadoPagoError:
        raise APIError(500, "INTERNAL_ERROR", "Error al procesar")

    payment_url = (
        preference.get("init_point")
        or preference.get("sandbox_init_point")
        or ""
    )
    return PaymentStartResponse(
        payment_id=payment.id,
        preference_id=str(preference.get("id", "")),
        payment_url=payment_url,
        quantity=payment.quantity,
        total=float(payment.amount),
    )


@router.post("/payments/start", response_model=PaymentStartResponse)
async def start_payment(
    body: PaymentStartRequest,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    db: Session = Depends(get_db),
) -> PaymentStartResponse:
    try:
        print("DATOS DENTRO DEL BACKEND: ", body)
        key_uuid = uuid.UUID(idempotency_key)
    except (ValueError, TypeError, AttributeError):
        raise APIError(400, "BAD_REQUEST", "Idempotency-Key inválida")

    existing = db.execute(
        select(Payment).where(Payment.idempotency_key == key_uuid)
    ).scalar_one_or_none()

    event = get_single_event(db)
    if event is None:
        raise APIError(500, "INTERNAL_ERROR", "Evento no configurado")

    if existing is not None:
        if not _same_payload(existing, body):
            raise APIError(
                409,
                "IDEMPOTENCY_CONFLICT",
                "Pago ya iniciado con esta clave de idempotencia",
            )
        return await _build_start_response(existing, event)

    result = db.execute(
        update(Event)
        .where(
            Event.id == event.id,
            Event.reserved_quantity + body.quantity <= Event.capacity,
        )
        .values(reserved_quantity=Event.reserved_quantity + body.quantity)
    )
    if result.rowcount == 0:
        db.rollback()
        raise APIError(409, "CONFLICT", "Capacidad insuficiente")

    try:
        now = datetime.now(timezone.utc)

        payment = Payment(
            buyer_name=body.buyer_name,
            buyer_lastname=body.buyer_lastname,
            buyer_email=body.buyer_email,
            quantity=body.quantity,
            amount=float(event.price) * body.quantity,
            status="pending",
            idempotency_key=key_uuid,
            expires_at=now + timedelta(minutes=15),
        )

        db.add(payment)
        db.commit()
        db.refresh(payment)

        logger.info("Pago creado correctamente: %s", payment.id)

        return await _build_start_response(payment, event)

    except Exception:
        db.rollback()
        logger.exception("Error al iniciar el pago")
        raise