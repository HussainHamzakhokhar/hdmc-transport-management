"""Driver schemas."""
import uuid
from datetime import date
from typing import Optional
from pydantic import BaseModel
from app.models.driver import DriverStatus
from app.utils.validation import PersonName, OptName, OptPhone, OptCNIC, OptEmail, VehicleNumber, OptVehicleNumber, ShortText, LongText


class DriverBase(BaseModel):
    owner_id: uuid.UUID
    name: str
    phone: Optional[str] = None
    cnic: Optional[str] = None
    license_number: Optional[str] = None
    license_expiry: Optional[date] = None
    status: DriverStatus = DriverStatus.AVAILABLE
    is_active: bool = True
    notes: Optional[str] = None


class DriverCreate(DriverBase):
    name: PersonName
    phone: OptPhone = None
    cnic: OptCNIC = None
    license_number: ShortText = None
    notes: LongText = None


class DriverUpdate(BaseModel):
    name: OptName = None
    phone: OptPhone = None
    cnic: OptCNIC = None
    license_number: ShortText = None
    license_expiry: Optional[date] = None
    status: Optional[DriverStatus] = None
    is_active: Optional[bool] = None
    notes: LongText = None


class DriverRead(DriverBase):
    id: uuid.UUID
    owner_name: Optional[str] = None

    model_config = {"from_attributes": True}
