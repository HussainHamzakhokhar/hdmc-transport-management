"""Material and MaterialSupplier endpoints — repository-backed."""
from __future__ import annotations

import uuid
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, RequireAdmin
from app.core.pagination import PaginatedResponse
from app.database import get_db
from app.repositories import (
    list_materials,
    get_material_by_id,
    create_material,
    update_material,
    soft_delete_material,
    list_suppliers,
    get_supplier_by_id,
    create_supplier,
    update_supplier,
    soft_delete_supplier,
)
from app.schemas.material import MaterialCreate, MaterialUpdate, MaterialRead
from app.utils.audit import log_action
from app.schemas.material_supplier import (
    MaterialSupplierCreate,
    MaterialSupplierUpdate,
    MaterialSupplierRead,
)

router = APIRouter(tags=["Materials"])

mat_router = APIRouter(prefix="/materials")
sup_router = APIRouter(prefix="/suppliers")


@mat_router.get("/", response_model=PaginatedResponse[MaterialRead])
def list_materials_endpoint(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = Query(None),
):
    items, total = list_materials(
        db, requesting_user=current_user, page=page, page_size=page_size, search=search
    )
    return PaginatedResponse(
        items=[MaterialRead.model_validate(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@mat_router.post("/", response_model=MaterialRead, status_code=201)
def create_material_endpoint(
    payload: MaterialCreate,
    _admin: RequireAdmin,
    db: Annotated[Session, Depends(get_db)],
):
    mat = create_material(db, payload.model_dump())
    db.commit()
    db.refresh(mat)
    return mat


@mat_router.get("/{material_id}", response_model=MaterialRead)
def get_material_endpoint(
    material_id: uuid.UUID,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    mat = get_material_by_id(db, material_id, requesting_user=current_user)
    if not mat:
        raise HTTPException(status_code=404, detail="Material not found")
    return mat


@mat_router.patch("/{material_id}", response_model=MaterialRead)
def update_material_endpoint(
    material_id: uuid.UUID,
    payload: MaterialUpdate,
    _admin: RequireAdmin,
    db: Annotated[Session, Depends(get_db)],
):
    mat = get_material_by_id(db, material_id, requesting_user=_admin)
    if not mat:
        raise HTTPException(status_code=404, detail="Material not found")
    mat = update_material(db, mat, payload.model_dump(exclude_unset=True))
    db.commit()
    db.refresh(mat)
    return mat


@mat_router.delete("/{material_id}", status_code=204)
def delete_material_endpoint(
    material_id: uuid.UUID,
    _admin: RequireAdmin,
    db: Annotated[Session, Depends(get_db)],
):
    mat = get_material_by_id(db, material_id, requesting_user=_admin)
    if not mat:
        raise HTTPException(status_code=404, detail="Material not found")
    soft_delete_material(db, mat)
    log_action(db, _admin.id, "DEACTIVATE", "material", str(mat.id))
    db.commit()


@sup_router.get("/", response_model=PaginatedResponse[MaterialSupplierRead])
def list_suppliers_endpoint(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = Query(None),
):
    items, total = list_suppliers(
        db, requesting_user=current_user, page=page, page_size=page_size, search=search
    )
    return PaginatedResponse(
        items=[MaterialSupplierRead.model_validate(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@sup_router.post("/", response_model=MaterialSupplierRead, status_code=201)
def create_supplier_endpoint(
    payload: MaterialSupplierCreate,
    _admin: RequireAdmin,
    db: Annotated[Session, Depends(get_db)],
):
    sup = create_supplier(db, payload.model_dump())
    db.commit()
    db.refresh(sup)
    return sup


@sup_router.get("/{supplier_id}", response_model=MaterialSupplierRead)
def get_supplier_endpoint(
    supplier_id: uuid.UUID,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    sup = get_supplier_by_id(db, supplier_id, requesting_user=current_user)
    if not sup:
        raise HTTPException(status_code=404, detail="Supplier not found")
    return sup


@sup_router.patch("/{supplier_id}", response_model=MaterialSupplierRead)
def update_supplier_endpoint(
    supplier_id: uuid.UUID,
    payload: MaterialSupplierUpdate,
    _admin: RequireAdmin,
    db: Annotated[Session, Depends(get_db)],
):
    sup = get_supplier_by_id(db, supplier_id, requesting_user=_admin)
    if not sup:
        raise HTTPException(status_code=404, detail="Supplier not found")
    sup = update_supplier(db, sup, payload.model_dump(exclude_unset=True))
    db.commit()
    db.refresh(sup)
    return sup


@sup_router.delete("/{supplier_id}", status_code=204)
def delete_supplier_endpoint(
    supplier_id: uuid.UUID,
    _admin: RequireAdmin,
    db: Annotated[Session, Depends(get_db)],
):
    sup = get_supplier_by_id(db, supplier_id, requesting_user=_admin)
    if not sup:
        raise HTTPException(status_code=404, detail="Supplier not found")
    soft_delete_supplier(db, sup)
    log_action(db, _admin.id, "DEACTIVATE", "material_supplier", str(sup.id))
    db.commit()


router.include_router(mat_router)
router.include_router(sup_router)
