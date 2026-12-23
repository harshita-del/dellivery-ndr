
import uuid
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    JSON,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, UUIDPrimaryKeyMixin, TimestampMixin


class Brand(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "brands"

    name: Mapped[str] = mapped_column(String(150), nullable=False)
    slug: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=False
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )

    shipments: Mapped[list["Shipment"]] = relationship(
        back_populates="brand",
        cascade="all, delete-orphan",
    )


class Shipment(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "shipments"

    __table_args__ = (
        UniqueConstraint(
            "brand_id",
            "awb",
            name="uq_shipments_brand_awb",
        ),
    )

    brand_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("brands.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    awb: Mapped[str] = mapped_column(String(100), nullable=False)
    external_order_id: Mapped[str | None] = mapped_column(
    String(100), nullable=True
    )

    customer_name: Mapped[str | None] = mapped_column(
        String(150), nullable=True
    )
    customer_phone: Mapped[str | None] = mapped_column(
        String(30), nullable=True
    )

    delivery_address: Mapped[str | None] = mapped_column(
        String(500), nullable=True
    )
    pincode: Mapped[str | None] = mapped_column(
        String(10), nullable=True
    )

    payment_mode: Mapped[str] = mapped_column(
        String(20), nullable=False
    )
    cod_amount: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), default=0, nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(30), default="in_transit", nullable=False
    )

    brand: Mapped["Brand"] = relationship(
        back_populates="shipments"
    )

    ndr_events: Mapped[list["NDREvent"]] = relationship(
        back_populates="shipment",
        cascade="all, delete-orphan",
    )


class NDREvent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ndr_events"

    __table_args__ = (
    UniqueConstraint(
        "external_event_id",
        name="uq_ndr_events_external_event_id",
    ),
    )

    shipment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("shipments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    external_event_id: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )

    failure_reason: Mapped[str] = mapped_column(
        String(100), nullable=False
    )
    attempt_number: Mapped[int] = mapped_column(
        Integer, default=1, nullable=False
    )

    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    raw_payload: Mapped[dict | None] = mapped_column(
        JSON, nullable=True
    )

    shipment: Mapped["Shipment"] = relationship(
        back_populates="ndr_events"
    )
