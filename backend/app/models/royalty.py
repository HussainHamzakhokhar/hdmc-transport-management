"""Royalty record — configurable per material, payer can be Adda or Contractor."""
import uuid
import enum
from datetime import date
from typing import Optional, TYPE_CHECKING
from sqlalchemy import String, Text, Numeric, Date, Boolean, Enum as SAEnum, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import Uuid

from .base import Base, UUIDMixin, TimestampMixin, SoftDeleteMixin
from .trip import RoyaltyPaidBy, RoyaltyStatus

if TYPE_CHECKING:
    from .trip import Trip
    from .material import Material


class Royalty(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "royalties"

    trip_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("trips.id", ondelete="CASCADE"), nullable=False
    )
    material_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("materials.id", ondelete="SET NULL"), nullable=True
    )

    royalty_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    rate: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)

    paid_by: Mapped[Optional[RoyaltyPaidBy]] = mapped_column(SAEnum(RoyaltyPaidBy), nullable=True)
    status: Mapped[RoyaltyStatus] = mapped_column(
        SAEnum(RoyaltyStatus), default=RoyaltyStatus.PENDING, nullable=False
    )

    # Recovered from the transporter's fare (HDMC pays the source on their behalf).
    deduct_from_fare: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    receipt_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    payment_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    supplier_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("material_suppliers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    document_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("documents.id", ondelete="SET NULL"), nullable=True
    )
    recorded_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    # Relationships
    trip: Mapped["Trip"] = relationship("Trip", back_populates="royalties")
    material: Mapped[Optional["Material"]] = relationship("Material", back_populates="royalties")

    def __repr__(self) -> str:
        return f"<Royalty trip={self.trip_id} amount={self.amount}>"
