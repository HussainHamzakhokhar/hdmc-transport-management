"""Marketplace: admin-configured zone/material rate tables + the
contractor-request -> admin-approval -> adda/dumper-owner-lock workflow."""
import uuid
import enum
from datetime import datetime
from typing import Optional, TYPE_CHECKING
from sqlalchemy import String, Text, Numeric, Boolean, DateTime, Enum as SAEnum, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import Uuid

from .base import Base, UUIDMixin, TimestampMixin

if TYPE_CHECKING:
    from .material import Material
    from .contractor import Contractor
    from .adda import Adda
    from .dumper_owner import DumperOwner
    from .user import User


class RateZone(Base, UUIDMixin, TimestampMixin):
    """A pricing zone / 'Pull' group (e.g. 'Pull 116', 'Pull 123, 119, 126')."""
    __tablename__ = "rate_zones"

    name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    def __repr__(self) -> str:
        return f"<RateZone {self.name}>"


class MaterialRate(Base, UUIDMixin, TimestampMixin):
    """Rs./unit rate for one material in one zone."""
    __tablename__ = "material_rates"
    __table_args__ = (UniqueConstraint("material_id", "zone_id", name="uq_material_rate_zone"),)

    material_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("materials.id", ondelete="CASCADE"), nullable=False
    )
    zone_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("rate_zones.id", ondelete="CASCADE"), nullable=False
    )
    rate: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), default="ft", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    material: Mapped["Material"] = relationship("Material")
    zone: Mapped["RateZone"] = relationship("RateZone")

    def __repr__(self) -> str:
        return f"<MaterialRate material={self.material_id} zone={self.zone_id} rate={self.rate}>"


class MarketplaceRequestStatus(str, enum.Enum):
    PENDING_ADMIN = "PENDING_ADMIN"
    ADMIN_APPROVED = "ADMIN_APPROVED"
    ADMIN_REJECTED = "ADMIN_REJECTED"
    LOCKED = "LOCKED"
    FULFILLED = "FULFILLED"
    CANCELLED = "CANCELLED"


class LockedByType(str, enum.Enum):
    ADDA = "ADDA"
    DUMPER_OWNER = "DUMPER_OWNER"


class MarketplaceRequest(Base, UUIDMixin, TimestampMixin):
    """A contractor's request to buy a quantity of material at a zone's rate,
    routed through admin approval and then locked by the first Adda Manager
    or Dumper Owner to accept it."""
    __tablename__ = "marketplace_requests"

    request_number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)

    contractor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("contractors.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    material_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("materials.id", ondelete="RESTRICT"), nullable=False
    )
    zone_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("rate_zones.id", ondelete="RESTRICT"), nullable=False
    )

    quantity: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)
    rate_snapshot: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    total_amount: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)

    status: Mapped[MarketplaceRequestStatus] = mapped_column(
        SAEnum(MarketplaceRequestStatus), default=MarketplaceRequestStatus.PENDING_ADMIN,
        nullable=False, index=True,
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    locked_by_type: Mapped[Optional[LockedByType]] = mapped_column(SAEnum(LockedByType), nullable=True)
    locked_by_adda_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("addas.id", ondelete="SET NULL"), nullable=True
    )
    locked_by_dumper_owner_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("dumper_owners.id", ondelete="SET NULL"), nullable=True
    )
    locked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    reviewed_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    contractor: Mapped["Contractor"] = relationship("Contractor")
    material: Mapped["Material"] = relationship("Material")
    zone: Mapped["RateZone"] = relationship("RateZone")
    locked_by_adda: Mapped[Optional["Adda"]] = relationship("Adda", foreign_keys=[locked_by_adda_id])
    locked_by_dumper_owner: Mapped[Optional["DumperOwner"]] = relationship(
        "DumperOwner", foreign_keys=[locked_by_dumper_owner_id]
    )
    reviewed_by: Mapped[Optional["User"]] = relationship("User", foreign_keys=[reviewed_by_id])

    def __repr__(self) -> str:
        return f"<MarketplaceRequest {self.request_number} {self.status}>"
