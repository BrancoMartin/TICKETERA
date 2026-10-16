import hashlib
import hmac
import logging
from typing import Any

import httpx

from ..config import settings

logger = logging.getLogger(__name__)

MP_API_BASE = "https://api.mercadopago.com"


class MercadoPagoError(Exception):
    """Raised when an interaction with the Mercado Pago API fails."""


def _auth_headers() -> dict[str, str]:
    if not settings.MERCADO_PAGO_ACCESS_TOKEN:
        raise MercadoPagoError("MERCADO_PAGO_ACCESS_TOKEN is not configured")
    return {
        "Authorization": f"Bearer {settings.MERCADO_PAGO_ACCESS_TOKEN}",
        "Content-Type": "application/json",
    }


async def create_preference(
    *,
    payment_id: str,
    title: str,
    quantity: int,
    unit_price: float,
    buyer_email: str,
    frontend_url: str,
    notification_url: str,
) -> dict[str, Any]:
    """Create a Mercado Pago checkout preference.

    Returns a dict with at least ``id`` and ``init_point``.
    """

    frontend_url = frontend_url.rstrip("/")

    payload = {
        "items": [
            {
                "title": title,
                "quantity": quantity,
                "unit_price": float(unit_price),
                "currency_id": "ARS",
            }
        ],
        "payer": {"email": buyer_email},
        "external_reference": payment_id,
        "notification_url": notification_url,
        "back_urls": {
            "success": f"{frontend_url}/ticket",
            "pending": f"{frontend_url}/ticket",
            "failure": f"{frontend_url}/checkout",
        },
    }

    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.post(
            f"{MP_API_BASE}/checkout/preferences",
            json=payload,
            headers=_auth_headers(),
        )

    if response.status_code >= 400:
        logger.error("Mercado Pago preference error: %s", response.text)
        raise MercadoPagoError("No se pudo crear la preferencia de pago")

    data = response.json()
    data.setdefault("init_point", data.get("sandbox_init_point"))
    return data


async def get_payment(merchant_payment_id: str) -> dict[str, Any]:
    """Fetch the authoritative payment status from Mercado Pago."""
    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.get(
            f"{MP_API_BASE}/v1/payments/{merchant_payment_id}",
            headers=_auth_headers(),
        )

    if response.status_code >= 400:
        logger.error("Mercado Pago payment fetch error: %s", response.text)
        raise MercadoPagoError("No se pudo consultar el pago en Mercado Pago")

    return response.json()


def verify_webhook_signature(
    *,
    x_signature: str | None,
    x_request_id: str | None,
    data_id: str | None,
) -> bool:
    """Validate the HMAC-SHA256 signature sent by Mercado Pago.

    If no webhook secret is configured (development), validation is skipped so
    the flow can be exercised locally.
    """
    secret = settings.MERCADO_PAGO_WEBHOOK_SECRET
    if not secret:
        logger.warning("MERCADO_PAGO_WEBHOOK_SECRET not set; skipping signature check")
        return True

    if not x_signature:
        return False

    parts: dict[str, str] = {}
    for chunk in x_signature.split(","):
        if "=" in chunk:
            key, _, value = chunk.partition("=")
            parts[key.strip()] = value.strip()

    ts = parts.get("ts")
    provided = parts.get("v1")
    if not ts or not provided:
        return False

    manifest = f"id:{data_id};request-id:{x_request_id};ts:{ts};"
    expected = hmac.new(
        secret.encode("utf-8"), manifest.encode("utf-8"), hashlib.sha256
    ).hexdigest()

    return hmac.compare_digest(expected, provided)
