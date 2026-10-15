"""Material Supplier schemas."""
import uuid
from typing import Optional
from pydantic import BaseModel, EmailStr
from app.models.material_supplier import SupplierType, SupplierStatus
from app.utils.validation import PersonName, OrgName, OptOrgName, OptName, OptPhone, OptCNIC, OptEmail, VehicleNumber, OptVehicleNumber, ShortText, LongText


class MaterialSupplierBase(BaseModel):
    name: str
    supplier_type: SupplierType = SupplierType.OTHER
    contact_person: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[EmailStr] = None
    address: Optional[str] = None
    location: Optional[str] = None
    status: SupplierStatus = SupplierStatus.ACTIVE
    notes: Optional[str] = None


class MaterialSupplierCreate(MaterialSupplierBase):
    name: OrgName
    contact_person: OptName = None
    phone: OptPhone = None
    email: OptEmail = None
    address: ShortText = None
    location: ShortText = None
    notes: LongText = None


class MaterialSupplierUpdate(BaseModel):
    name: OptOrgName = None
    supplier_type: Optional[SupplierType] = None
    contact_person: OptName = None
    phone: OptPhone = None
    email: OptEmail = None
    address: ShortText = None
    location: ShortText = None
    status: Optional[SupplierStatus] = None
    notes: LongText = None


class MaterialSupplierRead(MaterialSupplierBase):
    id: uuid.UUID

    model_config = {"from_attributes": True}
