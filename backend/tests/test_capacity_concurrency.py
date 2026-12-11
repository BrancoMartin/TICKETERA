"""Concurrency guarantees against real PostgreSQL (FR-016, FR-020, FR-106, quickstart §4.4).

These tests commit data through independent sessions (one per thread) and clean it up
in teardown, because the rollback-only ``db_session`` cannot be shared across threads.
"""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime, timedelta

from concurrency import run_in_threads
from factories import make_event, make_payment
from sqlalchemy import func, select

from src.api.errors import ApiError
from src.models import Event, Payment, PaymentEvent
from src.services.capacity import reserve_capacity
from src.services.expiry import expire_due_reservations


def test_concurrent_reservations_never_oversell(committed):
    factory, event_ids = committed
    with factory() as db:
        event = make_event(is_published=True, sales_status="on_sale", capacity=10)
        db.add(event)
        db.commit()
        event_ids.append(event.id)

    def attempt() -> str:
        with factory() as db:
            try:
                reserve_capacity(db, event.id, 1)
                db.commit()
                return "RESERVED"
            except ApiError as exc:
                db.rollback()
                return exc.code

    outcomes = Counter(run_in_threads(50, attempt))

    assert outcomes["RESERVED"] == 10
    assert outcomes["SOLD_OUT"] + outcomes["CAPACITY_EXCEEDED"] == 40
    with factory() as db:
        reserved, sold, capacity = db.execute(
            select(Event.reserved_quantity, Event.sold_quantity, Event.capacity).where(
                Event.id == event.id
            )
        ).one()
    assert (reserved, sold) == (10, 0)
    assert reserved + sold <= capacity


def test_parallel_expiry_releases_a_reservation_only_once(committed):
    factory, event_ids = committed
    now = datetime.now(UTC)
    with factory() as db:
        event = make_event(
            is_published=True, sales_status="on_sale", capacity=10, reserved_quantity=3
        )
        db.add(event)
        db.flush()
        payment = make_payment(event, quantity=3, expires_at=now - timedelta(minutes=1))
        db.add(payment)
        db.commit()
        event_ids.append(event.id)

    results = run_in_threads(2, lambda: expire_due_reservations(factory, now=now))

    assert sum(result.expired for result in results) == 1
    with factory() as db:
        assert db.scalar(select(Event.reserved_quantity).where(Event.id == event.id)) == 0
        assert db.execute(
            select(Payment.status, Payment.reservation_status).where(Payment.id == payment.id)
        ).one() == ("expired", "released")
        assert db.scalar(
            select(func.count()).select_from(PaymentEvent).where(
                PaymentEvent.payment_id == payment.id
            )
        ) == 1
