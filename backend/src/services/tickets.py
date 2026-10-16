from sqlalchemy.orm import Session

from ..models import Payment, Ticket


def create_tickets_for_payment(
    db: Session, payment: Payment, event_id
) -> list[Ticket]:
    """Create one active ticket per purchased unit.

    Runs inside the caller's transaction; it flushes but does not commit.
    """
    tickets: list[Ticket] = []
    for _ in range(payment.quantity):
        ticket = Ticket(
            payment_id=payment.id,
            event_id=event_id,
            status="active",
            buyer_name=payment.buyer_name,
            buyer_lastname=payment.buyer_lastname,
            buyer_email=payment.buyer_email,
        )
        db.add(ticket)
        tickets.append(ticket)

    db.flush()
    return tickets
