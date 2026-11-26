"""Mercado Pago webhook reception (T035, T040; data-model.md §3.5 and §4.9, FR-049, FR-117).

Order: signature -> register/count attempt -> ``duplicate`` if already
``processed``/``ignored`` -> mark ``processing`` -> query the provider (no open
transaction) -> business transaction that also marks ``processed`` -> respond.

Signature (Mercado Pago ``x-signature``): header ``ts=<ts>,v1=<hex>``; the HMAC-SHA256
of the manifest ``id:<data.id>;request-id:<x-request-id>;ts:<ts>;`` with the webhook
secret. Parts whose value is missing are left out of the manifest. ``data.id`` comes
from the query string (lower-cased when alphanumeric), falling back to the body.
"""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import json
import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from ..config import Settings
from .mercadopago import PaymentProvider, ProviderError, ProviderNotFound
from .provider_processing import process_provider_payment

logger = logging.getLogger(__name__)
security_log = logging.getLogger("security")

PAYMENT_TOPICS = frozenset({"payment"})


class InvalidSignature(Exception):
    pass


@dataclass(frozen=True)
class WebhookOutcome:
    http_status: int
    body: dict[str, Any]


def truncate_ip(ip: str | None) -> str | None:
    if not ip:
        return None
    try:
        address = ipaddress.ip_address(ip)
    except ValueError:
        return None
    prefix = 24 if address.version == 4 else 48
    return str(ipaddress.ip_network(f"{ip}/{prefix}", strict=False).network_address)


def log_invalid_signature(route: str, ip: str | None, reason: str) -> None:
    security_log.warning(
        json.dumps(
            {
                "event": "webhook_signature_invalid",
                "route": route,
                "ip": truncate_ip(ip),
                "received_at": datetime.now(UTC).isoformat(),
                "reason": reason,
            }
        )
    )


def _parse_signature_header(header: str) -> dict[str, str]:
    parts: dict[str, str] = {}
    for item in header.split(","):
        key, _, value = item.strip().partition("=")
        if key and value:
            parts[key.strip()] = value.strip()
    return parts


def build_manifest(data_id: str | None, request_id: str | None, ts: str) -> str:
    manifest = ""
    if data_id:
        manifest += f"id:{data_id.lower() if data_id.isalnum() else data_id};"
    if request_id:
        manifest += f"request-id:{request_id};"
    manifest += f"ts:{ts};"
    return manifest


def sign(secret: str, data_id: str | None, request_id: str | None, ts: str) -> str:
    """Helper used by tests and local tooling to produce a valid ``v1`` signature."""
    manifest = build_manifest(data_id, request_id, ts)
    return hmac.new(secret.encode(), manifest.encode(), hashlib.sha256).hexdigest()


def verify_signature(
    settings: Settings,
    *,
    signature_header: str | None,
    request_id: str | None,
    data_id: str | None,
) -> None:
    secret = settings.MERCADO_PAGO_WEBHOOK_SECRET
    if secret is None:
        if settings.APP_ENV == "local":
            return  # FR-049: only the local profile with an empty secret skips the check
        raise InvalidSignature("secret not configured")
    if not signature_header:
        raise InvalidSignature("missing signature")
    if not request_id:
        # contracts.md §4.1: x-request-id is mandatory whenever the signature is checked.
        raise InvalidSignature("missing request id")
    parts = _parse_signature_header(signature_header)
    ts, received = parts.get("ts"), parts.get("v1")
    if not ts or not received:
        raise InvalidSignature("malformed signature")
    expected = sign(secret.get_secret_value(), data_id, request_id, ts)
    if not hmac.compare_digest(expected, received.lower()):
        raise InvalidSignature("signature mismatch")


def extract_notification(body: dict[str, Any], query: dict[str, str]) -> tuple[str | None, str | None, str | None]:
    """Return (provider_event_id, topic, data_id) from a webhook body and query string."""
    data = body.get("data") if isinstance(body.get("data"), dict) else {}
    data_id = query.get("data.id") or query.get("id") or (str(data["id"]) if data.get("id") else None)
    topic = body.get("type") or body.get("topic") or query.get("type") or query.get("topic")
    event_id = str(body["id"]) if body.get("id") not in (None, "") else None
    return event_id, (str(topic) if topic else None), data_id


def payload_hash(raw: bytes) -> str:
    try:
        canonical = json.dumps(json.loads(raw or b"{}"), sort_keys=True, separators=(",", ":"))
    except ValueError:
        canonical = raw.decode("utf-8", "replace")
    return hashlib.sha256(canonical.encode()).hexdigest()


_REGISTER_SQL = text(
    """
    INSERT INTO webhook_events (id, provider, dedupe_key, provider_event_id, event_type, data_id,
                                payload_hash, result, attempts, received_at, last_attempt_at)
    VALUES (gen_random_uuid(), 'mercadopago', :dedupe_key, :provider_event_id, :event_type,
            :data_id, :payload_hash, 'received', 1, now(), now())
    ON CONFLICT (provider, dedupe_key)
    DO UPDATE SET attempts = webhook_events.attempts + 1, last_attempt_at = now()
    RETURNING id, result
    """
)


def mark_processing(db: Session, webhook_id: Any) -> None:
    """Mark a registered notification ``processing`` (caller commits)."""
    _mark(db, webhook_id, "processing")


def _mark(db: Session, webhook_id: Any, result: str, **values: Any) -> None:
    db.execute(
        text(
            "UPDATE webhook_events SET result = :result, error_code = :error_code, "
            "external_reference = COALESCE(:external_reference, external_reference), "
            "processed_at = CASE WHEN :result IN ('processed','ignored') THEN now() ELSE processed_at END "
            "WHERE id = :id"
        ),
        {
            "id": webhook_id,
            "result": result,
            "error_code": values.get("error_code"),
            "external_reference": values.get("external_reference"),
        },
    )


def handle_webhook(
    db: Session,
    settings: Settings,
    provider_factory: Callable[[], PaymentProvider],
    *,
    raw_body: bytes,
    body: dict[str, Any],
    query: dict[str, str],
) -> WebhookOutcome:
    """Steps 2-8 of §4.9 (the signature was verified by the caller)."""
    provider_event_id, topic, data_id = extract_notification(body, query)
    digest = payload_hash(raw_body)
    dedupe_key = f"id:{provider_event_id}" if provider_event_id else f"hash:{digest}"

    registered = db.execute(
        _REGISTER_SQL,
        {
            "dedupe_key": dedupe_key[:300],
            "provider_event_id": provider_event_id,
            "event_type": (topic or "")[:60] or None,
            "data_id": data_id,
            "payload_hash": digest,
        },
    ).one()
    db.commit()
    webhook_id = registered.id
    if registered.result in ("processed", "ignored"):
        return WebhookOutcome(200, {"status": "duplicate"})

    if topic not in PAYMENT_TOPICS or not data_id:
        _mark(db, webhook_id, "ignored")
        db.commit()
        return WebhookOutcome(200, {"status": "ignored"})

    _mark(db, webhook_id, "processing")
    db.commit()
    return process_notification(db, settings, provider_factory, webhook_id=webhook_id, data_id=data_id)


def process_notification(
    db: Session,
    settings: Settings,
    provider_factory: Callable[[], PaymentProvider],
    *,
    webhook_id: Any,
    data_id: str,
    source: str = "webhook",
) -> WebhookOutcome:
    """Steps 5-8 of §4.9 for a registered notification already marked ``processing``.

    Shared by the webhook route and the reconciliation sweep (T049), which reprocesses
    notifications left in ``error`` (FR-117, FR-119).
    """
    try:
        provider_payment = provider_factory().get_payment(data_id)
    except ProviderNotFound:
        _mark(db, webhook_id, "ignored", error_code="PROVIDER_NOT_FOUND")
        db.commit()
        return WebhookOutcome(200, {"status": "ignored"})
    except Exception as exc:  # noqa: BLE001 - provider down or not configured: retryable
        if not isinstance(exc, ProviderError):
            logger.warning("Payment provider unavailable for webhook: %s", type(exc).__name__)
        _mark(db, webhook_id, "error", error_code="PAYMENT_PROVIDER_ERROR")
        db.commit()
        return WebhookOutcome(500, {"error": "Error al procesar", "code": "INTERNAL_ERROR"})

    try:
        result = process_provider_payment(db, settings, provider_payment, source=source)
        _mark(db, webhook_id, result.outcome, external_reference=provider_payment.external_reference)
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Webhook processing failed: webhook_id=%s", webhook_id)
        _mark(
            db,
            webhook_id,
            "error",
            error_code="PROCESSING_ERROR",
            external_reference=provider_payment.external_reference,
        )
        db.commit()
        return WebhookOutcome(500, {"error": "Error al procesar", "code": "INTERNAL_ERROR"})

    status = "ignored" if result.outcome == "ignored" else "success"
    return WebhookOutcome(200, {"status": status})
