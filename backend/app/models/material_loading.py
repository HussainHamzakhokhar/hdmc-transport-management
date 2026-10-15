"""Material loading at the source (crush plant, sand supplier, brick plant…)
against a trip's dispatch code — the material provider's own receipt."""
import uuid
from datetime import date, datetime
from typing import Optional, TYPE_CHECKING

from sqlalchemy import String, Text, Numeric, Date, DateTime, Boolean, Enum as SAEnum, ForeignKey, CheckConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import Uuid

from .base import Base, UUIDMixin, TimestampMixin, SoftDeleteMixin
from .trip import PaymentStatus, RoyaltyPaidBy

if TYPE_CHECKING:
    from .trip import Trip
    from .material import Material
    from .material_supplier import MaterialSupplier


class MaterialLoading(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "material_loadings"
    __table_args__ = (
        CheckConstraint("quantity IS NULL OR quantity >= 0", name="ck_material_loading_quantity"),
        CheckConstraint("amount IS NULL OR amount >= 0", name="ck_material_loading_amount"),
    )

    trip_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("trips.id", ondelete="CASCADE"), nullable=False, index=True
    )
    supplier_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("material_suppliers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    material_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("materials.id", ondelete="SET NULL"), nullable=True
    )
    quantity: Mapped[Optional[float]] = mapped_column(Numeric(12, 3), nullable=True)
    quantity_unit: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    # Material cost payable to the source (separate from royalty and fare).
    amount: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    payer: Mapped[RoyaltyPaidBy] = mapped_column(SAEnum(RoyaltyPaidBy), default=RoyaltyPaidBy.HDMC, nullable=False)
    # Recovered from the transporter's fare (HDMC pays the source on their behalf).
    deduct_from_fare: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    payment_status: Mapped[PaymentStatus] = mapped_column(
        SAEnum(PaymentStatus), default=PaymentStatus.PENDING, nullable=False
    )
    paid_amount: Mapped[float] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    paid_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    receipt_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    loading_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    document_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("documents.id", ondelete="SET NULL"), nullable=True
    )
    recorded_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    # The pump / material source's check: who confirmed this record against its receipt.
    confirmed_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    trip: Mapped["Trip"] = relationship("Trip", back_populates="material_loadings")
    supplier: Mapped[Optional["MaterialSupplier"]] = relationship("MaterialSupplier")
    material: Mapped[Optional["Material"]] = relationship("Material")

    def __repr__(self) -> str:
        return f"<MaterialLoading trip={self.trip_id} qty={self.quantity}>"
