"""Material loadings at the source (crush plant, sand, brick, soil…).

A Material Provider looks up the trip by the dispatch code the driver shows,
records what was loaded (with receipt) and sees only its own loadings; Jeevay Rana Brothers
sees all; Adda Managers / Dumper Owners see loadings on their own trips."""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from app.api.deps import CurrentUser
from app.core.pagination import PaginatedResponse, paginate_query
from app.core.scoping import apply_trip_scope, get_supplier_id_for_user
from app.database import get_db
from app.models.material_loading import MaterialLoading
from app.models.trip import PaymentStatus, RoyaltyPaidBy, Trip, TripStatus
from app.models.user import UserRole
from app.repositories.base_repo import active_only
from app.schemas.common import Money
from app.services.notification_service import admin_user_ids, notify
from app.services.trip_service import recalculate_trip
from app.utils.audit import log_action

router = APIRouter(tags=["Material Loadings"])

LOADABLE = {TripStatus.ASSIGNED, TripStatus.BUILTY_ISSUED, TripStatus.LOADING, TripStatus.LOADED}


class LoadingLookup(BaseModel):
    trip_id: uuid.UUID
    trip_number: str
    dispatch_code: Optional[str]
    trip_date: date
    vehicle_number: Optional[str] = None
    driver_name: Optional[str] = None
    material_name: Optional[str] = None
    loading_point: Optional[str] = None
    destination: Optional[str] = None
    trip_status: TripStatus
    already_loaded: bool = False


class LoadingCreate(BaseModel):
    dispatch_code: Optional[str] = None
    trip_id: Optional[uuid.UUID] = None
    quantity: Optional[Money] = None
    quantity_unit: Optional[str] = None
    amount: Optional[Money] = None
    payer: RoyaltyPaidBy = RoyaltyPaidBy.HDMC
    deduct_from_fare: bool = True
    receipt_number: Optional[str] = Field(None, max_length=100)
    loading_date: Optional[date] = None
    notes: Optional[str] = Field(None, max_length=2000)
    supplier_id: Optional[uuid.UUID] = None  # admin / adda only


class LoadingUpdate(BaseModel):
    quantity: Optional[Money] = None
    quantity_unit: Optional[str] = Field(None, max_length=30)
    amount: Optional[Money] = None
    deduct_from_fare: Optional[bool] = None
    receipt_number: Optional[str] = Field(None, max_length=100)
    notes: Optional[str] = Field(None, max_length=2000)


class LoadingRead(BaseModel):
    id: uuid.UUID
    trip_id: uuid.UUID
    trip_number: Optional[str] = None
    dispatch_code: Optional[str] = None
    vehicle_number: Optional[str] = None
    supplier_id: Optional[uuid.UUID] = None
    supplier_name: Optional[str] = None
    material_name: Optional[str] = None
    quantity: Optional[Money] = None
    quantity_unit: Optional[str] = None
    amount: Optional[Money] = None
    payer: RoyaltyPaidBy
    deduct_from_fare: bool = True
    confirmed: bool = False
    confirmed_at: Optional[datetime] = None
    payment_status: PaymentStatus
    paid_amount: Money
    receipt_number: Optional[str] = None
    loading_date: Optional[date] = None
    document_id: Optional[uuid.UUID] = None
    notes: Optional[str] = None


def _scoped_trip(db: Session, user, *, code: Optional[str], trip_id: Optional[uuid.UUID]) -> Trip:
    q = apply_trip_scope(active_only(db.query(Trip), Trip), db, requesting_user=user).options(
        joinedload(Trip.dumper), joinedload(Trip.driver), joinedload(Trip.material),
        joinedload(Trip.material_loadings),
    )
    if code:
        q = q.filter(Trip.dispatch_code == code.strip().upper())
    elif trip_id:
        q = q.filter(Trip.id == trip_id)
    else:
        raise HTTPException(status_code=400, detail="Enter the dispatch code")
    trip = q.first()
    if not trip:
        raise HTTPException(status_code=404, detail="No trip with this code is authorised at your loading point")
    return trip


def _read(m: MaterialLoading) -> LoadingRead:
    return LoadingRead(
        id=m.id, trip_id=m.trip_id, trip_number=m.trip.trip_number if m.trip else None,
        dispatch_code=m.trip.dispatch_code if m.trip else None,
        vehicle_number=m.trip.dumper.vehicle_number if m.trip and m.trip.dumper else None,
        supplier_id=m.supplier_id, supplier_name=m.supplier.name if m.supplier else None,
        material_name=m.material.name if m.material else None,
        quantity=m.quantity, quantity_unit=m.quantity_unit, amount=m.amount, payer=m.payer,
        deduct_from_fare=m.deduct_from_fare, confirmed=m.confirmed_at is not None, confirmed_at=m.confirmed_at,
        payment_status=m.payment_status, paid_amount=m.paid_amount, receipt_number=m.receipt_number,
        loading_date=m.loading_date, document_id=m.document_id, notes=m.notes,
    )


@router.get("/material-loadings/lookup", response_model=LoadingLookup)
def lookup(current_user: CurrentUser, db: Annotated[Session, Depends(get_db)], code: str = Query(..., min_length=3)):
    if current_user.role not in {UserRole.MATERIAL_PROVIDER, UserRole.SUPER_ADMIN, UserRole.ADDA_MANAGER}:
        raise HTTPException(status_code=404, detail="Not found")
    trip = _scoped_trip(db, current_user, code=code, trip_id=None)
    return LoadingLookup(
        trip_id=trip.id, trip_number=trip.trip_number, dispatch_code=trip.dispatch_code, trip_date=trip.trip_date,
        vehicle_number=trip.dumper.vehicle_number if trip.dumper else None,
        driver_name=trip.driver.name if trip.driver else None,
        material_name=trip.material.name if trip.material else None,
        loading_point=trip.loading_point, destination=trip.destination, trip_status=trip.trip_status,
        already_loaded=any(m.deleted_at is None for m in trip.material_loadings),
    )


@router.post("/material-loadings", response_model=LoadingRead, status_code=201)
def record_loading(payload: LoadingCreate, current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    if current_user.role == UserRole.MATERIAL_PROVIDER:
        supplier_id = get_supplier_id_for_user(db, current_user)
        if supplier_id is None:
            raise HTTPException(status_code=403, detail="Your account is not linked to a material source yet")
    elif current_user.role in {UserRole.SUPER_ADMIN, UserRole.ADDA_MANAGER}:
        supplier_id = payload.supplier_id
    else:
        raise HTTPException(status_code=403, detail="Not authorized")

    _validate_amounts(payload.quantity, payload.amount)
    trip = _scoped_trip(db, current_user, code=payload.dispatch_code, trip_id=payload.trip_id)
    if trip.trip_status not in LOADABLE and current_user.role != UserRole.SUPER_ADMIN:
        raise HTTPException(status_code=400, detail=f"Loading can't be recorded on a trip that is {trip.trip_status.value}")
    supplier_id = supplier_id or trip.supplier_id

    m = MaterialLoading(
        trip_id=trip.id, supplier_id=supplier_id, material_id=trip.material_id,
        quantity=payload.quantity, quantity_unit=payload.quantity_unit, amount=payload.amount,
        payer=payload.payer,
        deduct_from_fare=payload.deduct_from_fare if current_user.role == UserRole.SUPER_ADMIN else True,
        receipt_number=payload.receipt_number,
        loading_date=payload.loading_date or date.today(), notes=payload.notes, recorded_by=current_user.id,
    )
    if current_user.role == UserRole.MATERIAL_PROVIDER:
        # The source entering its own receipt is its check.
        m.confirmed_by, m.confirmed_at = current_user.id, datetime.now(timezone.utc)
    trip.material_loadings.append(m)
    recalculate_trip(trip)
    db.flush()
    log_action(db, current_user.id, "CREATE", "material_loading", str(m.id), None,
               {"trip": trip.trip_number, "quantity": float(payload.quantity) if payload.quantity is not None else None,
                "amount": float(payload.amount) if payload.amount is not None else None})
    log_action(db, current_user.id, "MATERIAL_LOADED", "trip", str(trip.id), None,
               float(payload.quantity) if payload.quantity is not None else None)
    notify(db, admin_user_ids(db), f"Material loaded: {trip.dispatch_code or trip.trip_number}",
           f"{float(payload.quantity or 0):,.2f} {payload.quantity_unit or ''}".strip(),
           link=f"/trips/{trip.id}", category="loading")
    db.commit()
    return _read(_load(db, m.id))


def _validate_amounts(quantity, amount) -> None:
    if quantity is not None and quantity <= 0:
        raise HTTPException(status_code=400, detail="Quantity must be greater than zero")
    if amount is not None and amount < 0:
        raise HTTPException(status_code=400, detail="Amount cannot be negative")
    if amount is not None and amount > Decimal("10000000"):
        raise HTTPException(status_code=400, detail="Amount looks too large — please check it")


def _editable(db: Session, user, loading_id: uuid.UUID) -> MaterialLoading:
    m = _load(db, loading_id)
    if not m or m.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Loading not found")
    if user.role == UserRole.MATERIAL_PROVIDER:
        if m.supplier_id is None or m.supplier_id != get_supplier_id_for_user(db, user):
            raise HTTPException(status_code=404, detail="Loading not found")
    elif user.role != UserRole.SUPER_ADMIN:
        raise HTTPException(status_code=403, detail="Not authorized")
    return m


@router.post("/material-loadings/{loading_id}/confirm", response_model=LoadingRead)
def confirm_loading(loading_id: uuid.UUID, current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    """The material source's check: the dumper loaded this, as per the receipt."""
    m = _editable(db, current_user, loading_id)
    if m.confirmed_at is None:
        m.confirmed_by, m.confirmed_at = current_user.id, datetime.now(timezone.utc)
        log_action(db, current_user.id, "CONFIRM", "material_loading", str(m.id), None, "CONFIRMED")
        log_action(db, current_user.id, "MATERIAL_CONFIRMED", "trip", str(m.trip_id), None,
                   float(m.amount) if m.amount is not None else None)
        db.commit()
    return _read(_load(db, m.id))


@router.patch("/material-loadings/{loading_id}", response_model=LoadingRead)
def update_loading(
    loading_id: uuid.UUID, payload: LoadingUpdate, current_user: CurrentUser, db: Annotated[Session, Depends(get_db)],
):
    """Correct a loading. The source can fix its own until confirmed; Jeevay Rana Brothers always."""
    m = _editable(db, current_user, loading_id)
    if current_user.role == UserRole.MATERIAL_PROVIDER and m.payment_status != PaymentStatus.PENDING:
        raise HTTPException(status_code=400, detail="This loading is already (partly) paid — ask Jeevay Rana Brothers to correct it")
    data = payload.model_dump(exclude_unset=True)
    if current_user.role != UserRole.SUPER_ADMIN:
        data.pop("deduct_from_fare", None)
    _validate_amounts(data.get("quantity", m.quantity), data.get("amount", m.amount))
    old = {"amount": float(m.amount) if m.amount is not None else None, "quantity": float(m.quantity) if m.quantity is not None else None}
    for k, v in data.items():
        setattr(m, k, v)
    trip = db.query(Trip).filter(Trip.id == m.trip_id).first()
    if trip:
        recalculate_trip(trip)
    log_action(db, current_user.id, "UPDATE", "material_loading", str(m.id), old,
               {"amount": float(m.amount) if m.amount is not None else None,
                "quantity": float(m.quantity) if m.quantity is not None else None})
    db.commit()
    return _read(_load(db, m.id))


def _load(db: Session, loading_id: uuid.UUID) -> MaterialLoading:
    return db.query(MaterialLoading).options(
        joinedload(MaterialLoading.trip).joinedload(Trip.dumper),
        joinedload(MaterialLoading.supplier), joinedload(MaterialLoading.material),
    ).filter(MaterialLoading.id == loading_id).first()


@router.get("/material-loadings", response_model=PaginatedResponse[LoadingRead])
def list_loadings(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    trip_id: Optional[uuid.UUID] = None,
    supplier_id: Optional[uuid.UUID] = None,
):
    q = active_only(db.query(MaterialLoading), MaterialLoading).options(
        joinedload(MaterialLoading.trip).joinedload(Trip.dumper),
        joinedload(MaterialLoading.supplier), joinedload(MaterialLoading.material),
    )
    if current_user.role == UserRole.MATERIAL_PROVIDER:
        q = q.filter(MaterialLoading.supplier_id == (get_supplier_id_for_user(db, current_user) or uuid.UUID(int=0)))
    elif current_user.role in {UserRole.ADDA_MANAGER, UserRole.DUMPER_OWNER, UserRole.DRIVER}:
        q = q.filter(MaterialLoading.trip_id.in_(apply_trip_scope(db.query(Trip.id), db, requesting_user=current_user)))
    elif current_user.role != UserRole.SUPER_ADMIN:
        raise HTTPException(status_code=404, detail="Not found")
    if trip_id:
        q = q.filter(MaterialLoading.trip_id == trip_id)
    if supplier_id and current_user.role == UserRole.SUPER_ADMIN:
        q = q.filter(MaterialLoading.supplier_id == supplier_id)
    items, total = paginate_query(q.order_by(MaterialLoading.created_at.desc()), page, page_size)
    out = [_read(m) for m in items]
    if current_user.role == UserRole.DRIVER:
        for r in out:  # money is not shown to drivers
            r.amount = None
            r.paid_amount = Decimal("0")
    return PaginatedResponse(items=out, total=total, page=page, page_size=page_size)
