"""Pricing service (T020, data-model.md §4.1, FR-011, FR-024..FR-026, invariant 4)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from src.api.errors import ApiError
from src.services.pricing import CALCULATION_VERSION, calculate_price
from factories import make_event, make_payment


def test_amount_is_unit_price_times_quantity_with_exact_decimals():
    event = make_event(price=Decimal("0.10"), max_tickets_per_purchase=5)

    quote = calculate_price(event, 3)

    # Floating point would produce 0.30000000000000004.
    assert quote.unit_price == Decimal("0.10")
    assert quote.quantity == 3
    assert quote.subtotal == Decimal("0.30")
    assert quote.total == Decimal("0.30")
    assert all(isinstance(v, Decimal) for v in (quote.unit_price, quote.subtotal, quote.total))
    assert quote.currency == "ARS"


def test_snapshot_structure_has_breakdown_and_version_without_discounts():
    event = make_event(price=Decimal("1234.50"))

    snapshot = calculate_price(event, 2).snapshot()

    assert snapshot == {
        "calculation_version": CALCULATION_VERSION,
        "currency": "ARS",
        "unit_price": "1234.50",
        "quantity": 2,
        "subtotal": "2469.00",
        "total": "2469.00",
    }


def test_later_price_change_does_not_alter_an_existing_quote():
    event = make_event(price=Decimal("1000.00"))
    quote = calculate_price(event, 2)

    event.price = Decimal("5000.00")

    assert quote.total == Decimal("2000.00")
    assert quote.snapshot()["unit_price"] == "1000.00"


@pytest.mark.parametrize("quantity", [0, -1, 6])
def test_quantity_outside_range_is_invalid_quantity(quantity):
    event = make_event(max_tickets_per_purchase=5)

    with pytest.raises(ApiError) as exc:
        calculate_price(event, quantity)

    assert exc.value.code == "INVALID_QUANTITY"
    assert exc.value.status == 400
    assert exc.value.details == {"max_tickets_per_purchase": 5}


def test_quantity_limit_is_read_from_the_event():
    event = make_event(max_tickets_per_purchase=8)

    assert calculate_price(event, 8).quantity == 8
    with pytest.raises(ApiError) as exc:
        calculate_price(event, 9)
    assert exc.value.details == {"max_tickets_per_purchase": 8}


def test_event_without_price_cannot_be_priced():
    event = make_event(price=None)

    with pytest.raises(ApiError) as exc:
        calculate_price(event, 1)

    assert exc.value.code == "MISSING_EVENT_DATA"
    assert exc.value.details == {"missing": ["price"]}


def test_quote_satisfies_payment_amount_invariant_in_postgresql(db_session):
    event = make_event(price=Decimal("1500.25"))
    db_session.add(event)
    db_session.flush()
    quote = calculate_price(event, 3)

    payment = make_payment(
        event,
        quantity=quote.quantity,
        unit_price=quote.unit_price,
        subtotal_amount=quote.subtotal,
        amount=quote.total,
        pricing_snapshot=quote.snapshot(),
    )
    db_session.add(payment)
    db_session.flush()
    db_session.refresh(payment)

    assert payment.amount == payment.unit_price * payment.quantity == payment.subtotal_amount
    assert payment.amount == Decimal("4500.75")
