"""Dumper endpoints — repository-backed with trip history and status."""
from __future__ import annotations

import uuid
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, RequireAdmin, require_role
from app.core.pagination import PaginatedResponse
from app.core.scoping import get_adda_id_for_user, get_dumper_owner_id_for_user
from app.database import get_db
from app.models.dumper import Dumper, DumperStatus
from app.models.user import UserRole
from app.repositories import (
    list_dumpers,
    get_dumper_by_id,
    create_dumper,
    update_dumper,
    soft_delete_dumper,
)
from app.repositories.base_repo import active_only
from app.schemas.dumper import DumperCreate, DumperUpdate, DumperRead
from app.schemas.trip import TripRead
from app.utils.audit import log_action

router = APIRouter(prefix="/dumpers", tags=["Dumpers"])


class DumperStatusUpdate(BaseModel):
    status: DumperStatus
    current_location: Optional[str] = None


def _enrich(dumper) -> dict:
    d = DumperRead.model_validate(dumper).model_dump()
    if dumper.owner:
        d["owner_name"] = dumper.owner.name
    return d


@router.get("/", response_model=PaginatedResponse[DumperRead])
def list_dumpers_endpoint(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = Query(None),
    owner_id: Optional[uuid.UUID] = Query(None),
    adda_id: Optional[uuid.UUID] = Query(None),
):
    items, total = list_dumpers(
        db,
        requesting_user=current_user,
        page=page,
        page_size=page_size,
        search=search,
        owner_id=owner_id,
        adda_id=adda_id,
    )
    return PaginatedResponse(
        items=[DumperRead.model_validate(_enrich(d)) for d in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("/", response_model=DumperRead, status_code=status.HTTP_201_CREATED)
def create_dumper_endpoint(
    payload: DumperCreate,
    current_user: Annotated[object, Depends(require_role(UserRole.SUPER_ADMIN, UserRole.ADDA_MANAGER, UserRole.DUMPER_OWNER))],
    db: Annotated[Session, Depends(get_db)],
):
    vehicle = payload.vehicle_number.strip().upper()
    dup = active_only(db.query(Dumper), Dumper).filter(Dumper.vehicle_number == vehicle).first()
    if dup:
        raise HTTPException(status_code=400, detail="Vehicle number already exists")
    data = payload.model_dump()
    data["vehicle_number"] = vehicle
    if current_user.role == UserRole.ADDA_MANAGER:
        # An Adda Manager can only ever create a dumper under their own adda —
        # never take adda_id from the payload for this role.
        data["adda_id"] = get_adda_id_for_user(db, current_user)
        if data["adda_id"] is None:
            raise HTTPException(status_code=403, detail="Your account is not linked to an adda")
    elif current_user.role == UserRole.DUMPER_OWNER:
        # A Dumper Owner can only add dumpers they own.
        data["owner_id"] = get_dumper_owner_id_for_user(db, current_user)
        if data["owner_id"] is None:
            raise HTTPException(status_code=403, detail="Your account is not linked to a dumper owner profile")
    _check_owner_and_driver(db, data)
    dumper = create_dumper(db, data)
    log_action(db, current_user.id, "CREATE", "dumper", str(dumper.id), None, dumper.vehicle_number)
    db.commit()
    db.refresh(dumper)
    return dumper


def _check_owner_and_driver(db: Session, data: dict) -> None:
    from app.models.dumper_owner import DumperOwner
    from app.models.driver import Driver

    owner_id = data.get("owner_id")
    if owner_id and not active_only(db.query(DumperOwner), DumperOwner).filter(DumperOwner.id == owner_id).first():
        raise HTTPException(status_code=400, detail="Dumper owner not found")
    if data.get("driver_id"):
        driver = active_only(db.query(Driver), Driver).filter(Driver.id == data["driver_id"]).first()
        if not driver or driver.owner_id != owner_id:
            raise HTTPException(status_code=400, detail="The driver must work for this dumper's owner")


@router.get("/{dumper_id}", response_model=DumperRead)
def get_dumper_endpoint(
    dumper_id: uuid.UUID,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    dumper = get_dumper_by_id(db, dumper_id, requesting_user=current_user)
    if not dumper:
        raise HTTPException(status_code=404, detail="Dumper not found")
    return DumperRead.model_validate(_enrich(dumper))


@router.patch("/{dumper_id}", response_model=DumperRead)
def update_dumper_endpoint(
    dumper_id: uuid.UUID,
    payload: DumperUpdate,
    current_user: Annotated[object, Depends(require_role(UserRole.SUPER_ADMIN, UserRole.ADDA_MANAGER, UserRole.DUMPER_OWNER))],
    db: Annotated[Session, Depends(get_db)],
):
    dumper = get_dumper_by_id(db, dumper_id, requesting_user=current_user)
    if not dumper:
        raise HTTPException(status_code=404, detail="Dumper not found")
    data = payload.model_dump(exclude_unset=True)
    if current_user.role == UserRole.ADDA_MANAGER:
        data.pop("adda_id", None)
        data.pop("owner_id", None)
    elif current_user.role == UserRole.DUMPER_OWNER:
        data.pop("owner_id", None)
    if "vehicle_number" in data and data["vehicle_number"]:
        data["vehicle_number"] = data["vehicle_number"].strip().upper()
        dup = active_only(db.query(Dumper), Dumper).filter(
            Dumper.vehicle_number == data["vehicle_number"], Dumper.id != dumper.id).first()
        if dup:
            raise HTTPException(status_code=400, detail="Vehicle number already exists")
    _check_owner_and_driver(db, {"owner_id": data.get("owner_id", dumper.owner_id), "driver_id": data.get("driver_id")})
    dumper = update_dumper(db, dumper, data)
    log_action(db, current_user.id, "UPDATE", "dumper", str(dumper.id))
    db.commit()
    db.refresh(dumper)
    return DumperRead.model_validate(_enrich(dumper))


@router.delete("/{dumper_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_dumper_endpoint(
    dumper_id: uuid.UUID,
    _admin: RequireAdmin,
    db: Annotated[Session, Depends(get_db)],
):
    dumper = get_dumper_by_id(db, dumper_id, requesting_user=_admin)
    if not dumper:
        raise HTTPException(status_code=404, detail="Dumper not found")
    soft_delete_dumper(db, dumper)
    log_action(db, _admin.id, "DEACTIVATE", "dumper", str(dumper.id))
    db.commit()


@router.get("/{dumper_id}/trips", response_model=PaginatedResponse[TripRead])
def dumper_trip_history(
    dumper_id: uuid.UUID,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    from app.repositories.base_repo import active_only
    from app.models.trip import Trip
    from app.core.scoping import apply_trip_scope

    dumper = get_dumper_by_id(db, dumper_id, requesting_user=current_user)
    if not dumper:
        raise HTTPException(status_code=404, detail="Dumper not found")
    q = active_only(apply_trip_scope(db.query(Trip), db, requesting_user=current_user), Trip)
    q = q.filter(Trip.dumper_id == dumper_id).order_by(Trip.trip_date.desc())
    from app.core.pagination import paginate_query
    items, total = paginate_query(q, page, page_size)
    from app.core.redaction import redact_trip
    return PaginatedResponse(
        items=[TripRead.model_validate(redact_trip(TripRead.model_validate(t).model_dump(), current_user.role)) for t in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.patch("/{dumper_id}/status", response_model=DumperRead)
def update_dumper_status(
    dumper_id: uuid.UUID,
    payload: DumperStatusUpdate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    if current_user.role not in {UserRole.SUPER_ADMIN, UserRole.ADDA_MANAGER}:
        raise HTTPException(status_code=404, detail="Not found")
    dumper = get_dumper_by_id(db, dumper_id, requesting_user=current_user)
    if not dumper:
        raise HTTPException(status_code=404, detail="Dumper not found")
    dumper.status = payload.status
    if payload.current_location is not None:
        dumper.current_location = payload.current_location
    db.commit()
    db.refresh(dumper)
    return DumperRead.model_validate(_enrich(dumper))
