"""Shared API schemas.

Money (T016, data-model.md §1, contracts.md §1.1): amounts are ``Decimal`` values
that fit ``NUMERIC(12,2)`` and are serialized as decimal strings with exactly two
decimals (``"10000.00"``). Floating point input is rejected.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Annotated, Any

from pydantic import BaseModel, PlainSerializer, PlainValidator, WithJsonSchema

MONEY_QUANTUM = Decimal("0.01")
MONEY_MAX_EXCLUSIVE = Decimal("10000000000")  # NUMERIC(12,2): 10 integer digits


def parse_money(value: Any) -> Decimal:
    if isinstance(value, bool) or isinstance(value, float):
        raise ValueError("amounts must be decimal strings, not floating point numbers")
    if isinstance(value, int):
        value = Decimal(value)
    elif isinstance(value, str):
        try:
            value = Decimal(value.strip())
        except InvalidOperation as exc:
            raise ValueError("amount is not a valid decimal number") from exc
    if not isinstance(value, Decimal):
        raise ValueError("amount must be a decimal string")
    if not value.is_finite():
        raise ValueError("amount must be finite")
    quantized = value.quantize(MONEY_QUANTUM)
    if quantized != value:
        raise ValueError("amount must have at most two decimal places")
    if abs(quantized) >= MONEY_MAX_EXCLUSIVE:
        raise ValueError("amount exceeds NUMERIC(12,2)")
    return quantized


def format_money(value: Decimal) -> str:
    return f"{value.quantize(MONEY_QUANTUM):f}"


Money = Annotated[
    Decimal,
    PlainValidator(parse_money),
    PlainSerializer(format_money, return_type=str),
    WithJsonSchema({"type": "string", "pattern": r"^-?\d{1,10}\.\d{2}$", "examples": ["10000.00"]}),
]


class ErrorResponse(BaseModel):
    """Error envelope of contracts.md §1.2 (``details`` is optional)."""

    error: str
    code: str
    details: dict[str, Any] | None = None
