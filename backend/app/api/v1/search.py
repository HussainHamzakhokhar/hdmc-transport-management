"""Global search endpoint."""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser
from app.core.scoping import apply_trip_scope
from app.database import get_db
from app.models.trip import Trip
from app.models.contractor import Contractor
from app.models.dumper import Dumper
from app.models.dumper_owner import DumperOwner
from app.repositories.dumper_repo import list_dumpers

router = APIRouter(prefix="/search", tags=["Search"])


@router.get("")
def global_search(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    q: str = Query(..., min_length=1),
):
    qtrip = apply_trip_scope(db.query(Trip), db, requesting_user=current_user)
    trips = (
        qtrip.outerjoin(Trip.dumper)
        .filter(or_(
            Trip.trip_number.ilike(f"%{q}%"),
            Trip.builty_number.ilike(f"%{q}%"),
            Trip.dispatch_code.ilike(f"%{q}%"),
            Dumper.vehicle_number.ilike(f"%{q}%"),
        ))
        .limit(10)
        .all()
    )

    results = [{"type": "trip", "id": str(t.id), "label": t.trip_number} for t in trips]

    dumpers, _ = list_dumpers(db, requesting_user=current_user, page=1, page_size=5, search=q)
    results += [{"type": "dumper", "id": str(d.id), "label": d.vehicle_number} for d in dumpers]

    if current_user.role.value == "SUPER_ADMIN":  # contractor identities stay with Jeevay Rana Brothers
        contractors = db.query(Contractor).filter(Contractor.name.ilike(f"%{q}%")).limit(5).all()
        results += [{"type": "contractor", "id": str(c.id), "label": c.name} for c in contractors]
    if current_user.role.value in ("SUPER_ADMIN", "ADDA_MANAGER"):
        owners = db.query(DumperOwner).filter(
            or_(DumperOwner.name.ilike(f"%{q}%"), DumperOwner.phone.ilike(f"%{q}%"))
        ).limit(5).all()
        results += [{"type": "dumper_owner", "id": str(o.id), "label": o.name} for o in owners]

    return {"results": results}
