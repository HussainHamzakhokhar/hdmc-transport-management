"""DumperOwner schemas."""
import uuid
from typing import Optional
from pydantic import BaseModel, EmailStr
from app.models.dumper_owner import DumperOwnerStatus
from app.utils.validation import PersonName, OrgName, OptOrgName, OptName, OptPhone, OptCNIC, OptEmail, VehicleNumber, OptVehicleNumber, ShortText, LongText


class DumperOwnerBase(BaseModel):
    name: str
    contact_person: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    address: Optional[str] = None
    cnic: Optional[str] = None
    status: DumperOwnerStatus = DumperOwnerStatus.ACTIVE
    notes: Optional[str] = None


class DumperOwnerCreate(DumperOwnerBase):
    name: OrgName
    contact_person: OptName = None
    phone: OptPhone = None
    email: OptEmail = None
    address: ShortText = None
    cnic: OptCNIC = None
    notes: LongText = None


class DumperOwnerUpdate(BaseModel):
    name: OptOrgName = None
    contact_person: OptName = None
    phone: OptPhone = None
    email: OptEmail = None
    address: ShortText = None
    cnic: OptCNIC = None
    status: Optional[DumperOwnerStatus] = None
    notes: LongText = None


class DumperOwnerRead(DumperOwnerBase):
    id: uuid.UUID
    user_id: Optional[uuid.UUID] = None

    model_config = {"from_attributes": True}
