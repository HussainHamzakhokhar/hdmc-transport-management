"""Contractor schemas."""
import uuid
from typing import Optional
from pydantic import BaseModel, EmailStr
from app.models.contractor import ContractorStatus
from app.utils.validation import PersonName, OrgName, OptOrgName, OptName, OptPhone, OptCNIC, OptEmail, VehicleNumber, OptVehicleNumber, ShortText, LongText


class ContractorBase(BaseModel):
    name: str
    company_name: Optional[str] = None
    contact_person: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    address: Optional[str] = None
    ntn: Optional[str] = None
    status: ContractorStatus = ContractorStatus.ACTIVE
    notes: Optional[str] = None


class ContractorCreate(ContractorBase):
    name: OrgName
    company_name: ShortText = None
    contact_person: OptName = None
    phone: OptPhone = None
    email: OptEmail = None
    address: ShortText = None
    ntn: ShortText = None
    notes: LongText = None


class ContractorUpdate(BaseModel):
    name: OptOrgName = None
    company_name: ShortText = None
    contact_person: OptName = None
    phone: OptPhone = None
    email: OptEmail = None
    address: ShortText = None
    ntn: ShortText = None
    status: Optional[ContractorStatus] = None
    notes: LongText = None


class ContractorRead(ContractorBase):
    id: uuid.UUID
    user_id: Optional[uuid.UUID] = None

    model_config = {"from_attributes": True}
