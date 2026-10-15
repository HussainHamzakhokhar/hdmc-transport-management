"""Payment record — supports partial payments."""
import uuid
import enum
from datetime import date
from typing import Optional, TYPE_CHECKING
from sqlalchemy import String, Text, Numeric, Date, Enum as SAEnum, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import Uuid

from .base import Base, UUIDMixin, TimestampMixin, SoftDeleteMixin
from .trip import PaymentStatus

if TYPE_CHECKING:
    from .trip import Trip
    from .user import User


class PartyType(str, enum.Enum):
    DUMPER_OWNER = "DUMPER_OWNER"
    ADDA_MANAGER = "ADDA_MANAGER"
    CONTRACTOR = "CONTRACTOR"
    FUEL_PROVIDER = "FUEL_PROVIDER"
    MATERIAL_PROVIDER = "MATERIAL_PROVIDER"
    OTHER = "OTHER"


class PaymentMethod(str, enum.Enum):
    CASH = "CASH"
    BANK_TRANSFER = "BANK_TRANSFER"
    CHEQUE = "CHEQUE"
    OTHER = "OTHER"


class Payment(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "payments"

    trip_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("trips.id", ondelete="CASCADE"), nullable=False
    )

    party_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    party_type: Mapped[PartyType] = mapped_column(
        SAEnum(PartyType), default=PartyType.DUMPER_OWNER, nullable=False
    )
    party_id: Mapped[Optional[uuid.UUID]] = mapped_column(Uuid(as_uuid=True), nullable=True)

    gross_amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    deductions: Mapped[float] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    net_amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    paid_amount: Mapped[float] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    remaining_amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)

    payment_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    payment_method: Mapped[Optional[PaymentMethod]] = mapped_column(SAEnum(PaymentMethod), nullable=True)
    reference_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    status: Mapped[PaymentStatus] = mapped_column(
        SAEnum(PaymentStatus), default=PaymentStatus.PENDING, nullable=False
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    recorded_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    document_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("documents.id", ondelete="SET NULL"), nullable=True
    )

    # Relationships
    trip: Mapped["Trip"] = relationship("Trip", back_populates="payments")
    recorder: Mapped[Optional["User"]] = relationship("User", foreign_keys=[recorded_by])

    def __repr__(self) -> str:
        return f"<Payment trip={self.trip_id} paid={self.paid_amount}/{self.net_amount}>"
