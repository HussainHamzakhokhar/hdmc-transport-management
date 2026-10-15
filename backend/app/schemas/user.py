"""User schemas."""
import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field
from app.models.user import ApprovalStatus, UserRole
from app.models.material_supplier import SupplierType
from app.utils.validation import PersonName, OptName, OptPhone, OptCNIC, OptEmail, VehicleNumber, OptVehicleNumber, ShortText, LongText


class UserBase(BaseModel):
    email: EmailStr
    full_name: str
    phone: Optional[str] = None
    role: UserRole = UserRole.ADDA_MANAGER


class UserCreate(UserBase):
    full_name: PersonName
    phone: OptPhone = None
    password: str = Field(min_length=8, max_length=72)


class UserUpdate(BaseModel):
    full_name: OptName = None
    phone: OptPhone = None
    role: Optional[UserRole] = None
    is_active: Optional[bool] = None
    password: Optional[str] = Field(None, max_length=72)  # admin sets a new password


class UserSelfUpdate(BaseModel):
    """Fields a user may change on their own profile — no role/email/is_active."""
    full_name: OptName = None
    phone: OptPhone = None


class UserPasswordUpdate(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=72)


class ProfileLink(BaseModel):
    """The HDMC entity a login account acts for."""
    type: str  # CONTRACTOR | ADDA | DUMPER_OWNER | DRIVER | MATERIAL_SUPPLIER | FUEL_STATION
    id: uuid.UUID
    name: str


class UserRead(UserBase):
    id: uuid.UUID
    is_active: bool
    approval_status: ApprovalStatus = ApprovalStatus.APPROVED
    requested_role: Optional[UserRole] = None
    organization_name: Optional[str] = None
    request_details: Optional[str] = None
    rejection_reason: Optional[str] = None
    created_at: Optional[datetime] = None
    last_login_at: Optional[datetime] = None
    email_verified_at: Optional[datetime] = None
    profile: Optional[ProfileLink] = None

    model_config = {"from_attributes": True}


class UserReadMe(UserRead):
    """Extended schema for the currently logged-in user."""
    pass


class ApproveUserRequest(BaseModel):
    """Approve an access request (or re-link an existing user): confirm the
    role and attach the account to its HDMC entity — either an existing one
    (…_id) or a new one created from the request (create_new=True)."""
    role: UserRole
    create_new: bool = False
    new_name: Optional[str] = None           # name for a newly created entity
    new_location: Optional[str] = None
    contractor_id: Optional[uuid.UUID] = None
    adda_id: Optional[uuid.UUID] = None
    dumper_owner_id: Optional[uuid.UUID] = None
    driver_id: Optional[uuid.UUID] = None
    supplier_id: Optional[uuid.UUID] = None
    supplier_type: Optional[SupplierType] = None
    fuel_station_id: Optional[uuid.UUID] = None


class RejectUserRequest(BaseModel):
    reason: str = Field(min_length=1)
