"""Adda endpoints — repository-backed with pagination and soft delete."""
from __future__ import annotations

import uuid
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, RequireAdmin
from app.core.pagination import PaginatedResponse
from app.database import get_db
from app.repositories import (
    list_addas,
    get_adda_by_id,
    create_adda,
    update_adda,
    soft_delete_adda,
)
from app.schemas.adda import AddaCreate, AddaUpdate, AddaRead
from app.utils.audit import log_action

router = APIRouter(prefix="/addas", tags=["Addas"])


@router.get("/", response_model=PaginatedResponse[AddaRead])
def list_addas_endpoint(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = Query(None),
):
    items, total = list_addas(
        db, requesting_user=current_user, page=page, page_size=page_size, search=search
    )
    return PaginatedResponse(
        items=[AddaRead.model_validate(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("/", response_model=AddaRead, status_code=status.HTTP_201_CREATED)
def create_adda_endpoint(
    payload: AddaCreate,
    _admin: RequireAdmin,
    db: Annotated[Session, Depends(get_db)],
):
    adda = create_adda(db, payload.model_dump())
    db.commit()
    db.refresh(adda)
    return adda


@router.get("/{adda_id}", response_model=AddaRead)
def get_adda_endpoint(
    adda_id: uuid.UUID,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    adda = get_adda_by_id(db, adda_id, requesting_user=current_user)
    if not adda:
        raise HTTPException(status_code=404, detail="Adda not found")
    return adda


@router.patch("/{adda_id}", response_model=AddaRead)
def update_adda_endpoint(
    adda_id: uuid.UUID,
    payload: AddaUpdate,
    _admin: RequireAdmin,
    db: Annotated[Session, Depends(get_db)],
):
    adda = get_adda_by_id(db, adda_id, requesting_user=_admin)
    if not adda:
        raise HTTPException(status_code=404, detail="Adda not found")
    adda = update_adda(db, adda, payload.model_dump(exclude_unset=True))
    db.commit()
    db.refresh(adda)
    return adda


@router.delete("/{adda_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_adda_endpoint(
    adda_id: uuid.UUID,
    _admin: RequireAdmin,
    db: Annotated[Session, Depends(get_db)],
):
    adda = get_adda_by_id(db, adda_id, requesting_user=_admin)
    if not adda:
        raise HTTPException(status_code=404, detail="Adda not found")
    soft_delete_adda(db, adda)
    log_action(db, _admin.id, "DEACTIVATE", "adda", str(adda.id))
    db.commit()
