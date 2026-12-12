"""Email outbox (T038; data-model.md §3.6, FR-073..FR-076, FR-120, FR-126).

* ``enqueue_purchase_email`` inserts one row per ``(payment_id, template)`` in the
  same transaction that issues the tickets (``ON CONFLICT DO NOTHING``).
* ``claim_next`` takes one message with a lease (``FOR UPDATE SKIP LOCKED``); a
  ``sending`` row whose lease expired becomes eligible again (crashed sender).
* ``enqueue_review_alert`` queues one email per purchase for the owner when a review is
  opened (NFR-006, owner decision of 2026-12-11); it carries no data of the buyer.
* ``enqueue_refund_link`` queues the single-use refund link of a purchase (S2, A1); the
  plain link lives only in this row until the message leaves: it is removed from the
  payload once the message is sent or given up. A new request replaces the row.
* ``enqueue_refund_alert`` tells the owner that a buyer confirmed a refund (A3).
* ``send_pending`` sends a batch: ``sent`` right after the SMTP server accepts the
  message, ``failed`` with exponential backoff for transient errors and
  ``failed_permanent`` for permanent ones or after ``MAX_ATTEMPTS``.

Links use the ticket ``access_token`` only; the ``qr_token`` never leaves the QR image.
"""

from __future__ import annotations

import logging
import smtplib
import ssl
import tempfile
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from email.message import EmailMessage
from html import escape
from pathlib import Path
from typing import Any, Protocol

from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from ..config import Settings
from ..models import EmailOutbox, Event, Payment, Ticket

logger = logging.getLogger(__name__)

TEMPLATE_PURCHASE = "ticket_purchase"
TEMPLATE_REVIEW_ALERT = "review_alert"
TEMPLATE_REFUND_LINK = "refund_link"
TEMPLATE_REFUND_ALERT = "refund_alert"
REVIEW_DESCRIPTIONS = {
    "LATE_APPROVAL": "El pago se aprobó después de vencida la reserva. No se emitieron entradas.",
    "AMOUNT_MISMATCH": "El importe cobrado no coincide con el de la compra. No se emitieron entradas.",
    "CURRENCY_MISMATCH": "La moneda cobrada no coincide con la de la compra. No se emitieron entradas.",
    "REFERENCE_MISMATCH": "El cobro no corresponde a la compra indicada. No se emitieron entradas.",
    "DUPLICATE_CHARGE": "La misma compra se cobró más de una vez.",
    "PARTIAL_REFUND": "Se devolvió una parte del pago. Las entradas no se modificaron.",
    "FULL_REFUND": "Se devolvió el pago completo. Las entradas activas se cancelaron.",
    "IN_MEDIATION": "El comprador abrió un reclamo en Mercado Pago.",
    "CHARGEBACK": "El comprador desconoció el pago ante su banco.",
    "EVENT_CANCELLED": (
        "El pago se aprobó después de cancelar el evento. No se emitieron entradas y la devolución "
        "quedó en cola."
    ),
    "REFUND_FAILED": (
        "Mercado Pago no aceptó la devolución automática. Hay que devolver el dinero a mano desde "
        "Mercado Pago."
    ),
    "DISPUTE_NOT_REFUNDED": (
        "El evento se canceló, pero la compra tiene un reclamo abierto en Mercado Pago y no se puede "
        "devolver automáticamente."
    ),
    "BUYER_REFUND_REQUESTED": (
        "El comprador confirmó el pedido de devolución. El sistema la pide a Mercado Pago "
        "automáticamente."
    ),
}
REVIEW_DEFAULT_DESCRIPTION = "Mercado Pago informó un estado que requiere revisión manual."
LEASE_SECONDS = 120
MAX_ATTEMPTS = 8
BASE_BACKOFF_SECONDS = 60
MAX_BACKOFF_SECONDS = 3600
TO_BE_CONFIRMED = "a confirmar"


class PermanentEmailError(RuntimeError):
    """The message can never be delivered as is (bad recipient, rejected content)."""


class TransientEmailError(RuntimeError):
    """Temporary failure; the message is retried with backoff."""


class EmailSender(Protocol):
    def send(self, message: EmailMessage) -> None: ...


def ticket_url(settings: Settings, access_token: uuid.UUID) -> str:
    base = (settings.FRONTEND_PUBLIC_URL or "").rstrip("/")
    return f"{base}/ticket/{access_token}"


def build_payload(settings: Settings, event: Event, tickets: list[Ticket]) -> dict[str, Any]:
    """Renderable data only: optional event fields that are empty are omitted (FR-126)."""
    venue = {
        key: value
        for key, value in {
            "name": event.venue_name,
            "address": event.venue_address,
            "city": event.city,
        }.items()
        if value
    }
    return {
        "event": {
            "name": event.name,
            "date": event.event_date.isoformat() if event.event_date else TO_BE_CONFIRMED,
            "start_time": event.start_time.strftime("%H:%M") if event.start_time else TO_BE_CONFIRMED,
            "timezone": event.timezone,
            "venue": venue,
        },
        "tickets": [
            {
                "sequence": ticket.ticket_sequence,
                "url": ticket_url(settings, ticket.access_token),
                "companion_name": ticket.companion_name,
            }
            for ticket in sorted(tickets, key=lambda item: item.ticket_sequence)
        ],
    }


def enqueue_purchase_email(
    db: Session, settings: Settings, payment: Payment, event: Event, tickets: list[Ticket]
) -> None:
    db.execute(
        insert(EmailOutbox)
        .values(
            id=uuid.uuid4(),
            payment_id=payment.id,
            event_id=payment.event_id,
            recipient=payment.buyer_email,
            template=TEMPLATE_PURCHASE,
            payload=build_payload(settings, event, tickets),
        )
        .on_conflict_do_nothing(index_elements=["payment_id", "template"])
    )


def enqueue_review_alert(db: Session, settings: Settings, payment: Payment, reason: str) -> None:
    """Queue the owner alert; a review opened again after being closed sends a new email."""
    _enqueue_owner_alert(db, settings, payment, reason, TEMPLATE_REVIEW_ALERT)


def enqueue_refund_alert(db: Session, settings: Settings, payment: Payment, reason: str) -> None:
    """Tell the owner that a buyer confirmed a refund; it carries no data of the buyer."""
    _enqueue_owner_alert(db, settings, payment, reason, TEMPLATE_REFUND_ALERT)


def _enqueue_owner_alert(db: Session, settings: Settings, payment: Payment, reason: str, template: str) -> None:
    if settings.ALERT_EMAIL is None:
        return
    values = {
        "recipient": settings.ALERT_EMAIL,
        "payload": {
            "reason": reason,
            "payment_id": str(payment.id),
            "event_name": db.scalar(select(Event.name).where(Event.id == payment.event_id)),
        },
    }
    db.execute(
        insert(EmailOutbox)
        .values(
            id=uuid.uuid4(),
            payment_id=payment.id,
            event_id=payment.event_id,
            template=template,
            **values,
        )
        .on_conflict_do_update(
            index_elements=["payment_id", "template"],
            set_={
                **values,
                "status": "pending",
                "attempts": 0,
                "locked_until": None,
                "next_attempt_at": None,
                "last_error": None,
                "last_error_code": None,
                "updated_at": func.now(),
            },
        )
    )


def refund_link_url(settings: Settings, token: str) -> str:
    base = (settings.FRONTEND_PUBLIC_URL or "").rstrip("/")
    return f"{base}/devolucion/{token}"


def enqueue_refund_link(
    db: Session, settings: Settings, payment: Payment, event: Event, token: str, ttl_hours: int
) -> None:
    """Queue (or replace) the refund link email of a purchase (S2, A1)."""
    values = {
        "recipient": payment.buyer_email,
        "payload": {
            "link": refund_link_url(settings, token),
            "event_name": event.name,
            "quantity": payment.quantity,
            "amount": f"{Decimal(payment.amount).quantize(Decimal('0.01')):f}",
            "currency": payment.currency,
            "ttl_hours": ttl_hours,
        },
    }
    db.execute(
        insert(EmailOutbox)
        .values(
            id=uuid.uuid4(),
            payment_id=payment.id,
            event_id=payment.event_id,
            template=TEMPLATE_REFUND_LINK,
            **values,
        )
        .on_conflict_do_update(
            index_elements=["payment_id", "template"],
            set_={
                **values,
                "status": "pending",
                "attempts": 0,
                "locked_until": None,
                "next_attempt_at": None,
                "sent_at": None,
                "last_error": None,
                "last_error_code": None,
                "updated_at": func.now(),
            },
        )
    )


def render_message(settings: Settings, row: EmailOutbox) -> EmailMessage:
    if row.template == TEMPLATE_REVIEW_ALERT:
        return _render_review_alert(settings, row, "Una compra necesita revisión")
    if row.template == TEMPLATE_REFUND_ALERT:
        return _render_review_alert(settings, row, "Un comprador pidió la devolución")
    if row.template == TEMPLATE_REFUND_LINK:
        return _render_refund_link(settings, row)
    return _render_purchase(settings, row)


def _new_message(settings: Settings, row: EmailOutbox, subject: str) -> EmailMessage:
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.SMTP_FROM or "no-reply@localhost"
    message["To"] = row.recipient
    return message


def _render_review_alert(settings: Settings, row: EmailOutbox, subject: str) -> EmailMessage:
    reason = str(row.payload.get("reason") or "")
    panel = f"{(settings.FRONTEND_PUBLIC_URL or '').rstrip('/')}/admin"
    message = _new_message(settings, row, subject)
    message.set_content(
        "\n".join(
            [
                "Una compra necesita atención.",
                "",
                REVIEW_DESCRIPTIONS.get(reason, REVIEW_DEFAULT_DESCRIPTION),
                "",
                f"Evento: {row.payload.get('event_name') or ''}",
                f"Compra: {row.payload.get('payment_id')}",
                f"Motivo: {reason}",
                "",
                f"Panel de administración: {panel}",
            ]
        )
    )
    return message


def _render_refund_link(settings: Settings, row: EmailOutbox) -> EmailMessage:
    payload = row.payload
    event_name = str(payload.get("event_name") or "")
    message = _new_message(settings, row, f"Pedido de devolución - {event_name or 'Evento'}")
    message.set_content(
        "\n".join(
            [
                "Recibimos un pedido de devolución para tu compra.",
                "",
                f"Evento: {event_name}",
                f"Entradas: {payload.get('quantity')}",
                f"Importe: {payload.get('amount')} {payload.get('currency')}",
                "",
                "Para confirmar la devolución, abre este enlace:",
                str(payload.get("link") or ""),
                "",
                f"El enlace vence en {payload.get('ttl_hours')} horas y se puede usar una sola vez.",
                "Si no pediste la devolución, ignora este correo: tus entradas siguen siendo válidas.",
            ]
        )
    )
    return message


def _render_purchase(settings: Settings, row: EmailOutbox) -> EmailMessage:
    payload = row.payload
    event = payload.get("event", {})
    tickets = payload.get("tickets", [])
    venue = event.get("venue") or {}
    venue_text = ", ".join(str(venue[key]) for key in ("name", "address", "city") if venue.get(key))
    lines = [
        "¡Gracias por tu compra!",
        "",
        f"Evento: {event.get('name') or ''}",
        f"Fecha: {event.get('date')}",
        f"Hora: {event.get('start_time')}",
    ]
    if venue_text:
        lines.append(f"Lugar: {venue_text}")
    lines += ["", "Tus entradas (cada enlace muestra el QR de una entrada):"]
    for ticket in tickets:
        label = f"Entrada {ticket['sequence']}"
        if ticket.get("companion_name"):
            label += f" ({ticket['companion_name']})"
        lines.append(f"- {label}: {ticket['url']}")
    lines += ["", "No compartas estos enlaces: quien tenga el enlace puede usar la entrada."]
    body = "\n".join(lines)

    html_items = "".join(
        f'<li><a href="{escape(t["url"])}">Entrada {t["sequence"]}'
        + (f" ({escape(t['companion_name'])})" if t.get("companion_name") else "")
        + "</a></li>"
        for t in tickets
    )
    html = (
        f"<p>¡Gracias por tu compra!</p>"
        f"<p><strong>{escape(str(event.get('name') or ''))}</strong><br>"
        f"Fecha: {escape(str(event.get('date')))} - Hora: {escape(str(event.get('start_time')))}"
        + (f"<br>Lugar: {escape(venue_text)}" if venue_text else "")
        + f"</p><p>Tus entradas:</p><ul>{html_items}</ul>"
        "<p>No compartas estos enlaces: quien tenga el enlace puede usar la entrada.</p>"
    )

    message = _new_message(settings, row, f"Tus entradas - {event.get('name') or 'Evento'}")
    message.set_content(body)
    message.add_alternative(html, subtype="html")
    return message


class SmtpSender:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def send(self, message: EmailMessage) -> None:
        settings = self._settings
        port = settings.SMTP_PORT or 587
        try:
            if port == 465:
                server: smtplib.SMTP = smtplib.SMTP_SSL(
                    settings.SMTP_HOST, port, timeout=20, context=ssl.create_default_context()
                )
            else:
                server = smtplib.SMTP(settings.SMTP_HOST, port, timeout=20)
            with server:
                if port != 465:
                    server.starttls(context=ssl.create_default_context())
                if settings.SMTP_USER and settings.SMTP_PASSWORD:
                    server.login(settings.SMTP_USER, settings.SMTP_PASSWORD.get_secret_value())
                server.send_message(message)
        except smtplib.SMTPRecipientsRefused as exc:
            if all(code >= 500 for code, _ in exc.recipients.values()):
                raise PermanentEmailError("RECIPIENT_REFUSED") from None
            raise TransientEmailError("RECIPIENT_DEFERRED") from None
        except smtplib.SMTPDataError as exc:
            if exc.smtp_code >= 500:
                raise PermanentEmailError(f"SMTP_{exc.smtp_code}") from None
            raise TransientEmailError(f"SMTP_{exc.smtp_code}") from None
        except smtplib.SMTPResponseException as exc:
            # Login, sender or connection refused: the account is wrong, not this message.
            raise TransientEmailError(f"SMTP_{exc.smtp_code}") from None
        except (smtplib.SMTPException, OSError) as exc:
            raise TransientEmailError(type(exc).__name__) from None


class FileSender:
    """Local/test sink: writes ``.eml`` files instead of sending (no SMTP configured)."""

    def __init__(self, directory: Path) -> None:
        self.directory = directory

    def send(self, message: EmailMessage) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        path = self.directory / f"{datetime.now(UTC):%Y%m%dT%H%M%S}-{uuid.uuid4().hex[:8]}.eml"
        path.write_bytes(bytes(message))
        logger.info("Email written to local sink %s", path)


def default_sender(settings: Settings) -> EmailSender:
    if settings.SMTP_HOST:
        return SmtpSender(settings)
    if settings.APP_ENV in ("local", "test"):
        return FileSender(Path(tempfile.gettempdir()) / "festival-mails")
    raise RuntimeError("SMTP is not configured")


def backoff_seconds(attempts: int) -> int:
    return min(BASE_BACKOFF_SECONDS * 2 ** max(attempts - 1, 0), MAX_BACKOFF_SECONDS)


_CLAIM_SQL = text(
    """
    UPDATE email_outbox
    SET status = 'sending',
        locked_until = now() + make_interval(secs => :lease_seconds),
        attempts = attempts + 1,
        updated_at = now()
    WHERE id = (
      SELECT id FROM email_outbox
      WHERE (status IN ('pending','failed') AND (next_attempt_at IS NULL OR next_attempt_at <= now()))
         OR (status = 'sending' AND locked_until < now())
      ORDER BY created_at
      FOR UPDATE SKIP LOCKED
      LIMIT 1
    )
    RETURNING id
    """
)


def claim_next(db: Session, lease_seconds: int = LEASE_SECONDS) -> uuid.UUID | None:
    row = db.execute(_CLAIM_SQL, {"lease_seconds": lease_seconds}).first()
    return row.id if row else None


@dataclass(frozen=True)
class SendResult:
    sent: int
    failed: int
    failed_permanent: int


def _finish(db: Session, outbox_id: uuid.UUID, values: dict[str, Any], *, drop_link: bool = False) -> None:
    """Record the outcome; ``drop_link`` removes the single-use refund link from the payload."""
    db.execute(
        text(
            "UPDATE email_outbox SET status = :status, locked_until = NULL, "
            "last_error = :last_error, last_error_code = :last_error_code, "
            "next_attempt_at = :next_attempt_at, sent_at = :sent_at, updated_at = now(), "
            "payload = CASE WHEN :drop_link THEN payload - 'link' ELSE payload END "
            "WHERE id = :id AND status = 'sending'"
        ),
        {
            "id": outbox_id,
            "last_error": None,
            "last_error_code": None,
            "next_attempt_at": None,
            "sent_at": None,
            "drop_link": drop_link,
            **values,
        },
    )


def send_pending(
    session_factory: Callable[[], Session],
    settings: Settings,
    sender: EmailSender | None = None,
    *,
    limit: int = 50,
) -> SendResult:
    """Send up to ``limit`` messages; each claim and each outcome is its own transaction."""
    sender = sender or default_sender(settings)
    sent = failed = permanent = 0
    for _ in range(limit):
        with session_factory() as db:
            outbox_id = claim_next(db)
            db.commit()
            if outbox_id is None:
                break
            row = db.scalars(
                select(EmailOutbox)
                .where(EmailOutbox.id == outbox_id)
                .execution_options(populate_existing=True)
            ).one()
            attempts = row.attempts
            payment_id, template = row.payment_id, row.template
            message = render_message(settings, row)
        try:
            sender.send(message)
        except PermanentEmailError as exc:
            outcome = {"status": "failed_permanent", "last_error_code": str(exc)[:60]}
            permanent += 1
        except Exception as exc:  # noqa: BLE001 - every other failure is retried
            code = str(exc)[:60] if isinstance(exc, TransientEmailError) else type(exc).__name__
            if attempts >= MAX_ATTEMPTS:
                outcome = {"status": "failed_permanent", "last_error_code": code}
                permanent += 1
            else:
                outcome = {
                    "status": "failed",
                    "last_error_code": code,
                    "next_attempt_at": datetime.now(UTC) + timedelta(seconds=backoff_seconds(attempts)),
                }
                failed += 1
        else:
            outcome = {"status": "sent", "sent_at": datetime.now(UTC)}
            sent += 1
        if outcome["status"] == "failed_permanent":
            logger.error(
                "Email will not be delivered: payment_id=%s template=%s error=%s",
                payment_id,
                template,
                outcome["last_error_code"],
            )
        drop_link = template == TEMPLATE_REFUND_LINK and outcome["status"] != "failed"
        with session_factory() as db:
            _finish(db, outbox_id, outcome, drop_link=drop_link)
            db.commit()
    if sent or failed or permanent:
        logger.info("Email outbox: sent=%d failed=%d failed_permanent=%d", sent, failed, permanent)
    return SendResult(sent=sent, failed=failed, failed_permanent=permanent)
