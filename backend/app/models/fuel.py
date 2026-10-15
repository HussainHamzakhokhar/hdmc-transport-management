"""Fuel record — fuel provided by Adda Manager and deducted from dumper fare."""
import uuid
import enum
from datetime import date, datetime
from typing import Optional, TYPE_CHECKING
from sqlalchemy import String, Text, Numeric, Date, DateTime, Boolean, Enum as SAEnum, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import Uuid

from .base import Base, UUIDMixin, TimestampMixin, SoftDeleteMixin
from .trip import PaymentStatus

if TYPE_CHECKING:
    from .trip import Trip
    from .fuel_station import FuelStation


class FuelProvider(str, enum.Enum):
    ADDA_MANAGER = "ADDA_MANAGER"
    FUEL_STATION = "FUEL_STATION"
    OTHER = "OTHER"


class FuelPayer(str, enum.Enum):
    """Who settles the pump's bill. Independent of deduct_from_fare, which
    decides whether the amount is recovered from the dumper's fare."""
    HDMC = "HDMC"
    DUMPER_OWNER = "DUMPER_OWNER"
    ADDA_MANAGER = "ADDA_MANAGER"


class FuelRecord(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "fuel_records"

    trip_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("trips.id", ondelete="CASCADE"), nullable=False
    )
    vehicle_number: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    fuel_liters: Mapped[Optional[float]] = mapped_column(Numeric(10, 3), nullable=True)
    fuel_amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)

    fuel_provider: Mapped[FuelProvider] = mapped_column(
        SAEnum(FuelProvider), default=FuelProvider.ADDA_MANAGER, nullable=False
    )
    fuel_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    receipt_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    deduct_from_fare: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    fuel_station_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("fuel_stations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    fuel_unit: Mapped[str] = mapped_column(String(20), default="LITERS", nullable=False)
    payer: Mapped[FuelPayer] = mapped_column(SAEnum(FuelPayer), default=FuelPayer.HDMC, nullable=False)
    payment_status: Mapped[PaymentStatus] = mapped_column(
        SAEnum(PaymentStatus), default=PaymentStatus.PENDING, nullable=False
    )
    paid_amount: Mapped[float] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    paid_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    document_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("documents.id", ondelete="SET NULL"), nullable=True
    )
    recorded_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    # The pump / material source's check: who confirmed this record against its receipt.
    confirmed_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    trip: Mapped["Trip"] = relationship("Trip", back_populates="fuel_records")
    fuel_station: Mapped[Optional["FuelStation"]] = relationship("FuelStation")

    def __repr__(self) -> str:
        return f"<FuelRecord trip={self.trip_id} amount={self.fuel_amount}>"
