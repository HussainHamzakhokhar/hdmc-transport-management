"""Marketplace schemas — rate zones, material rates, marketplace requests."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel

from app.models.marketplace import MarketplaceRequestStatus, LockedByType
from app.schemas.common import Money


class RateZoneCreate(BaseModel):
    name: str
    is_active: bool = True


class RateZoneUpdate(BaseModel):
    name: Optional[str] = None
    is_active: Optional[bool] = None


class RateZoneRead(BaseModel):
    id: uuid.UUID
    name: str
    is_active: bool

    model_config = {"from_attributes": True}


class MaterialRateCell(BaseModel):
    material_id: uuid.UUID
    zone_id: uuid.UUID
    rate: Money
    unit: str = "ft"
    is_active: bool = True


class MaterialRateBulkUpsert(BaseModel):
    rates: list[MaterialRateCell]


class MaterialRateRead(BaseModel):
    id: uuid.UUID
    material_id: uuid.UUID
    material_name: Optional[str] = None
    zone_id: uuid.UUID
    zone_name: Optional[str] = None
    rate: Money
    unit: str
    is_active: bool

    model_config = {"from_attributes": True}


class MarketplaceRequestCreate(BaseModel):
    material_id: uuid.UUID
    zone_id: uuid.UUID
    quantity: Money
    notes: Optional[str] = None


class MarketplaceRequestReject(BaseModel):
    rejection_reason: str


class MarketplaceRequestRead(BaseModel):
    id: uuid.UUID
    request_number: str
    contractor_id: uuid.UUID
    contractor_name: Optional[str] = None
    material_id: uuid.UUID
    material_name: Optional[str] = None
    zone_id: uuid.UUID
    zone_name: Optional[str] = None
    quantity: Money
    unit: str
    rate_snapshot: Money
    total_amount: Money
    status: MarketplaceRequestStatus
    notes: Optional[str] = None
    rejection_reason: Optional[str] = None
    locked_by_type: Optional[LockedByType] = None
    locked_by_name: Optional[str] = None
    locked_at: Optional[datetime] = None
    reviewed_by_name: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    created_at: datetime

    model_config = {"from_attributes": True}
