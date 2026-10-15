"""Royalty nested trip endpoints."""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, forbid_roles
from app.database import get_db
from app.models.royalty import Royalty
from app.models.trip import RoyaltyPaidBy, RoyaltyStatus
from app.models.user import UserRole
from app.repositories.trip_repo import get_trip_by_id
from app.schemas.common import Money
from app.services.calculation_service import royalty_amount
from app.services.trip_service import recalculate_trip
from app.utils.audit import log_action

router = APIRouter(tags=["Royalty"])


class RoyaltyCreate(BaseModel):
    # Leave amount empty to calculate it from the material's royalty rule
    # (per dumper / per ton / fixed); give it for CUSTOM or to override.
    amount: Optional[Money] = None
    paid_by: RoyaltyPaidBy
    supplier_id: Optional[uuid.UUID] = None
    rate: Optional[Money] = None
    royalty_type: Optional[str] = None
    # None = deduct unless the contractor pays the source directly
    deduct_from_fare: Optional[bool] = None
    receipt_number: Optional[str] = Field(None, max_length=100)
    payment_date: Optional[date] = None
    notes: Optional[str] = Field(None, max_length=2000)


class RoyaltyUpdate(BaseModel):
    amount: Optional[Money] = None
    paid_by: Optional[RoyaltyPaidBy] = None
    rate: Optional[Money] = None
    royalty_type: Optional[str] = None
    receipt_number: Optional[str] = None
    payment_date: Optional[date] = None
    status: Optional[RoyaltyStatus] = None
    deduct_from_fare: Optional[bool] = None
    notes: Optional[str] = None


class RoyaltyRead(BaseModel):
    id: uuid.UUID
    trip_id: uuid.UUID
    amount: Money
    rate: Optional[Money] = None
    royalty_type: Optional[str] = None
    paid_by: Optional[RoyaltyPaidBy] = None
    status: RoyaltyStatus
    deduct_from_fare: bool = True
    receipt_number: Optional[str] = None
    payment_date: Optional[date] = None
    notes: Optional[str] = None
    supplier_id: Optional[uuid.UUID] = None
    document_id: Optional[uuid.UUID] = None

    model_config = {"from_attributes": True}


@router.get("/trips/{trip_id}/royalty", response_model=list[RoyaltyRead])
def list_royalty(trip_id: uuid.UUID, current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    forbid_roles(current_user, UserRole.FUEL_PROVIDER)
    trip = get_trip_by_id(db, trip_id, requesting_user=current_user)
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")
    return trip.royalties


@router.post("/trips/{trip_id}/royalty", response_model=RoyaltyRead, status_code=201)
def create_royalty(
    trip_id: uuid.UUID,
    payload: RoyaltyCreate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    if current_user.role not in {UserRole.SUPER_ADMIN, UserRole.ADDA_MANAGER}:
        raise HTTPException(status_code=403, detail="Not authorized")
    trip = get_trip_by_id(db, trip_id, requesting_user=current_user)
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")

    material = trip.material
    rule = payload.royalty_type or (material.royalty_type.value if material else "CUSTOM")
    rate = payload.rate if payload.rate is not None else (
        Decimal(str(material.royalty_rate)) if material and material.royalty_rate is not None else None
    )
    if payload.amount is not None:
        # An entered amount is a manual/custom figure overriding the rule.
        if payload.amount < 0:
            raise HTTPException(status_code=400, detail="Royalty cannot be negative")
        amount, rule_used = payload.amount, "CUSTOM"
    else:
        try:
            amount = royalty_amount(
                rule, rate,
                net_tons_value=Decimal(str(trip.net_tons)) if trip.net_tons is not None else None,
                custom_amount=payload.amount,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        rule_used = rule

    r = Royalty(
        trip_id=trip.id,
        material_id=trip.material_id,
        supplier_id=payload.supplier_id or trip.supplier_id,
        royalty_type=rule_used,
        rate=rate,
        amount=amount,
        paid_by=payload.paid_by,
        status=RoyaltyStatus.NOT_APPLICABLE if rule_used == "NONE" else RoyaltyStatus.PENDING,
        deduct_from_fare=(payload.deduct_from_fare if payload.deduct_from_fare is not None
                          else payload.paid_by != RoyaltyPaidBy.CONTRACTOR),
        receipt_number=payload.receipt_number,
        payment_date=payload.payment_date,
        notes=payload.notes,
        recorded_by=current_user.id,
    )
    trip.royalties.append(r)
    trip.royalty_amount = sum(
        (Decimal(str(x.amount)) for x in trip.royalties if x.deleted_at is None), Decimal("0")
    )
    trip.royalty_paid_by = payload.paid_by
    trip.royalty_status = r.status
    recalculate_trip(trip)
    db.flush()
    log_action(db, current_user.id, "CREATE", "royalty", str(r.id), None,
               {"amount": float(amount), "rule": rule_used, "paid_by": payload.paid_by.value,
                "deduct_from_fare": r.deduct_from_fare})
    db.commit()
    db.refresh(r)
    return r


@router.patch("/royalties/{royalty_id}", response_model=RoyaltyRead)
def update_royalty(
    royalty_id: uuid.UUID,
    payload: RoyaltyUpdate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    if current_user.role not in {UserRole.SUPER_ADMIN, UserRole.ADDA_MANAGER}:
        raise HTTPException(status_code=403, detail="Not authorized")
    r = db.query(Royalty).filter(Royalty.id == royalty_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Royalty not found")
    trip = get_trip_by_id(db, r.trip_id, requesting_user=current_user)
    if not trip:
        raise HTTPException(status_code=404, detail="Royalty not found")
    old = {"amount": float(r.amount), "status": r.status.value, "paid_by": r.paid_by.value if r.paid_by else None}
    if payload.amount is not None and payload.amount < 0:
        raise HTTPException(status_code=400, detail="Royalty cannot be negative")
    for k, v in payload.model_dump(exclude_unset=True).items():
        if v is not None:
            setattr(r, k, v)
    live = [x for x in trip.royalties if x.deleted_at is None]
    trip.royalty_amount = sum((Decimal(str(x.amount)) for x in live), Decimal("0"))
    if payload.paid_by is not None:
        trip.royalty_paid_by = r.paid_by
    if live and all(x.status == RoyaltyStatus.PAID for x in live):
        trip.royalty_status = RoyaltyStatus.PAID
    elif payload.status is not None:
        trip.royalty_status = RoyaltyStatus.PENDING if any(x.status == RoyaltyStatus.PENDING for x in live) else r.status
    recalculate_trip(trip)
    log_action(db, current_user.id, "UPDATE", "royalty", str(r.id), old,
               {"amount": float(r.amount), "status": r.status.value, "paid_by": r.paid_by.value if r.paid_by else None})
    db.commit()
    return r
