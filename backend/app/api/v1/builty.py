"""Builty sub-resource endpoints."""
from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser
from app.database import get_db
from app.models.builty import Builty
from app.models.trip import TripStatus
from app.repositories.trip_repo import get_trip_by_id
from app.models.user import UserRole
from app.services.trip_service import transition_trip
from app.utils.audit import log_action

router = APIRouter(tags=["Builty"])


class BuiltyCreate(BaseModel):
    builty_number: str
    date: Optional[date] = None
    vehicle_number: Optional[str] = None
    notes: Optional[str] = None


class BuiltyRead(BaseModel):
    id: uuid.UUID
    trip_id: uuid.UUID
    builty_number: str
    date: Optional[date] = None
    vehicle_number: Optional[str] = None
    notes: Optional[str] = None

    model_config = {"from_attributes": True}


@router.get("/trips/{trip_id}/builty", response_model=BuiltyRead)
def get_builty(trip_id: uuid.UUID, current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    trip = get_trip_by_id(db, trip_id, requesting_user=current_user)
    if not trip or not trip.builty:
        raise HTTPException(status_code=404, detail="Builty not found")
    return trip.builty


@router.post("/trips/{trip_id}/builty", response_model=BuiltyRead, status_code=201)
def issue_builty(
    trip_id: uuid.UUID,
    payload: BuiltyCreate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    if current_user.role not in {UserRole.SUPER_ADMIN, UserRole.ADDA_MANAGER}:
        raise HTTPException(status_code=403, detail="Not authorized")

    trip = get_trip_by_id(db, trip_id, requesting_user=current_user)
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")
    if trip.builty:
        raise HTTPException(status_code=400, detail="Builty already issued")

    existing = db.query(Builty).join(Builty.trip).filter(
        Builty.builty_number == payload.builty_number,
        Builty.trip.has(adda_id=trip.adda_id),
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Builty number already used at this adda")

    b = Builty(
        trip_id=trip.id,
        builty_number=payload.builty_number,
        date=payload.date or trip.trip_date,
        vehicle_number=payload.vehicle_number or (trip.dumper.vehicle_number if trip.dumper else None),
        notes=payload.notes,
    )
    trip.builty_number = payload.builty_number
    db.add(b)

    if trip.trip_status == TripStatus.ASSIGNED:
        transition_trip(db, trip, TripStatus.BUILTY_ISSUED, user_id=current_user.id)

    db.flush()
    log_action(db, current_user.id, "CREATE", "builty", str(b.id), None, payload.builty_number)
    db.commit()
    db.refresh(b)
    return b


@router.patch("/builtys/{builty_id}", response_model=BuiltyRead)
def update_builty(
    builty_id: uuid.UUID,
    payload: BuiltyCreate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    if current_user.role not in {UserRole.SUPER_ADMIN, UserRole.ADDA_MANAGER}:
        raise HTTPException(status_code=403, detail="Not authorized")

    b = db.query(Builty).filter(Builty.id == builty_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="Builty not found")
    trip = get_trip_by_id(db, b.trip_id, requesting_user=current_user)
    if not trip:
        raise HTTPException(status_code=404, detail="Builty not found")

    old_number = b.builty_number
    for field in ("builty_number", "date", "vehicle_number", "notes"):
        value = getattr(payload, field, None)
        if value is not None:
            setattr(b, field, value)
    if payload.builty_number and payload.builty_number != old_number:
        trip.builty_number = payload.builty_number

    log_action(db, current_user.id, "UPDATE", "builty", str(b.id), old_number, b.builty_number)
    db.commit()
    db.refresh(b)
    return b


@router.get("/builtys/search")
def search_builty(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    number: str = Query(..., min_length=1),
):
    from app.core.scoping import apply_trip_scope

    q = apply_trip_scope(
        db.query(Builty).join(Builty.trip).filter(Builty.builty_number.ilike(f"%{number}%")),
        db,
        requesting_user=current_user,
    )
    results = q.limit(20).all()
    return [{"id": str(b.id), "builty_number": b.builty_number, "trip_id": str(b.trip_id)} for b in results]
