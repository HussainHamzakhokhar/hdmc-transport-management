"""Dumper (vehicle) model."""
import uuid
import enum
from datetime import date
from typing import Optional, List, TYPE_CHECKING
from sqlalchemy import String, Text, Numeric, Date, Enum as SAEnum, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import Uuid

from .base import Base, UUIDMixin, TimestampMixin, SoftDeleteMixin

if TYPE_CHECKING:
    from .dumper_owner import DumperOwner
    from .driver import Driver
    from .adda import Adda
    from .trip import Trip


class DumperStatus(str, enum.Enum):
    AVAILABLE = "AVAILABLE"
    ASSIGNED = "ASSIGNED"
    LOADING = "LOADING"
    ON_ROUTE = "ON_ROUTE"
    DELIVERED = "DELIVERED"
    MAINTENANCE = "MAINTENANCE"
    INACTIVE = "INACTIVE"


class Dumper(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "dumpers"

    vehicle_number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    owner_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("dumper_owners.id", ondelete="RESTRICT"), nullable=False
    )
    driver_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("drivers.id", ondelete="SET NULL"), nullable=True
    )
    adda_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("addas.id", ondelete="SET NULL"), nullable=True
    )

    capacity_tons: Mapped[Optional[float]] = mapped_column(Numeric(8, 3), nullable=True)
    vehicle_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    model: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    registration_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    registration_expiry: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    status: Mapped[DumperStatus] = mapped_column(
        SAEnum(DumperStatus), default=DumperStatus.AVAILABLE, nullable=False
    )
    current_location: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    owner: Mapped["DumperOwner"] = relationship("DumperOwner", back_populates="dumpers")
    driver: Mapped[Optional["Driver"]] = relationship(
        "Driver", back_populates="assigned_dumper", foreign_keys=[driver_id]
    )
    adda: Mapped[Optional["Adda"]] = relationship("Adda", back_populates="dumpers")
    trips: Mapped[List["Trip"]] = relationship("Trip", back_populates="dumper")

    def __repr__(self) -> str:
        return f"<Dumper {self.vehicle_number}>"
