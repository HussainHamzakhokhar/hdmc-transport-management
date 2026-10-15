"""Dumper schemas."""
import uuid
from datetime import date
from typing import Optional
from pydantic import BaseModel
from app.models.dumper import DumperStatus
from app.utils.validation import PersonName, OptName, OptPhone, OptCNIC, OptEmail, VehicleNumber, OptVehicleNumber, ShortText, LongText


class DumperBase(BaseModel):
    vehicle_number: str
    owner_id: uuid.UUID
    driver_id: Optional[uuid.UUID] = None
    adda_id: Optional[uuid.UUID] = None
    capacity_tons: Optional[float] = None
    vehicle_type: Optional[str] = None
    model: Optional[str] = None
    registration_number: Optional[str] = None
    registration_expiry: Optional[date] = None
    status: DumperStatus = DumperStatus.AVAILABLE
    current_location: Optional[str] = None
    is_active: bool = True
    notes: Optional[str] = None


class DumperCreate(DumperBase):
    vehicle_number: VehicleNumber
    vehicle_type: ShortText = None
    model: ShortText = None
    registration_number: ShortText = None
    current_location: ShortText = None
    notes: LongText = None


class DumperUpdate(BaseModel):
    vehicle_number: OptVehicleNumber = None
    owner_id: Optional[uuid.UUID] = None
    driver_id: Optional[uuid.UUID] = None
    adda_id: Optional[uuid.UUID] = None
    capacity_tons: Optional[float] = None
    vehicle_type: ShortText = None
    model: ShortText = None
    registration_number: ShortText = None
    registration_expiry: Optional[date] = None
    status: Optional[DumperStatus] = None
    current_location: ShortText = None
    is_active: Optional[bool] = None
    notes: LongText = None


class DumperRead(DumperBase):
    id: uuid.UUID
    owner_name: Optional[str] = None

    model_config = {"from_attributes": True}
