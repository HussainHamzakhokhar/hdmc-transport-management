"""Contract endpoints.

A Contractor submits a transportation requirement; it is visible only to
that Contractor and the Jeevay Rana Brothers Administrator (see contract_repo scoping). Jeevay Rana Brothers
reviews it (approve / reject / ask for clarification / quote a fare) and then
publishes TransportOffers from it (see offers.py). Admins can still create
contracts directly, as before."""
from __future__ import annotations

import random
import string
import uuid
from datetime import datetime, timezone
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session, joinedload, selectinload

from app.api.deps import CurrentUser, RequireAdmin
from app.core.pagination import PaginatedResponse
from app.core.scoping import get_contractor_id_for_user
from app.database import get_db
from app.models.contract import Contract, ContractStatus
from app.models.offer import OfferResponseStatus, OfferStatus
from app.models.trip import Trip, TripStatus
from app.models.user import User, UserRole
from app.repositories import (
    list_contracts,
    get_contract_by_id,
    create_contract,
    update_contract,
    soft_delete_contract,
)
from app.repositories.base_repo import active_only
from app.schemas.contract import (
    CONTRACTOR_EDITABLE, ContractCreate, ContractRead, ContractRequestCreate, ContractReview, ContractUpdate,
)
from app.services.contract_ledger_service import build_contracts_workbook, ledger
from app.services.notification_service import admin_user_ids, contractor_user_ids, notify
from app.utils.audit import log_action

router = APIRouter(prefix="/contracts", tags=["Contracts"])

CONTRACTOR_EDITABLE_STATUSES = {
    ContractStatus.DRAFT, ContractStatus.SUBMITTED, ContractStatus.CLARIFICATION_REQUESTED,
}
# Fields a Contractor never sees on their own contract.
CONTRACTOR_HIDDEN = {"adda_id", "adda_name", "supplier_id", "supplier_name", "admin_notes", "allocated_dumpers", "offer_count"}


def _generate_contract_number(db: Session) -> str:
    prefix = "HDMC-C"
    while True:
        suffix = "".join(random.choices(string.digits, k=5))
        number = f"{prefix}-{suffix}"
        if not active_only(db.query(Contract), Contract).filter(Contract.contract_number == number).first():
            return number


def _enrich(contract: Contract, user: User) -> dict:
    d = ContractRead.model_validate(contract).model_dump()
    d["contractor_name"] = contract.contractor.name if contract.contractor else None
    d["adda_name"] = contract.adda.name if contract.adda else None
    d["material_name"] = contract.material.name if contract.material else None
    d["supplier_name"] = contract.supplier.name if contract.supplier else None
    live_trips = [t for t in contract.trips if t.deleted_at is None and t.trip_status != TripStatus.CANCELLED]
    d["trip_count"] = len(live_trips)
    d["completed_trips"] = sum(1 for t in live_trips if t.trip_status == TripStatus.COMPLETED)
    offers = [o for o in contract.offers if o.status != OfferStatus.CANCELLED]
    d["offer_count"] = len(offers)
    d["allocated_dumpers"] = sum(
        r.dumpers_confirmed for o in offers for r in o.recipients if r.status == OfferResponseStatus.CONFIRMED
    )
    d.update(ledger(contract))
    if user.role == UserRole.CONTRACTOR:
        for k in CONTRACTOR_HIDDEN:
            d[k] = None if k not in {"allocated_dumpers", "offer_count"} else 0
    return d


def _read(contract: Contract, user: User) -> ContractRead:
    return ContractRead.model_validate(_enrich(contract, user))


def _get_or_404(db: Session, contract_id: uuid.UUID, user: User) -> Contract:
    contract = get_contract_by_id(db, contract_id, requesting_user=user)
    if not contract:
        raise HTTPException(status_code=404, detail="Contract not found")
    return contract


@router.get("/", response_model=PaginatedResponse[ContractRead])
def list_contracts_endpoint(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = Query(None),
    status_filter: Optional[ContractStatus] = Query(None, alias="status"),
):
    items, total = list_contracts(
        db, requesting_user=current_user, page=page, page_size=page_size, search=search, status=status_filter,
    )
    return PaginatedResponse(
        items=[_read(c, current_user) for c in items], total=total, page=page, page_size=page_size,
    )


@router.post("/", response_model=ContractRead, status_code=status.HTTP_201_CREATED)
def create_contract_endpoint(
    payload: ContractCreate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    """Admin: create any contract (legacy form). Contractor: use /contracts/request
    — kept accepting here too, but contractor_id/fare/adda/status are forced."""
    if current_user.role == UserRole.CONTRACTOR:
        req = ContractRequestCreate(
            project_name=payload.project_name, material_id=payload.material_id,
            loading_point=payload.loading_point, destination=payload.destination or "—",
            quantity=payload.quantity, quantity_unit=payload.quantity_unit,
            required_dumpers=payload.required_dumpers or 1,
            royalty_payer=payload.royalty_payer or "HDMC",
            start_date=payload.start_date, end_date=payload.end_date, notes=payload.notes,
        )
        return submit_request(req, current_user, db)
    if current_user.role != UserRole.SUPER_ADMIN:
        raise HTTPException(status_code=403, detail="Not authorized")
    contract = create_contract(
        db, {**payload.model_dump(), "contract_number": _generate_contract_number(db), "created_by": current_user.id},
    )
    log_action(db, current_user.id, "CREATE", "contract", str(contract.id), None, contract.contract_number)
    db.commit()
    return _read(_get_or_404(db, contract.id, current_user), current_user)


@router.post("/request", response_model=ContractRead, status_code=status.HTTP_201_CREATED)
def submit_request(
    payload: ContractRequestCreate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    if current_user.role != UserRole.CONTRACTOR:
        raise HTTPException(status_code=403, detail="Only contractors submit contract requests")
    cid = get_contractor_id_for_user(db, current_user)
    if cid is None:
        raise HTTPException(status_code=403, detail="No contractor profile linked to this account")
    data = payload.model_dump(exclude={"save_as_draft"})
    now = datetime.now(timezone.utc)
    contract = create_contract(db, {
        **data,
        "contractor_id": cid,
        "contract_number": _generate_contract_number(db),
        "status": ContractStatus.DRAFT if payload.save_as_draft else ContractStatus.SUBMITTED,
        "submitted_at": None if payload.save_as_draft else now,
        "created_by": current_user.id,
    })
    log_action(db, current_user.id, "CREATE", "contract", str(contract.id), None, contract.status.value,
               description=f"Contract {contract.contract_number} {'saved as draft' if payload.save_as_draft else 'submitted'}")
    if not payload.save_as_draft:
        _notify_submitted(db, contract)
    db.commit()
    return _read(_get_or_404(db, contract.id, current_user), current_user)


def _notify_submitted(db: Session, contract: Contract) -> None:
    notify(
        db, admin_user_ids(db),
        f"New contract {contract.contract_number}: {contract.required_dumpers or '?'} dumper(s)",
        f"{contract.project_name} · {contract.loading_point or '—'} → {contract.destination or '—'}",
        link="/contracts", category="contract",
    )


@router.get("/export")
def export_contracts(current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    """Excel record of every contractor <-> Jeevay Rana Brothers deal the user may see: the
    agreement, what is due and received, and both sides' payment ticks."""
    if current_user.role not in {UserRole.SUPER_ADMIN, UserRole.CONTRACTOR}:
        raise HTTPException(status_code=403, detail="Not authorized")
    from app.repositories.contract_repo import _scope
    q = active_only(db.query(Contract), Contract).options(
        joinedload(Contract.contractor), joinedload(Contract.material),
        selectinload(Contract.trips).selectinload(Trip.payments), selectinload(Contract.trips).joinedload(Trip.dumper),
    )
    contracts = _scope(db, q, requesting_user=current_user).order_by(Contract.created_at.desc()).all()
    buf = build_contracts_workbook(contracts)
    from datetime import date
    filename = f"HDMC_contracts_{date.today().isoformat()}.xlsx"
    return StreamingResponse(
        buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


class PaymentConfirm(BaseModel):
    confirmed: bool = True


@router.post("/{contract_id}/payment-confirm", response_model=ContractRead)
def confirm_contract_payment(
    contract_id: uuid.UUID, payload: PaymentConfirm, current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    """Two-sided payment tick: the contractor ticks "I have paid", Jeevay Rana Brothers ticks
    "payment received". Each side can only set its own tick."""
    contract = _get_or_404(db, contract_id, current_user)
    now = datetime.now(timezone.utc)
    if current_user.role == UserRole.CONTRACTOR:
        side = "contractor_paid"
        title = f"Contractor marked {contract.contract_number} as paid" if payload.confirmed else \
            f"Contractor removed the paid tick on {contract.contract_number}"
        recipients = admin_user_ids(db)
    elif current_user.role == UserRole.SUPER_ADMIN:
        side = "admin_received"
        title = f"HDMC confirmed payment received for {contract.contract_number}" if payload.confirmed else \
            f"HDMC removed the received tick on {contract.contract_number}"
        recipients = contractor_user_ids(db, contract.contractor_id)
    else:
        raise HTTPException(status_code=403, detail="Not authorized")
    old = getattr(contract, f"{side}_confirmed_at")
    setattr(contract, f"{side}_confirmed_at", now if payload.confirmed else None)
    setattr(contract, f"{side}_confirmed_by", current_user.id if payload.confirmed else None)
    log_action(db, current_user.id, "PAYMENT_CONFIRM", "contract", str(contract.id),
               old.isoformat() if old else None, side if payload.confirmed else None)
    notify(db, recipients, title, link="/contracts", category="contract")
    db.commit()
    db.refresh(contract)
    return _read(contract, current_user)


@router.get("/{contract_id}", response_model=ContractRead)
def get_contract_endpoint(contract_id: uuid.UUID, current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    return _read(_get_or_404(db, contract_id, current_user), current_user)


@router.patch("/{contract_id}", response_model=ContractRead)
def update_contract_endpoint(
    contract_id: uuid.UUID,
    payload: ContractUpdate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    contract = _get_or_404(db, contract_id, current_user)
    data = payload.model_dump(exclude_unset=True)
    if current_user.role == UserRole.CONTRACTOR:
        if contract.status not in CONTRACTOR_EDITABLE_STATUSES:
            raise HTTPException(status_code=400, detail="This contract is already under Jeevay Rana Brothers review and can't be edited")
        forbidden = set(data) - CONTRACTOR_EDITABLE
        if forbidden:
            raise HTTPException(status_code=403, detail=f"Contractors can't change: {', '.join(sorted(forbidden))}")
    elif current_user.role != UserRole.SUPER_ADMIN:
        raise HTTPException(status_code=403, detail="Not authorized")

    tracked = {"fare_per_trip", "required_dumpers", "status", "royalty_payer"}
    old = {k: getattr(contract, k) for k in tracked if k in data}
    contract = update_contract(db, contract, data)
    if old:
        log_action(db, current_user.id, "UPDATE", "contract", str(contract.id),
                   old, {k: getattr(contract, k) for k in old})
    db.commit()
    return _read(_get_or_404(db, contract_id, current_user), current_user)


@router.post("/{contract_id}/submit", response_model=ContractRead)
def submit_contract(contract_id: uuid.UUID, current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    if current_user.role != UserRole.CONTRACTOR:
        raise HTTPException(status_code=403, detail="Not authorized")
    contract = _get_or_404(db, contract_id, current_user)
    if contract.status not in {ContractStatus.DRAFT, ContractStatus.CLARIFICATION_REQUESTED}:
        raise HTTPException(status_code=400, detail=f"Can't submit a contract that is {contract.status.value}")
    old = contract.status.value
    contract.status = ContractStatus.SUBMITTED
    contract.submitted_at = datetime.now(timezone.utc)
    log_action(db, current_user.id, "STATUS_CHANGE", "contract", str(contract.id), old, "SUBMITTED")
    _notify_submitted(db, contract)
    db.commit()
    return _read(_get_or_404(db, contract_id, current_user), current_user)


REVIEW_TRANSITIONS = {
    "START_REVIEW": ({ContractStatus.SUBMITTED}, ContractStatus.UNDER_REVIEW),
    "APPROVE": ({ContractStatus.SUBMITTED, ContractStatus.UNDER_REVIEW, ContractStatus.CLARIFICATION_REQUESTED,
                 ContractStatus.DRAFT}, ContractStatus.APPROVED),
    "REJECT": ({ContractStatus.SUBMITTED, ContractStatus.UNDER_REVIEW, ContractStatus.CLARIFICATION_REQUESTED},
               ContractStatus.REJECTED),
    "REQUEST_CLARIFICATION": ({ContractStatus.SUBMITTED, ContractStatus.UNDER_REVIEW},
                              ContractStatus.CLARIFICATION_REQUESTED),
}


@router.post("/{contract_id}/review", response_model=ContractRead)
def review_contract(
    contract_id: uuid.UUID, payload: ContractReview, admin: RequireAdmin, db: Annotated[Session, Depends(get_db)],
):
    contract = _get_or_404(db, contract_id, admin)
    allowed_from, to_status = REVIEW_TRANSITIONS[payload.action]
    if contract.status not in allowed_from:
        raise HTTPException(status_code=400, detail=f"Can't {payload.action.lower().replace('_', ' ')} a contract that is {contract.status.value}")
    if payload.action in {"REJECT", "REQUEST_CLARIFICATION"} and not (payload.note or "").strip():
        raise HTTPException(status_code=400, detail="Write a note for the contractor explaining why")

    old = {"status": contract.status.value, "fare_per_trip": float(contract.fare_per_trip) if contract.fare_per_trip is not None else None}
    contract.status = to_status
    if payload.note is not None:
        contract.review_note = payload.note
    if payload.fare_per_trip is not None:
        contract.fare_per_trip = payload.fare_per_trip
    if payload.royalty_payer is not None:
        contract.royalty_payer = payload.royalty_payer
    if payload.supplier_id is not None:
        contract.supplier_id = payload.supplier_id
    if payload.admin_notes is not None:
        contract.admin_notes = payload.admin_notes
    contract.reviewed_at = datetime.now(timezone.utc)
    contract.reviewed_by = admin.id
    log_action(db, admin.id, "REVIEW", "contract", str(contract.id), old,
               {"status": to_status.value, "fare_per_trip": float(contract.fare_per_trip) if contract.fare_per_trip is not None else None},
               description=payload.note)

    messages = {
        "START_REVIEW": "HDMC is reviewing your contract",
        "APPROVE": "Your contract was approved",
        "REJECT": "Your contract was not approved",
        "REQUEST_CLARIFICATION": "HDMC needs more information about your contract",
    }
    body = payload.note
    if payload.action == "APPROVE" and contract.fare_per_trip is not None:
        body = f"Quoted fare: Rs. {float(contract.fare_per_trip):,.0f} per dumper" + (f" · {payload.note}" if payload.note else "")
    notify(db, contractor_user_ids(db, contract.contractor_id),
           f"{contract.contract_number}: {messages[payload.action]}", body, link="/contracts", category="contract")
    db.commit()
    return _read(_get_or_404(db, contract_id, admin), admin)


@router.post("/{contract_id}/cancel", response_model=ContractRead)
def cancel_contract(contract_id: uuid.UUID, current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    contract = _get_or_404(db, contract_id, current_user)
    if current_user.role == UserRole.CONTRACTOR:
        if contract.status not in CONTRACTOR_EDITABLE_STATUSES | {ContractStatus.UNDER_REVIEW, ContractStatus.APPROVED}:
            raise HTTPException(status_code=400, detail="Contact Jeevay Rana Brothers to cancel a contract that is already being dispatched")
    elif current_user.role != UserRole.SUPER_ADMIN:
        raise HTTPException(status_code=403, detail="Not authorized")
    active = db.query(Trip.id).filter(
        Trip.contract_id == contract.id, Trip.deleted_at.is_(None),
        Trip.trip_status.notin_([TripStatus.CANCELLED, TripStatus.COMPLETED, TripStatus.PAID]),
    ).first()
    if active:
        raise HTTPException(status_code=400, detail="Cancel or finish the contract's active trips first")
    old = contract.status.value
    contract.status = ContractStatus.CANCELLED
    for offer in contract.offers:
        if offer.status in {OfferStatus.OPEN, OfferStatus.PARTIALLY_ALLOCATED, OfferStatus.FULLY_ALLOCATED}:
            offer.status = OfferStatus.CANCELLED
    log_action(db, current_user.id, "STATUS_CHANGE", "contract", str(contract.id), old, "CANCELLED")
    if current_user.role == UserRole.CONTRACTOR:
        notify(db, admin_user_ids(db), f"Contract {contract.contract_number} cancelled by contractor", link="/contracts")
    else:
        notify(db, contractor_user_ids(db, contract.contractor_id), f"Contract {contract.contract_number} was cancelled",
               link="/contracts", category="contract")
    db.commit()
    return _read(_get_or_404(db, contract_id, current_user), current_user)


@router.get("/{contract_id}/history")
def contract_history(contract_id: uuid.UUID, current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    """Status timeline. Contractors see their contract's status changes only,
    never internal offer/dispatch entries."""
    from app.models.audit_log import AuditLog

    _get_or_404(db, contract_id, current_user)
    q = db.query(AuditLog).filter(AuditLog.entity == "contract", AuditLog.entity_id == str(contract_id))
    if current_user.role == UserRole.CONTRACTOR:
        q = q.filter(AuditLog.action.in_(["CREATE", "STATUS_CHANGE"]))
    logs = q.order_by(AuditLog.created_at.asc()).all()
    return [
        {
            "id": str(l.id), "action": l.action, "old_value": l.old_value, "new_value": l.new_value,
            "description": l.description if current_user.role == UserRole.SUPER_ADMIN or l.action != "REVIEW" else None,
            "user_name": (l.user.full_name if l.user else None) if current_user.role == UserRole.SUPER_ADMIN else None,
            "created_at": l.created_at,
        }
        for l in logs
    ]


@router.delete("/{contract_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_contract_endpoint(contract_id: uuid.UUID, _admin: RequireAdmin, db: Annotated[Session, Depends(get_db)]):
    contract = _get_or_404(db, contract_id, _admin)
    soft_delete_contract(db, contract)
    log_action(db, _admin.id, "DELETE", "contract", str(contract.id))
    db.commit()
