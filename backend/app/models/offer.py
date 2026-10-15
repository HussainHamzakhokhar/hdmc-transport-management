"""Transportation offers — HDMC's published version of a Contractor's
contract, sent to selected Addas / Dumper Owners who accept or decline
(inDrive-style), after which HDMC confirms how many dumpers each supplies.

The offer always points at the original contract; it carries only what a
transporter needs to decide (route, material, dumpers, rate, dates, terms),
never the Contractor's identity or HDMC's internal notes."""
import uuid
import enum
from datetime import date, datetime
from typing import Optional, List, TYPE_CHECKING

from sqlalchemy import (
    String, Text, Numeric, Integer, Date, DateTime, Enum as SAEnum, ForeignKey,
    UniqueConstraint, CheckConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import Uuid

from .base import Base, UUIDMixin, TimestampMixin
from .commission import CommissionType

if TYPE_CHECKING:
    from .contract import Contract
    from .material import Material
    from .material_supplier import MaterialSupplier
    from .fuel_station import FuelStation
    from .adda import Adda
    from .dumper_owner import DumperOwner
    from .user import User


class OfferStatus(str, enum.Enum):
    OPEN = "OPEN"
    PARTIALLY_ALLOCATED = "PARTIALLY_ALLOCATED"
    FULLY_ALLOCATED = "FULLY_ALLOCATED"
    CLOSED = "CLOSED"
    CANCELLED = "CANCELLED"


class OfferRateUnit(str, enum.Enum):
    PER_DUMPER = "PER_DUMPER"  # one full dumper load / trip
    PER_TON = "PER_TON"        # multiplied by measured net tons


class OfferRecipientType(str, enum.Enum):
    ADDA = "ADDA"
    DUMPER_OWNER = "DUMPER_OWNER"


class OfferResponseStatus(str, enum.Enum):
    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    DECLINED = "DECLINED"
    CONFIRMED = "CONFIRMED"        # HDMC confirmed an allocation of dumpers
    NOT_SELECTED = "NOT_SELECTED"  # offer closed / recipient released by HDMC


class TransportOffer(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "transport_offers"
    __table_args__ = (
        CheckConstraint("required_dumpers > 0", name="ck_offer_required_dumpers_positive"),
        CheckConstraint("rate >= 0", name="ck_offer_rate_non_negative"),
    )

    offer_number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    contract_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("contracts.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    material_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("materials.id", ondelete="SET NULL"), nullable=True
    )
    supplier_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("material_suppliers.id", ondelete="SET NULL"), nullable=True
    )
    fuel_station_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("fuel_stations.id", ondelete="SET NULL"), nullable=True
    )

    loading_point: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    destination: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    quantity: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    quantity_unit: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    required_dumpers: Mapped[int] = mapped_column(Integer, nullable=False)

    rate: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    rate_unit: Mapped[OfferRateUnit] = mapped_column(
        SAEnum(OfferRateUnit), default=OfferRateUnit.PER_DUMPER, nullable=False
    )
    # Commission HDMC keeps from each trip's fare (fixed rupees or fraction).
    commission_type: Mapped[Optional[CommissionType]] = mapped_column(SAEnum(CommissionType), nullable=True)
    commission_amount: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    commission_rate: Mapped[Optional[float]] = mapped_column(Numeric(6, 4), nullable=True)

    distance_km: Mapped[Optional[float]] = mapped_column(Numeric(10, 2), nullable=True)
    fuel_limit_liters: Mapped[Optional[float]] = mapped_column(Numeric(10, 3), nullable=True)
    expected_loading_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    terms: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    status: Mapped[OfferStatus] = mapped_column(
        SAEnum(OfferStatus), default=OfferStatus.OPEN, nullable=False, index=True
    )
    published_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    contract: Mapped["Contract"] = relationship("Contract", back_populates="offers")
    material: Mapped[Optional["Material"]] = relationship("Material")
    supplier: Mapped[Optional["MaterialSupplier"]] = relationship("MaterialSupplier")
    fuel_station: Mapped[Optional["FuelStation"]] = relationship("FuelStation")
    recipients: Mapped[List["OfferRecipient"]] = relationship(
        "OfferRecipient", back_populates="offer", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<TransportOffer {self.offer_number} {self.status}>"


class OfferRecipient(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "offer_recipients"
    __table_args__ = (
        UniqueConstraint("offer_id", "adda_id", name="uq_offer_recipient_adda"),
        UniqueConstraint("offer_id", "dumper_owner_id", name="uq_offer_recipient_owner"),
        CheckConstraint(
            "(recipient_type = 'ADDA' AND adda_id IS NOT NULL AND dumper_owner_id IS NULL) OR "
            "(recipient_type = 'DUMPER_OWNER' AND dumper_owner_id IS NOT NULL AND adda_id IS NULL)",
            name="ck_offer_recipient_target",
        ),
        CheckConstraint("dumpers_confirmed >= 0", name="ck_offer_recipient_confirmed_non_negative"),
    )

    offer_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("transport_offers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    recipient_type: Mapped[OfferRecipientType] = mapped_column(SAEnum(OfferRecipientType), nullable=False)
    adda_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("addas.id", ondelete="CASCADE"), nullable=True, index=True
    )
    dumper_owner_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("dumper_owners.id", ondelete="CASCADE"), nullable=True, index=True
    )

    status: Mapped[OfferResponseStatus] = mapped_column(
        SAEnum(OfferResponseStatus), default=OfferResponseStatus.PENDING, nullable=False
    )
    dumpers_offered: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    dumpers_confirmed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    response_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    responded_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    responded_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    confirmed_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    offer: Mapped["TransportOffer"] = relationship("TransportOffer", back_populates="recipients")
    adda: Mapped[Optional["Adda"]] = relationship("Adda")
    dumper_owner: Mapped[Optional["DumperOwner"]] = relationship("DumperOwner")
    responder: Mapped[Optional["User"]] = relationship("User", foreign_keys=[responded_by])

    @property
    def recipient_name(self) -> Optional[str]:
        if self.recipient_type == OfferRecipientType.ADDA:
            return self.adda.name if self.adda else None
        return self.dumper_owner.name if self.dumper_owner else None

    def __repr__(self) -> str:
        return f"<OfferRecipient offer={self.offer_id} {self.recipient_type} {self.status}>"
