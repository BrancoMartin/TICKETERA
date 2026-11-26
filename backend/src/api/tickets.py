"""Public ticket view and QR image (contracts.md §5.1-§5.2; T045, FR-062..FR-068).

The ``access_token`` is the credential. Responses never include the ticket ``id``,
the ``qr_token``, the ``payment_id`` nor other tickets; the email is masked. The QR
image is generated server-side and contains only the ``qr_token``.
"""

from __future__ import annotations

import io
import uuid

import qrcode
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Event, Payment, Ticket
from ..services.catalog import format_timestamp, not_found
from .errors import ApiError

router = APIRouter(prefix="/v1/tickets", tags=["tickets"])

PRIVATE_HEADERS = {
    "Cache-Control": "no-store",
    "Pragma": "no-cache",
    "Referrer-Policy": "no-referrer",
}


def mask_email(email: str) -> str:
    local, _, domain = email.partition("@")
    return f"{local[:1]}***@{domain}"


def _load(db: Session, access_token: str) -> Ticket:
    try:
        token = uuid.UUID(access_token)
    except ValueError:
        raise ApiError("BAD_REQUEST", 400, "Invalid ticket token", headers=PRIVATE_HEADERS) from None
    ticket = db.scalars(select(Ticket).where(Ticket.access_token == token)).first()
    if ticket is None:
        error = not_found()
        error.headers = {**(error.headers or {}), **PRIVATE_HEADERS}
        raise error
    return ticket


@router.get("/{access_token}")
def ticket_view(access_token: str, request: Request, db: Session = Depends(get_db)) -> JSONResponse:
    ticket = _load(db, access_token)
    event = db.get(Event, ticket.event_id)
    payment = db.get(Payment, ticket.payment_id)
    base = (request.app.state.settings.BACKEND_PUBLIC_URL or str(request.base_url)).rstrip("/")
    body = {
        "status": ticket.status,
        "ticket_sequence": ticket.ticket_sequence,
        "currency": payment.currency if payment else "ARS",
        "buyer_name": ticket.buyer_name,
        "buyer_lastname": ticket.buyer_lastname,
        "buyer_email_masked": mask_email(ticket.buyer_email),
        "companion_name": ticket.companion_name,
        "event": {
            "slug": event.slug,
            "name": event.name,
            "event_date": event.event_date.isoformat() if event.event_date else None,
            "start_time": event.start_time.isoformat() if event.start_time else None,
            "timezone": event.timezone,
            "venue": {"name": event.venue_name, "address": event.venue_address, "city": event.city},
        },
        "qr_code_url": f"{base}/v1/tickets/{ticket.access_token}/qr.png",
        "used_at": format_timestamp(ticket.used_at),
        "created_at": format_timestamp(ticket.created_at),
    }
    return JSONResponse(content=body, headers=PRIVATE_HEADERS)


@router.get("/{access_token}/qr.png")
def ticket_qr(access_token: str, db: Session = Depends(get_db)) -> Response:
    ticket = _load(db, access_token)
    image = qrcode.make(str(ticket.qr_token), box_size=10, border=2)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return Response(content=buffer.getvalue(), media_type="image/png", headers=PRIVATE_HEADERS)
