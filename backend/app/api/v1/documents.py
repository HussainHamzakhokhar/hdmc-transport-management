"""Receipts & documents (PDF / images), always stored against a trip.

Visibility = trip scope (who can see the trip) ∩ document-type rules per role
(app.core.redaction), and pumps / material sources only ever see receipts for
their own transactions. Receipts can also be attached to a specific fuel,
royalty, material-loading or payment record."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Literal, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session, joinedload

from app.api.deps import CurrentUser, RequireAdmin
from app.core.pagination import PaginatedResponse
from app.core.redaction import can_upload_document_type, can_view_document_type
from app.core.scoping import apply_trip_scope, get_fuel_station_id_for_user, get_supplier_id_for_user
from app.database import get_db
from app.models.document import Document, DocumentType
from app.models.fuel import FuelRecord
from app.models.material_loading import MaterialLoading
from app.models.payment import Payment
from app.models.royalty import Royalty
from app.models.trip import Trip
from app.models.user import UserRole
from app.repositories.trip_repo import get_trip_by_id
from app.services.storage_service import storage_service
from app.utils.audit import log_action

router = APIRouter(tags=["Documents"])

RECORD_TYPES = {
    "fuel": (FuelRecord, DocumentType.FUEL_RECEIPT),
    "royalty": (Royalty, DocumentType.ROYALTY_RECEIPT),
    "material-loading": (MaterialLoading, DocumentType.MATERIAL_RECEIPT),
    "payment": (Payment, DocumentType.PAYMENT_RECEIPT),
}


class DocumentRead(BaseModel):
    id: uuid.UUID
    trip_id: uuid.UUID
    trip_number: Optional[str] = None
    document_type: DocumentType
    original_filename: str
    file_type: str
    description: Optional[str] = None
    created_at: Optional[datetime] = None
    download_url: str | None = None

    model_config = {"from_attributes": True}


def _to_read(d: Document) -> DocumentRead:
    dr = DocumentRead.model_validate(d)
    dr.trip_number = d.trip.trip_number if d.trip else None
    dr.download_url = storage_service.get_signed_url(d.file_path)
    return dr


def _own_receipt_ids(db: Session, user, trip_ids=None) -> Optional[set]:
    """For pumps / material sources: ids of documents attached to their own
    records. None for every other role (no extra restriction)."""
    if user.role == UserRole.FUEL_PROVIDER:
        sid = get_fuel_station_id_for_user(db, user) or uuid.UUID(int=0)
        q = db.query(FuelRecord.document_id).filter(FuelRecord.fuel_station_id == sid, FuelRecord.document_id.isnot(None))
        return {r[0] for r in q.all()}
    if user.role == UserRole.MATERIAL_PROVIDER:
        sid = get_supplier_id_for_user(db, user) or uuid.UUID(int=0)
        a = db.query(MaterialLoading.document_id).filter(MaterialLoading.supplier_id == sid, MaterialLoading.document_id.isnot(None))
        b = db.query(Royalty.document_id).filter(Royalty.supplier_id == sid, Royalty.document_id.isnot(None))
        return {r[0] for r in a.all()} | {r[0] for r in b.all()}
    return None


def _visible(db: Session, user, docs: list[Document]) -> list[Document]:
    out = [d for d in docs if d.deleted_at is None and can_view_document_type(user.role, d.document_type.value)]
    own = _own_receipt_ids(db, user)
    if own is not None:
        out = [d for d in out if d.id in own or d.uploaded_by == user.id]
    return out


@router.get("/documents", response_model=PaginatedResponse[DocumentRead])
def list_all_documents(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    document_type: Optional[DocumentType] = None,
    trip_id: Optional[uuid.UUID] = None,
):
    """All receipts the caller may see, across every trip in their scope."""
    q = db.query(Document).options(joinedload(Document.trip)).filter(
        Document.deleted_at.is_(None),
        Document.trip_id.in_(apply_trip_scope(db.query(Trip.id), db, requesting_user=current_user)),
    )
    if document_type:
        q = q.filter(Document.document_type == document_type)
    if trip_id:
        q = q.filter(Document.trip_id == trip_id)
    docs = _visible(db, current_user, q.order_by(Document.created_at.desc()).limit(2000).all())
    total = len(docs)
    window = docs[(page - 1) * page_size: page * page_size]
    return PaginatedResponse(items=[_to_read(d) for d in window], total=total, page=page, page_size=page_size)


@router.get("/trips/{trip_id}/documents", response_model=list[DocumentRead])
def list_documents(trip_id: uuid.UUID, current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    trip = get_trip_by_id(db, trip_id, requesting_user=current_user)
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")
    return [_to_read(d) for d in _visible(db, current_user, list(trip.documents))]


async def _store(db: Session, trip: Trip, file: UploadFile, document_type: DocumentType, user,
                 description: Optional[str] = None) -> Document:
    if not can_upload_document_type(user.role, document_type.value):
        raise HTTPException(status_code=403, detail=f"Your role can't upload {document_type.value.replace('_', ' ').lower()} documents")
    meta = await storage_service.upload(trip.id, file)
    doc = Document(
        trip_id=trip.id,
        document_type=document_type,
        original_filename=meta["original_filename"],
        stored_filename=meta["stored_filename"],
        file_path=meta["storage_key"],
        file_type=meta["file_type"],
        file_size_bytes=meta["file_size_bytes"],
        description=description,
        uploaded_by=user.id,
    )
    db.add(doc)
    db.flush()
    log_action(db, user.id, "UPLOAD", "trip", str(trip.id), None, document_type.value,
               description=meta["original_filename"])
    return doc


@router.post("/trips/{trip_id}/documents", response_model=DocumentRead, status_code=201)
async def upload_document(
    trip_id: uuid.UUID,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    file: UploadFile = File(...),
    document_type: DocumentType = Form(DocumentType.OTHER),
    description: Optional[str] = Form(None),
):
    trip = get_trip_by_id(db, trip_id, requesting_user=current_user)
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")
    doc = await _store(db, trip, file, document_type, current_user, description)
    db.commit()
    db.refresh(doc)
    return _to_read(doc)


def _record_access(db: Session, user, record_type: str, record) -> None:
    """Who may attach a receipt to which record."""
    role = user.role
    if role in {UserRole.SUPER_ADMIN, UserRole.ADDA_MANAGER}:
        return
    if role == UserRole.FUEL_PROVIDER and record_type == "fuel":
        if record.fuel_station_id == get_fuel_station_id_for_user(db, user):
            return
    if role == UserRole.MATERIAL_PROVIDER and record_type in {"material-loading", "royalty"}:
        sid = get_supplier_id_for_user(db, user)
        if sid and record.supplier_id == sid:
            return
    if role == UserRole.CONTRACTOR and record_type == "royalty" and record.paid_by and record.paid_by.value == "CONTRACTOR":
        return  # option B: contractor paid the source and uploads the receipt
    raise HTTPException(status_code=403, detail="You can't attach a receipt to this record")


@router.post("/records/{record_type}/{record_id}/receipt", response_model=DocumentRead, status_code=201)
async def attach_receipt(
    record_type: Literal["fuel", "royalty", "material-loading", "payment"],
    record_id: uuid.UUID,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    file: UploadFile = File(...),
):
    model, doc_type = RECORD_TYPES[record_type]
    record = db.query(model).filter(model.id == record_id, model.deleted_at.is_(None)).first()
    if not record:
        raise HTTPException(status_code=404, detail="Record not found")
    trip = get_trip_by_id(db, record.trip_id, requesting_user=current_user)
    if not trip:
        raise HTTPException(status_code=404, detail="Record not found")
    _record_access(db, current_user, record_type, record)
    doc = await _store(db, trip, file, doc_type, current_user, description=f"Receipt for {record_type} record")
    record.document_id = doc.id
    db.commit()
    db.refresh(doc)
    return _to_read(doc)


@router.get("/documents/{document_id}", response_model=DocumentRead)
def get_document(document_id: uuid.UUID, current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    doc = db.query(Document).options(joinedload(Document.trip)).filter(
        Document.id == document_id, Document.deleted_at.is_(None)).first()
    if not doc or not doc.trip_id or not get_trip_by_id(db, doc.trip_id, requesting_user=current_user):
        raise HTTPException(status_code=404, detail="Document not found")
    if not _visible(db, current_user, [doc]):
        raise HTTPException(status_code=404, detail="Document not found")
    return _to_read(doc)


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(document_id: uuid.UUID, _admin: RequireAdmin, db: Annotated[Session, Depends(get_db)]):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    from app.models.builty import Builty
    for model in (FuelRecord, Royalty, MaterialLoading, Payment, Builty):
        db.query(model).filter(model.document_id == doc.id).update({"document_id": None})
    log_action(db, _admin.id, "DELETE", "document", str(doc.id), doc.original_filename, None)
    storage_service.delete(doc.file_path)
    db.delete(doc)
    db.commit()
