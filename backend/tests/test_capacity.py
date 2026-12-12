"""Capacity service: atomic reservation and release (T021, data-model.md §4.2, §5 inv. 1-6)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from factories import make_event, make_payment
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.api.errors import ApiError
from src.models import Event, Payment, PaymentEvent
from src.services.capacity import (
    CapacityCounterIncident,
    release_reservation,
    reserve_capacity,
)

NOW = datetime(2030, 1, 1, 12, 0, tzinfo=UTC)


def _on_sale_event(db: Session, **overrides) -> Event:
    values = {"is_published": True, "sales_status": "on_sale", "capacity": 10}
    values.update(overrides)
    event = make_event(**values)
    db.add(event)
    db.flush()
    return event


def _counters(db: Session, event: Event) -> tuple[int, int]:
    db.expire_all()
    row = db.execute(
        select(Event.reserved_quantity, Event.sold_quantity).where(Event.id == event.id)
    ).one()
    return row.reserved_quantity, row.sold_quantity


def _held_payment(db: Session, event: Event, quantity: int, **overrides) -> Payment:
    reserve_capacity(db, event.id, quantity, now=NOW)
    payment = make_payment(event, quantity=quantity, **overrides)
    db.add(payment)
    db.flush()
    return payment


def _reserve_error(db: Session, event: Event, quantity: int, now: datetime = NOW) -> ApiError:
    with pytest.raises(ApiError) as exc:
        reserve_capacity(db, event.id, quantity, now=now)
    return exc.value


# --- Reservation (§4.2) ---------------------------------------------------------------


def test_reservation_increments_reserved_quantity(db_session):
    event = _on_sale_event(db_session)

    reserve_capacity(db_session, event.id, 3, now=NOW)

    assert _counters(db_session, event) == (3, 0)


def test_reservation_up_to_capacity_is_allowed(db_session):
    event = _on_sale_event(db_session, capacity=5, sold_quantity=2)

    reserve_capacity(db_session, event.id, 3, now=NOW)

    assert _counters(db_session, event) == (3, 2)


def test_zero_availability_is_sold_out_and_reserves_nothing(db_session):
    event = _on_sale_event(db_session, capacity=4, reserved_quantity=1, sold_quantity=3)

    error = _reserve_error(db_session, event, 1)

    assert (error.status, error.code) == (409, "SOLD_OUT")
    assert _counters(db_session, event) == (1, 3)


def test_insufficient_availability_is_capacity_exceeded(db_session):
    event = _on_sale_event(db_session, capacity=4, reserved_quantity=1, sold_quantity=1)

    error = _reserve_error(db_session, event, 3)

    assert (error.status, error.code) == (409, "CAPACITY_EXCEEDED")
    assert error.details == {"available": 2}
    assert _counters(db_session, event) == (1, 1)


@pytest.mark.parametrize(
    ("overrides", "reason"),
    [
        ({"sales_status": "paused"}, "PAUSED"),
        ({"sales_status": "closed"}, "CLOSED"),
        ({"sales_status": "cancelled"}, "CANCELLED"),  # A7: refunds are automatic
        ({"sales_status": "draft"}, "SALE_NOT_STARTED"),
        ({"sales_status": "scheduled", "sale_starts_at": NOW + timedelta(days=1)}, "SALE_NOT_STARTED"),
        ({"sale_starts_at": NOW + timedelta(minutes=1)}, "SALE_NOT_STARTED"),
        ({"sale_ends_at": NOW}, "SALE_ENDED"),
    ],
)
def test_event_not_on_sale_is_rejected_with_reason(db_session, overrides, reason):
    event = _on_sale_event(db_session, **overrides)

    error = _reserve_error(db_session, event, 1)

    assert (error.status, error.code) == (409, "EVENT_NOT_ON_SALE")
    assert error.details == {"reason": reason}
    assert _counters(db_session, event) == (0, 0)


def test_not_on_sale_takes_precedence_over_sold_out(db_session):
    event = _on_sale_event(db_session, sales_status="paused", capacity=2, sold_quantity=2)

    assert _reserve_error(db_session, event, 1).code == "EVENT_NOT_ON_SALE"


def test_unpublished_event_is_not_found(db_session):
    event = make_event(capacity=None)
    db_session.add(event)
    db_session.flush()

    error = _reserve_error(db_session, event, 1)

    assert (error.status, error.code) == (404, "NOT_FOUND")
    assert _counters(db_session, event) == (0, 0)


def test_null_capacity_prevents_reservation(db_session):
    """Invariant 3: a draft without capacity never reserves (SC-002)."""
    event = make_event(capacity=None, price=None, name=None)
    db_session.add(event)
    db_session.flush()

    with pytest.raises(ApiError):
        reserve_capacity(db_session, event.id, 1, now=NOW)

    assert _counters(db_session, event) == (0, 0)


@pytest.mark.parametrize("quantity", [0, -2])
def test_non_positive_quantity_is_rejected(db_session, quantity):
    event = _on_sale_event(db_session)

    error = _reserve_error(db_session, event, quantity)

    assert error.code == "INVALID_QUANTITY"
    assert _counters(db_session, event) == (0, 0)


# --- Release (held only, invariant 5) ------------------------------------------------


def test_release_of_held_payment_frees_capacity_once(db_session):
    event = _on_sale_event(db_session)
    payment = _held_payment(db_session, event, 2)

    first = release_reservation(
        db_session, payment.id, to_status="expired", source="expiration", reason="TEST", now=NOW
    )
    second = release_reservation(
        db_session, payment.id, to_status="expired", source="expiration", reason="TEST", now=NOW
    )

    assert (first, second) == (True, False)
    assert _counters(db_session, event) == (0, 0)
    db_session.refresh(payment)
    assert (payment.status, payment.reservation_status) == ("expired", "released")
    assert payment.expired_at is not None
    history = db_session.scalars(
        select(PaymentEvent).where(PaymentEvent.payment_id == payment.id)
    ).all()
    assert [(h.from_status, h.to_status, h.source, h.reason) for h in history] == [
        ("pending", "expired", "expiration", "TEST")
    ]


def test_release_never_touches_a_converted_reservation(db_session):
    event = _on_sale_event(db_session, sold_quantity=2)
    payment = make_payment(
        event, quantity=2, status="approved", reservation_status="converted"
    )
    db_session.add(payment)
    db_session.flush()

    released = release_reservation(
        db_session, payment.id, to_status="expired", source="expiration", reason="TEST", now=NOW
    )

    assert released is False
    assert _counters(db_session, event) == (0, 2)
    db_session.refresh(payment)
    assert (payment.status, payment.reservation_status) == ("approved", "converted")


def test_release_with_drifted_counter_is_an_incident_and_changes_nothing(db_session):
    event = _on_sale_event(db_session)
    payment = make_payment(event, quantity=2)  # held, but the counter was never reserved
    db_session.add(payment)
    db_session.flush()

    with pytest.raises(CapacityCounterIncident):
        release_reservation(
            db_session, payment.id, to_status="expired", source="expiration", reason="TEST", now=NOW
        )

    db_session.refresh(payment)
    assert (payment.status, payment.reservation_status) == ("pending", "held")
    assert _counters(db_session, event) == (0, 0)
    assert db_session.scalar(
        select(func.count()).select_from(PaymentEvent).where(PaymentEvent.payment_id == payment.id)
    ) == 0


def test_reserved_quantity_equals_sum_of_held_payments(db_session):
    """Invariant 6 after reservations and one release."""
    event = _on_sale_event(db_session)
    p1 = _held_payment(db_session, event, 2)
    _held_payment(db_session, event, 3)
    _held_payment(db_session, event, 1)
    release_reservation(
        db_session, p1.id, to_status="expired", source="expiration", reason="TEST", now=NOW
    )

    reserved, _ = _counters(db_session, event)
    held_sum = db_session.scalar(
        select(func.coalesce(func.sum(Payment.quantity), 0)).where(
            Payment.event_id == event.id, Payment.reservation_status == "held"
        )
    )
    assert reserved == held_sum == 4
