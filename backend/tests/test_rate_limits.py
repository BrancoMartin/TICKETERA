"""Rate limiting (T054, T056; contracts.md §1.6, FR-060). Every value here is TEST DATA."""

from __future__ import annotations

import json
import logging
import uuid

import pytest
from conftest import ADMIN_TEST_USER, SCANNER_TEST_SECRET
from test_payment_flow import deliver, start, tickets_of

from src.services.rate_limit import RateLimiter


def assert_limited(response) -> None:
    assert (response.status_code, response.json()["code"]) == (429, "RATE_LIMITED")
    assert 1 <= int(response.headers["retry-after"]) <= 60


def limits(client, **values) -> None:
    for name, value in values.items():
        setattr(client.app.state.settings, name, value)


# --- The counter itself -------------------------------------------------------------------------


def test_limiter_counts_per_key_and_resets_after_the_window():
    now = [100.0]
    limiter = RateLimiter(window_seconds=60, clock=lambda: now[0])
    assert [limiter.hit("b", "a", 2) for _ in range(3)] == [None, None, 60]
    assert limiter.hit("b", "other", 2) is None
    assert limiter.hit("other bucket", "a", 2) is None
    now[0] += 45.5
    assert limiter.hit("b", "a", 2) == 15
    now[0] += 15
    assert limiter.hit("b", "a", 2) is None


def test_limiter_memory_is_bounded():
    now = [0.0]
    limiter = RateLimiter(window_seconds=60, max_keys=100, clock=lambda: now[0])
    for index in range(1000):
        now[0] += 0.001
        limiter.hit("b", str(index), 5)
    assert len(limiter) <= 100


# --- Purchase -------------------------------------------------------------------------------------


def buy(shop, event, email):
    return shop.post(
        "/v1/payments/start",
        json={
            "event_slug": event.slug,
            "buyer_name": "Ana",
            "buyer_lastname": "Test",
            "buyer_email": email,
            "quantity": 1,
        },
        headers={"Idempotency-Key": str(uuid.uuid4())},
    )


def test_purchases_are_limited_per_email(shop, on_sale_event):
    for _ in range(5):
        assert buy(shop, on_sale_event, "ana@example.com").status_code == 200
    assert_limited(buy(shop, on_sale_event, " ANA@example.com "))
    assert buy(shop, on_sale_event, "other@example.com").status_code == 200


def test_purchases_are_limited_per_ip_whatever_the_body(shop, on_sale_event):
    limits(shop, RATE_LIMIT_PURCHASE_IP=3)
    for index in range(3):
        assert buy(shop, on_sale_event, f"buyer{index}@example.com").status_code == 200
    assert_limited(buy(shop, on_sale_event, "buyer9@example.com"))
    assert_limited(shop.post("/v1/payments/start", content=b"not json"))


# --- Public reads ----------------------------------------------------------------------------------


def test_payment_status_is_limited_per_ip(shop, on_sale_event):
    payment_id = start(shop, on_sale_event)
    limits(shop, RATE_LIMIT_PUBLIC_IP=2)
    path = f"/v1/payments/{payment_id}/status"
    assert [shop.get(path).status_code for _ in range(2)] == [200, 200]
    assert_limited(shop.get(path))


def test_ticket_view_and_qr_share_the_limit(shop, db_session, on_sale_event, fake_provider):
    payment_id = start(shop, on_sale_event)
    fake_provider.set_payment("mp-1", "approved", payment_id, "2000.00")
    deliver(shop, "mp-1")
    token = tickets_of(db_session, payment_id)[0].access_token
    limits(shop, RATE_LIMIT_PUBLIC_IP=2)
    assert shop.get(f"/v1/tickets/{token}").status_code == 200
    assert shop.get(f"/v1/tickets/{token}/qr.png").status_code == 200
    limited = shop.get(f"/v1/tickets/{token}")
    assert_limited(limited)
    assert limited.headers["cache-control"] == "no-store"


def test_catalog_and_webhooks_are_not_limited(shop, on_sale_event):
    limits(shop, RATE_LIMIT_PUBLIC_IP=1, RATE_LIMIT_PURCHASE_IP=1)
    assert {shop.get("/v1/events").status_code for _ in range(5)} == {200}
    assert {deliver(shop, "mp-unknown").status_code for _ in range(5)} == {200}


# --- Administration and scanner ---------------------------------------------------------------------


def test_administration_is_limited_per_credential(admin):
    limits(admin, RATE_LIMIT_ADMIN=3)
    assert [admin.get("/v1/admin/events").status_code for _ in range(3)] == [200] * 3
    assert_limited(admin.get("/v1/admin/events"))


def test_anonymous_requests_do_not_spend_the_administration_limit(admin):
    limits(admin, RATE_LIMIT_ADMIN=2)
    from fastapi.testclient import TestClient

    anonymous = TestClient(admin.app, base_url="https://testserver")
    assert {anonymous.get("/v1/admin/events").status_code for _ in range(5)} == {401}
    assert admin.get("/v1/admin/events").status_code == 200


def test_scanner_is_limited_per_credential(admin_client):
    limits(admin_client, RATE_LIMIT_SCANNER=2)
    headers = {"Authorization": f"Bearer {SCANNER_TEST_SECRET}"}
    path = f"/v1/events/missing/tickets/{uuid.uuid4()}/validate"
    assert [admin_client.post(path, headers=headers).status_code for _ in range(2)] == [404, 404]
    assert_limited(admin_client.post(path, headers=headers))
    assert admin_client.post(path).status_code == 401


# --- Login ------------------------------------------------------------------------------------------------


def login(client, password="wrong-password"):
    return client.post("/v1/admin/session", json={"username": ADMIN_TEST_USER, "password": password})


def test_login_block_says_when_to_retry_and_failures_leave_a_security_record(admin_client, caplog):
    with caplog.at_level(logging.WARNING, logger="security"):
        for _ in range(5):
            assert login(admin_client).status_code == 401
        blocked = login(admin_client)
    assert (blocked.status_code, blocked.json()["code"]) == (429, "RATE_LIMITED")
    assert 1 <= int(blocked.headers["retry-after"]) <= 15 * 60
    records = [json.loads(r.getMessage()) for r in caplog.records if r.name == "security"]
    assert [r["event"] for r in records] == ["admin_auth_failed"] * 5
    assert set(records[0]) == {"event", "route", "ip", "received_at", "reason"}
    assert "wrong-password" not in caplog.text and ADMIN_TEST_USER not in caplog.text


# --- Cross-origin headers used by the frontend ---------------------------------------------------------


@pytest.mark.parametrize("header", ["Idempotency-Key", "If-Match", "Content-Type"])
def test_cors_allows_the_contract_headers(client, header):
    from fastapi.testclient import TestClient

    from src.main import create_app

    settings = client.app.state.settings.model_copy(update={"CORS_ORIGINS": ["https://shop.test.invalid"]})
    with TestClient(create_app(settings)) as cross:
        response = cross.options(
            "/v1/payments/start",
            headers={
                "Origin": "https://shop.test.invalid",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": header,
            },
        )
    assert response.status_code == 200
    assert header.lower() in response.headers["access-control-allow-headers"].lower()
