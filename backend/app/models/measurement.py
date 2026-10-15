"""Measurement / Weighbridge record."""
import uuid
import enum
from datetime import date
from typing import Optional, TYPE_CHECKING
from sqlalchemy import String, Text, Numeric, Date, Boolean, CheckConstraint, Enum as SAEnum, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import Uuid

from .base import Base, UUIDMixin, TimestampMixin, SoftDeleteMixin

if TYPE_CHECKING:
    from .trip import Trip
    from .user import User


class VerificationStatus(str, enum.Enum):
    PENDING = "PENDING"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"


class Measurement(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "measurements"
    __table_args__ = (
        CheckConstraint(
            "tare_weight_kg <= gross_weight_kg AND gross_weight_kg >= 0",
            name="ck_measurements_weight_valid",
        ),
    )

    trip_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("trips.id", ondelete="CASCADE"), nullable=False
    )
    builty_number: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    vehicle_number: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    gross_weight_kg: Mapped[float] = mapped_column(Numeric(12, 3), nullable=False)
    tare_weight_kg: Mapped[float] = mapped_column(Numeric(12, 3), nullable=False)
    net_weight_kg: Mapped[float] = mapped_column(Numeric(12, 3), nullable=False)
    net_tons: Mapped[float] = mapped_column(Numeric(10, 4), nullable=False)

    measurement_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    weighbridge_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    receipt_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    verification_status: Mapped[VerificationStatus] = mapped_column(
        SAEnum(VerificationStatus), default=VerificationStatus.PENDING, nullable=False
    )
    verified_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    trip: Mapped["Trip"] = relationship("Trip", back_populates="measurements")
    verifier: Mapped[Optional["User"]] = relationship("User", foreign_keys=[verified_by])

    def __repr__(self) -> str:
        return f"<Measurement trip={self.trip_id} net={self.net_tons}t>"
