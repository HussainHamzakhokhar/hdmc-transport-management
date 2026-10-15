"""Commission nested trip endpoints."""
from __future__ import annotations

import uuid
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, forbid_roles
from app.database import get_db
from app.models.commission import Commission, CommissionType
from app.models.user import UserRole
from app.repositories.trip_repo import get_trip_by_id
from app.schemas.common import Money
from app.services.calculation_service import commission_net_fare
from app.services.trip_service import recalculate_trip
from app.utils.audit import log_action
from decimal import Decimal

router = APIRouter(tags=["Commission"])


class CommissionUpsert(BaseModel):
    commission_type: CommissionType = CommissionType.FIXED_AMOUNT
    commission_amount: Money = Decimal("0")
    commission_rate: Optional[Money] = None
    notes: Optional[str] = None


class CommissionRead(BaseModel):
    id: uuid.UUID
    trip_id: uuid.UUID
    gross_fare: Money
    commission_type: CommissionType
    commission_amount: Money
    commission_rate: Optional[Money] = None
    net_fare: Money
    notes: Optional[str] = None

    model_config = {"from_attributes": True}


@router.get("/trips/{trip_id}/commission", response_model=Optional[CommissionRead])
def get_commission(trip_id: uuid.UUID, current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    forbid_roles(current_user, UserRole.CONTRACTOR, UserRole.DRIVER, UserRole.FUEL_PROVIDER, UserRole.MATERIAL_PROVIDER)
    trip = get_trip_by_id(db, trip_id, requesting_user=current_user)
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")
    return trip.commissions[0] if trip.commissions else None


@router.post("/trips/{trip_id}/commission", response_model=CommissionRead, status_code=201)
def upsert_commission(
    trip_id: uuid.UUID,
    payload: CommissionUpsert,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    if current_user.role not in {UserRole.SUPER_ADMIN, UserRole.ADDA_MANAGER}:
        raise HTTPException(status_code=403, detail="Not authorized")
    trip = get_trip_by_id(db, trip_id, requesting_user=current_user)
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")
    if not trip.gross_fare:
        raise HTTPException(status_code=400, detail="Gross fare required")

    gross = Decimal(str(trip.gross_fare))
    if payload.commission_type == CommissionType.PERCENTAGE and payload.commission_rate:
        amount = gross * payload.commission_rate
    else:
        amount = payload.commission_amount

    net = commission_net_fare(gross, amount)
    c = trip.commissions[0] if trip.commissions else Commission(trip_id=trip.id)
    c.gross_fare = trip.gross_fare
    c.commission_type = payload.commission_type
    c.commission_amount = amount
    c.commission_rate = payload.commission_rate
    c.net_fare = net
    c.notes = payload.notes
    if not trip.commissions:
        db.add(c)
    trip.commission_amount = amount
    recalculate_trip(trip)
    db.flush()
    log_action(db, current_user.id, "UPSERT", "commission", str(c.id), None, float(amount))
    db.commit()
    db.refresh(c)
    return c
