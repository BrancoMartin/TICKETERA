"""Error envelope {error, code, details?} and normalization (T017, contracts.md §1.2-§1.3)."""

from __future__ import annotations

import logging
import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, EmailStr

from src.api.errors import ERROR_CODES, ApiError
from src.main import create_app

PII_EMAIL = "private.person@mailbox-provider.ar"  # synthetic


class ProbeBody(BaseModel):
    buyer_email: EmailStr
    quantity: int


@pytest.fixture
def probe_client() -> TestClient:
    app: FastAPI = create_app()

    @app.post("/v1/_probe/{item_id}")
    def probe(item_id: uuid.UUID, body: ProbeBody) -> dict:
        return {"ok": True}

    @app.get("/v1/_probe/api-error")
    def api_error() -> dict:
        raise ApiError("INVALID_QUANTITY", 400, "Quantity exceeds the allowed maximum", {"max_tickets_per_purchase": 5})

    @app.get("/v1/_probe/api-error-plain")
    def api_error_plain() -> dict:
        raise ApiError("SOLD_OUT", 409, "Sold out")

    @app.get("/v1/_probe/rate-limited")
    def rate_limited() -> dict:
        raise ApiError("RATE_LIMITED", 429, "Too many requests", headers={"Retry-After": "30"})

    @app.get("/v1/_probe/crash")
    def crash() -> dict:
        raise RuntimeError(f"database said: duplicate key {PII_EMAIL}")

    return TestClient(app, raise_server_exceptions=False)


def _assert_envelope(body: dict, code: str) -> None:
    assert set(body) <= {"error", "code", "details"}
    assert body["code"] == code
    assert isinstance(body["error"], str) and body["error"]


def test_contract_error_codes_table() -> None:
    assert ERROR_CODES["BAD_REQUEST"] == 400
    assert ERROR_CODES["NOT_FOUND"] == 404
    assert ERROR_CODES["EVENT_ALREADY_PUBLISHED"] == 409
    assert ERROR_CODES["TICKET_ACCESS_ENDED"] == 410
    assert ERROR_CODES["PAYMENT_VERIFICATION_FAILED"] == 422
    assert ERROR_CODES["RATE_LIMITED"] == 429
    assert ERROR_CODES["INTERNAL_ERROR"] == 500
    assert ERROR_CODES["PAYMENT_PROVIDER_ERROR"] == 502
    assert ERROR_CODES["REFUNDS_NOT_OPEN"] == 409
    assert ERROR_CODES["REFUND_NOT_ELIGIBLE"] == 409
    assert ERROR_CODES["REFUND_LINK_EXPIRED"] == 410
    assert len(ERROR_CODES) == 38


def test_api_error_rejects_unknown_code_or_wrong_status() -> None:
    with pytest.raises(ValueError):
        ApiError("NOT_A_CODE", 400, "x")
    with pytest.raises(ValueError):
        ApiError("SOLD_OUT", 400, "x")


def test_api_error_renders_envelope_with_details(probe_client: TestClient) -> None:
    response = probe_client.get("/v1/_probe/api-error")
    assert response.status_code == 400
    assert response.json() == {
        "error": "Quantity exceeds the allowed maximum",
        "code": "INVALID_QUANTITY",
        "details": {"max_tickets_per_purchase": 5},
    }


def test_api_error_without_details_omits_the_key(probe_client: TestClient) -> None:
    response = probe_client.get("/v1/_probe/api-error-plain")
    assert response.status_code == 409
    assert response.json() == {"error": "Sold out", "code": "SOLD_OUT"}


def test_api_error_headers_are_forwarded(probe_client: TestClient) -> None:
    response = probe_client.get("/v1/_probe/rate-limited")
    assert response.status_code == 429
    assert response.headers["Retry-After"] == "30"
    assert response.json() == {"error": "Too many requests", "code": "RATE_LIMITED"}


@pytest.mark.parametrize(
    ("path", "kwargs"),
    [
        (f"/v1/_probe/{uuid.uuid4()}", {"content": b"{not json", "headers": {"Content-Type": "application/json"}}),
        ("/v1/_probe/not-a-uuid", {"json": {"buyer_email": PII_EMAIL, "quantity": 1}}),
        (f"/v1/_probe/{uuid.uuid4()}", {"json": {"buyer_email": PII_EMAIL}}),
        (f"/v1/_probe/{uuid.uuid4()}", {"json": {"buyer_email": PII_EMAIL, "quantity": "many"}}),
        (f"/v1/_probe/{uuid.uuid4()}", {"json": {"buyer_email": "not-an-email-" + PII_EMAIL.replace("@", "#"), "quantity": 1}}),
    ],
)
def test_validation_errors_are_normalized_to_400_bad_request(
    probe_client: TestClient, path: str, kwargs: dict
) -> None:
    response = probe_client.post(path, **kwargs)
    assert response.status_code == 400
    body = response.json()
    _assert_envelope(body, "BAD_REQUEST")
    assert body["error"] == "Invalid request"
    assert all(set(field) == {"loc", "type"} for field in body["details"]["fields"])
    # Never echo the submitted values (PII) back to the client.
    assert "private.person" not in response.text
    assert "many" not in response.text


def test_valid_probe_request_succeeds(probe_client: TestClient) -> None:
    response = probe_client.post(
        f"/v1/_probe/{uuid.uuid4()}", json={"buyer_email": PII_EMAIL, "quantity": 1}
    )
    assert response.status_code == 200
    assert response.json() == {"ok": True}


def test_unknown_route_returns_404_envelope(client: TestClient) -> None:
    response = client.get("/v1/does-not-exist")
    assert response.status_code == 404
    assert response.json() == {"error": "Resource not found", "code": "NOT_FOUND"}


ACTIONS = ("occurrence", "publish", "sales", "unpublish", "validation")


def test_wrong_method_returns_envelope(client: TestClient) -> None:
    response = client.delete("/health")
    assert response.status_code == 405
    assert response.json() == {"error": "Method not allowed", "code": "METHOD_NOT_ALLOWED"}


def test_unhandled_error_is_500_without_internal_details(
    probe_client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.ERROR):
        response = probe_client.get("/v1/_probe/crash")
    assert response.status_code == 500
    assert response.json() == {"error": "Internal error", "code": "INTERNAL_ERROR"}
    assert PII_EMAIL not in response.text
    assert "Traceback" not in response.text
    assert "RuntimeError" in caplog.text
    assert PII_EMAIL not in caplog.text


def test_only_the_contract_routes_are_served(client: TestClient) -> None:
    """T086: no legacy route comes back by accident."""
    served = {
        (method.upper(), path)
        for path, operations in client.app.openapi()["paths"].items()
        for method in operations
    }
    event, admin_event = "/v1/events/{slug}", "/v1/admin/events/{slug}"
    payment = "/v1/admin/payments/{payment_id}"
    assert served == {
        ("GET", "/health"),
        ("GET", "/v1/events"),
        ("GET", event),
        ("POST", "/v1/payments/start"),
        ("GET", "/v1/payments/{payment_id}/status"),
        ("POST", "/v1/webhooks/mercado-pago"),
        ("GET", "/v1/tickets/{access_token}"),
        ("GET", "/v1/tickets/{access_token}/qr.png"),
        ("POST", "/v1/events/{event_slug}/tickets/{qr_token}/validate"),
        ("POST", "/v1/tickets/{qr_token}/validate"),
        ("GET", "/v1/admin/session"),
        ("POST", "/v1/admin/session"),
        ("DELETE", "/v1/admin/session"),
        ("GET", "/v1/admin/events"),
        ("POST", "/v1/admin/events"),
        ("GET", admin_event),
        ("PATCH", admin_event),
        *{("POST", f"{admin_event}/{action}") for action in ACTIONS},
        *{("GET", f"{admin_event}/{view}") for view in ("audit", "buyers", "capacity")},
        ("GET", "/v1/admin/payments"),
        *{("POST", f"{payment}/{action}") for action in ("reconcile", "resend-email", "review")},
        ("POST", "/v1/admin/tickets/cancel"),
        ("POST", "/v1/events/{slug}/refund-requests"),
        ("GET", "/v1/refund-requests/{token}"),
        ("POST", "/v1/refund-requests/{token}/confirm"),
    }


@pytest.mark.parametrize(
    "legacy_path",
    [
        ("GET", f"/v1/tickets/qr/{uuid.uuid4()}.png"),
    ],
)
def test_legacy_001_routes_are_not_served(client: TestClient, legacy_path: tuple[str, str]) -> None:
    method, path = legacy_path
    response = client.request(method, path, json={})
    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"
