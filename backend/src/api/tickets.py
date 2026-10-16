import uuid

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import Event, Ticket
from ..schemas import EventInfo, TicketResponse
from ..services.qr import generate_qr_png
from .errors import APIError

router = APIRouter()


@router.get("/tickets/qr/{qr_token}.png")
async def get_ticket_qr(
    qr_token: str, db: Session = Depends(get_db)
) -> Response:
    try:
        token_uuid = uuid.UUID(qr_token)
    except (ValueError, TypeError):
        raise APIError(404, "NOT_FOUND", "Ticket no encontrado")

    ticket = db.execute(
        select(Ticket).where(Ticket.qr_token == token_uuid)
    ).scalar_one_or_none()
    if ticket is None:
        raise APIError(404, "NOT_FOUND", "Ticket no encontrado")

    png = generate_qr_png(str(ticket.qr_token))
    return Response(content=png, media_type="image/png")


@router.get("/tickets/{access_token}", response_model=TicketResponse)
async def get_ticket(
    access_token: str, db: Session = Depends(get_db)
) -> TicketResponse:
    try:
        token_uuid = uuid.UUID(access_token)
    except (ValueError, TypeError):
        raise APIError(400, "BAD_REQUEST", "Token inválido")

    ticket = db.execute(
        select(Ticket).where(Ticket.access_token == token_uuid)
    ).scalar_one_or_none()
    if ticket is None:
        raise APIError(404, "NOT_FOUND", "Ticket no encontrado")

    event = db.execute(
        select(Event).where(Event.id == ticket.event_id)
    ).scalar_one_or_none()
    if event is None:
        raise APIError(404, "NOT_FOUND", "Ticket no encontrado")

    qr_code_url = (
        f"{settings.BACKEND_PUBLIC_URL}/v1/tickets/qr/{ticket.qr_token}.png"
    )

    return TicketResponse(
        id=ticket.id,
        status=ticket.status,
        buyer_name=ticket.buyer_name,
        buyer_lastname=ticket.buyer_lastname,
        buyer_email=ticket.buyer_email,
        event=EventInfo(
            name=event.name,
            date=event.date,
            time=event.time,
            location=event.location,
            price=float(event.price),
        ),
        qr_code_url=qr_code_url,
    )
