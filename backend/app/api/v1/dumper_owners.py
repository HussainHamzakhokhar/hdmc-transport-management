"""DumperOwner endpoints — repository-backed with pagination and soft delete."""
from __future__ import annotations

import uuid
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, RequireAdmin
from app.core.pagination import PaginatedResponse
from app.database import get_db
from app.repositories import (
    list_dumper_owners,
    get_dumper_owner_by_id,
    create_dumper_owner,
    update_dumper_owner,
    soft_delete_dumper_owner,
)
from app.schemas.dumper_owner import DumperOwnerCreate, DumperOwnerUpdate, DumperOwnerRead
from app.utils.audit import log_action

def _ensure_cnic_free(db: Session, cnic, exclude_id=None) -> None:
    if not cnic:
        return
    from app.models.dumper_owner import DumperOwner
    q = db.query(DumperOwner.id).filter(DumperOwner.cnic == cnic, DumperOwner.deleted_at.is_(None))
    if exclude_id is not None:
        q = q.filter(DumperOwner.id != exclude_id)
    if q.first():
        raise HTTPException(status_code=400, detail="A dumper owner with this CNIC is already registered")


router = APIRouter(prefix="/dumper-owners", tags=["Dumper Owners"])


@router.get("/", response_model=PaginatedResponse[DumperOwnerRead])
def list_dumper_owners_endpoint(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = Query(None),
):
    items, total = list_dumper_owners(
        db, requesting_user=current_user, page=page, page_size=page_size, search=search
    )
    return PaginatedResponse(
        items=[DumperOwnerRead.model_validate(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("/", response_model=DumperOwnerRead, status_code=status.HTTP_201_CREATED)
def create_dumper_owner_endpoint(
    payload: DumperOwnerCreate,
    _admin: RequireAdmin,
    db: Annotated[Session, Depends(get_db)],
):
    _ensure_cnic_free(db, payload.cnic)
    owner = create_dumper_owner(db, payload.model_dump())
    db.commit()
    db.refresh(owner)
    return owner


@router.get("/{owner_id}", response_model=DumperOwnerRead)
def get_dumper_owner_endpoint(
    owner_id: uuid.UUID,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    owner = get_dumper_owner_by_id(db, owner_id, requesting_user=current_user)
    if not owner:
        raise HTTPException(status_code=404, detail="Dumper owner not found")
    return owner


@router.patch("/{owner_id}", response_model=DumperOwnerRead)
def update_dumper_owner_endpoint(
    owner_id: uuid.UUID,
    payload: DumperOwnerUpdate,
    _admin: RequireAdmin,
    db: Annotated[Session, Depends(get_db)],
):
    owner = get_dumper_owner_by_id(db, owner_id, requesting_user=_admin)
    if not owner:
        raise HTTPException(status_code=404, detail="Dumper owner not found")
    data = payload.model_dump(exclude_unset=True)
    _ensure_cnic_free(db, data.get("cnic"), exclude_id=owner.id)
    owner = update_dumper_owner(db, owner, data)
    db.commit()
    db.refresh(owner)
    return owner


@router.delete("/{owner_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_dumper_owner_endpoint(
    owner_id: uuid.UUID,
    _admin: RequireAdmin,
    db: Annotated[Session, Depends(get_db)],
):
    owner = get_dumper_owner_by_id(db, owner_id, requesting_user=_admin)
    if not owner:
        raise HTTPException(status_code=404, detail="Dumper owner not found")
    soft_delete_dumper_owner(db, owner)
    log_action(db, _admin.id, "DEACTIVATE", "dumper_owner", str(owner.id))
    db.commit()
