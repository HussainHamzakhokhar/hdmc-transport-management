"""Adda Manager endpoints at /adda-managers."""
from __future__ import annotations

import uuid
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, RequireAdmin
from app.core.pagination import PaginatedResponse
from app.database import get_db
from app.repositories import (
    list_adda_managers,
    get_adda_manager_by_id,
    create_adda_manager,
    update_adda_manager,
    soft_delete_adda_manager,
    get_adda_by_id,
)
from app.schemas.adda import AddaManagerCreate, AddaManagerUpdate, AddaManagerRead
from app.utils.audit import log_action

router = APIRouter(prefix="/adda-managers", tags=["Adda Managers"])


@router.get("/", response_model=PaginatedResponse[AddaManagerRead])
def list_adda_managers_endpoint(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    adda_id: Optional[uuid.UUID] = Query(None),
    search: Optional[str] = Query(None),
):
    items, total = list_adda_managers(
        db,
        requesting_user=current_user,
        page=page,
        page_size=page_size,
        adda_id=adda_id,
        search=search,
    )
    return PaginatedResponse(
        items=[AddaManagerRead.model_validate(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("/", response_model=AddaManagerRead, status_code=status.HTTP_201_CREATED)
def create_adda_manager_endpoint(
    payload: AddaManagerCreate,
    _admin: RequireAdmin,
    db: Annotated[Session, Depends(get_db)],
):
    adda = get_adda_by_id(db, payload.adda_id, requesting_user=_admin)
    if not adda:
        raise HTTPException(status_code=404, detail="Adda not found")
    manager = create_adda_manager(db, payload.model_dump())
    db.commit()
    db.refresh(manager)
    return manager


@router.get("/{manager_id}", response_model=AddaManagerRead)
def get_adda_manager_endpoint(
    manager_id: uuid.UUID,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    manager = get_adda_manager_by_id(db, manager_id, requesting_user=current_user)
    if not manager:
        raise HTTPException(status_code=404, detail="Adda manager not found")
    return manager


@router.patch("/{manager_id}", response_model=AddaManagerRead)
def update_adda_manager_endpoint(
    manager_id: uuid.UUID,
    payload: AddaManagerUpdate,
    _admin: RequireAdmin,
    db: Annotated[Session, Depends(get_db)],
):
    manager = get_adda_manager_by_id(db, manager_id, requesting_user=_admin)
    if not manager:
        raise HTTPException(status_code=404, detail="Adda manager not found")
    manager = update_adda_manager(db, manager, payload.model_dump(exclude_unset=True))
    db.commit()
    db.refresh(manager)
    return manager


@router.delete("/{manager_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_adda_manager_endpoint(
    manager_id: uuid.UUID,
    _admin: RequireAdmin,
    db: Annotated[Session, Depends(get_db)],
):
    manager = get_adda_manager_by_id(db, manager_id, requesting_user=_admin)
    if not manager:
        raise HTTPException(status_code=404, detail="Adda manager not found")
    soft_delete_adda_manager(db, manager)
    log_action(db, _admin.id, "DEACTIVATE", "adda_manager", str(manager.id))
    db.commit()
