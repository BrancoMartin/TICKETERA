"""Refunds under simultaneous requests on real connections (S1, S2; A8).

Exactly one refund row per payment must result, whatever the interleaving. Every
value here is TEST DATA.
"""

from __future__ import annotations

import uuid
from collections import Counter
from collections.abc import Iterator

import pytest
from concurrency import run_in_threads
from conftest import ADMIN_TEST_PASSWORD, ADMIN_TEST_USER
from factories import make_event
from sqlalchemy import func, select, update
from test_payment_flow import deliver

from src.models import EmailOutbox, Event, Payment, Refund
from src.services.refunds import process_refunds

LINK_PREFIX = "https://shop.test.invalid/devolucion/"


@pytest.fixture
def live(committed, shop_settings, fake_provider) -> Iterator:
    """``(client, session factory, event)``: the API over committed sessions, logged in."""
    from fastapi.testclient import TestClient

    from src.database import get_db
    from src.main import create_app

    factory, event_ids = committed
    with factory() as db:
        event = make_event(is_published=True, sales_status="on_sale", capacity=10, max_tickets_per_purchase=5)
        db.add(event)
        db.commit()
        event_ids.append(event.id)
    for name in (
        "RATE_LIMIT_PURCHASE_EMAIL",
        "RATE_LIMIT_PURCHASE_IP",
        "RATE_LIMIT_ADMIN",
        "RATE_LIMIT_REFUND_REQUEST_IP",
        "RATE_LIMIT_REFUND_REQUEST_EMAIL",
        "RATE_LIMIT_REFUND_CONFIRM_IP",
    ):
        setattr(shop_settings, name, 10_000)
    app = create_app(shop_settings)
    app.state.payment_provider = fake_provider

    def own_session():
        with factory() as db:
            yield db

    app.dependency_overrides[get_db] = own_session
    with TestClient(app, base_url="https://testserver", raise_server_exceptions=False) as client:
        login = client.post("/v1/admin/session", json={"username": ADMIN_TEST_USER, "password": ADMIN_TEST_PASSWORD})
        assert login.status_code == 200
        yield client, factory, event


def paid(client, provider, event, charge) -> uuid.UUID:
    response = client.post(
        "/v1/payments/start",
        json={
            "event_slug": event.slug,
            "buyer_name": "Ana",
            "buyer_lastname": "Test",
            "buyer_email": "ana@example.com",
            "quantity": 1,
        },
        headers={"Idempotency-Key": str(uuid.uuid4())},
    )
    assert response.status_code == 200, response.text
    payment_id = uuid.UUID(response.json()["payment_id"])
    provider.set_payment(charge, "approved", payment_id, "1000.00")
    assert deliver(client, charge).status_code == 200
    return payment_id


def suspended_with_link(client, factory, provider, event, charge="mp-1") -> tuple[uuid.UUID, str]:
    payment_id = paid(client, provider, event, charge)
    with factory() as db:
        db.execute(update(Event).where(Event.id == event.id).values(occurrence_status="suspended"))
        db.commit()
    response = client.post(f"/v1/events/{event.slug}/refund-requests", json={"email": "ana@example.com"})
    assert response.status_code == 202
    with factory() as db:
        payload = db.scalar(
            select(EmailOutbox.payload).where(
                EmailOutbox.payment_id == payment_id, EmailOutbox.template == "refund_link"
            )
        )
    return payment_id, payload["link"].removeprefix(LINK_PREFIX)


def refund_rows(factory, payment_id) -> list[Refund]:
    with factory() as db:
        return list(db.scalars(select(Refund).where(Refund.payment_id == payment_id)))


def alerts(factory, payment_id) -> int:
    with factory() as db:
        return db.scalar(
            select(func.count())
            .select_from(EmailOutbox)
            .where(EmailOutbox.payment_id == payment_id, EmailOutbox.template == "refund_alert")
        )


def test_simultaneous_confirms_of_the_same_link_create_one_refund(live, fake_provider, shop_settings):
    client, factory, event = live
    shop_settings.ALERT_EMAIL = "owner@example.com"
    payment_id, token = suspended_with_link(client, factory, fake_provider, event)

    responses = run_in_threads(10, lambda: client.post(f"/v1/refund-requests/{token}/confirm"))

    assert Counter(r.status_code for r in responses) == {202: 1, 200: 9}
    assert {r.json()["status"] for r in responses} == {"requested"}
    (refund,) = refund_rows(factory, payment_id)
    assert refund.origin == "buyer_request"
    assert alerts(factory, payment_id) == 1


@pytest.mark.parametrize("round_", range(3))
def test_cancel_and_confirm_at_the_same_time_create_one_refund(live, fake_provider, round_):
    client, factory, event = live
    payment_id, token = suspended_with_link(client, factory, fake_provider, event)

    def act(index: int):
        if index == 0:
            return client.post(
                f"/v1/admin/events/{event.slug}/sales",
                json={"action": "cancel", "reason": "Lluvia", "confirm": True},
            )
        return client.post(f"/v1/refund-requests/{token}/confirm")

    cancelled, confirmed = run_in_threads(2, act, indexed=True)

    assert cancelled.status_code == 200, cancelled.text
    assert confirmed.status_code in (200, 202), confirmed.text
    assert confirmed.json() == {"status": "requested"}
    (refund,) = refund_rows(factory, payment_id)
    assert refund.origin == ("buyer_request" if confirmed.status_code == 202 else "event_cancelled")


def test_two_workers_submit_a_refund_once(live, fake_provider, shop_settings):
    client, factory, event = live
    payment_id = paid(client, fake_provider, event, "mp-1")
    assert client.post(
        f"/v1/admin/events/{event.slug}/sales",
        json={"action": "cancel", "reason": "Lluvia", "confirm": True},
    ).status_code == 200

    results = run_in_threads(4, lambda: process_refunds(factory, shop_settings, fake_provider))

    assert not [result for result in results if isinstance(result, Exception)]
    assert len(fake_provider.refunds) == 1
    (refund,) = refund_rows(factory, payment_id)
    assert refund.status == "completed"
    with factory() as db:
        assert db.scalar(select(Payment.status).where(Payment.id == payment_id)) == "refunded"
