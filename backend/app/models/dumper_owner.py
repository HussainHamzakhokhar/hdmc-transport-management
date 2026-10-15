"""DumperOwner model."""
import uuid
import enum
from typing import Optional, List, TYPE_CHECKING
from sqlalchemy import String, Text, Enum as SAEnum, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import Uuid

from .base import Base, UUIDMixin, TimestampMixin, SoftDeleteMixin

if TYPE_CHECKING:
    from .user import User
    from .dumper import Dumper
    from .driver import Driver
    from .trip import Trip


class DumperOwnerStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"


class DumperOwner(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "dumper_owners"

    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    contact_person: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    cnic: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    status: Mapped[DumperOwnerStatus] = mapped_column(
        SAEnum(DumperOwnerStatus), default=DumperOwnerStatus.ACTIVE, nullable=False
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    user: Mapped[Optional["User"]] = relationship("User", foreign_keys=[user_id])

    # Relationships
    dumpers: Mapped[List["Dumper"]] = relationship("Dumper", back_populates="owner")
    drivers: Mapped[List["Driver"]] = relationship("Driver", back_populates="owner")
    trips: Mapped[List["Trip"]] = relationship("Trip", back_populates="dumper_owner")

    def __repr__(self) -> str:
        return f"<DumperOwner {self.name}>"
