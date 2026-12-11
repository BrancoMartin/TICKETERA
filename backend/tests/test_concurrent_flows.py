"""Simultaneous purchases, notifications and cleanups on real connections (T050-T052).

SC-006, SC-008, SC-019, SC-020. Every request uses its own committed session, as in
production. Every value here is TEST DATA.
"""

from __future__ import annotations

import uuid
from collections import Counter
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from concurrency import run_in_threads
from factories import make_event
from sqlalchemy import func, select
from test_payment_flow import deliver

from src.models import EmailOutbox, Event, Payment, PaymentEvent, Ticket
from src.services import provider_processing
from src.services.expiry import expire_due_reservations
from src.services.reconciliation import reconcile_payment

UNIT = 1000


@pytest.fixture
def live(committed, shop_settings, fake_provider) -> Iterator:
    """``(client, session factory, event)``: the API over committed sessions."""
    from fastapi.testclient import TestClient

    from src.database import get_db
    from src.main import create_app

    factory, event_ids = committed
    with factory() as db:
        event = make_event(is_published=True, sales_status="on_sale", capacity=10, max_tickets_per_purchase=5)
        db.add(event)
        db.commit()
        event_ids.append(event.id)
    shop_settings.RATE_LIMIT_PURCHASE_EMAIL = shop_settings.RATE_LIMIT_PURCHASE_IP = 10_000
    app = create_app(shop_settings)
    app.state.payment_provider = fake_provider

    def own_session():
        with factory() as db:
            yield db

    app.dependency_overrides[get_db] = own_session
    with TestClient(app, base_url="https://testserver", raise_server_exceptions=False) as client:
        yield client, factory, event


def buy(client, event, quantity=1, key=None):
    return client.post(
        "/v1/payments/start",
        json={
            "event_slug": event.slug,
            "buyer_name": "Ana",
            "buyer_lastname": "Test",
            "buyer_email": "ana@example.com",
            "quantity": quantity,
        },
        headers={"Idempotency-Key": str(key or uuid.uuid4())},
    )


def paid(client, provider, event, quantity=2, charge="mp-1") -> uuid.UUID:
    response = buy(client, event, quantity)
    assert response.status_code == 200, response.text
    payment_id = uuid.UUID(response.json()["payment_id"])
    provider.set_payment(charge, "approved", payment_id, UNIT * quantity)
    return payment_id


def counters(factory, event) -> tuple[int, int]:
    with factory() as db:
        return tuple(
            db.execute(select(Event.reserved_quantity, Event.sold_quantity).where(Event.id == event.id)).one()
        )


def count(factory, model, *where) -> int:
    with factory() as db:
        return db.scalar(select(func.count()).select_from(model).where(*where))


# --- T050 ------------------------------------------------------------------------------------------


def test_fifty_simultaneous_purchases_sell_exactly_the_ten_places(live):
    client, factory, event = live
    responses = run_in_threads(50, lambda: buy(client, event))
    assert Counter(r.status_code for r in responses) == {200: 10, 409: 40}
    assert {r.json()["code"] for r in responses if r.status_code == 409} == {"SOLD_OUT"}
    assert counters(factory, event) == (10, 0)
    assert count(factory, Payment, Payment.event_id == event.id) == 10


def test_a_double_click_reserves_once(live):
    client, factory, event = live
    key = uuid.uuid4()
    responses = run_in_threads(10, lambda: buy(client, event, 3, key))
    assert {r.status_code for r in responses} == {200}
    assert len({r.json()["payment_id"] for r in responses}) == 1
    assert counters(factory, event) == (3, 0)


# --- T051 ------------------------------------------------------------------------------------------


@pytest.mark.parametrize("same_notification", [True, False])
def test_ten_simultaneous_notifications_issue_once(live, fake_provider, same_notification):
    client, factory, event = live
    payment_id = paid(client, fake_provider, event)
    event_id = str(uuid.uuid4()) if same_notification else None
    responses = run_in_threads(10, lambda: deliver(client, "mp-1", event_id=event_id))
    assert {r.status_code for r in responses} == {200}
    assert count(factory, Ticket, Ticket.payment_id == payment_id) == 2
    assert count(factory, EmailOutbox, EmailOutbox.payment_id == payment_id) == 1
    assert counters(factory, event) == (0, 2)


def test_a_failure_in_the_middle_leaves_nothing_and_the_retry_completes(live, fake_provider, monkeypatch):
    client, factory, event = live
    payment_id = paid(client, fake_provider, event)
    notification = str(uuid.uuid4())

    def explode(*args, **kwargs):
        raise RuntimeError("after issuing the tickets")

    with monkeypatch.context() as patch:
        patch.setattr(provider_processing, "enqueue_purchase_email", explode)
        assert deliver(client, "mp-1", event_id=notification).status_code == 500
    assert count(factory, Ticket, Ticket.payment_id == payment_id) == 0
    assert counters(factory, event) == (2, 0)

    assert deliver(client, "mp-1", event_id=notification).json() == {"status": "success"}
    assert deliver(client, "mp-1", event_id=notification).json() == {"status": "duplicate"}
    assert count(factory, Ticket, Ticket.payment_id == payment_id) == 2
    assert counters(factory, event) == (0, 2)


def test_simultaneous_refund_notifications_release_once(live, fake_provider):
    client, factory, event = live
    payment_id = paid(client, fake_provider, event)
    deliver(client, "mp-1")
    fake_provider.set_payment("mp-1", "refunded", payment_id, 2 * UNIT, refunded=2 * UNIT)
    responses = run_in_threads(10, lambda: deliver(client, "mp-1"))
    assert {r.status_code for r in responses} == {200}
    assert counters(factory, event) == (0, 0)
    assert count(factory, PaymentEvent, PaymentEvent.reason == "REFUND_EFFECTS_APPLIED") == 1


# --- T052 ------------------------------------------------------------------------------------------


@pytest.mark.parametrize("attempt", range(5))
def test_cleanup_notification_and_reconciliation_of_an_overdue_purchase(
    live, fake_provider, shop_settings, attempt
):
    client, factory, event = live
    payment_id = paid(client, fake_provider, event)
    with factory() as db:
        db.get(Payment, payment_id).expires_at = datetime.now(UTC) - timedelta(seconds=1)
        db.commit()

    def reconcile():
        with factory() as db:
            return reconcile_payment(
                db,
                shop_settings,
                fake_provider,
                payment_id,
                source="reconciliation",
                actor_label="owner-test",
                reason="race",
            )

    actions = [lambda: expire_due_reservations(factory), lambda: deliver(client, "mp-1"), reconcile] * 4
    results = run_in_threads(len(actions), lambda index: actions[index](), indexed=True)
    assert not [r for r in results if isinstance(r, Exception)]

    with factory() as db:
        payment = db.get(Payment, payment_id)
        assert (payment.status, payment.reservation_status) == ("late_approved", "released")
    assert count(factory, Ticket, Ticket.payment_id == payment_id) == 0
    assert counters(factory, event) == (0, 0)


@pytest.mark.parametrize("attempt", range(5))
def test_an_approval_racing_with_the_deadline_either_sells_or_releases(live, fake_provider, attempt):
    """Both outcomes are valid; a mix of them never is."""
    client, factory, event = live
    payment_id = paid(client, fake_provider, event)
    with factory() as db:
        db.get(Payment, payment_id).expires_at = datetime.now(UTC) + timedelta(milliseconds=15 * attempt)
        db.commit()

    actions = [lambda: expire_due_reservations(factory), lambda: deliver(client, "mp-1")] * 5
    results = run_in_threads(len(actions), lambda index: actions[index](), indexed=True)
    assert not [r for r in results if isinstance(r, Exception)]

    with factory() as db:
        status = db.get(Payment, payment_id).status
    tickets = count(factory, Ticket, Ticket.payment_id == payment_id)
    assert (status, tickets, counters(factory, event)) in [
        ("approved", 2, (0, 2)),
        ("late_approved", 0, (0, 0)),
    ]
