from sqlalchemy import UUID, Column, DateTime, Enum, ForeignKey, String, Index
from sqlalchemy.sql import func

from ..database import Base


class Ticket(Base):
    __tablename__ = "tickets"

    id = Column(UUID(as_uuid=True), primary_key=True, default=func.gen_random_uuid())
    payment_id = Column(
        UUID(as_uuid=True),
        ForeignKey("payments.id", ondelete="CASCADE"),
        nullable=False,
    )
    event_id = Column(
        UUID(as_uuid=True),
        ForeignKey("events.id", ondelete="CASCADE"),
        nullable=False,
    )
    access_token = Column(UUID(as_uuid=True), unique=True, nullable=False)
    qr_token = Column(UUID(as_uuid=True), unique=True, nullable=False)
    status = Column(
        Enum("active", "used", "cancelled", name="ticket_status"),
        nullable=False,
    )
    buyer_name = Column(String(100), nullable=False)
    buyer_lastname = Column(String(100), nullable=False)
    buyer_email = Column(String(255), nullable=False)
    used_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    __table_args__ = (
        Index("ix_tickets_payment_id", "payment_id"),
        Index("ix_tickets_event_id", "event_id"),
        Index("ix_tickets_status", "status"),
    )