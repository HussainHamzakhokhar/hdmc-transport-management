"""
Model registry — import all models here so SQLAlchemy metadata is complete
for Alembic autogenerate and relationship resolution.
"""
from .base import Base
from .user import User, UserRole, ApprovalStatus
from .contractor import Contractor, ContractorStatus
from .adda import Adda, AddaManager, AddaStatus
from .dumper_owner import DumperOwner, DumperOwnerStatus
from .dumper import Dumper, DumperStatus
from .driver import Driver, DriverStatus
from .material import Material, RoyaltyType
from .material_supplier import MaterialSupplier, SupplierType, SupplierStatus
from .contract import Contract, ContractStatus
from .trip import (
    Trip, TripStatus, RoyaltyPaidBy, RoyaltyStatus,
    ReachingStatus, PaymentStatus,
)
from .measurement import Measurement, VerificationStatus
from .royalty import Royalty
from .fuel import FuelRecord, FuelProvider, FuelPayer
from .fuel_station import FuelStation
from .material_loading import MaterialLoading
from .notification import Notification
from .commission import Commission, CommissionType
from .reaching import Reaching
from .payment import Payment, PartyType, PaymentMethod
from .document import Document, DocumentType
from .builty import Builty
from .audit_log import AuditLog
from .system_setting import SystemSetting
from .kv_entry import KVEntry
from .marketplace import (
    RateZone, MaterialRate, MarketplaceRequest,
    MarketplaceRequestStatus, LockedByType,
)
from .offer import (
    TransportOffer, OfferRecipient, OfferStatus, OfferRateUnit,
    OfferRecipientType, OfferResponseStatus,
)

__all__ = [
    "Base",
    "KVEntry",
    "User", "UserRole", "ApprovalStatus",
    "Contractor", "ContractorStatus",
    "Adda", "AddaManager", "AddaStatus",
    "DumperOwner", "DumperOwnerStatus",
    "Dumper", "DumperStatus",
    "Driver", "DriverStatus",
    "Material", "RoyaltyType",
    "MaterialSupplier", "SupplierType", "SupplierStatus",
    "Contract", "ContractStatus",
    "Trip", "TripStatus", "RoyaltyPaidBy", "RoyaltyStatus",
    "ReachingStatus", "PaymentStatus",
    "Measurement", "VerificationStatus",
    "Royalty",
    "FuelRecord", "FuelProvider", "FuelPayer", "FuelStation",
    "MaterialLoading", "Notification",
    "Commission", "CommissionType",
    "Reaching",
    "Payment", "PartyType", "PaymentMethod",
    "Document", "DocumentType",
    "Builty",
    "AuditLog",
    "SystemSetting",
    "RateZone", "MaterialRate", "MarketplaceRequest",
    "MarketplaceRequestStatus", "LockedByType",
    "TransportOffer", "OfferRecipient", "OfferStatus", "OfferRateUnit",
    "OfferRecipientType", "OfferResponseStatus",
]
