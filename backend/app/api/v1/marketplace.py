"""Marketplace — admin rate config + contractor request -> admin approval ->
adda/dumper-owner first-to-accept lock workflow."""
from __future__ import annotations

import random
import string
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import update
from sqlalchemy.orm import Session, joinedload

from app.api.deps import CurrentUser, RequireAdmin
from app.core.pagination import PaginatedResponse
from app.core.scoping import (
    apply_marketplace_scope,
    marketplace_request_visible,
    get_contractor_id_for_user,
    get_adda_id_for_user,
    get_dumper_owner_id_for_user,
)
from app.database import get_db
from app.models.audit_log import AuditLog
from app.models.material import Material
from app.models.marketplace import (
    RateZone, MaterialRate, MarketplaceRequest, MarketplaceRequestStatus, LockedByType,
)
from app.models.user import UserRole
from app.schemas.marketplace import (
    RateZoneCreate, RateZoneUpdate, RateZoneRead,
    MaterialRateBulkUpsert, MaterialRateRead,
    MarketplaceRequestCreate, MarketplaceRequestReject, MarketplaceRequestRead,
)
from app.utils.audit import log_action

router = APIRouter(prefix="/marketplace", tags=["Marketplace"])


# ── Rate zones ──────────────────────────────────────────────────────────────

@router.get("/zones", response_model=list[RateZoneRead])
def list_zones(current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    return db.query(RateZone).filter(RateZone.is_active == True).order_by(RateZone.name).all()  # noqa: E712


@router.post("/zones", response_model=RateZoneRead, status_code=201)
def create_zone(payload: RateZoneCreate, _admin: RequireAdmin, db: Annotated[Session, Depends(get_db)]):
    if db.query(RateZone).filter(RateZone.name == payload.name).first():
        raise HTTPException(status_code=400, detail="Zone already exists")
    zone = RateZone(**payload.model_dump())
    db.add(zone)
    db.flush()
    log_action(db, _admin.id, "CREATE", "rate_zone", str(zone.id), None, payload.name)
    db.commit()
    db.refresh(zone)
    return zone


@router.patch("/zones/{zone_id}", response_model=RateZoneRead)
def update_zone(
    zone_id: uuid.UUID, payload: RateZoneUpdate, _admin: RequireAdmin, db: Annotated[Session, Depends(get_db)]
):
    zone = db.query(RateZone).filter(RateZone.id == zone_id).first()
    if not zone:
        raise HTTPException(status_code=404, detail="Zone not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(zone, k, v)
    log_action(db, _admin.id, "UPDATE", "rate_zone", str(zone.id))
    db.commit()
    db.refresh(zone)
    return zone


@router.delete("/zones/{zone_id}", status_code=204)
def delete_zone(zone_id: uuid.UUID, _admin: RequireAdmin, db: Annotated[Session, Depends(get_db)]):
    zone = db.query(RateZone).filter(RateZone.id == zone_id).first()
    if not zone:
        raise HTTPException(status_code=404, detail="Zone not found")
    zone.is_active = False
    log_action(db, _admin.id, "DEACTIVATE", "rate_zone", str(zone.id))
    db.commit()


# ── Material rates ──────────────────────────────────────────────────────────

def _rate_read(rate: MaterialRate) -> MaterialRateRead:
    d = MaterialRateRead.model_validate(rate).model_dump()
    d["material_name"] = rate.material.name if rate.material else None
    d["zone_name"] = rate.zone.name if rate.zone else None
    return MaterialRateRead.model_validate(d)


@router.get("/rates", response_model=list[MaterialRateRead])
def list_rates(current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    rates = (
        db.query(MaterialRate)
        .options(joinedload(MaterialRate.material), joinedload(MaterialRate.zone))
        .filter(MaterialRate.is_active == True)  # noqa: E712
        .all()
    )
    return [_rate_read(r) for r in rates]


@router.put("/rates/bulk", response_model=list[MaterialRateRead])
def bulk_upsert_rates(
    payload: MaterialRateBulkUpsert, _admin: RequireAdmin, db: Annotated[Session, Depends(get_db)]
):
    result: list[MaterialRate] = []
    for cell in payload.rates:
        rate = (
            db.query(MaterialRate)
            .filter(MaterialRate.material_id == cell.material_id, MaterialRate.zone_id == cell.zone_id)
            .first()
        )
        if rate:
            rate.rate = cell.rate
            rate.unit = cell.unit
            rate.is_active = cell.is_active
        else:
            rate = MaterialRate(**cell.model_dump())
            db.add(rate)
            db.flush()
        result.append(rate)
    log_action(db, _admin.id, "BULK_UPDATE", "material_rate", None, None, {"count": len(result)})
    db.commit()
    for r in result:
        db.refresh(r)
    return [_rate_read(r) for r in result]


# ── Marketplace requests ─────────────────────────────────────────────────────

def _generate_request_number(db: Session) -> str:
    prefix = "HDMC-MR"
    while True:
        suffix = "".join(random.choices(string.digits, k=5))
        number = f"{prefix}-{suffix}"
        if not db.query(MarketplaceRequest).filter(MarketplaceRequest.request_number == number).first():
            return number


def _enrich(req: MarketplaceRequest) -> dict:
    d = MarketplaceRequestRead.model_validate(req).model_dump()
    d["contractor_name"] = req.contractor.name if req.contractor else None
    d["material_name"] = req.material.name if req.material else None
    d["zone_name"] = req.zone.name if req.zone else None
    d["reviewed_by_name"] = req.reviewed_by.full_name if req.reviewed_by else None
    if req.locked_by_type == LockedByType.ADDA:
        d["locked_by_name"] = req.locked_by_adda.name if req.locked_by_adda else None
    elif req.locked_by_type == LockedByType.DUMPER_OWNER:
        d["locked_by_name"] = req.locked_by_dumper_owner.name if req.locked_by_dumper_owner else None
    else:
        d["locked_by_name"] = None
    return d


def _load(db: Session, req_id: uuid.UUID) -> Optional[MarketplaceRequest]:
    return (
        db.query(MarketplaceRequest)
        .options(
            joinedload(MarketplaceRequest.contractor),
            joinedload(MarketplaceRequest.material),
            joinedload(MarketplaceRequest.zone),
            joinedload(MarketplaceRequest.reviewed_by),
            joinedload(MarketplaceRequest.locked_by_adda),
            joinedload(MarketplaceRequest.locked_by_dumper_owner),
        )
        .filter(MarketplaceRequest.id == req_id)
        .first()
    )


@router.get("/requests", response_model=PaginatedResponse[MarketplaceRequestRead])
def list_requests(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: Optional[MarketplaceRequestStatus] = Query(None, alias="status"),
):
    q = db.query(MarketplaceRequest).options(
        joinedload(MarketplaceRequest.contractor),
        joinedload(MarketplaceRequest.material),
        joinedload(MarketplaceRequest.zone),
        joinedload(MarketplaceRequest.reviewed_by),
        joinedload(MarketplaceRequest.locked_by_adda),
        joinedload(MarketplaceRequest.locked_by_dumper_owner),
    )
    q = apply_marketplace_scope(q, db, requesting_user=current_user)
    if status_filter:
        q = q.filter(MarketplaceRequest.status == status_filter)
    q = q.order_by(MarketplaceRequest.created_at.desc())
    total = q.count()
    items = q.offset((page - 1) * page_size).limit(page_size).all()
    return PaginatedResponse(
        items=[MarketplaceRequestRead.model_validate(_enrich(i)) for i in items],
        total=total, page=page, page_size=page_size,
    )


@router.post("/requests", response_model=MarketplaceRequestRead, status_code=201)
def create_request(
    payload: MarketplaceRequestCreate, current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]
):
    if current_user.role != UserRole.CONTRACTOR:
        raise HTTPException(status_code=403, detail="Only contractors can submit marketplace requests")
    cid = get_contractor_id_for_user(db, current_user)
    if cid is None:
        raise HTTPException(status_code=403, detail="No contractor profile linked to this account")

    rate = (
        db.query(MaterialRate)
        .filter(
            MaterialRate.material_id == payload.material_id,
            MaterialRate.zone_id == payload.zone_id,
            MaterialRate.is_active == True,  # noqa: E712
        )
        .first()
    )
    if not rate:
        raise HTTPException(status_code=404, detail="No configured rate for this material/zone")

    total = (Decimal(str(rate.rate)) * Decimal(str(payload.quantity))).quantize(Decimal("0.01"))
    req = MarketplaceRequest(
        request_number=_generate_request_number(db),
        contractor_id=cid,
        material_id=payload.material_id,
        zone_id=payload.zone_id,
        quantity=payload.quantity,
        unit=rate.unit,
        rate_snapshot=rate.rate,
        total_amount=total,
        notes=payload.notes,
    )
    db.add(req)
    db.flush()
    log_action(db, current_user.id, "CREATE", "marketplace_request", str(req.id), None, req.request_number)
    db.commit()
    req = _load(db, req.id)
    return MarketplaceRequestRead.model_validate(_enrich(req))


@router.get("/requests/{request_id}", response_model=MarketplaceRequestRead)
def get_request(request_id: uuid.UUID, current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    req = _load(db, request_id)
    if not req or not marketplace_request_visible(db, req, requesting_user=current_user):
        raise HTTPException(status_code=404, detail="Request not found")
    return MarketplaceRequestRead.model_validate(_enrich(req))


@router.get("/requests/{request_id}/timeline")
def get_request_timeline(request_id: uuid.UUID, current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    req = _load(db, request_id)
    if not req or not marketplace_request_visible(db, req, requesting_user=current_user):
        raise HTTPException(status_code=404, detail="Request not found")
    logs = (
        db.query(AuditLog)
        .options(joinedload(AuditLog.user))
        .filter(AuditLog.entity == "marketplace_request", AuditLog.entity_id == str(request_id))
        .order_by(AuditLog.created_at.asc())
        .all()
    )
    return [
        {
            "id": str(log.id),
            "user_name": log.user.full_name if log.user else None,
            "action": log.action,
            "old_value": log.old_value,
            "new_value": log.new_value,
            "description": log.description,
            "created_at": log.created_at,
        }
        for log in logs
    ]


@router.patch("/requests/{request_id}/approve", response_model=MarketplaceRequestRead)
def approve_request(request_id: uuid.UUID, _admin: RequireAdmin, db: Annotated[Session, Depends(get_db)]):
    req = db.query(MarketplaceRequest).filter(MarketplaceRequest.id == request_id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Request not found")
    if req.status != MarketplaceRequestStatus.PENDING_ADMIN:
        raise HTTPException(status_code=400, detail=f"Cannot approve a request in status {req.status.value}")
    req.status = MarketplaceRequestStatus.ADMIN_APPROVED
    req.reviewed_by_id = _admin.id
    req.reviewed_at = datetime.now(timezone.utc)
    log_action(
        db, _admin.id, "STATUS_CHANGE", "marketplace_request", str(req.id),
        MarketplaceRequestStatus.PENDING_ADMIN.value, MarketplaceRequestStatus.ADMIN_APPROVED.value,
    )
    db.commit()
    req = _load(db, request_id)
    return MarketplaceRequestRead.model_validate(_enrich(req))


@router.patch("/requests/{request_id}/reject", response_model=MarketplaceRequestRead)
def reject_request(
    request_id: uuid.UUID, payload: MarketplaceRequestReject, _admin: RequireAdmin,
    db: Annotated[Session, Depends(get_db)],
):
    req = db.query(MarketplaceRequest).filter(MarketplaceRequest.id == request_id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Request not found")
    if req.status != MarketplaceRequestStatus.PENDING_ADMIN:
        raise HTTPException(status_code=400, detail=f"Cannot reject a request in status {req.status.value}")
    req.status = MarketplaceRequestStatus.ADMIN_REJECTED
    req.rejection_reason = payload.rejection_reason
    req.reviewed_by_id = _admin.id
    req.reviewed_at = datetime.now(timezone.utc)
    log_action(
        db, _admin.id, "STATUS_CHANGE", "marketplace_request", str(req.id),
        MarketplaceRequestStatus.PENDING_ADMIN.value, MarketplaceRequestStatus.ADMIN_REJECTED.value,
        description=payload.rejection_reason,
    )
    db.commit()
    req = _load(db, request_id)
    return MarketplaceRequestRead.model_validate(_enrich(req))


@router.post("/requests/{request_id}/accept", response_model=MarketplaceRequestRead)
def accept_request(request_id: uuid.UUID, current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    if current_user.role not in {UserRole.ADDA_MANAGER, UserRole.DUMPER_OWNER}:
        raise HTTPException(status_code=403, detail="Only Adda Managers or Dumper Owners can accept requests")

    values = {"status": MarketplaceRequestStatus.LOCKED, "locked_at": datetime.now(timezone.utc)}
    if current_user.role == UserRole.ADDA_MANAGER:
        aid = get_adda_id_for_user(db, current_user)
        if aid is None:
            raise HTTPException(status_code=403, detail="No adda profile linked to this account")
        values["locked_by_type"] = LockedByType.ADDA
        values["locked_by_adda_id"] = aid
    else:
        oid = get_dumper_owner_id_for_user(db, current_user)
        if oid is None:
            raise HTTPException(status_code=403, detail="No dumper owner profile linked to this account")
        values["locked_by_type"] = LockedByType.DUMPER_OWNER
        values["locked_by_dumper_owner_id"] = oid

    # Atomic conditional update — only succeeds if still ADMIN_APPROVED, so exactly
    # one accepter can ever win the race regardless of concurrent requests.
    result = db.execute(
        update(MarketplaceRequest)
        .where(
            MarketplaceRequest.id == request_id,
            MarketplaceRequest.status == MarketplaceRequestStatus.ADMIN_APPROVED,
        )
        .values(**values)
    )
    if result.rowcount == 0:
        existing = db.query(MarketplaceRequest).filter(MarketplaceRequest.id == request_id).first()
        if not existing:
            raise HTTPException(status_code=404, detail="Request not found")
        raise HTTPException(status_code=409, detail="This request has already been accepted by someone else")

    log_action(
        db, current_user.id, "STATUS_CHANGE", "marketplace_request", str(request_id),
        MarketplaceRequestStatus.ADMIN_APPROVED.value, MarketplaceRequestStatus.LOCKED.value,
        description=f"Locked by {current_user.full_name}",
    )
    db.commit()
    req = _load(db, request_id)
    return MarketplaceRequestRead.model_validate(_enrich(req))


@router.patch("/requests/{request_id}/fulfill", response_model=MarketplaceRequestRead)
def fulfill_request(request_id: uuid.UUID, current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    req = db.query(MarketplaceRequest).filter(MarketplaceRequest.id == request_id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Request not found")
    is_locker = (
        (req.locked_by_type == LockedByType.ADDA and req.locked_by_adda_id == get_adda_id_for_user(db, current_user))
        or (
            req.locked_by_type == LockedByType.DUMPER_OWNER
            and req.locked_by_dumper_owner_id == get_dumper_owner_id_for_user(db, current_user)
        )
    )
    if current_user.role != UserRole.SUPER_ADMIN and not is_locker:
        raise HTTPException(status_code=403, detail="Not authorized")
    if req.status != MarketplaceRequestStatus.LOCKED:
        raise HTTPException(status_code=400, detail=f"Cannot fulfill a request in status {req.status.value}")
    req.status = MarketplaceRequestStatus.FULFILLED
    log_action(
        db, current_user.id, "STATUS_CHANGE", "marketplace_request", str(req.id),
        MarketplaceRequestStatus.LOCKED.value, MarketplaceRequestStatus.FULFILLED.value,
    )
    db.commit()
    req = _load(db, request_id)
    return MarketplaceRequestRead.model_validate(_enrich(req))


@router.patch("/requests/{request_id}/cancel", response_model=MarketplaceRequestRead)
def cancel_request(request_id: uuid.UUID, current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    req = db.query(MarketplaceRequest).filter(MarketplaceRequest.id == request_id).first()
    if not req:
        raise HTTPException(status_code=404, detail="Request not found")
    if req.status in {MarketplaceRequestStatus.FULFILLED, MarketplaceRequestStatus.CANCELLED, MarketplaceRequestStatus.ADMIN_REJECTED}:
        raise HTTPException(status_code=400, detail=f"Cannot cancel a request in status {req.status.value}")

    if current_user.role == UserRole.SUPER_ADMIN:
        pass
    elif current_user.role == UserRole.CONTRACTOR:
        cid = get_contractor_id_for_user(db, current_user)
        if cid != req.contractor_id:
            raise HTTPException(status_code=404, detail="Request not found")
        if req.status != MarketplaceRequestStatus.PENDING_ADMIN:
            raise HTTPException(status_code=400, detail="Can only cancel a request before it's approved")
    else:
        raise HTTPException(status_code=403, detail="Not authorized")

    old_status = req.status.value
    req.status = MarketplaceRequestStatus.CANCELLED
    log_action(db, current_user.id, "STATUS_CHANGE", "marketplace_request", str(req.id), old_status, "CANCELLED")
    db.commit()
    req = _load(db, request_id)
    return MarketplaceRequestRead.model_validate(_enrich(req))
