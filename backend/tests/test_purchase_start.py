"""POST /v1/payments/start (T033, T034, T102; contracts.md §1.3, §1.4, §3.1)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from factories import make_event
from sqlalchemy import select

from src.models import Event, Payment

START = "/v1/payments/start"


def body(event: Event, **overrides):
    values = {
        "event_slug": event.slug,
        "buyer_name": "Ana María",
        "buyer_lastname": "O'Brien",
        "buyer_email": "Ana@Example.COM",
        "quantity": 2,
    }
    values.update(overrides)
    return values


def post(shop, payload, key=None):
    return shop.post(START, json=payload, headers={"Idempotency-Key": key or str(uuid.uuid4())})


def test_start_reserves_capacity_and_creates_preference(shop, db_session, on_sale_event, fake_provider):
    response = post(shop, body(on_sale_event))
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["quantity"] == 2
    assert data["unit_price"] == "1000.00"
    assert data["total"] == "2000.00"
    assert data["currency"] == "ARS"
    assert data["preference_id"] == "pref-1"
    assert data["payment_url"].startswith("https://checkout.test.invalid/")

    payment = db_session.get(Payment, uuid.UUID(data["payment_id"]))
    db_session.refresh(payment)
    assert payment.status == "pending"
    assert payment.reservation_status == "held"
    assert payment.buyer_email == "ana@example.com"
    assert payment.preference_id == "pref-1"
    db_session.refresh(on_sale_event)
    assert on_sale_event.reserved_quantity == 2

    request = fake_provider.preferences[0]
    assert request.notification_url == "https://api.test.invalid/v1/webhooks/mercado-pago"
    assert request.expires_at == payment.expires_at


def test_same_key_and_payload_is_idempotent(shop, db_session, on_sale_event, fake_provider):
    key = str(uuid.uuid4())
    first = post(shop, body(on_sale_event), key)
    second = post(shop, body(on_sale_event), key)
    assert first.status_code == second.status_code == 200
    assert first.json()["payment_id"] == second.json()["payment_id"]
    assert len(fake_provider.preferences) == 1
    db_session.refresh(on_sale_event)
    assert on_sale_event.reserved_quantity == 2


def test_same_key_different_payload_conflicts(shop, on_sale_event):
    key = str(uuid.uuid4())
    assert post(shop, body(on_sale_event), key).status_code == 200
    response = post(shop, body(on_sale_event, quantity=3), key)
    assert response.status_code == 409
    assert response.json()["code"] == "IDEMPOTENCY_CONFLICT"


def test_replay_of_expired_reservation_returns_payment_expired(shop, db_session, on_sale_event):
    key = str(uuid.uuid4())
    payment_id = post(shop, body(on_sale_event), key).json()["payment_id"]
    payment = db_session.get(Payment, uuid.UUID(payment_id))
    payment.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db_session.flush()
    response = post(shop, body(on_sale_event), key)
    assert response.status_code == 409
    assert response.json()["code"] == "PAYMENT_EXPIRED"
    db_session.refresh(on_sale_event)
    assert on_sale_event.reserved_quantity == 0


def test_provider_failure_returns_502_and_retry_reuses_reservation(
    shop, db_session, on_sale_event, fake_provider
):
    key = str(uuid.uuid4())
    fake_provider.fail_preference = True
    response = post(shop, body(on_sale_event), key)
    assert response.status_code == 502
    assert response.json()["code"] == "PAYMENT_PROVIDER_ERROR"
    fake_provider.fail_preference = False
    retry = post(shop, body(on_sale_event), key)
    assert retry.status_code == 200
    db_session.refresh(on_sale_event)
    assert on_sale_event.reserved_quantity == 2


def test_sold_out_and_capacity_exceeded(shop, db_session):
    event = make_event(is_published=True, sales_status="on_sale", capacity=3, max_tickets_per_purchase=5)
    db_session.add(event)
    db_session.commit()
    exceeded = post(shop, body(event, quantity=4))
    assert exceeded.status_code == 409
    assert exceeded.json()["code"] == "CAPACITY_EXCEEDED"
    assert post(shop, body(event, quantity=3)).status_code == 200
    sold_out = post(shop, body(event, quantity=1))
    assert sold_out.status_code == 409
    assert sold_out.json()["code"] == "SOLD_OUT"


def test_event_not_on_sale(shop, db_session):
    event = make_event(is_published=True, sales_status="paused", capacity=10)
    db_session.add(event)
    db_session.commit()
    response = post(shop, body(event))
    assert response.status_code == 409
    assert response.json()["code"] == "EVENT_NOT_ON_SALE"


def test_unknown_or_unpublished_event_is_404(shop, db_session):
    hidden = make_event(is_published=False, capacity=10)
    db_session.add(hidden)
    db_session.commit()
    assert post(shop, body(hidden)).status_code == 404
    response = post(shop, {**body(hidden), "event_slug": "does-not-exist"})
    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"


def test_event_slug_optional_with_single_on_sale_event(shop, on_sale_event):
    payload = body(on_sale_event)
    del payload["event_slug"]
    assert post(shop, payload).status_code == 200


def test_missing_slug_without_on_sale_event_is_event_required(shop):
    payload = {"buyer_name": "Ana", "buyer_lastname": "Test", "buyer_email": "a@example.com", "quantity": 1}
    response = post(shop, payload)
    assert response.status_code == 409
    assert response.json()["code"] == "EVENT_REQUIRED"


def test_payload_validation_codes(shop, on_sale_event):
    shop.app.state.settings.RATE_LIMIT_PURCHASE_EMAIL = 1000  # every case shares one email
    cases = [
        ({"quantity": 0}, "INVALID_QUANTITY"),
        ({"quantity": 6}, "INVALID_QUANTITY"),
        ({"quantity": "2"}, "INVALID_QUANTITY"),
        ({"buyer_name": "R2D2"}, "INVALID_NAME"),
        ({"buyer_lastname": "   "}, "INVALID_NAME"),
        ({"buyer_email": "not-an-email"}, "INVALID_EMAIL"),
        ({"price": "1.00"}, "BAD_REQUEST"),
        ({"total": "1.00"}, "BAD_REQUEST"),
        ({"companion_names": ["Solo uno"]}, "BAD_REQUEST"),
    ]
    for override, code in cases:
        response = post(shop, body(on_sale_event, **override))
        assert response.status_code == 400, (override, response.text)
        assert response.json()["code"] == code, override


def test_invalid_json_and_missing_key_are_bad_request(shop, on_sale_event):
    raw = shop.post(START, content=b"{nope", headers={"Idempotency-Key": str(uuid.uuid4())})
    assert raw.status_code == 400
    assert raw.json()["code"] == "BAD_REQUEST"
    missing_key = shop.post(START, json=body(on_sale_event))
    assert missing_key.status_code == 400
    assert missing_key.json()["code"] == "BAD_REQUEST"


def test_404_precedes_payload_validation(shop):
    response = post(shop, {"event_slug": "does-not-exist", "quantity": 0})
    assert response.status_code == 404


def test_companion_names_are_stored_per_ticket(shop, db_session, on_sale_event):
    response = post(shop, body(on_sale_event, companion_names=["Juan Pérez", None]))
    assert response.status_code == 200
    payment = db_session.scalars(
        select(Payment).where(Payment.id == uuid.UUID(response.json()["payment_id"]))
    ).one()
    assert payment.companion_names == ["Juan Pérez", None]
