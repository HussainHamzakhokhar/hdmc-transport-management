"""Commission record — Adda Manager commission deducted from gross fare."""
import uuid
import enum
from typing import Optional, TYPE_CHECKING
from sqlalchemy import String, Text, Numeric, Enum as SAEnum, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import Uuid

from .base import Base, UUIDMixin, TimestampMixin, SoftDeleteMixin

if TYPE_CHECKING:
    from .trip import Trip


class CommissionType(str, enum.Enum):
    FIXED_AMOUNT = "FIXED_AMOUNT"
    PERCENTAGE = "PERCENTAGE"


class Commission(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "commissions"

    trip_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("trips.id", ondelete="CASCADE"), nullable=False
    )

    gross_fare: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    commission_type: Mapped[CommissionType] = mapped_column(
        SAEnum(CommissionType), default=CommissionType.FIXED_AMOUNT, nullable=False
    )
    commission_amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    commission_rate: Mapped[Optional[float]] = mapped_column(
        Numeric(6, 4), nullable=True,
        comment="Used when commission_type = PERCENTAGE (e.g. 0.05 for 5%)"
    )
    net_fare: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    trip: Mapped["Trip"] = relationship("Trip", back_populates="commissions")

    def __repr__(self) -> str:
        return f"<Commission trip={self.trip_id} amount={self.commission_amount}>"
