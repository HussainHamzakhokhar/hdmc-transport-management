"""Contract schemas."""
import uuid
from datetime import date, datetime
from typing import Optional
from pydantic import BaseModel, Field, model_validator
from app.models.contract import ContractStatus
from app.models.trip import RoyaltyPaidBy


class _DateRange(BaseModel):
    @model_validator(mode="after")
    def _dates_in_order(self):
        start, end = getattr(self, "start_date", None), getattr(self, "end_date", None)
        if start and end and end < start:
            raise ValueError("End date can't be before the start date")
        return self


class ContractBase(BaseModel):
    contractor_id: uuid.UUID
    adda_id: Optional[uuid.UUID] = None
    project_name: str
    material_id: Optional[uuid.UUID] = None
    supplier_id: Optional[uuid.UUID] = None
    loading_point: Optional[str] = None
    destination: Optional[str] = None
    quantity: Optional[float] = Field(default=None, ge=0)
    quantity_unit: Optional[str] = None
    required_dumpers: Optional[int] = Field(default=None, ge=1)
    fare_per_trip: Optional[float] = Field(default=None, ge=0)
    royalty_payer: Optional[RoyaltyPaidBy] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    status: ContractStatus = ContractStatus.DRAFT
    notes: Optional[str] = None


class ContractCreate(ContractBase, _DateRange):
    """Admin create (legacy form) — any fields."""
    project_name: str = Field(min_length=2, max_length=255)
    required_dumpers: Optional[int] = Field(default=None, ge=1, le=1000)


class ContractRequestCreate(_DateRange):
    """What a Contractor submits. contractor_id, fare, adda and status are
    never taken from the request — HDMC decides those."""
    project_name: str = Field(min_length=2, max_length=255)
    material_id: Optional[uuid.UUID] = None
    loading_point: Optional[str] = Field(None, max_length=255)
    destination: str = Field(min_length=2, max_length=255)
    quantity: Optional[float] = Field(default=None, gt=0, le=10_000_000)
    quantity_unit: Optional[str] = Field(None, max_length=30)
    required_dumpers: int = Field(ge=1, le=1000)
    royalty_payer: RoyaltyPaidBy = RoyaltyPaidBy.HDMC
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    notes: Optional[str] = Field(None, max_length=2000)
    save_as_draft: bool = False


class ContractUpdate(_DateRange):
    adda_id: Optional[uuid.UUID] = None
    project_name: Optional[str] = None
    material_id: Optional[uuid.UUID] = None
    supplier_id: Optional[uuid.UUID] = None
    loading_point: Optional[str] = None
    destination: Optional[str] = None
    quantity: Optional[float] = Field(default=None, ge=0)
    quantity_unit: Optional[str] = None
    required_dumpers: Optional[int] = Field(default=None, ge=1)
    fare_per_trip: Optional[float] = Field(default=None, ge=0)
    royalty_payer: Optional[RoyaltyPaidBy] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    status: Optional[ContractStatus] = None
    notes: Optional[str] = None
    admin_notes: Optional[str] = None


CONTRACTOR_EDITABLE = {
    "project_name", "material_id", "loading_point", "destination", "quantity", "quantity_unit",
    "required_dumpers", "royalty_payer", "start_date", "end_date", "notes",
}


class ContractReview(BaseModel):
    action: str = Field(pattern="^(START_REVIEW|APPROVE|REJECT|REQUEST_CLARIFICATION)$")
    note: Optional[str] = None
    fare_per_trip: Optional[float] = Field(default=None, ge=0)
    royalty_payer: Optional[RoyaltyPaidBy] = None
    supplier_id: Optional[uuid.UUID] = None
    admin_notes: Optional[str] = None


class ContractRead(ContractBase):
    id: uuid.UUID
    contract_number: str
    contractor_name: Optional[str] = None
    adda_name: Optional[str] = None
    material_name: Optional[str] = None
    supplier_name: Optional[str] = None
    admin_notes: Optional[str] = None
    review_note: Optional[str] = None
    submitted_at: Optional[datetime] = None
    reviewed_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    # progress
    offer_count: int = 0
    allocated_dumpers: int = 0
    trip_count: int = 0
    completed_trips: int = 0
    # contractor <-> HDMC money (see contract_ledger_service)
    deal_value: Optional[float] = None
    delivered_trips: int = 0
    amount_due: float = 0
    amount_received: float = 0
    outstanding: float = 0
    contractor_payment_status: Optional[str] = None
    contractor_paid_confirmed_at: Optional[datetime] = None
    admin_received_confirmed_at: Optional[datetime] = None

    model_config = {"from_attributes": True}
