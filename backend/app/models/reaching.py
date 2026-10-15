"""Reaching / Delivery confirmation record."""
import uuid
import enum
from datetime import date, datetime, time
from typing import Optional, TYPE_CHECKING
from sqlalchemy import String, Text, Numeric, Date, DateTime, Time, Boolean, Enum as SAEnum, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import Uuid

from .base import Base, UUIDMixin, TimestampMixin, SoftDeleteMixin
from .trip import ReachingStatus

if TYPE_CHECKING:
    from .trip import Trip


class Reaching(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "reachings"

    trip_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("trips.id", ondelete="CASCADE"), nullable=False
    )
    builty_number: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    vehicle_number: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    destination: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    arrival_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    arrival_time: Mapped[Optional[time]] = mapped_column(Time, nullable=True)

    receiver_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    receiver_phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    received_quantity_tons: Mapped[Optional[float]] = mapped_column(Numeric(10, 4), nullable=True)

    status: Mapped[ReachingStatus] = mapped_column(
        SAEnum(ReachingStatus), default=ReachingStatus.PENDING, nullable=False
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # The contractor's delivery check at site: material is satisfactory and
    # the weight is complete. Both ticked = delivery verified, pay order ready.
    material_ok: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    weight_ok: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    contractor_remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    contractor_confirmed_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    contractor_confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships
    trip: Mapped["Trip"] = relationship("Trip", back_populates="reachings")

    def __repr__(self) -> str:
        return f"<Reaching trip={self.trip_id} status={self.status}>"
