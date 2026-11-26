"""Administrative ticket correction (contracts.md §3.7; T064, FR-021).

``release_capacity`` is mandatory per ticket (the decision is human). Everything runs
in one transaction: a foreign ticket or a capacity counter incident leaves no change.
This is a correction, not a check-in (D-23) nor the confirmed-refund effect (T058).
"""

from __future__ import annotations

import logging
import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from sqlalchemy.orm import Session

from ..database import get_db
from ..services.audit import validate_reason
from ..services.capacity import CapacityCounterIncident
from ..services.catalog import format_timestamp
from ..services.payment_admin import cancel_tickets
from .deps import AdminPrincipal, require_admin
from .errors import ApiError

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/v1/admin/tickets", tags=["admin-tickets"])


class TicketDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ticket_id: uuid.UUID
    release_capacity: StrictBool


class CancelBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    payment_id: uuid.UUID
    tickets: list[TicketDecision] = Field(min_length=1, max_length=20)
    reason: str | None = None


@router.post("/cancel")
def cancel(
    body: CancelBody,
    principal: AdminPrincipal = Depends(require_admin),
    db: Session = Depends(get_db),
) -> dict:
    reason = validate_reason(body.reason)
    try:
        result = cancel_tickets(
            db,
            body.payment_id,
            [(item.ticket_id, item.release_capacity) for item in body.tickets],
            actor_label=principal.actor_label,
            reason=reason,
        )
        db.commit()
    except CapacityCounterIncident:
        db.rollback()
        logger.critical("Capacity counter incident on ticket cancel: payment_id=%s", body.payment_id)
        raise ApiError("INTERNAL_ERROR", 500, "Capacity counters are inconsistent") from None
    except ApiError:
        db.rollback()
        raise
    return {
        "payment_id": str(result.payment_id),
        "cancelled": [
            {
                "ticket_id": str(item.ticket_id),
                "ticket_sequence": item.ticket_sequence,
                "capacity_released": item.capacity_released,
            }
            for item in result.cancelled
        ],
        "released_units": result.released_units,
        "cancelled_at": format_timestamp(result.cancelled_at),
        "cancellation_reason": result.cancellation_reason,
    }
