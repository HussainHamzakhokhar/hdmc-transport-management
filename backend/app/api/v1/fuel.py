"""Fuel nested trip endpoints."""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, forbid_roles
from app.database import get_db
from app.models.fuel import FuelRecord, FuelProvider, FuelPayer
from app.models.trip import PaymentStatus
from app.models.user import UserRole
from app.repositories.trip_repo import get_trip_by_id
from app.schemas.common import Money
from app.services.trip_service import recompute_fuel
from app.utils.audit import log_action

router = APIRouter(tags=["Fuel"])


class FuelCreate(BaseModel):
    fuel_amount: Money
    fuel_liters: Optional[Money] = None
    fuel_provider: FuelProvider = FuelProvider.ADDA_MANAGER
    fuel_station_id: Optional[uuid.UUID] = None
    fuel_unit: str = "LITERS"
    payer: FuelPayer = FuelPayer.HDMC
    fuel_date: Optional[date] = None
    receipt_number: Optional[str] = Field(None, max_length=100)
    deduct_from_fare: bool = True
    notes: Optional[str] = Field(None, max_length=2000)


class FuelUpdate(BaseModel):
    fuel_amount: Optional[Money] = None
    fuel_liters: Optional[Money] = None
    fuel_provider: Optional[FuelProvider] = None
    fuel_date: Optional[date] = None
    receipt_number: Optional[str] = None
    deduct_from_fare: Optional[bool] = None
    payer: Optional[FuelPayer] = None
    notes: Optional[str] = None


class FuelRead(BaseModel):
    id: uuid.UUID
    trip_id: uuid.UUID
    fuel_amount: Money
    fuel_liters: Optional[Money] = None
    fuel_provider: FuelProvider
    fuel_station_id: Optional[uuid.UUID] = None
    fuel_unit: str = "LITERS"
    payer: FuelPayer = FuelPayer.HDMC
    payment_status: PaymentStatus = PaymentStatus.PENDING
    paid_amount: Money = Decimal("0")
    fuel_date: Optional[date] = None
    receipt_number: Optional[str] = None
    deduct_from_fare: bool
    document_id: Optional[uuid.UUID] = None
    notes: Optional[str] = None
    confirmed_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


def _validate(amount, liters) -> None:
    if amount is None or Decimal(str(amount)) <= 0:
        raise HTTPException(status_code=400, detail="Fuel amount must be greater than zero")
    if liters is not None and Decimal(str(liters)) <= 0:
        raise HTTPException(status_code=400, detail="Fuel quantity must be greater than zero")


@router.get("/trips/{trip_id}/fuel", response_model=list[FuelRead])
def list_fuel(trip_id: uuid.UUID, current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    forbid_roles(current_user, UserRole.CONTRACTOR, UserRole.MATERIAL_PROVIDER)
    trip = get_trip_by_id(db, trip_id, requesting_user=current_user)
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")
    records = [f for f in trip.fuel_records if f.deleted_at is None]
    if current_user.role == UserRole.FUEL_PROVIDER:
        from app.core.scoping import get_fuel_station_id_for_user
        sid = get_fuel_station_id_for_user(db, current_user)
        records = [f for f in records if sid and f.fuel_station_id == sid]
    return records


@router.post("/trips/{trip_id}/fuel", response_model=FuelRead, status_code=201)
def create_fuel(
    trip_id: uuid.UUID,
    payload: FuelCreate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    if current_user.role not in {UserRole.SUPER_ADMIN, UserRole.ADDA_MANAGER}:
        raise HTTPException(status_code=403, detail="Not authorized")
    trip = get_trip_by_id(db, trip_id, requesting_user=current_user)
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")

    _validate(payload.fuel_amount, payload.fuel_liters)
    station_id = payload.fuel_station_id
    if station_id is None and payload.fuel_provider == FuelProvider.FUEL_STATION:
        station_id = trip.fuel_station_id  # the pump named on the dispatch confirms it
    f = FuelRecord(
        trip_id=trip.id,
        vehicle_number=trip.dumper.vehicle_number if trip.dumper else None,
        fuel_liters=payload.fuel_liters,
        fuel_amount=payload.fuel_amount,
        fuel_provider=FuelProvider.FUEL_STATION if station_id else payload.fuel_provider,
        fuel_station_id=station_id,
        fuel_unit=payload.fuel_unit,
        payer=payload.payer,
        fuel_date=payload.fuel_date,
        receipt_number=payload.receipt_number,
        deduct_from_fare=payload.deduct_from_fare,
        notes=payload.notes,
        recorded_by=current_user.id,
    )
    trip.fuel_records.append(f)
    recompute_fuel(trip)
    db.flush()
    log_action(db, current_user.id, "CREATE", "fuel", str(f.id), None, float(payload.fuel_amount))
    db.commit()
    db.refresh(f)
    return f


@router.patch("/fuel-records/{fuel_id}", response_model=FuelRead)
def update_fuel(
    fuel_id: uuid.UUID,
    payload: FuelUpdate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    if current_user.role not in {UserRole.SUPER_ADMIN, UserRole.ADDA_MANAGER}:
        raise HTTPException(status_code=403, detail="Not authorized")
    f = db.query(FuelRecord).filter(FuelRecord.id == fuel_id).first()
    if not f:
        raise HTTPException(status_code=404, detail="Fuel record not found")
    trip = get_trip_by_id(db, f.trip_id, requesting_user=current_user)
    if not trip:
        raise HTTPException(status_code=404, detail="Fuel record not found")
    old_amount = float(f.fuel_amount)
    for k, v in payload.model_dump(exclude_unset=True).items():
        if v is not None:
            setattr(f, k, v)
    _validate(f.fuel_amount, f.fuel_liters)
    recompute_fuel(trip)
    log_action(db, current_user.id, "UPDATE", "fuel", str(f.id), old_amount, float(f.fuel_amount))
    db.commit()
    return f


@router.post("/fuel-records/{fuel_id}/confirm", response_model=FuelRead)
def confirm_fuel(fuel_id: uuid.UUID, current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    """The pump owner's check: the dumper took this fuel, as per the receipt."""
    f = db.query(FuelRecord).filter(FuelRecord.id == fuel_id, FuelRecord.deleted_at.is_(None)).first()
    if not f:
        raise HTTPException(status_code=404, detail="Fuel record not found")
    if current_user.role == UserRole.FUEL_PROVIDER:
        from app.core.scoping import get_fuel_station_id_for_user
        if f.fuel_station_id is None or f.fuel_station_id != get_fuel_station_id_for_user(db, current_user):
            raise HTTPException(status_code=404, detail="Fuel record not found")
    elif current_user.role != UserRole.SUPER_ADMIN:
        raise HTTPException(status_code=403, detail="Only the pump (or Jeevay Rana Brothers) can confirm fuel")
    if f.confirmed_at is None:
        f.confirmed_by, f.confirmed_at = current_user.id, datetime.now(timezone.utc)
        log_action(db, current_user.id, "CONFIRM", "fuel", str(f.id), None, "CONFIRMED")
        log_action(db, current_user.id, "FUEL_CONFIRMED", "trip", str(f.trip_id), None, float(f.fuel_amount))
        db.commit()
    return f
