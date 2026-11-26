"""Purchase start (T033, T034, T102; contracts.md §1.3, §1.4, §3.1; data-model.md §4.1-§4.2).

Precedence (first failure wins): ``404`` event -> ``400`` payload -> ``409
IDEMPOTENCY_CONFLICT`` -> ``409 EVENT_NOT_ON_SALE`` -> ``409 PAYMENT_EXPIRED`` ->
``SOLD_OUT`` -> ``CAPACITY_EXCEEDED``.

The reservation and the ``pending``/``held`` payment are created in one transaction;
the Mercado Pago preference is created afterwards, outside any transaction (FR-118).
A failed preference answers ``502`` and keeps the reservation until a retry with the
same ``Idempotency-Key`` or its expiry.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import unicodedata
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from email_validator import EmailNotValidError, validate_email
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..api.errors import ApiError
from ..config import Settings
from ..models import Event, Payment
from ..schemas import format_money
from .capacity import reserve_capacity
from .catalog import get_public_event, not_found
from .expiry import expire_payment
from .mercadopago import (
    PaymentProvider,
    PreferenceRequest,
    ProviderError,
    excluded_payment_types,
)
from .pricing import calculate_price, validate_quantity

logger = logging.getLogger(__name__)

FORBIDDEN_FIELDS = ("price", "total")
NAME_MAX = 100
# Letters (any script) and spaces; apostrophes and hyphens are accepted inside
# compound names (O'Brien, María-José).
_NAME_RE = re.compile(r"^[^\W\d_]+(?:[ '\-][^\W\d_]+)*$", re.UNICODE)


@dataclass(frozen=True)
class StartInput:
    event_slug: str | None
    buyer_name: str
    buyer_lastname: str
    buyer_email: str
    quantity: int
    companion_names: list[str | None] | None


def _bad_request(message: str, field: str | None = None) -> ApiError:
    details = {"field": field} if field else None
    return ApiError("BAD_REQUEST", 400, message, details=details)


def _clean_name(value: Any, field: str, *, code: str = "INVALID_NAME") -> str:
    if not isinstance(value, str):
        raise ApiError(code, 400, "The name is invalid", details={"field": field})
    cleaned = " ".join(unicodedata.normalize("NFC", value).split())
    if not cleaned or len(cleaned) > NAME_MAX or not _NAME_RE.match(cleaned):
        raise ApiError(code, 400, "The name is invalid", details={"field": field})
    return cleaned


def normalize_email(value: Any) -> str:
    if not isinstance(value, str) or len(value.strip()) > 254:
        raise ApiError("INVALID_EMAIL", 400, "The email is invalid")
    try:
        result = validate_email(value.strip(), check_deliverability=False)
    except EmailNotValidError:
        raise ApiError("INVALID_EMAIL", 400, "The email is invalid") from None
    return result.normalized.lower()


def parse_body(body: Any) -> dict[str, Any]:
    if not isinstance(body, dict):
        raise _bad_request("The request body must be a JSON object")
    for field in FORBIDDEN_FIELDS:
        if field in body:
            raise _bad_request("Prices are calculated by the server", field)
    return body


def validate_payload(body: dict[str, Any], event: Event) -> StartInput:
    quantity = body.get("quantity")
    if isinstance(quantity, bool) or not isinstance(quantity, int):
        raise ApiError("INVALID_QUANTITY", 400, "The quantity is outside the allowed range")
    validate_quantity(event, quantity)
    name = _clean_name(body.get("buyer_name"), "buyer_name")
    lastname = _clean_name(body.get("buyer_lastname"), "buyer_lastname")
    email = normalize_email(body.get("buyer_email"))
    companions_raw = body.get("companion_names")
    companions: list[str | None] | None = None
    if companions_raw is not None:
        if not isinstance(companions_raw, list) or len(companions_raw) != quantity:
            raise _bad_request("companion_names must have exactly one element per ticket", "companion_names")
        companions = []
        for item in companions_raw:
            if item is None or (isinstance(item, str) and not item.strip()):
                companions.append(None)
            else:
                companions.append(_clean_name(item, "companion_names", code="BAD_REQUEST"))
    return StartInput(event.slug, name, lastname, email, quantity, companions)


def payload_hash(data: StartInput) -> str:
    canonical = json.dumps(
        {
            "event_slug": data.event_slug,
            "buyer_name": data.buyer_name,
            "buyer_lastname": data.buyer_lastname,
            "buyer_email": data.buyer_email,
            "quantity": data.quantity,
            "companion_names": data.companion_names,
        },
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode()).hexdigest()


def resolve_event(db: Session, slug: Any) -> Event:
    if slug is None or slug == "":
        candidates = db.scalars(
            select(Event).where(Event.is_published.is_(True), Event.sales_status == "on_sale")
        ).all()
        if len(candidates) != 1:
            raise ApiError("EVENT_REQUIRED", 409, "An event must be selected")
        return candidates[0]
    if not isinstance(slug, str):
        raise not_found()
    return get_public_event(db, slug)


def start_response(payment: Payment, checkout_url: str | None) -> dict[str, Any]:
    return {
        "payment_id": str(payment.id),
        "preference_id": payment.preference_id,
        "payment_url": checkout_url,
        "quantity": payment.quantity,
        "unit_price": format_money(payment.unit_price),
        "subtotal": format_money(payment.subtotal_amount),
        "total": format_money(payment.amount),
        "currency": payment.currency,
        "expires_at": payment.expires_at.astimezone(UTC).isoformat().replace("+00:00", "Z"),
    }


def _existing(db: Session, key: uuid.UUID) -> Payment | None:
    return db.scalars(
        select(Payment)
        .where(Payment.idempotency_key == key)
        .execution_options(populate_existing=True)
    ).first()


def _check_replay(db: Session, payment: Payment, digest: str, now: datetime) -> Payment:
    if payment.idempotency_payload_hash != digest:
        raise ApiError("IDEMPOTENCY_CONFLICT", 409, "The key was used with a different purchase")
    if payment.reservation_status == "held" and payment.expires_at <= now:
        expire_payment(db, payment.id, now=now)
        db.commit()
        payment = _existing(db, payment.idempotency_key) or payment
    if payment.reservation_status != "held":
        raise ApiError("PAYMENT_EXPIRED", 409, "The reservation is no longer held")
    return payment


def start_purchase(
    db: Session,
    settings: Settings,
    provider: PaymentProvider,
    *,
    body: Any,
    idempotency_key: str | None,
    now: datetime | None = None,
) -> dict[str, Any]:
    now = now or datetime.now(UTC)
    body = parse_body(body)
    event = resolve_event(db, body.get("event_slug"))
    data = validate_payload(body, event)
    try:
        key = uuid.UUID(str(idempotency_key))
    except (ValueError, TypeError):
        raise _bad_request("Idempotency-Key must be a UUID", "Idempotency-Key") from None
    digest = payload_hash(data)

    payment = _existing(db, key)
    if payment is not None:
        payment = _check_replay(db, payment, digest, now)
    else:
        payment = _create_reserved_payment(db, settings, event, data, key, digest, now)

    return _ensure_preference(db, settings, provider, payment, event)


def _create_reserved_payment(
    db: Session,
    settings: Settings,
    event: Event,
    data: StartInput,
    key: uuid.UUID,
    digest: str,
    now: datetime,
) -> Payment:
    quote = calculate_price(event, data.quantity)
    try:
        reserve_capacity(db, event.id, data.quantity, now=now)
        payment = Payment(
            id=uuid.uuid4(),
            event_id=event.id,
            buyer_name=data.buyer_name,
            buyer_lastname=data.buyer_lastname,
            buyer_email=data.buyer_email,
            quantity=data.quantity,
            companion_names=data.companion_names,
            unit_price=quote.unit_price,
            subtotal_amount=quote.subtotal,
            amount=quote.total,
            currency=quote.currency,
            pricing_snapshot=quote.snapshot(),
            status="pending",
            reservation_status="held",
            idempotency_key=key,
            idempotency_payload_hash=digest,
            expires_at=now + timedelta(minutes=settings.RESERVATION_TTL_MINUTES),
        )
        db.add(payment)
        db.flush()
        db.commit()
        logger.info("Purchase started: payment_id=%s quantity=%d", payment.id, payment.quantity)
        return payment
    except IntegrityError:
        # Concurrent request with the same key: answer idempotently (contracts §1.4).
        db.rollback()
        existing = _existing(db, key)
        if existing is None:
            raise
        return _check_replay(db, existing, digest, now)
    except ApiError:
        db.rollback()
        raise


def _ensure_preference(
    db: Session, settings: Settings, provider: PaymentProvider, payment: Payment, event: Event
) -> dict[str, Any]:
    if payment.preference_id:
        return start_response(payment, provider.checkout_url(payment.preference_id))
    backend = (settings.BACKEND_PUBLIC_URL or "").rstrip("/")
    frontend = (settings.FRONTEND_PUBLIC_URL or "").rstrip("/")
    request = PreferenceRequest(
        payment_id=payment.id,
        title=f"{event.name or 'Entrada'} - Entrada",
        quantity=payment.quantity,
        unit_price=payment.unit_price,
        currency=payment.currency,
        payer_name=payment.buyer_name,
        payer_lastname=payment.buyer_lastname,
        payer_email=payment.buyer_email,
        expires_at=payment.expires_at,
        notification_url=f"{backend}/v1/webhooks/mercado-pago" if backend.startswith("https://") else None,
        back_url=f"{frontend}/payment/return?payment_id={payment.id}" if frontend else None,
        excluded_payment_types=excluded_payment_types(settings.MP_ALLOWED_PAYMENT_TYPES),
    )
    try:
        created = provider.create_preference(request)
    except ProviderError:
        raise ApiError("PAYMENT_PROVIDER_ERROR", 502, "The payment provider is unavailable") from None
    db.execute(
        update(Payment)
        .where(Payment.id == payment.id, Payment.preference_id.is_(None))
        .values(preference_id=created.id, preference_expires_at=payment.expires_at)
        .execution_options(synchronize_session=False)
    )
    db.commit()
    payment.preference_id = created.id
    return start_response(payment, created.checkout_url)
