"""
Trip model — the core entity of the HDMC system.

Every trip captures the full lifecycle of a single dumper load:
from assignment through loading, weighbridge, royalty, fuel,
travel, reaching, and final payment.
"""
import uuid
import enum
from datetime import date, datetime
from typing import Optional, List, TYPE_CHECKING
from sqlalchemy import String, Text, Numeric, Date, Boolean, Enum as SAEnum, ForeignKey, Index, text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import Uuid

from .base import Base, UUIDMixin, TimestampMixin, SoftDeleteMixin

if TYPE_CHECKING:
    from .contractor import Contractor
    from .contract import Contract
    from .adda import Adda, AddaManager
    from .dumper_owner import DumperOwner
    from .dumper import Dumper
    from .driver import Driver
    from .material import Material
    from .material_supplier import MaterialSupplier
    from .user import User
    from .measurement import Measurement
    from .royalty import Royalty
    from .fuel import FuelRecord
    from .commission import Commission
    from .reaching import Reaching
    from .payment import Payment
    from .document import Document
    from .builty import Builty
    from .offer import TransportOffer
    from .fuel_station import FuelStation
    from .material_loading import MaterialLoading


class TripStatus(str, enum.Enum):
    DRAFT = "DRAFT"
    ASSIGNED = "ASSIGNED"
    BUILTY_ISSUED = "BUILTY_ISSUED"
    LOADING = "LOADING"
    LOADED = "LOADED"
    ON_ROUTE = "ON_ROUTE"
    REACHED = "REACHED"
    MEASUREMENT_VERIFIED = "MEASUREMENT_VERIFIED"
    PAYMENT_PENDING = "PAYMENT_PENDING"
    PAID = "PAID"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class RoyaltyPaidBy(str, enum.Enum):
    HDMC = "HDMC"                  # option A: HDMC pays the material source
    CONTRACTOR = "CONTRACTOR"      # option B: Contractor pays the source directly
    ADDA_MANAGER = "ADDA_MANAGER"  # legacy


class RoyaltyStatus(str, enum.Enum):
    PENDING = "PENDING"
    PAID = "PAID"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class ReachingStatus(str, enum.Enum):
    PENDING = "PENDING"
    REACHED = "REACHED"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"


class PaymentStatus(str, enum.Enum):
    PENDING = "PENDING"
    PARTIAL = "PARTIAL"
    PAID = "PAID"


# Statuses in which a dumper is physically committed to a trip — a dumper
# may be on at most one of these at a time (enforced by ux_trips_dumper_active).
DUMPER_BUSY_STATUSES = ("DRAFT", "ASSIGNED", "BUILTY_ISSUED", "LOADING", "LOADED", "ON_ROUTE")
_BUSY_WHERE = text(
    "dumper_id IS NOT NULL AND deleted_at IS NULL AND trip_status IN ("
    + ",".join(f"'{s}'" for s in DUMPER_BUSY_STATUSES) + ")"
)


class Trip(Base, UUIDMixin, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "trips"
    __table_args__ = (
        Index(
            "ux_trips_dumper_active", "dumper_id", unique=True,
            postgresql_where=_BUSY_WHERE, sqlite_where=_BUSY_WHERE,
        ),
    )

    # ── Identity ─────────────────────────────────────────────────────────────
    trip_number: Mapped[str] = mapped_column(
        String(50), unique=True, nullable=False, index=True,
        comment="Auto-generated e.g. TRP-2026-000042"
    )
    builty_number: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, index=True)
    trip_date: Mapped[date] = mapped_column(Date, nullable=False)

    # ── Relationships ─────────────────────────────────────────────────────────
    contractor_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("contractors.id", ondelete="SET NULL"), nullable=True
    )
    contract_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("contracts.id", ondelete="SET NULL"), nullable=True
    )
    adda_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("addas.id", ondelete="SET NULL"), nullable=True
    )
    adda_manager_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("adda_managers.id", ondelete="SET NULL"), nullable=True
    )
    dumper_owner_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("dumper_owners.id", ondelete="SET NULL"), nullable=True
    )
    dumper_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("dumpers.id", ondelete="SET NULL"), nullable=True
    )
    driver_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("drivers.id", ondelete="SET NULL"), nullable=True
    )
    material_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("materials.id", ondelete="SET NULL"), nullable=True
    )
    supplier_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("material_suppliers.id", ondelete="SET NULL"), nullable=True
    )

    # ── Offer / dispatch ──────────────────────────────────────────────────────
    offer_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("transport_offers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    offer_recipient_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("offer_recipients.id", ondelete="SET NULL"), nullable=True, index=True
    )
    dispatch_code: Mapped[Optional[str]] = mapped_column(
        String(20), unique=True, nullable=True,
        comment="Short code the driver shows at the pump and the loading point"
    )
    fuel_station_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("fuel_stations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    fuel_limit_liters: Mapped[Optional[float]] = mapped_column(Numeric(10, 3), nullable=True)
    # Transporter rate snapshot from the offer. PER_TON fares are recomputed
    # from net tons once the measurement is recorded.
    fare_rate: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    fare_rate_unit: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)

    # ── Route ─────────────────────────────────────────────────────────────────
    loading_point: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    destination: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # ── Measurement / Weight ──────────────────────────────────────────────────
    gross_weight_kg: Mapped[Optional[float]] = mapped_column(Numeric(12, 3), nullable=True)
    tare_weight_kg: Mapped[Optional[float]] = mapped_column(Numeric(12, 3), nullable=True)
    net_weight_kg: Mapped[Optional[float]] = mapped_column(
        Numeric(12, 3), nullable=True,
        comment="Computed: gross_weight_kg - tare_weight_kg"
    )
    net_tons: Mapped[Optional[float]] = mapped_column(
        Numeric(10, 4), nullable=True,
        comment="Computed: net_weight_kg / 1000"
    )

    # ── Financial ─────────────────────────────────────────────────────────────
    gross_fare: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    royalty_amount: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    royalty_paid_by: Mapped[Optional[RoyaltyPaidBy]] = mapped_column(
        SAEnum(RoyaltyPaidBy), nullable=True
    )
    royalty_status: Mapped[RoyaltyStatus] = mapped_column(
        SAEnum(RoyaltyStatus), default=RoyaltyStatus.PENDING, nullable=False
    )
    fuel_amount: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    commission_amount: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    # Recovered from the transporter's fare — summed from the royalty records
    # and material loadings marked deduct_from_fare.
    royalty_deducted: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    material_deducted: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    net_dumper_payment: Mapped[Optional[float]] = mapped_column(
        Numeric(12, 2), nullable=True,
        comment="Computed: gross_fare - commission - fuel - royalty - material deducted"
    )

    # ── Status ────────────────────────────────────────────────────────────────
    reaching_status: Mapped[ReachingStatus] = mapped_column(
        SAEnum(ReachingStatus), default=ReachingStatus.PENDING, nullable=False
    )
    payment_status: Mapped[PaymentStatus] = mapped_column(
        SAEnum(PaymentStatus), default=PaymentStatus.PENDING, nullable=False
    )
    trip_status: Mapped[TripStatus] = mapped_column(
        SAEnum(TripStatus), default=TripStatus.DRAFT, nullable=False, index=True
    )

    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    # ── ORM Relationships ─────────────────────────────────────────────────────
    contractor: Mapped[Optional["Contractor"]] = relationship("Contractor", back_populates="trips")
    contract: Mapped[Optional["Contract"]] = relationship("Contract", back_populates="trips")
    adda: Mapped[Optional["Adda"]] = relationship("Adda", back_populates="trips")
    adda_manager: Mapped[Optional["AddaManager"]] = relationship("AddaManager", back_populates="trips")
    dumper_owner: Mapped[Optional["DumperOwner"]] = relationship("DumperOwner", back_populates="trips")
    dumper: Mapped[Optional["Dumper"]] = relationship("Dumper", back_populates="trips")
    driver: Mapped[Optional["Driver"]] = relationship("Driver", back_populates="trips")
    material: Mapped[Optional["Material"]] = relationship("Material", back_populates="trips")
    supplier: Mapped[Optional["MaterialSupplier"]] = relationship("MaterialSupplier", back_populates="trips")
    creator: Mapped[Optional["User"]] = relationship("User", foreign_keys=[created_by])

    measurements: Mapped[List["Measurement"]] = relationship("Measurement", back_populates="trip")
    royalties: Mapped[List["Royalty"]] = relationship("Royalty", back_populates="trip")
    fuel_records: Mapped[List["FuelRecord"]] = relationship("FuelRecord", back_populates="trip")
    commissions: Mapped[List["Commission"]] = relationship("Commission", back_populates="trip")
    reachings: Mapped[List["Reaching"]] = relationship("Reaching", back_populates="trip")
    payments: Mapped[List["Payment"]] = relationship("Payment", back_populates="trip")
    documents: Mapped[List["Document"]] = relationship("Document", back_populates="trip")
    builty: Mapped[Optional["Builty"]] = relationship("Builty", back_populates="trip", uselist=False)
    offer: Mapped[Optional["TransportOffer"]] = relationship("TransportOffer", foreign_keys=[offer_id])
    fuel_station: Mapped[Optional["FuelStation"]] = relationship("FuelStation", foreign_keys=[fuel_station_id])
    material_loadings: Mapped[List["MaterialLoading"]] = relationship("MaterialLoading", back_populates="trip")

    def __repr__(self) -> str:
        return f"<Trip {self.trip_number} [{self.trip_status}]>"
