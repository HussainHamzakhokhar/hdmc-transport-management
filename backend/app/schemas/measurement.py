"""Measurement schemas."""
import uuid
from datetime import date
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, model_validator
from app.models.measurement import VerificationStatus
from app.schemas.common import Money


class MeasurementBase(BaseModel):
    trip_id: uuid.UUID
    builty_number: Optional[str] = None
    vehicle_number: Optional[str] = None
    gross_weight_kg: Money
    tare_weight_kg: Money
    measurement_date: Optional[date] = None
    weighbridge_name: Optional[str] = None
    receipt_number: Optional[str] = None
    verification_status: VerificationStatus = VerificationStatus.PENDING
    notes: Optional[str] = None

    @model_validator(mode="after")
    def validate_weights(self) -> "MeasurementBase":
        if self.gross_weight_kg <= 0:
            raise ValueError("Gross weight must be positive")
        if self.tare_weight_kg < 0:
            raise ValueError("Tare weight cannot be negative")
        if self.tare_weight_kg >= self.gross_weight_kg:
            raise ValueError("Tare weight must be less than gross weight")
        return self

    @property
    def net_weight_kg(self) -> Decimal:
        return self.gross_weight_kg - self.tare_weight_kg

    @property
    def net_tons(self) -> Decimal:
        return self.net_weight_kg / Decimal("1000")


class MeasurementCreate(MeasurementBase):
    pass


class MeasurementUpdate(BaseModel):
    gross_weight_kg: Optional[Money] = None
    tare_weight_kg: Optional[Money] = None
    measurement_date: Optional[date] = None
    weighbridge_name: Optional[str] = None
    receipt_number: Optional[str] = None
    verification_status: Optional[VerificationStatus] = None
    notes: Optional[str] = None


class MeasurementRead(BaseModel):
    id: uuid.UUID
    trip_id: uuid.UUID
    builty_number: Optional[str] = None
    vehicle_number: Optional[str] = None
    gross_weight_kg: Money
    tare_weight_kg: Money
    net_weight_kg: Money
    net_tons: Money
    measurement_date: Optional[date] = None
    weighbridge_name: Optional[str] = None
    receipt_number: Optional[str] = None
    verification_status: VerificationStatus

    model_config = {"from_attributes": True}
