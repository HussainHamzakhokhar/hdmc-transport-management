"""Driver endpoints — repository-backed with pagination and soft delete."""
from __future__ import annotations

import uuid
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, RequireAdmin, require_role
from app.core.pagination import PaginatedResponse
from app.database import get_db
from app.models.user import UserRole
from app.core.scoping import get_dumper_owner_id_for_user
from app.repositories import (
    list_drivers,
    get_driver_by_id,
    create_driver,
    update_driver,
    soft_delete_driver,
)
from app.schemas.driver import DriverCreate, DriverUpdate, DriverRead
from app.utils.audit import log_action

def _ensure_cnic_free(db: Session, cnic: Optional[str], exclude_id=None) -> None:
    if not cnic:
        return
    from app.models.driver import Driver
    q = db.query(Driver.id).filter(Driver.cnic == cnic, Driver.deleted_at.is_(None))
    if exclude_id is not None:
        q = q.filter(Driver.id != exclude_id)
    if q.first():
        raise HTTPException(status_code=400, detail="A driver with this CNIC is already registered")


router = APIRouter(prefix="/drivers", tags=["Drivers"])


@router.get("/", response_model=PaginatedResponse[DriverRead])
def list_drivers_endpoint(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    owner_id: Optional[uuid.UUID] = Query(None),
    search: Optional[str] = Query(None),
):
    items, total = list_drivers(
        db,
        requesting_user=current_user,
        page=page,
        page_size=page_size,
        owner_id=owner_id,
        search=search,
    )
    return PaginatedResponse(
        items=[DriverRead.model_validate(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("/", response_model=DriverRead, status_code=status.HTTP_201_CREATED)
def create_driver_endpoint(
    payload: DriverCreate,
    current_user: Annotated[object, Depends(require_role(UserRole.SUPER_ADMIN, UserRole.ADDA_MANAGER, UserRole.DUMPER_OWNER))],
    db: Annotated[Session, Depends(get_db)],
):
    data = payload.model_dump()
    if current_user.role == UserRole.DUMPER_OWNER:
        data["owner_id"] = get_dumper_owner_id_for_user(db, current_user)
        if data["owner_id"] is None:
            raise HTTPException(status_code=403, detail="Your account is not linked to a dumper owner profile")
    from app.models.dumper_owner import DumperOwner
    if not db.query(DumperOwner).filter(DumperOwner.id == data["owner_id"], DumperOwner.deleted_at.is_(None)).first():
        raise HTTPException(status_code=400, detail="Dumper owner not found")
    _ensure_cnic_free(db, data.get("cnic"))
    driver = create_driver(db, data)
    log_action(db, current_user.id, "CREATE", "driver", str(driver.id), None, driver.name)
    db.commit()
    db.refresh(driver)
    return driver


@router.get("/{driver_id}", response_model=DriverRead)
def get_driver_endpoint(
    driver_id: uuid.UUID,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    driver = get_driver_by_id(db, driver_id, requesting_user=current_user)
    if not driver:
        raise HTTPException(status_code=404, detail="Driver not found")
    return driver


@router.patch("/{driver_id}", response_model=DriverRead)
def update_driver_endpoint(
    driver_id: uuid.UUID,
    payload: DriverUpdate,
    _admin: Annotated[object, Depends(require_role(UserRole.SUPER_ADMIN, UserRole.ADDA_MANAGER, UserRole.DUMPER_OWNER))],
    db: Annotated[Session, Depends(get_db)],
):
    driver = get_driver_by_id(db, driver_id, requesting_user=_admin)
    if not driver:
        raise HTTPException(status_code=404, detail="Driver not found")
    data = payload.model_dump(exclude_unset=True)
    _ensure_cnic_free(db, data.get("cnic"), exclude_id=driver.id)
    driver = update_driver(db, driver, data)
    db.commit()
    db.refresh(driver)
    return driver


@router.delete("/{driver_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_driver_endpoint(
    driver_id: uuid.UUID,
    _admin: RequireAdmin,
    db: Annotated[Session, Depends(get_db)],
):
    driver = get_driver_by_id(db, driver_id, requesting_user=_admin)
    if not driver:
        raise HTTPException(status_code=404, detail="Driver not found")
    soft_delete_driver(db, driver)
    log_action(db, _admin.id, "DEACTIVATE", "driver", str(driver.id))
    db.commit()
