"""Contractor endpoints — repository-backed with pagination and soft delete."""
from __future__ import annotations

import uuid
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, RequireAdmin
from app.core.pagination import PaginatedResponse
from app.database import get_db
from app.repositories import (
    list_contractors,
    get_contractor_by_id,
    create_contractor,
    update_contractor,
    soft_delete_contractor,
)
from app.schemas.contractor import ContractorCreate, ContractorUpdate, ContractorRead
from app.utils.audit import log_action

router = APIRouter(prefix="/contractors", tags=["Contractors"])


@router.get("/", response_model=PaginatedResponse[ContractorRead])
def list_contractors_endpoint(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = Query(None),
):
    items, total = list_contractors(
        db, requesting_user=current_user, page=page, page_size=page_size, search=search
    )
    return PaginatedResponse(
        items=[ContractorRead.model_validate(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("/", response_model=ContractorRead, status_code=status.HTTP_201_CREATED)
def create_contractor_endpoint(
    payload: ContractorCreate,
    _admin: RequireAdmin,
    db: Annotated[Session, Depends(get_db)],
):
    contractor = create_contractor(db, payload.model_dump())
    db.commit()
    db.refresh(contractor)
    return contractor


@router.get("/{contractor_id}", response_model=ContractorRead)
def get_contractor_endpoint(
    contractor_id: uuid.UUID,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    contractor = get_contractor_by_id(db, contractor_id, requesting_user=current_user)
    if not contractor:
        raise HTTPException(status_code=404, detail="Contractor not found")
    return contractor


@router.patch("/{contractor_id}", response_model=ContractorRead)
def update_contractor_endpoint(
    contractor_id: uuid.UUID,
    payload: ContractorUpdate,
    _admin: RequireAdmin,
    db: Annotated[Session, Depends(get_db)],
):
    contractor = get_contractor_by_id(db, contractor_id, requesting_user=_admin)
    if not contractor:
        raise HTTPException(status_code=404, detail="Contractor not found")
    contractor = update_contractor(db, contractor, payload.model_dump(exclude_unset=True))
    db.commit()
    db.refresh(contractor)
    return contractor


@router.delete("/{contractor_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_contractor_endpoint(
    contractor_id: uuid.UUID,
    _admin: RequireAdmin,
    db: Annotated[Session, Depends(get_db)],
):
    contractor = get_contractor_by_id(db, contractor_id, requesting_user=_admin)
    if not contractor:
        raise HTTPException(status_code=404, detail="Contractor not found")
    if contractor.trips:
        raise HTTPException(status_code=400, detail="Cannot delete contractor with existing trips")
    soft_delete_contractor(db, contractor)
    log_action(db, _admin.id, "DEACTIVATE", "contractor", str(contractor.id))
    db.commit()
