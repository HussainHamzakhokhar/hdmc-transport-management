"""Fuel stations (diesel / petrol pumps) and pump-side fuel transactions.

Admin manages the stations. A Fuel Provider looks up a trip by the dispatch
code the driver shows, records the fuel given (with receipt), and sees only
its own transactions and their payment status."""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from app.api.deps import CurrentUser, RequireAdmin
from app.core.pagination import PaginatedResponse, paginate_query
from app.core.scoping import apply_trip_scope, get_fuel_station_id_for_user
from app.database import get_db
from app.models.fuel import FuelPayer, FuelProvider, FuelRecord
from app.models.fuel_station import FuelStation
from app.models.trip import PaymentStatus, Trip, TripStatus
from app.models.user import UserRole
from app.repositories.base_repo import active_only, soft_delete_entity
from app.schemas.common import Money
from app.services.notification_service import admin_user_ids, notify
from app.services.trip_service import recompute_fuel
from app.utils.audit import log_action

router = APIRouter(tags=["Fuel Stations"])

FUELABLE = {
    TripStatus.ASSIGNED, TripStatus.BUILTY_ISSUED, TripStatus.LOADING,
    TripStatus.LOADED, TripStatus.ON_ROUTE,
}


class FuelStationBase(BaseModel):
    name: str = Field(min_length=1)
    location: Optional[str] = None
    contact_person: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    is_active: bool = True
    notes: Optional[str] = None


class FuelStationUpdate(BaseModel):
    name: Optional[str] = None
    location: Optional[str] = None
    contact_person: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    is_active: Optional[bool] = None
    notes: Optional[str] = None


class FuelStationRead(FuelStationBase):
    id: uuid.UUID
    user_id: Optional[uuid.UUID] = None

    model_config = {"from_attributes": True}


class DispatchLookup(BaseModel):
    trip_id: uuid.UUID
    trip_number: str
    dispatch_code: Optional[str]
    trip_date: date
    vehicle_number: Optional[str] = None
    driver_name: Optional[str] = None
    loading_point: Optional[str] = None
    destination: Optional[str] = None
    material_name: Optional[str] = None
    trip_status: TripStatus
    fuel_limit_liters: Optional[Money] = None
    liters_already_given: Money = Decimal("0")


class FuelTransactionCreate(BaseModel):
    dispatch_code: Optional[str] = None
    trip_id: Optional[uuid.UUID] = None
    fuel_liters: Money
    fuel_amount: Money
    fuel_unit: str = "LITERS"
    fuel_date: Optional[date] = None
    receipt_number: Optional[str] = None
    notes: Optional[str] = None
    fuel_station_id: Optional[uuid.UUID] = None  # admin only


class FuelTransactionRead(BaseModel):
    id: uuid.UUID
    trip_id: uuid.UUID
    trip_number: Optional[str] = None
    dispatch_code: Optional[str] = None
    vehicle_number: Optional[str] = None
    fuel_station_id: Optional[uuid.UUID] = None
    fuel_station_name: Optional[str] = None
    fuel_liters: Optional[Money] = None
    fuel_unit: str
    fuel_amount: Money
    fuel_date: Optional[date] = None
    receipt_number: Optional[str] = None
    payer: FuelPayer
    deduct_from_fare: bool
    confirmed: bool = False
    payment_status: PaymentStatus
    paid_amount: Money
    document_id: Optional[uuid.UUID] = None
    notes: Optional[str] = None


# ── Station management (admin) ───────────────────────────────────────────────

@router.get("/fuel-stations", response_model=PaginatedResponse[FuelStationRead])
def list_stations(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = None,
):
    q = active_only(db.query(FuelStation), FuelStation)
    if current_user.role == UserRole.FUEL_PROVIDER:
        q = q.filter(FuelStation.id == (get_fuel_station_id_for_user(db, current_user) or uuid.UUID(int=0)))
    elif current_user.role != UserRole.SUPER_ADMIN:
        raise HTTPException(status_code=404, detail="Not found")
    if search:
        q = q.filter(FuelStation.name.ilike(f"%{search}%"))
    items, total = paginate_query(q.order_by(FuelStation.name), page, page_size)
    return PaginatedResponse(items=items, total=total, page=page, page_size=page_size)


@router.post("/fuel-stations", response_model=FuelStationRead, status_code=status.HTTP_201_CREATED)
def create_station(payload: FuelStationBase, admin: RequireAdmin, db: Annotated[Session, Depends(get_db)]):
    st = FuelStation(**payload.model_dump())
    db.add(st)
    db.flush()
    log_action(db, admin.id, "CREATE", "fuel_station", str(st.id), None, st.name)
    db.commit()
    db.refresh(st)
    return st


@router.patch("/fuel-stations/{station_id}", response_model=FuelStationRead)
def update_station(
    station_id: uuid.UUID, payload: FuelStationUpdate, admin: RequireAdmin, db: Annotated[Session, Depends(get_db)],
):
    st = active_only(db.query(FuelStation), FuelStation).filter(FuelStation.id == station_id).first()
    if not st:
        raise HTTPException(status_code=404, detail="Fuel station not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(st, k, v)
    log_action(db, admin.id, "UPDATE", "fuel_station", str(st.id))
    db.commit()
    db.refresh(st)
    return st


@router.delete("/fuel-stations/{station_id}", status_code=204)
def delete_station(station_id: uuid.UUID, admin: RequireAdmin, db: Annotated[Session, Depends(get_db)]):
    st = active_only(db.query(FuelStation), FuelStation).filter(FuelStation.id == station_id).first()
    if not st:
        raise HTTPException(status_code=404, detail="Fuel station not found")
    soft_delete_entity(st)
    log_action(db, admin.id, "DEACTIVATE", "fuel_station", str(st.id))
    db.commit()


# ── Pump-side workflow ───────────────────────────────────────────────────────

def _scoped_trip(db: Session, user, *, code: Optional[str], trip_id: Optional[uuid.UUID]) -> Trip:
    q = apply_trip_scope(active_only(db.query(Trip), Trip), db, requesting_user=user).options(
        joinedload(Trip.dumper), joinedload(Trip.driver), joinedload(Trip.material), joinedload(Trip.fuel_records),
    )
    if code:
        q = q.filter(Trip.dispatch_code == code.strip().upper())
    elif trip_id:
        q = q.filter(Trip.id == trip_id)
    else:
        raise HTTPException(status_code=400, detail="Enter the dispatch code")
    trip = q.first()
    if not trip:
        raise HTTPException(status_code=404, detail="No trip with this code is authorised at your station")
    return trip


def _liters_given(trip: Trip) -> Decimal:
    return sum((Decimal(str(f.fuel_liters or 0)) for f in trip.fuel_records if f.deleted_at is None), Decimal("0"))


@router.get("/fuel-station/lookup", response_model=DispatchLookup)
def lookup_dispatch(
    current_user: CurrentUser, db: Annotated[Session, Depends(get_db)], code: str = Query(..., min_length=3),
):
    if current_user.role not in {UserRole.FUEL_PROVIDER, UserRole.SUPER_ADMIN}:
        raise HTTPException(status_code=404, detail="Not found")
    trip = _scoped_trip(db, current_user, code=code, trip_id=None)
    return DispatchLookup(
        trip_id=trip.id, trip_number=trip.trip_number, dispatch_code=trip.dispatch_code,
        trip_date=trip.trip_date, vehicle_number=trip.dumper.vehicle_number if trip.dumper else None,
        driver_name=trip.driver.name if trip.driver else None, loading_point=trip.loading_point,
        destination=trip.destination, material_name=trip.material.name if trip.material else None,
        trip_status=trip.trip_status, fuel_limit_liters=trip.fuel_limit_liters,
        liters_already_given=_liters_given(trip),
    )


def _read(f: FuelRecord) -> FuelTransactionRead:
    return FuelTransactionRead(
        id=f.id, trip_id=f.trip_id, trip_number=f.trip.trip_number if f.trip else None,
        dispatch_code=f.trip.dispatch_code if f.trip else None, vehicle_number=f.vehicle_number,
        fuel_station_id=f.fuel_station_id, fuel_station_name=f.fuel_station.name if f.fuel_station else None,
        fuel_liters=f.fuel_liters, fuel_unit=f.fuel_unit, fuel_amount=f.fuel_amount, fuel_date=f.fuel_date,
        receipt_number=f.receipt_number, payer=f.payer, deduct_from_fare=f.deduct_from_fare,
        confirmed=f.confirmed_at is not None, payment_status=f.payment_status, paid_amount=f.paid_amount, document_id=f.document_id, notes=f.notes,
    )


@router.post("/fuel-station/transactions", response_model=FuelTransactionRead, status_code=201)
def record_fuel(payload: FuelTransactionCreate, current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    if current_user.role == UserRole.FUEL_PROVIDER:
        station_id = get_fuel_station_id_for_user(db, current_user)
        if station_id is None:
            raise HTTPException(status_code=403, detail="Your account is not linked to a fuel station yet")
    elif current_user.role == UserRole.SUPER_ADMIN:
        station_id = payload.fuel_station_id
        if not station_id:
            raise HTTPException(status_code=400, detail="Select the fuel station")
    else:
        raise HTTPException(status_code=403, detail="Not authorized")

    if payload.fuel_amount <= 0 or payload.fuel_liters <= 0:
        raise HTTPException(status_code=400, detail="Fuel quantity and amount must be greater than zero")
    trip = _scoped_trip(db, current_user, code=payload.dispatch_code, trip_id=payload.trip_id)
    if trip.trip_status not in FUELABLE:
        raise HTTPException(status_code=400, detail=f"Fuel can't be given to a trip that is {trip.trip_status.value}")
    if trip.fuel_limit_liters is not None and current_user.role != UserRole.SUPER_ADMIN:
        remaining = Decimal(str(trip.fuel_limit_liters)) - _liters_given(trip)
        if payload.fuel_liters > remaining:
            raise HTTPException(
                status_code=400,
                detail=f"Only {max(remaining, Decimal('0')):,.1f} litres remain authorised for this trip",
            )

    f = FuelRecord(
        trip_id=trip.id,
        vehicle_number=trip.dumper.vehicle_number if trip.dumper else None,
        fuel_liters=payload.fuel_liters,
        fuel_amount=payload.fuel_amount,
        fuel_unit=payload.fuel_unit,
        fuel_provider=FuelProvider.FUEL_STATION,
        fuel_station_id=station_id,
        payer=FuelPayer.HDMC,
        deduct_from_fare=True,
        fuel_date=payload.fuel_date or date.today(),
        receipt_number=payload.receipt_number,
        notes=payload.notes,
        recorded_by=current_user.id,
    )
    if current_user.role == UserRole.FUEL_PROVIDER:
        # The pump entering its own receipt is its check.
        f.confirmed_by, f.confirmed_at = current_user.id, datetime.now(timezone.utc)
    trip.fuel_records.append(f)
    recompute_fuel(trip)
    db.flush()
    log_action(db, current_user.id, "CREATE", "fuel", str(f.id), None,
               {"liters": float(payload.fuel_liters), "amount": float(payload.fuel_amount), "trip": trip.trip_number})
    log_action(db, current_user.id, "FUEL", "trip", str(trip.id), None, float(payload.fuel_amount),
               description=f"{float(payload.fuel_liters):,.1f} L at station")
    notify(db, admin_user_ids(db), f"Fuel given: {trip.dispatch_code or trip.trip_number}",
           f"{float(payload.fuel_liters):,.1f} L · Rs. {float(payload.fuel_amount):,.0f}",
           link=f"/trips/{trip.id}", category="fuel")
    db.commit()
    f = db.query(FuelRecord).options(joinedload(FuelRecord.trip), joinedload(FuelRecord.fuel_station)).filter(
        FuelRecord.id == f.id).first()
    return _read(f)


@router.get("/fuel-station/transactions", response_model=PaginatedResponse[FuelTransactionRead])
def list_fuel_transactions(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    fuel_station_id: Optional[uuid.UUID] = None,
    payment_status: Optional[PaymentStatus] = None,
):
    """Fuel Provider: own station only. Admin: all (filterable). Adda Manager /
    Dumper Owner: fuel given to their own trips."""
    q = active_only(db.query(FuelRecord), FuelRecord).options(
        joinedload(FuelRecord.trip), joinedload(FuelRecord.fuel_station),
    )
    if current_user.role == UserRole.FUEL_PROVIDER:
        q = q.filter(FuelRecord.fuel_station_id == (get_fuel_station_id_for_user(db, current_user) or uuid.UUID(int=0)))
    elif current_user.role in {UserRole.ADDA_MANAGER, UserRole.DUMPER_OWNER}:
        q = q.filter(FuelRecord.trip_id.in_(apply_trip_scope(db.query(Trip.id), db, requesting_user=current_user)))
    elif current_user.role != UserRole.SUPER_ADMIN:
        raise HTTPException(status_code=404, detail="Not found")
    if fuel_station_id and current_user.role == UserRole.SUPER_ADMIN:
        q = q.filter(FuelRecord.fuel_station_id == fuel_station_id)
    if payment_status:
        q = q.filter(FuelRecord.payment_status == payment_status)
    items, total = paginate_query(q.order_by(FuelRecord.created_at.desc()), page, page_size)
    return PaginatedResponse(items=[_read(f) for f in items], total=total, page=page, page_size=page_size)
