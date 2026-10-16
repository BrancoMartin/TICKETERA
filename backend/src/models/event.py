import uuid
from datetime import date as DateType
from datetime import datetime as DateTimeType
from datetime import time as TimeType

from sqlalchemy import CheckConstraint, DateTime, Integer, Numeric, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base


class Event(Base):
    __tablename__ = "events"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    date: Mapped[DateType] = mapped_column(nullable=False)
    time: Mapped[TimeType] = mapped_column(nullable=False)
    location: Mapped[str] = mapped_column(String(255), nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    reserved_quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    price: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    created_at: Mapped[DateTimeType] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[DateTimeType] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    __table_args__ = (
        CheckConstraint("capacity > 0", name="ck_events_capacity_positive"),
        CheckConstraint(
            "reserved_quantity >= 0", name="ck_events_reserved_quantity_non_negative"
        ),
        CheckConstraint(
            "reserved_quantity <= capacity",
            name="ck_events_reserved_quantity_lte_capacity",
        ),
        CheckConstraint("price > 0", name="ck_events_price_positive"),
    )
