"""Contractor model."""
import uuid
import enum
from typing import Optional, TYPE_CHECKING
from sqlalchemy import String, Text, Enum as SAEnum, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import Uuid

from .base import Base, UUIDMixin, TimestampMixin, SoftDeleteMixin

if TYPE_CHECKING:
    from .user import User
    from .contract import Contract
    from .trip import Trip


class ContractorStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"


class Contractor(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "contractors"

    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    company_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    contact_person: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ntn: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # National Tax Number
    status: Mapped[ContractorStatus] = mapped_column(
        SAEnum(ContractorStatus), default=ContractorStatus.ACTIVE, nullable=False
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # FK to linked user account (nullable — a contractor may not have portal access)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    user: Mapped[Optional["User"]] = relationship("User", foreign_keys=[user_id])

    # Relationships
    contracts: Mapped[list["Contract"]] = relationship("Contract", back_populates="contractor")
    trips: Mapped[list["Trip"]] = relationship("Trip", back_populates="contractor")

    def __repr__(self) -> str:
        return f"<Contractor {self.name}>"
