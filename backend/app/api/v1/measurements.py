"""Measurement endpoints with verify workflow."""
from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Annotated, List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser
from app.database import get_db
from app.models.measurement import Measurement, VerificationStatus
from app.models.trip import TripStatus
from app.models.user import UserRole
from app.repositories.trip_repo import get_trip_by_id
from app.schemas.measurement import MeasurementCreate, MeasurementRead, MeasurementUpdate
from app.services.calculation_service import net_tons, net_weight_kg
from app.services.trip_service import recalculate_trip, transition_trip
from app.utils.audit import log_action

router = APIRouter(tags=["Measurements"])


@router.get("/trips/{trip_id}/measurement", response_model=List[MeasurementRead])
def get_trip_measurements(
    trip_id: uuid.UUID,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    trip = get_trip_by_id(db, trip_id, requesting_user=current_user)
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")
    return trip.measurements


@router.post("/trips/{trip_id}/measurement", response_model=MeasurementRead, status_code=status.HTTP_201_CREATED)
def create_trip_measurement(
    trip_id: uuid.UUID,
    payload: MeasurementCreate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    if current_user.role not in {UserRole.SUPER_ADMIN, UserRole.ADDA_MANAGER}:
        raise HTTPException(status_code=403, detail="Not authorized")

    trip = get_trip_by_id(db, trip_id, requesting_user=current_user)
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")

    nw = net_weight_kg(payload.gross_weight_kg, payload.tare_weight_kg)
    nt = net_tons(nw)

    m = Measurement(
        trip_id=trip.id,
        builty_number=payload.builty_number,
        vehicle_number=payload.vehicle_number,
        gross_weight_kg=payload.gross_weight_kg,
        tare_weight_kg=payload.tare_weight_kg,
        net_weight_kg=nw,
        net_tons=nt,
        measurement_date=payload.measurement_date,
        weighbridge_name=payload.weighbridge_name,
        receipt_number=payload.receipt_number,
        verification_status=payload.verification_status,
        notes=payload.notes,
    )
    db.add(m)
    trip.gross_weight_kg = payload.gross_weight_kg
    trip.tare_weight_kg = payload.tare_weight_kg
    trip.net_weight_kg = nw
    trip.net_tons = nt
    recalculate_trip(trip)
    db.flush()
    log_action(db, current_user.id, "CREATE", "measurement", str(m.id), None, nt)
    db.commit()
    db.refresh(m)
    return m


@router.patch("/measurements/{measurement_id}", response_model=MeasurementRead)
def update_measurement(
    measurement_id: uuid.UUID,
    payload: MeasurementUpdate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    if current_user.role not in {UserRole.SUPER_ADMIN, UserRole.ADDA_MANAGER}:
        raise HTTPException(status_code=403, detail="Not authorized")

    m = db.query(Measurement).filter(Measurement.id == measurement_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Measurement not found")
    trip = get_trip_by_id(db, m.trip_id, requesting_user=current_user)
    if not trip:
        raise HTTPException(status_code=404, detail="Measurement not found")
    if m.verification_status == VerificationStatus.VERIFIED:
        raise HTTPException(status_code=400, detail="Cannot edit a verified measurement")

    data = payload.model_dump(exclude_unset=True)
    data.pop("verification_status", None)  # verification goes through /verify only
    for field, value in data.items():
        setattr(m, field, value)
    if "gross_weight_kg" in data or "tare_weight_kg" in data:
        try:
            nw = net_weight_kg(Decimal(str(m.gross_weight_kg)), Decimal(str(m.tare_weight_kg)))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        nt = net_tons(nw)
        m.net_weight_kg = nw
        m.net_tons = nt
        trip.gross_weight_kg = m.gross_weight_kg
        trip.tare_weight_kg = m.tare_weight_kg
        trip.net_weight_kg = nw
        trip.net_tons = nt
        recalculate_trip(trip)
    log_action(db, current_user.id, "UPDATE", "measurement", str(m.id))
    db.commit()
    db.refresh(m)
    return m


@router.post("/measurements/{measurement_id}/verify", response_model=MeasurementRead)
def verify_measurement(
    measurement_id: uuid.UUID,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    if current_user.role not in {UserRole.SUPER_ADMIN, UserRole.ADDA_MANAGER}:
        raise HTTPException(status_code=403, detail="Not authorized")

    m = db.query(Measurement).filter(Measurement.id == measurement_id).first()
    if not m:
        raise HTTPException(status_code=404, detail="Measurement not found")
    trip = get_trip_by_id(db, m.trip_id, requesting_user=current_user)
    if not trip:
        raise HTTPException(status_code=404, detail="Measurement not found")

    m.verification_status = VerificationStatus.VERIFIED
    m.verified_by = current_user.id
    if trip.trip_status == TripStatus.REACHED:
        transition_trip(db, trip, TripStatus.MEASUREMENT_VERIFIED, user_id=current_user.id)
    elif trip.trip_status == TripStatus.ON_ROUTE:
        # Business rule: measurement verification is allowed to skip the intermediate
        # REACHED state in one step — this is not a privilege escalation (the caller
        # already passed the ADDA_MANAGER/SUPER_ADMIN role check above), just a
        # deliberate exception to the normal one-step transition guard.
        transition_trip(db, trip, TripStatus.MEASUREMENT_VERIFIED, user_id=current_user.id, admin_override=True)
    log_action(db, current_user.id, "VERIFY", "measurement", str(m.id))
    db.commit()
    return m
