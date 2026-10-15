"""Payment schemas."""
import uuid
from datetime import date
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel
from app.models.payment import PartyType, PaymentMethod
from app.models.trip import PaymentStatus
from app.schemas.common import Money


class PaymentBase(BaseModel):
    trip_id: uuid.UUID
    party_name: Optional[str] = None
    party_type: PartyType = PartyType.DUMPER_OWNER
    party_id: Optional[uuid.UUID] = None
    gross_amount: Money
    deductions: Money = Decimal("0")
    net_amount: Money
    paid_amount: Money = Decimal("0")
    remaining_amount: Money
    payment_date: Optional[date] = None
    payment_method: Optional[PaymentMethod] = None
    reference_number: Optional[str] = None
    status: PaymentStatus = PaymentStatus.PENDING
    notes: Optional[str] = None


class PaymentCreate(PaymentBase):
    pass


class PaymentUpdate(BaseModel):
    paid_amount: Optional[Money] = None
    payment_date: Optional[date] = None
    payment_method: Optional[PaymentMethod] = None
    reference_number: Optional[str] = None
    status: Optional[PaymentStatus] = None
    notes: Optional[str] = None


class PaymentRead(PaymentBase):
    id: uuid.UUID
    model_config = {"from_attributes": True}
