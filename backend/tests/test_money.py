"""Money is Decimal / NUMERIC(12,2) and serialized as a two-decimal string (T016)."""

from __future__ import annotations

from decimal import Decimal

import pytest
from factories import make_event, make_payment
from pydantic import BaseModel, ValidationError
from sqlalchemy import Float, Numeric
from sqlalchemy.orm import Session

from src.database import Base
from src.schemas import Money

MONEY_COLUMNS = {
    ("events", "price"),
    ("payments", "unit_price"),
    ("payments", "subtotal_amount"),
    ("payments", "amount"),
    ("payments", "refunded_amount"),
    ("refunds", "amount"),
}


class PriceBody(BaseModel):
    price: Money


def test_no_float_columns_and_money_is_numeric_12_2() -> None:
    numeric_columns = set()
    for table in Base.metadata.tables.values():
        for column in table.columns:
            assert not isinstance(column.type, Float), f"{table.name}.{column.name} is float"
            if isinstance(column.type, Numeric):
                numeric_columns.add((table.name, column.name))
                assert (column.type.precision, column.type.scale) == (12, 2)
                assert column.type.asdecimal is True
    assert numeric_columns == MONEY_COLUMNS


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("10000.00", "10000.00"),
        ("10000", "10000.00"),
        ("0.5", "0.50"),
        (10000, "10000.00"),
        (Decimal("1234.5"), "1234.50"),
        ("9999999999.99", "9999999999.99"),
    ],
)
def test_money_is_parsed_as_decimal_and_serialized_as_string(raw, expected: str) -> None:
    body = PriceBody(price=raw)
    assert isinstance(body.price, Decimal)
    assert body.price == Decimal(expected)
    assert body.model_dump(mode="json") == {"price": expected}
    assert body.model_dump_json() == f'{{"price":"{expected}"}}'


@pytest.mark.parametrize(
    "raw",
    [10.5, 1e3, True, "abc", "1.234", "NaN", "Infinity", "10000000000.00", None, ""],
)
def test_money_rejects_floats_and_invalid_amounts(raw) -> None:
    with pytest.raises(ValidationError) as info:
        PriceBody(price=raw)
    assert info.value.errors()[0]["loc"] == ("price",)


def test_money_round_trips_through_postgresql_as_decimal(db_session: Session) -> None:
    event = make_event(price=Decimal("10000.00"))
    db_session.add(event)
    db_session.flush()
    payment = make_payment(event, quantity=3, unit_price=Decimal("3333.33"))
    db_session.add(payment)
    db_session.flush()
    db_session.expire_all()
    assert event.price == Decimal("10000.00") and isinstance(event.price, Decimal)
    assert payment.amount == Decimal("9999.99") and isinstance(payment.amount, Decimal)
    assert PriceBody(price=payment.amount).model_dump(mode="json") == {"price": "9999.99"}
