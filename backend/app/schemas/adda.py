"""Adda schemas."""
import uuid
from typing import Optional, List
from pydantic import BaseModel, EmailStr
from app.models.adda import AddaStatus
from app.utils.validation import PersonName, OrgName, OptOrgName, OptName, OptPhone, OptCNIC, OptEmail, VehicleNumber, OptVehicleNumber, ShortText, LongText


class AddaBase(BaseModel):
    name: str
    location: Optional[str] = None
    contact_person: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    status: AddaStatus = AddaStatus.ACTIVE
    notes: Optional[str] = None


class AddaCreate(AddaBase):
    name: OrgName
    location: ShortText = None
    contact_person: OptName = None
    phone: OptPhone = None
    email: OptEmail = None
    notes: LongText = None


class AddaUpdate(BaseModel):
    name: OptOrgName = None
    location: ShortText = None
    contact_person: OptName = None
    phone: OptPhone = None
    email: OptEmail = None
    status: Optional[AddaStatus] = None
    notes: LongText = None


class AddaRead(AddaBase):
    id: uuid.UUID
    model_config = {"from_attributes": True}


class AddaManagerBase(BaseModel):
    adda_id: uuid.UUID
    name: str
    phone: Optional[str] = None
    is_primary: bool = True
    is_active: bool = True


class AddaManagerCreate(AddaManagerBase):
    name: PersonName
    phone: OptPhone = None


class AddaManagerUpdate(BaseModel):
    name: OptName = None
    phone: OptPhone = None
    is_primary: Optional[bool] = None
    is_active: Optional[bool] = None


class AddaManagerRead(AddaManagerBase):
    id: uuid.UUID
    user_id: Optional[uuid.UUID] = None
    adda: Optional[AddaRead] = None

    model_config = {"from_attributes": True}
