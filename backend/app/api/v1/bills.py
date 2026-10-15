"""Bills / pay orders — consolidated payables & receivables with the
paid / not-paid tick mark (admin), and each party's own view of its bills."""
from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated, Literal, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, RequireAdmin
from app.database import get_db
from app.models.payment import PaymentMethod
from app.services.billing_service import list_bills, set_bill_paid, summarize

router = APIRouter(prefix="/bills", tags=["Bills"])


class MarkPaidRequest(BaseModel):
    bill_type: Literal["TRANSPORTER", "FUEL", "ROYALTY", "MATERIAL", "CONTRACTOR"]
    ref_id: uuid.UUID
    paid: bool = True
    reference_number: Optional[str] = None
    payment_method: Optional[PaymentMethod] = None


@router.get("")
def get_bills(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    bill_type: Optional[str] = None,
    status: Optional[Literal["PAID", "PARTIAL", "PENDING", "UNPAID"]] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    limit: int = Query(500, ge=1, le=2000),
):
    rows = list_bills(db, current_user, bill_type=bill_type, status=status, date_from=date_from, date_to=date_to)
    return {"summary": summarize(rows), "items": rows[:limit], "total": len(rows)}


@router.post("/mark-paid")
def mark_paid(payload: MarkPaidRequest, admin: RequireAdmin, db: Annotated[Session, Depends(get_db)]):
    set_bill_paid(
        db, admin, payload.bill_type, payload.ref_id, paid=payload.paid,
        reference_number=payload.reference_number, payment_method=payload.payment_method,
    )
    db.commit()
    return {"ok": True}
