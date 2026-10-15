"""Driver model."""
import uuid
import enum
from datetime import date
from typing import Optional, TYPE_CHECKING
from sqlalchemy import String, Text, Date, Enum as SAEnum, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import Uuid

from .base import Base, UUIDMixin, TimestampMixin, SoftDeleteMixin

if TYPE_CHECKING:
    from .dumper_owner import DumperOwner
    from .dumper import Dumper
    from .trip import Trip


class DriverStatus(str, enum.Enum):
    AVAILABLE = "AVAILABLE"
    ON_TRIP = "ON_TRIP"
    INACTIVE = "INACTIVE"


class Driver(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "drivers"

    owner_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("dumper_owners.id", ondelete="RESTRICT"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    cnic: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    license_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    license_expiry: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    status: Mapped[DriverStatus] = mapped_column(
        SAEnum(DriverStatus), default=DriverStatus.AVAILABLE, nullable=False
    )
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Linked login account (role DRIVER) — nullable, most drivers have none.
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    # Relationships
    owner: Mapped["DumperOwner"] = relationship("DumperOwner", back_populates="drivers")
    assigned_dumper: Mapped[Optional["Dumper"]] = relationship(
        "Dumper", back_populates="driver", foreign_keys="Dumper.driver_id"
    )
    trips: Mapped[list["Trip"]] = relationship("Trip", back_populates="driver")

    def __repr__(self) -> str:
        return f"<Driver {self.name}>"
