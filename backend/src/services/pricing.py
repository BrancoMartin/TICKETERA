"""Pricing service (T020, data-model.md §4.1; FR-011, FR-024..FR-027, invariant 4).

The amount is always ``unit_price * quantity`` computed with ``Decimal``; there are
no discounts, promotions or complimentary tickets in the MVP. The quote is an
immutable value object whose ``snapshot()`` is stored in ``payments.pricing_snapshot``
so later price changes never alter a started purchase (FR-026).

Sale-state validation (published, ``on_sale``, window) belongs to the purchase start
(T033) and to the atomic reservation (``capacity.reserve_capacity``).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from ..api.errors import ApiError
from ..models import Event
from ..schemas import MONEY_QUANTUM, format_money

CALCULATION_VERSION = 1
DEFAULT_MAX_TICKETS_PER_PURCHASE = 5


@dataclass(frozen=True)
class PriceQuote:
    unit_price: Decimal
    quantity: int
    subtotal: Decimal
    total: Decimal
    currency: str

    def snapshot(self) -> dict[str, Any]:
        """Breakdown and calculation version stored in ``payments.pricing_snapshot``."""
        return {
            "calculation_version": CALCULATION_VERSION,
            "currency": self.currency,
            "unit_price": format_money(self.unit_price),
            "quantity": self.quantity,
            "subtotal": format_money(self.subtotal),
            "total": format_money(self.total),
        }


def validate_quantity(event: Event, quantity: int) -> int:
    """``1 <= quantity <= event.max_tickets_per_purchase`` (FR-017, FR-018)."""
    maximum = event.max_tickets_per_purchase
    if maximum is None:  # transient object before INSERT: schema default (§3.1)
        maximum = DEFAULT_MAX_TICKETS_PER_PURCHASE
    if isinstance(quantity, bool) or not isinstance(quantity, int) or not 1 <= quantity <= maximum:
        raise ApiError(
            "INVALID_QUANTITY",
            400,
            "The quantity is outside the allowed range",
            details={"max_tickets_per_purchase": maximum},
        )
    return quantity


def calculate_price(event: Event, quantity: int) -> PriceQuote:
    """Compute the quote from the current event price (data-model.md §4.1 steps 2-5)."""
    if event.price is None:
        raise ApiError(
            "MISSING_EVENT_DATA", 422, "The event has no price", details={"missing": ["price"]}
        )
    validate_quantity(event, quantity)
    unit_price = Decimal(event.price).quantize(MONEY_QUANTUM)
    subtotal = (unit_price * quantity).quantize(MONEY_QUANTUM)
    return PriceQuote(
        unit_price=unit_price,
        quantity=quantity,
        subtotal=subtotal,
        total=subtotal,
        currency=event.currency or "ARS",
    )
