import logging
import smtplib
from email.message import EmailMessage

from ..config import settings
from ..models import Event, Ticket
from .qr import generate_qr_png

logger = logging.getLogger(__name__)


def _format_date(value) -> str:
    return value.strftime("%d/%m/%Y")


def _format_time(value) -> str:
    return value.strftime("%H:%M")


def build_ticket_email(ticket: Ticket, event: Event) -> EmailMessage:
    link = f"{settings.FRONTEND_PUBLIC_URL}/ticket/{ticket.access_token}"

    message = EmailMessage()
    message["Subject"] = "Tu entrada para el Festival Wachín"
    message["From"] = settings.SMTP_FROM or settings.SMTP_USER
    message["To"] = ticket.buyer_email
    message.set_content(
        "Hola {name},\n\n"
        "Tu compra fue confirmada. Aquí están los datos de tu entrada:\n\n"
        "Evento: {event}\n"
        "Fecha: {date}\n"
        "Hora: {time}\n"
        "Lugar: {location}\n"
        "Comprador: {name} {lastname}\n"
        "Identificador: {ticket_id}\n\n"
        "Accedé a tu entrada y QR en:\n{link}\n\n"
        "Presentá el QR en la puerta del evento.\n".format(
            name=ticket.buyer_name,
            lastname=ticket.buyer_lastname,
            event=event.name,
            date=_format_date(event.date),
            time=_format_time(event.time),
            location=event.location,
            ticket_id=ticket.access_token,
            link=link,
        )
    )

    message.add_alternative(
        "<html><body>"
        f"<h2>{event.name}</h2>"
        f"<p>{_format_date(event.date)} - {_format_time(event.time)} - {event.location}</p>"
        f"<p><strong>{ticket.buyer_name} {ticket.buyer_lastname}</strong></p>"
        f"<p>Identificador: {ticket.access_token}</p>"
        f'<p><img src="cid:qr-{ticket.id}" alt="QR de la entrada" /></p>'
        f'<p><a href="{link}">Ver mi entrada online</a></p>'
        "</body></html>",
        subtype="html",
    )

    png = generate_qr_png(str(ticket.qr_token))
    message.get_payload()[1].add_related(
        png, maintype="image", subtype="png", cid=f"<qr-{ticket.id}>"
    )
    return message


def send_ticket_email(ticket: Ticket, event: Event) -> None:
    """Send the ticket email. Failures are logged but never raise."""
    if not settings.SMTP_HOST:
        logger.warning("SMTP not configured; skipping email to %s", ticket.buyer_email)
        return

    try:
        message = build_ticket_email(ticket, event)
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=20) as smtp:
            smtp.ehlo()
            smtp.starttls()
            smtp.ehlo()
            if settings.SMTP_USER:
                smtp.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            smtp.send_message(message)
        logger.info("Ticket email sent to %s", ticket.buyer_email)
    except Exception:
        logger.exception("Failed to send ticket email to %s", ticket.buyer_email)
