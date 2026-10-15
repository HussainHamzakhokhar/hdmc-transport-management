"""Material model with configurable royalty settings."""
import enum
from typing import Optional, List, TYPE_CHECKING
from sqlalchemy import String, Text, Numeric, Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, UUIDMixin, TimestampMixin, SoftDeleteMixin

if TYPE_CHECKING:
    from .trip import Trip
    from .royalty import Royalty
    from .contract import Contract
    from .material_supplier import MaterialSupplier


class RoyaltyType(str, enum.Enum):
    PER_DUMPER = "PER_DUMPER"   # Fixed amount per full dumper load
    PER_TON = "PER_TON"         # Rate per ton of net weight
    FIXED = "FIXED"             # A fixed amount regardless of load
    CUSTOM = "CUSTOM"           # Manually entered each time
    NONE = "NONE"               # No royalty for this material


class Material(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "materials"

    name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Default royalty configuration for this material
    royalty_type: Mapped[RoyaltyType] = mapped_column(
        SAEnum(RoyaltyType), default=RoyaltyType.NONE, nullable=False
    )
    royalty_rate: Mapped[Optional[float]] = mapped_column(
        Numeric(12, 2), nullable=True,
        comment="Default royalty rate in PKR (per dumper or per ton depending on royalty_type)"
    )
    unit: Mapped[str] = mapped_column(String(50), default="tons", nullable=False)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)

    # Relationships
    trips: Mapped[List["Trip"]] = relationship("Trip", back_populates="material")
    royalties: Mapped[List["Royalty"]] = relationship("Royalty", back_populates="material")
    contracts: Mapped[List["Contract"]] = relationship("Contract", back_populates="material")
    suppliers: Mapped[List["MaterialSupplier"]] = relationship(
        "MaterialSupplier", secondary="supplier_materials", back_populates="materials"
    )

    def __repr__(self) -> str:
        return f"<Material {self.name}>"
