"""Material Supplier / Loading Point model."""
import enum
import uuid
from typing import Optional, List, TYPE_CHECKING

from sqlalchemy import String, Text, Enum as SAEnum, Table, Column, ForeignKey, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import Uuid
from sqlalchemy import Uuid

from .base import Base, UUIDMixin, TimestampMixin, SoftDeleteMixin

if TYPE_CHECKING:
    from .trip import Trip
    from .contract import Contract
    from .material import Material


supplier_materials = Table(
    "supplier_materials",
    Base.metadata,
    Column("supplier_id", Uuid(as_uuid=True), ForeignKey("material_suppliers.id", ondelete="CASCADE"), primary_key=True),
    Column("material_id", Uuid(as_uuid=True), ForeignKey("materials.id", ondelete="CASCADE"), primary_key=True),
    Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
)


class SupplierType(str, enum.Enum):
    SAND_SUPPLIER = "SAND_SUPPLIER"
    CRUSH_PLANT = "CRUSH_PLANT"
    BOULDER_SUPPLIER = "BOULDER_SUPPLIER"
    BRICK_PLANT = "BRICK_PLANT"
    SOIL_SUPPLIER = "SOIL_SUPPLIER"
    OTHER = "OTHER"


class SupplierStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"


class MaterialSupplier(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "material_suppliers"

    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    supplier_type: Mapped[SupplierType] = mapped_column(
        SAEnum(SupplierType), default=SupplierType.OTHER, nullable=False
    )
    contact_person: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    location: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    status: Mapped[SupplierStatus] = mapped_column(
        SAEnum(SupplierStatus), default=SupplierStatus.ACTIVE, nullable=False
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Linked login account (role MATERIAL_PROVIDER)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    # Relationships
    trips: Mapped[List["Trip"]] = relationship("Trip", back_populates="supplier")
    contracts: Mapped[List["Contract"]] = relationship("Contract", back_populates="supplier")
    materials: Mapped[List["Material"]] = relationship(
        "Material", secondary=supplier_materials, back_populates="suppliers"
    )

    def __repr__(self) -> str:
        return f"<MaterialSupplier {self.name}>"
