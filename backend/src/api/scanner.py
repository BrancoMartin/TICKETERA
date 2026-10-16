import hmac
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header
from fastapi.responses import JSONResponse
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import Ticket
from ..schemas import ScannerResponse
from .errors import APIError

router = APIRouter()


def _check_scanner_auth(authorization: str | None) -> None:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise APIError(401, "UNAUTHORIZED", "No autorizado")
    token = authorization[7:].strip()
    if not hmac.compare_digest(token, settings.SCANNER_SECRET):
        raise APIError(401, "UNAUTHORIZED", "No autorizado")


@router.post("/tickets/{qr_token}/validate")
async def validate_ticket(
    qr_token: str,
    db: Session = Depends(get_db),
    authorization: str | None = Header(None, alias="Authorization"),
):
    _check_scanner_auth(authorization)

    try:
        token_uuid = uuid.UUID(qr_token)
    except (ValueError, TypeError):
        return JSONResponse(
            status_code=404,
            content={"valid": False, "message": "Ticket no encontrado"},
        )

    result = db.execute(
        update(Ticket)
        .where(Ticket.qr_token == token_uuid, Ticket.status == "active")
        .values(status="used", used_at=datetime.now(timezone.utc))
        .returning(Ticket.id)
    )
    row = result.first()
    db.commit()

    if row is not None:
        return ScannerResponse(
            valid=True,
            ticket_status="used",
            ticket_id=row[0],
            message="Entrada validada - acceso permitido",
        )

    ticket = db.execute(
        select(Ticket).where(Ticket.qr_token == token_uuid)
    ).scalar_one_or_none()

    if ticket is None:
        return JSONResponse(
            status_code=404,
            content={"valid": False, "message": "Ticket no encontrado"},
        )

    if ticket.status == "used":
        return ScannerResponse(
            valid=False,
            ticket_status="used",
            ticket_id=ticket.id,
            message="Entrada ya fue utilizada",
        )

    return ScannerResponse(
        valid=False,
        ticket_status="cancelled",
        ticket_id=ticket.id,
        message="Entrada cancelada",
    )
