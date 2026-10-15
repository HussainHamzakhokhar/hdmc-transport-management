"""Material schemas."""
import uuid
from typing import Optional
from pydantic import BaseModel
from app.models.material import RoyaltyType


class MaterialBase(BaseModel):
    name: str
    description: Optional[str] = None
    royalty_type: RoyaltyType = RoyaltyType.NONE
    royalty_rate: Optional[float] = None
    unit: str = "tons"
    is_active: bool = True


class MaterialCreate(MaterialBase):
    pass


class MaterialUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    royalty_type: Optional[RoyaltyType] = None
    royalty_rate: Optional[float] = None
    unit: Optional[str] = None
    is_active: Optional[bool] = None


class MaterialRead(MaterialBase):
    id: uuid.UUID

    model_config = {"from_attributes": True}
