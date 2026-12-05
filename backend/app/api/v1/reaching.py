"""Reaching / delivery confirmation endpoints."""
from __future__ import annotations

import uuid
from datetime import date, datetime, time, timezone
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser
from app.database import get_db
from app.models.reaching import Reaching
from app.models.trip import ReachingStatus, TripStatus
from app.models.user import UserRole
from app.repositories.trip_repo import get_trip_by_id
from app.schemas.common import Money
from app.models.dumper import DumperStatus
from app.services.notification_service import admin_user_ids, adda_user_ids, notify, owner_user_ids
from app.services.trip_service import STATUS_ORDER, transition_trip
from app.utils.validation import OptName, OptPhone
from app.utils.audit import log_action

router = APIRouter(tags=["Reaching"])

REACHING_ROLES = {UserRole.SUPER_ADMIN, UserRole.ADDA_MANAGER, UserRole.DUMPER_OWNER, UserRole.DRIVER}


class DeliveryCheck(BaseModel):
    """The contractor's two checks at site."""
    material_ok: bool
    weight_ok: bool
    remarks: Optional[str] = Field(None, max_length=1000)


def _live_reaching(trip) -> Optional[Reaching]:
    return next((r for r in trip.reachings if r.deleted_at is None), None)


def _mark_reached(db: Session, trip, user_id) -> None:
    """Arrival at site moves the trip to REACHED and frees the dumper."""
    if STATUS_ORDER.index(trip.trip_status) < STATUS_ORDER.index(TripStatus.REACHED):
        transition_trip(db, trip, TripStatus.REACHED, user_id=user_id, admin_override=True)
        if trip.dumper:
            trip.dumper.status = DumperStatus.AVAILABLE


class ReachingCreate(BaseModel):
    destination: Optional[str] = None
    arrival_date: Optional[date] = None
    arrival_time: Optional[time] = None
    received_by: OptName = None
    receiver_name: OptName = None
    receiver_phone: OptPhone = None
    received_quantity_tons: Optional[Money] = None
    notes: Optional[str] = Field(None, max_length=2000)


class ReachingStatusUpdate(BaseModel):
    status: ReachingStatus
    notes: Optional[str] = None


class ReachingRead(BaseModel):
    id: uuid.UUID
    trip_id: uuid.UUID
    destination: Optional[str] = None
    receiver_name: Optional[str] = None
    receiver_phone: Optional[str] = None
    status: ReachingStatus
    notes: Optional[str] = None
    reached_at: Optional[datetime] = Field(None, validation_alias="created_at")
    material_ok: Optional[bool] = None
    weight_ok: Optional[bool] = None
    contractor_remarks: Optional[str] = None
    contractor_confirmed_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


@router.get("/trips/{trip_id}/reaching", response_model=Optional[ReachingRead])
def get_reaching(trip_id: uuid.UUID, current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    trip = get_trip_by_id(db, trip_id, requesting_user=current_user)
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")
    return trip.reachings[0] if trip.reachings else None


@router.post("/trips/{trip_id}/reaching", response_model=ReachingRead, status_code=201)
def create_reaching(
    trip_id: uuid.UUID,
    payload: ReachingCreate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    if current_user.role not in REACHING_ROLES:
        raise HTTPException(status_code=403, detail="Not authorized")
    trip = get_trip_by_id(db, trip_id, requesting_user=current_user)
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")
    if trip.trip_status == TripStatus.CANCELLED:
        raise HTTPException(status_code=400, detail="This trip is cancelled")
    if _live_reaching(trip):
        raise HTTPException(status_code=400, detail="Reaching is already recorded for this trip")
    if STATUS_ORDER.index(trip.trip_status) < STATUS_ORDER.index(TripStatus.LOADED) and current_user.role != UserRole.SUPER_ADMIN:
        raise HTTPException(status_code=400, detail="The dumper must be loaded before it can reach the site")

    r = Reaching(
        trip_id=trip.id,
        destination=payload.destination or trip.destination,
        arrival_date=payload.arrival_date,
        arrival_time=payload.arrival_time,
        receiver_name=payload.receiver_name or payload.received_by,
        receiver_phone=payload.receiver_phone,
        received_quantity_tons=payload.received_quantity_tons,
        status=ReachingStatus.REACHED,
        notes=payload.notes,
    )
    trip.reaching_status = ReachingStatus.REACHED
    trip.reachings.append(r)
    _mark_reached(db, trip, current_user.id)
    db.flush()
    log_action(db, current_user.id, "CREATE", "reaching", str(r.id))
    from app.services.notification_service import contractor_user_ids
    notify(db, contractor_user_ids(db, trip.contractor_id) + admin_user_ids(db),
           f"Dumper reached site: {trip.trip_number}",
           "Please check the material and weight and confirm the delivery.",
           link=f"/trips/{trip.id}", category="delivery")
    db.commit()
    db.refresh(r)
    return r


@router.patch("/reachings/{reaching_id}", response_model=ReachingRead)
def update_reaching(
    reaching_id: uuid.UUID,
    payload: ReachingStatusUpdate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    if current_user.role not in REACHING_ROLES:
        raise HTTPException(status_code=403, detail="Not authorized")
    r = db.query(Reaching).filter(Reaching.id == reaching_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Reaching not found")
    trip = get_trip_by_id(db, r.trip_id, requesting_user=current_user)
    if not trip:
        raise HTTPException(status_code=404, detail="Reaching not found")

    old_status = r.status.value
    r.status = payload.status
    if payload.notes is not None:
        r.notes = payload.notes
    trip.reaching_status = payload.status

    if payload.status in {ReachingStatus.VERIFIED, ReachingStatus.REACHED} and trip.trip_status == TripStatus.ON_ROUTE:
        transition_trip(db, trip, TripStatus.REACHED, user_id=current_user.id)

    log_action(db, current_user.id, "UPDATE", "reaching", str(r.id), old_status, payload.status.value)
    db.commit()
    return r


@router.post("/trips/{trip_id}/delivery-check", response_model=ReachingRead)
def delivery_check(
    trip_id: uuid.UUID,
    payload: DeliveryCheck,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    """Contractor (or Jeevay Rana Brothers on their behalf) confirms at site that the material
    is satisfactory and the weight complete. Both ticked = delivery verified:
    the trip moves to Payment Pending and the dumper's pay order is ready."""
    if current_user.role not in {UserRole.CONTRACTOR, UserRole.SUPER_ADMIN}:
        raise HTTPException(status_code=403, detail="Only the contractor (or Jeevay Rana Brothers) can confirm the delivery")
    trip = get_trip_by_id(db, trip_id, requesting_user=current_user)
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")
    if trip.trip_status == TripStatus.CANCELLED:
        raise HTTPException(status_code=400, detail="This trip is cancelled")
    r = _live_reaching(trip)
    if r is None:
        if STATUS_ORDER.index(trip.trip_status) < STATUS_ORDER.index(TripStatus.ON_ROUTE):
            raise HTTPException(status_code=400, detail="The dumper has not left for the site yet")
        r = Reaching(trip_id=trip.id, destination=trip.destination, status=ReachingStatus.REACHED,
                     arrival_date=date.today())
        trip.reachings.append(r)
        _mark_reached(db, trip, current_user.id)
    if r.status == ReachingStatus.VERIFIED and current_user.role != UserRole.SUPER_ADMIN:
        raise HTTPException(status_code=400, detail="Delivery is already confirmed — contact Jeevay Rana Brothers to change it")

    r.material_ok, r.weight_ok = payload.material_ok, payload.weight_ok
    r.contractor_remarks = payload.remarks
    r.contractor_confirmed_by, r.contractor_confirmed_at = current_user.id, datetime.now(timezone.utc)
    ok = payload.material_ok and payload.weight_ok
    r.status = ReachingStatus.VERIFIED if ok else ReachingStatus.REACHED
    trip.reaching_status = r.status
    if ok and STATUS_ORDER.index(trip.trip_status) < STATUS_ORDER.index(TripStatus.PAYMENT_PENDING):
        transition_trip(db, trip, TripStatus.PAYMENT_PENDING, user_id=current_user.id, admin_override=True)
    db.flush()
    log_action(db, current_user.id, "DELIVERY_CHECK", "trip", str(trip.id), None,
               {"material_ok": payload.material_ok, "weight_ok": payload.weight_ok},
               description=payload.remarks)
    if ok:
        notify(db, admin_user_ids(db), f"Delivery confirmed — pay order ready: {trip.trip_number}",
               "Contractor confirmed material and weight.", link="/bills", category="delivery")
        notify(db, adda_user_ids(db, trip.adda_id) + owner_user_ids(db, trip.dumper_owner_id),
               f"Delivery confirmed: {trip.trip_number}", "Your payment is now due from Jeevay Rana Brothers.",
               link=f"/trips/{trip.id}", category="delivery")
        # Already paid in full? Then the trip completes now.
        from app.services.billing_service import complete_if_settled
        complete_if_settled(db, trip, current_user.id)
    else:
        problems = [n for n, v in (("material", payload.material_ok), ("weight", payload.weight_ok)) if not v]
        notify(db, admin_user_ids(db), f"Delivery problem on {trip.trip_number}",
               f"Contractor did not confirm: {', '.join(problems)}. {payload.remarks or ''}".strip(),
               link=f"/trips/{trip.id}", category="delivery")
    db.commit()
    db.refresh(r)
    return r
