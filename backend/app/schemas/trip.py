"""Trip schemas — the core entity of HDMC."""
import uuid
from datetime import date
from typing import Optional
from pydantic import BaseModel, model_validator
from app.models.trip import (
    TripStatus, RoyaltyPaidBy, RoyaltyStatus,
    ReachingStatus, PaymentStatus,
)
from app.schemas.common import Money


class TripBase(BaseModel):
    trip_date: date
    builty_number: Optional[str] = None

    # Foreign keys
    contractor_id: Optional[uuid.UUID] = None
    contract_id: Optional[uuid.UUID] = None
    adda_id: Optional[uuid.UUID] = None
    adda_manager_id: Optional[uuid.UUID] = None
    dumper_owner_id: Optional[uuid.UUID] = None
    dumper_id: Optional[uuid.UUID] = None
    driver_id: Optional[uuid.UUID] = None
    material_id: Optional[uuid.UUID] = None
    supplier_id: Optional[uuid.UUID] = None

    # Route
    loading_point: Optional[str] = None
    destination: Optional[str] = None

    # Weights (in kg)
    gross_weight_kg: Optional[Money] = None
    tare_weight_kg: Optional[Money] = None

    # Financial
    gross_fare: Optional[Money] = None
    royalty_amount: Optional[Money] = None
    royalty_paid_by: Optional[RoyaltyPaidBy] = None
    royalty_status: RoyaltyStatus = RoyaltyStatus.PENDING
    fuel_amount: Optional[Money] = None
    commission_amount: Optional[Money] = None

    trip_status: TripStatus = TripStatus.DRAFT
    notes: Optional[str] = None


class TripCreate(TripBase):
    pass


class TripUpdate(BaseModel):
    trip_date: Optional[date] = None
    builty_number: Optional[str] = None
    contractor_id: Optional[uuid.UUID] = None
    contract_id: Optional[uuid.UUID] = None
    adda_id: Optional[uuid.UUID] = None
    adda_manager_id: Optional[uuid.UUID] = None
    dumper_owner_id: Optional[uuid.UUID] = None
    dumper_id: Optional[uuid.UUID] = None
    driver_id: Optional[uuid.UUID] = None
    material_id: Optional[uuid.UUID] = None
    supplier_id: Optional[uuid.UUID] = None
    loading_point: Optional[str] = None
    destination: Optional[str] = None
    gross_weight_kg: Optional[Money] = None
    tare_weight_kg: Optional[Money] = None
    gross_fare: Optional[Money] = None
    royalty_amount: Optional[Money] = None
    royalty_paid_by: Optional[RoyaltyPaidBy] = None
    royalty_status: Optional[RoyaltyStatus] = None
    fuel_amount: Optional[Money] = None
    commission_amount: Optional[Money] = None
    trip_status: Optional[TripStatus] = None
    notes: Optional[str] = None
    # reaching_status and payment_status are intentionally absent here — they may
    # only change via the /reaching and /payments sub-resource endpoints, which
    # apply the business-rule gating (measurement verified, payment exists, etc.)
    # that a raw PATCH on the trip would bypass.


class TripRead(TripBase):
    id: uuid.UUID
    trip_number: str

    # Offer / dispatch (set by the offer workflow, read-only here)
    offer_id: Optional[uuid.UUID] = None
    offer_recipient_id: Optional[uuid.UUID] = None
    offer_number: Optional[str] = None
    dispatch_code: Optional[str] = None
    fuel_station_id: Optional[uuid.UUID] = None
    fuel_station_name: Optional[str] = None
    fuel_limit_liters: Optional[Money] = None
    fare_rate: Optional[Money] = None
    fare_rate_unit: Optional[str] = None

    # Computed
    net_weight_kg: Optional[Money] = None
    net_tons: Optional[Money] = None
    royalty_deducted: Optional[Money] = None
    material_deducted: Optional[Money] = None
    net_dumper_payment: Optional[Money] = None

    # Status
    reaching_status: ReachingStatus = ReachingStatus.PENDING
    payment_status: PaymentStatus = PaymentStatus.PENDING

    # Denormalized display names
    contractor_name: Optional[str] = None
    adda_name: Optional[str] = None
    dumper_owner_name: Optional[str] = None
    vehicle_number: Optional[str] = None
    driver_name: Optional[str] = None
    material_name: Optional[str] = None
    supplier_name: Optional[str] = None

    model_config = {"from_attributes": True}


class TripAggregateRead(TripRead):
    material_loadings: list = []
    measurements: list = []
    royalties: list = []
    fuel_records: list = []
    commissions: list = []
    reachings: list = []
    payments: list = []
    documents: list = []
    builty: Optional[dict] = None
    audit_trail: list = []
