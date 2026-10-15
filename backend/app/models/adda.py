"""Adda (dispatch station) and AdaManager models."""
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
    from .trip import Trip
    from .contract import Contract


class AddaStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"


class Adda(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "addas"

    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    location: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    contact_person: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    status: Mapped[AddaStatus] = mapped_column(
        SAEnum(AddaStatus), default=AddaStatus.ACTIVE, nullable=False
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    managers: Mapped[List["AddaManager"]] = relationship("AddaManager", back_populates="adda")
    dumpers: Mapped[List["Dumper"]] = relationship("Dumper", back_populates="adda")
    trips: Mapped[List["Trip"]] = relationship("Trip", back_populates="adda")
    contracts: Mapped[List["Contract"]] = relationship("Contract", back_populates="adda")

    def __repr__(self) -> str:
        return f"<Adda {self.name}>"


class AddaManager(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    """Represents the manager(s) of an Adda."""
    __tablename__ = "adda_managers"

    adda_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("addas.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    is_primary: Mapped[bool] = mapped_column(default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)

    # Relationships
    adda: Mapped["Adda"] = relationship("Adda", back_populates="managers")
    user: Mapped[Optional["User"]] = relationship("User", foreign_keys=[user_id])
    trips: Mapped[List["Trip"]] = relationship("Trip", back_populates="adda_manager")

    def __repr__(self) -> str:
        return f"<AddaManager {self.name} @ {self.adda_id}>"
