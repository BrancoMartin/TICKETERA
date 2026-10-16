import uuid
from datetime import date, time
from typing import Any

from pydantic import BaseModel, EmailStr, Field, field_validator

NAME_PATTERN = r"^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ\s]+$"


class PaymentStartRequest(BaseModel):
    buyer_name: str = Field(..., min_length=1, max_length=100)
    buyer_lastname: str = Field(..., min_length=1, max_length=100)
    buyer_email: EmailStr = Field(..., max_length=255)
    quantity: int = Field(..., ge=1, le=5)

    @field_validator("buyer_name", "buyer_lastname")
    @classmethod
    def validate_names(cls, value: str) -> str:
        import re

        if not re.fullmatch(NAME_PATTERN, value):
            raise ValueError("Solo se permiten letras y espacios")
        return value.strip()


class PaymentStartResponse(BaseModel):
    payment_id: uuid.UUID
    preference_id: str
    payment_url: str
    quantity: int
    total: float


class EventInfo(BaseModel):
    name: str
    date: date
    time: time
    location: str
    price: float


class TicketResponse(BaseModel):
    id: uuid.UUID
    status: str
    buyer_name: str
    buyer_lastname: str
    buyer_email: str
    event: EventInfo
    qr_code_url: str


class ScannerResponse(BaseModel):
    valid: bool
    ticket_status: str | None = None
    ticket_id: uuid.UUID | None = None
    message: str


class ErrorResponse(BaseModel):
    error: str
    code: str


def error_payload(error: str, code: str) -> dict[str, Any]:
    return {"error": error, "code": code}
