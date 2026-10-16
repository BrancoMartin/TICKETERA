import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
    func,
    Enum as SQLAlchemyEnum
)
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base


class PaymentStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"
    refunded = "refunded"


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    buyer_name: Mapped[str] = mapped_column(String(100), nullable=False)
    buyer_lastname: Mapped[str] = mapped_column(String(100), nullable=False)
    buyer_email: Mapped[str] = mapped_column(String(255), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    amount: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    status: Mapped[PaymentStatus] = mapped_column(
    SQLAlchemyEnum(
        PaymentStatus,
        name="payment_status",
        values_callable=lambda enum_cls: [item.value for item in enum_cls],
        create_type=False,
        validate_strings=True,
    ),
    nullable=False,
    default=PaymentStatus.pending,
)
    merchant_payment_id: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    idempotency_key: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), nullable=False, unique=True
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    __table_args__ = (
        CheckConstraint(
            "quantity BETWEEN 1 AND 5", name="ck_payments_quantity_range"
        ),
        CheckConstraint("amount > 0", name="ck_payments_amount_positive"),
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected', 'refunded')",
            name="ck_payments_status_valid",
        ),
        UniqueConstraint("merchant_payment_id", name="uq_payments_merchant_payment_id"),
        Index("ix_payments_status", "status"),
    )
