"""Concurrency guarantees against real PostgreSQL (FR-016, FR-020, FR-106, quickstart §4.4).

These tests commit data through independent sessions (one per thread) and clean it up
in teardown, because the rollback-only ``db_session`` cannot be shared across threads.
"""

from __future__ import annotations

import threading
import uuid
from collections import Counter
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from conftest import TEST_DATABASE_URL
from factories import make_event, make_payment
from sqlalchemy import create_engine, delete, func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from src.api.errors import ApiError
from src.models import Event, EventAuditLog, Payment, PaymentEvent
from src.services.capacity import reserve_capacity
from src.services.expiry import expire_due_reservations


@pytest.fixture
def committed(migrated_engine) -> Iterator[tuple[sessionmaker[Session], list[uuid.UUID]]]:
    engine: Engine = create_engine(TEST_DATABASE_URL, poolclass=NullPool)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    event_ids: list[uuid.UUID] = []
    try:
        yield factory, event_ids
    finally:
        with factory() as db:
            payment_ids = select(Payment.id).where(Payment.event_id.in_(event_ids))
            db.execute(delete(PaymentEvent).where(PaymentEvent.payment_id.in_(payment_ids)))
            db.execute(delete(Payment).where(Payment.event_id.in_(event_ids)))
            db.execute(delete(EventAuditLog).where(EventAuditLog.event_id.in_(event_ids)))
            db.execute(delete(Event).where(Event.id.in_(event_ids)))
            db.commit()
        engine.dispose()


def _run_in_threads(count: int, target) -> list:
    barrier = threading.Barrier(count)
    results: list = [None] * count

    def worker(index: int) -> None:
        barrier.wait()
        results[index] = target()

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)
    return results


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

    outcomes = Counter(_run_in_threads(50, attempt))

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

    results = _run_in_threads(2, lambda: expire_due_reservations(factory, now=now))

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
