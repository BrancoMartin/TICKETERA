"""Mercado Pago gateway (Checkout Pro preferences, payment lookups and refunds).

The rest of the code depends only on the ``PaymentProvider`` protocol and the
``ProviderPayment`` value object, so tests (and local runs) inject a fake provider
without network access. The real client talks to ``https://api.mercadopago.com``
with the configured access token; switching sandbox -> production is done only by
changing ``MERCADO_PAGO_ACCESS_TOKEN``/``MERCADO_PAGO_PUBLIC_KEY`` (FR-125).

No call here is made while a database row lock is held (data-model.md §4.3).
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Protocol

import httpx

from ..config import MP_SANDBOX_PREFIX, Settings

logger = logging.getLogger(__name__)

API_BASE_URL = "https://api.mercadopago.com"
CHECKOUT_REDIRECT_URL = "https://www.mercadopago.com.ar/checkout/v1/redirect?pref_id={pref_id}"
SANDBOX_CHECKOUT_REDIRECT_URL = (
    "https://sandbox.mercadopago.com.ar/checkout/v1/redirect?pref_id={pref_id}"
)
# ``account_money`` is missing on purpose: Mercado Pago does not allow excluding it.
EXCLUDABLE_PAYMENT_TYPES = (
    "credit_card",
    "debit_card",
    "prepaid_card",
    "ticket",
    "bank_transfer",
    "atm",
    "digital_currency",
    "digital_wallet",
    "crypto_transfer",
)
DEFAULT_TIMEOUT_SECONDS = 15.0


class ProviderError(RuntimeError):
    """The provider did not answer or answered with an unexpected error."""


class ProviderNotFound(ProviderError):
    """The provider does not know the requested resource."""


class ProviderHTTPError(ProviderError):
    """The provider answered with an HTTP error (other than 404).

    ``codes`` are the ``cause[].code`` values of the error body, as strings; the body
    itself is never kept nor logged.
    """

    def __init__(self, message: str, *, status_code: int, codes: tuple[str, ...] = ()) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.codes = codes


@dataclass(frozen=True)
class ProviderPayment:
    """Verified state of one provider payment (only the fields the domain uses)."""

    id: str
    status: str
    external_reference: str | None
    transaction_amount: Decimal | None
    currency_id: str | None
    transaction_amount_refunded: Decimal = Decimal(0)
    status_detail: str | None = None

    @classmethod
    def from_api(cls, data: dict[str, Any]) -> ProviderPayment:
        return cls(
            id=str(data.get("id")),
            status=str(data.get("status") or ""),
            status_detail=(str(data["status_detail"])[:120] if data.get("status_detail") else None),
            external_reference=(
                str(data["external_reference"]) if data.get("external_reference") else None
            ),
            transaction_amount=_decimal(data.get("transaction_amount")),
            currency_id=data.get("currency_id"),
            transaction_amount_refunded=_decimal(data.get("transaction_amount_refunded"))
            or Decimal(0),
        )


@dataclass(frozen=True)
class PreferenceRequest:
    payment_id: uuid.UUID
    title: str
    quantity: int
    unit_price: Decimal
    currency: str
    payer_name: str
    payer_lastname: str
    payer_email: str
    expires_at: datetime
    notification_url: str | None
    back_url: str | None
    excluded_payment_types: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class CreatedPreference:
    id: str
    checkout_url: str


@dataclass(frozen=True)
class ProviderRefund:
    """Answer of ``POST /v1/payments/{id}/refunds``: the refund id and its status."""

    id: str | None
    status: str | None


class PaymentProvider(Protocol):
    def create_preference(self, request: PreferenceRequest) -> CreatedPreference: ...

    def get_payment(self, provider_payment_id: str) -> ProviderPayment: ...

    def search_payments(self, external_reference: str) -> list[ProviderPayment]: ...

    def create_refund(
        self, merchant_payment_id: str, amount: Decimal | None, idempotency_key: str
    ) -> ProviderRefund: ...

    def checkout_url(self, preference_id: str) -> str: ...


def _decimal(value: Any) -> Decimal | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        # str() avoids binary float artifacts (e.g. 2000.1 -> 2000.1, not 2000.09999...).
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


def _cause_codes(response: httpx.Response) -> tuple[str, ...]:
    """``cause[].code`` of a Mercado Pago error body (a list or a single object)."""
    try:
        data = response.json()
    except ValueError:
        return ()
    cause = data.get("cause") if isinstance(data, dict) else None
    items = cause if isinstance(cause, list) else [cause]
    return tuple(
        str(item["code"]) for item in items if isinstance(item, dict) and item.get("code") is not None
    )


def excluded_payment_types(allowed: list[str]) -> list[str]:
    """Payment types to exclude so that only ``MP_ALLOWED_PAYMENT_TYPES`` remain (D-18).

    The money in the buyer's Mercado Pago account is always accepted by the provider.
    """
    if not allowed:
        return []
    allowed_set = {item.strip() for item in allowed if item.strip()}
    return [item for item in EXCLUDABLE_PAYMENT_TYPES if item not in allowed_set]


def _mp_datetime(value: datetime) -> str:
    """ISO 8601 with milliseconds and offset, the format the preference API expects."""
    return value.isoformat(timespec="milliseconds")


def build_preference_body(request: PreferenceRequest) -> dict[str, Any]:
    body: dict[str, Any] = {
        "items": [
            {
                "id": str(request.payment_id),
                "title": request.title[:256],
                "quantity": request.quantity,
                # The API expects a JSON number; the value has exactly two decimals.
                "unit_price": float(request.unit_price),
                "currency_id": request.currency,
            }
        ],
        "payer": {
            "name": request.payer_name,
            "surname": request.payer_lastname,
            "email": request.payer_email,
        },
        "external_reference": str(request.payment_id),
        # FR-118: the checkout link and offline payment methods never outlive the reservation.
        "expires": True,
        "expiration_date_to": _mp_datetime(request.expires_at),
        "date_of_expiration": _mp_datetime(request.expires_at),
        # Approved or rejected at once, never pending (owner decision of 2026-12-11).
        "binary_mode": True,
    }
    if request.notification_url:
        body["notification_url"] = request.notification_url
    if request.back_url:
        body["back_urls"] = {
            "success": request.back_url,
            "pending": request.back_url,
            "failure": request.back_url,
        }
        # Mercado Pago only accepts auto_return with a public HTTPS return URL.
        if request.back_url.startswith("https://"):
            body["auto_return"] = "approved"
    if request.excluded_payment_types:
        body["payment_methods"] = {
            "excluded_payment_types": [{"id": item} for item in request.excluded_payment_types]
        }
    return body


class MercadoPagoClient:
    """HTTP client for the Mercado Pago REST API."""

    def __init__(
        self,
        access_token: str,
        *,
        base_url: str = API_BASE_URL,
        transport: httpx.BaseTransport | None = None,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
    ) -> None:
        self._sandbox = access_token.upper().startswith(MP_SANDBOX_PREFIX)
        self._client = httpx.Client(
            base_url=base_url,
            timeout=timeout,
            transport=transport,
            headers={"Authorization": f"Bearer {access_token}"},
        )

    @property
    def sandbox(self) -> bool:
        return self._sandbox

    def checkout_url(self, preference_id: str) -> str:
        template = SANDBOX_CHECKOUT_REDIRECT_URL if self._sandbox else CHECKOUT_REDIRECT_URL
        return template.format(pref_id=preference_id)

    def _request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        try:
            response = self._client.request(method, path, **kwargs)
        except httpx.HTTPError as exc:
            logger.warning("Mercado Pago request failed: %s %s (%s)", method, path, type(exc).__name__)
            raise ProviderError("provider unreachable") from None
        if response.status_code == 404:
            raise ProviderNotFound("resource not found")
        if response.status_code >= 400:
            logger.warning("Mercado Pago error: %s %s -> HTTP %s", method, path, response.status_code)
            raise ProviderHTTPError(
                f"provider answered HTTP {response.status_code}",
                status_code=response.status_code,
                codes=_cause_codes(response),
            )
        try:
            return response.json()
        except ValueError:
            raise ProviderError("provider answered invalid JSON") from None

    def create_preference(self, request: PreferenceRequest) -> CreatedPreference:
        data = self._request(
            "POST",
            "/checkout/preferences",
            json=build_preference_body(request),
            headers={"X-Idempotency-Key": f"preference-{request.payment_id}"},
        )
        preference_id = str(data.get("id") or "")
        if not preference_id:
            raise ProviderError("preference without id")
        url = data.get("sandbox_init_point" if self._sandbox else "init_point")
        return CreatedPreference(id=preference_id, checkout_url=url or self.checkout_url(preference_id))

    def get_payment(self, provider_payment_id: str) -> ProviderPayment:
        data = self._request("GET", f"/v1/payments/{provider_payment_id}")
        return ProviderPayment.from_api(data)

    def search_payments(self, external_reference: str) -> list[ProviderPayment]:
        data = self._request(
            "GET",
            "/v1/payments/search",
            params={
                "external_reference": external_reference,
                "sort": "date_created",
                "criteria": "asc",
                "limit": 50,
            },
        )
        return [ProviderPayment.from_api(item) for item in data.get("results") or []]

    def create_refund(
        self, merchant_payment_id: str, amount: Decimal | None, idempotency_key: str
    ) -> ProviderRefund:
        """Ask for a refund: an empty body refunds the whole payment, ``amount`` a part (L3)."""
        data = self._request(
            "POST",
            f"/v1/payments/{merchant_payment_id}/refunds",
            # The API expects a JSON number; the value has exactly two decimals.
            json={} if amount is None else {"amount": float(amount)},
            headers={"X-Idempotency-Key": idempotency_key},
        )
        refund_id = data.get("id")
        return ProviderRefund(
            id=str(refund_id) if refund_id is not None else None,
            status=str(data["status"]) if data.get("status") else None,
        )


def provider_from_settings(settings: Settings) -> PaymentProvider:
    if settings.MERCADO_PAGO_ACCESS_TOKEN is None:
        raise ProviderError("MERCADO_PAGO_ACCESS_TOKEN is not configured")
    return MercadoPagoClient(settings.MERCADO_PAGO_ACCESS_TOKEN.get_secret_value())
