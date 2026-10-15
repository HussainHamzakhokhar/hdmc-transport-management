"""Contract model — transportation agreement between Contractor and Adda."""
import uuid
import enum
from datetime import date, datetime
from typing import Optional, List, TYPE_CHECKING
from sqlalchemy import String, Text, Numeric, Integer, Date, DateTime, Enum as SAEnum, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import Uuid

from .base import Base, UUIDMixin, TimestampMixin, SoftDeleteMixin
from .trip import RoyaltyPaidBy

if TYPE_CHECKING:
    from .contractor import Contractor
    from .adda import Adda
    from .material import Material
    from .material_supplier import MaterialSupplier
    from .user import User
    from .trip import Trip
    from .offer import TransportOffer


class ContractStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    SUBMITTED = "SUBMITTED"
    UNDER_REVIEW = "UNDER_REVIEW"
    CLARIFICATION_REQUESTED = "CLARIFICATION_REQUESTED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    PUBLISHED = "PUBLISHED"        # published to Addas / Dumper Owners as an offer
    ASSIGNED = "ASSIGNED"          # allocation confirmed by HDMC
    IN_PROGRESS = "IN_PROGRESS"
    ACTIVE = "ACTIVE"              # legacy: admin-created contracts before the offer workflow
    COMPLETED = "COMPLETED"
    SUSPENDED = "SUSPENDED"
    CANCELLED = "CANCELLED"


class Contract(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "contracts"

    contract_number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    contractor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("contractors.id", ondelete="RESTRICT"), nullable=False
    )
    adda_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("addas.id", ondelete="SET NULL"), nullable=True
    )
    project_name: Mapped[str] = mapped_column(String(255), nullable=False)
    material_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("materials.id", ondelete="SET NULL"), nullable=True
    )
    supplier_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("material_suppliers.id", ondelete="SET NULL"), nullable=True
    )
    loading_point: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    destination: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    quantity: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    quantity_unit: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    required_dumpers: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    # Fare per dumper/trip that HDMC quotes to the Contractor (visible to them).
    # The rate paid to transporters lives on the TransportOffer and is internal.
    fare_per_trip: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    # Who pays royalty to the material source: HDMC (option A) or the
    # Contractor directly (option B). Copied onto each trip.
    royalty_payer: Mapped[Optional[RoyaltyPaidBy]] = mapped_column(SAEnum(RoyaltyPaidBy), nullable=True)
    start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[ContractStatus] = mapped_column(
        SAEnum(ContractStatus), default=ContractStatus.DRAFT, nullable=False
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Review workflow — admin_notes are internal; review_note is shown to the
    # Contractor (rejection reason / clarification request).
    admin_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    review_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    reviewed_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    # Contractor <-> HDMC payment record — ticked by both sides.
    contractor_paid_confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    contractor_paid_confirmed_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    admin_received_confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    admin_received_confirmed_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    # Relationships
    contractor: Mapped["Contractor"] = relationship("Contractor", back_populates="contracts")
    adda: Mapped[Optional["Adda"]] = relationship("Adda", back_populates="contracts")
    material: Mapped[Optional["Material"]] = relationship("Material", back_populates="contracts")
    supplier: Mapped[Optional["MaterialSupplier"]] = relationship("MaterialSupplier", back_populates="contracts")
    creator: Mapped[Optional["User"]] = relationship("User", foreign_keys=[created_by])
    trips: Mapped[List["Trip"]] = relationship("Trip", back_populates="contract")
    offers: Mapped[List["TransportOffer"]] = relationship("TransportOffer", back_populates="contract")

    def __repr__(self) -> str:
        return f"<Contract {self.contract_number}>"
