"""Mercado Pago HTTP client and webhook signature (no network; TEST DATA only)."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from decimal import Decimal

import httpx
import pytest

from src.services.mercadopago import (
    MercadoPagoClient,
    PreferenceRequest,
    ProviderError,
    ProviderNotFound,
    excluded_payment_types,
)
from src.services.webhooks import build_manifest, sign


def request(**overrides) -> PreferenceRequest:
    values = dict(
        payment_id=uuid.uuid4(),
        title="Synthetic Event - Entrada",
        quantity=2,
        unit_price=Decimal("1000.00"),
        currency="ARS",
        payer_name="Ana",
        payer_lastname="Test",
        payer_email="ana@example.com",
        expires_at=datetime(2030, 1, 1, 12, 0, tzinfo=UTC),
        notification_url="https://api.example.com/v1/webhooks/mercado-pago",
        back_url="https://shop.example.com/payment/return",
    )
    values.update(overrides)
    return PreferenceRequest(**values)


def test_create_preference_sends_snapshot_and_expiry():
    seen = {}

    def handler(http_request: httpx.Request) -> httpx.Response:
        seen["auth"] = http_request.headers["authorization"]
        seen["idempotency"] = http_request.headers["x-idempotency-key"]
        seen["body"] = json.loads(http_request.content)
        return httpx.Response(201, json={"id": "pref-9", "sandbox_init_point": "https://sandbox/x"})

    client = MercadoPagoClient("TEST-synthetic-token", transport=httpx.MockTransport(handler))
    req = request()
    created = client.create_preference(req)
    assert created.id == "pref-9"
    assert created.checkout_url == "https://sandbox/x"
    assert seen["auth"] == "Bearer TEST-synthetic-token"
    assert seen["idempotency"] == f"preference-{req.payment_id}"
    body = seen["body"]
    assert body["external_reference"] == str(req.payment_id)
    assert body["items"][0]["unit_price"] == 1000.0
    assert body["expires"] is True
    assert body["expiration_date_to"].startswith("2030-01-01T12:00:00.000")
    assert body["auto_return"] == "approved"
    # Owner decision of 2026-12-11: only approved or rejected, never a pending payment.
    assert body["binary_mode"] is True


def test_production_token_uses_init_point():
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(201, json={"id": "p", "init_point": "https://prod/x"})

    client = MercadoPagoClient("APP_USR-synthetic", transport=httpx.MockTransport(handler))
    assert client.sandbox is False
    assert client.create_preference(request()).checkout_url == "https://prod/x"


def test_get_payment_errors_are_typed():
    def handler(http_request: httpx.Request) -> httpx.Response:
        if http_request.url.path.endswith("/missing"):
            return httpx.Response(404, json={})
        if http_request.url.path.endswith("/boom"):
            return httpx.Response(500, json={})
        return httpx.Response(
            200,
            json={"id": 7, "status": "approved", "external_reference": "ref", "transaction_amount": 2000.1,
                  "currency_id": "ARS"},
        )

    client = MercadoPagoClient("TEST-x", transport=httpx.MockTransport(handler))
    payment = client.get_payment("7")
    assert payment.transaction_amount == Decimal("2000.1")
    with pytest.raises(ProviderNotFound):
        client.get_payment("missing")
    with pytest.raises(ProviderError):
        client.get_payment("boom")


def test_excluded_payment_types():
    assert excluded_payment_types([]) == []
    excluded = excluded_payment_types(["credit_card", "debit_card"])
    assert "ticket" in excluded and "credit_card" not in excluded
    assert "crypto_transfer" in excluded


def test_account_money_is_never_excluded():
    """Mercado Pago does not allow excluding it; asking for it would break every sale."""
    assert "account_money" not in excluded_payment_types(["credit_card"])


def test_signature_manifest_matches_mercado_pago_format():
    assert build_manifest("ABC123", "req-1", "17") == "id:abc123;request-id:req-1;ts:17;"
    assert build_manifest(None, None, "17") == "ts:17;"
    assert len(sign("secret", "1", "r", "17")) == 64
