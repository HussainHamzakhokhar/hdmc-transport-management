"""Reports — 14 types with Celery export jobs."""
from __future__ import annotations

from datetime import date
from typing import Annotated, Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, RequireAdmin
from app.core.redis_client import cache_get
from app.database import get_db
from app.services.report_service import REPORT_TYPES, run_report
from app.tasks.report_tasks import queue_export_job

router = APIRouter(prefix="/reports", tags=["Reports"])

# Reports expose transporter fares, commission and fuel — internal to Jeevay Rana Brothers and
# the transporter. Other roles export their own dashboard (/dashboard/export).
REPORT_ROLES = {"SUPER_ADMIN", "ADDA_MANAGER", "DUMPER_OWNER"}


def _report_role(user) -> None:
    if user.role.value not in REPORT_ROLES:
        raise HTTPException(status_code=404, detail="Not found")


class ExportJobResponse(BaseModel):
    job_id: str
    status: str


def _enrich_export_job(job_id: str, data: dict) -> dict:
    if data.get("status") == "completed" and not data.get("download_url"):
        data = {**data, "download_url": f"/api/v1/reports/export-jobs/{job_id}/download"}
    return data


@router.get("/types")
def list_report_types():
    return {"types": REPORT_TYPES}


@router.get("/{report_type}")
def report_preview(
    report_type: str,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    contractor_id: Optional[str] = Query(None),
    adda_id: Optional[str] = Query(None),
):
    _report_role(current_user)
    if report_type not in REPORT_TYPES:
        return {"error": "Unknown report type"}
    filters: Dict[str, Any] = {
        "date_from": date_from,
        "date_to": date_to,
        "contractor_id": contractor_id,
        "adda_id": adda_id,
    }
    return run_report(db, report_type, requesting_user=current_user, filters=filters)


def _own_job_or_404(data: Optional[dict], current_user) -> dict:
    """Job cache entries are scoped to the user who queued them — anyone else
    (including a guessed/observed job_id) gets a 404, never the payload."""
    from app.models.user import UserRole

    if not data:
        raise HTTPException(status_code=404, detail="Export job not found")
    owner_id = data.get("requesting_user_id")
    if current_user.role != UserRole.SUPER_ADMIN and owner_id != str(current_user.id):
        raise HTTPException(status_code=404, detail="Export job not found")
    return data


@router.post("/{report_type}/export", response_model=ExportJobResponse)
def export_report(
    report_type: str,
    current_user: CurrentUser,
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    contractor_id: Optional[str] = Query(None),
    adda_id: Optional[str] = Query(None),
):
    _report_role(current_user)
    if report_type not in REPORT_TYPES:
        return ExportJobResponse(job_id="", status="unknown_type")
    job_id = queue_export_job(
        {
            "report_type": report_type,
            "date_from": date_from.isoformat() if date_from else None,
            "date_to": date_to.isoformat() if date_to else None,
            "contractor_id": contractor_id,
            "adda_id": adda_id,
        },
        requesting_user_id=str(current_user.id),
    )
    return ExportJobResponse(job_id=job_id, status="queued")


@router.get("/export-jobs/{job_id}")
def export_job_status(job_id: str, current_user: CurrentUser):
    data = _own_job_or_404(cache_get(f"export_job:{job_id}"), current_user)
    return _enrich_export_job(job_id, data)


@router.get("/export-jobs/{job_id}/download")
def download_export_job(job_id: str, current_user: CurrentUser):
    import base64
    from fastapi.responses import StreamingResponse
    import io

    data = _own_job_or_404(cache_get(f"export_job:{job_id}"), current_user)
    if data.get("status") != "completed":
        raise HTTPException(status_code=404, detail="Export job not ready")
    payload = data.get("data_b64")
    if not payload:
        raise HTTPException(status_code=404, detail="Export file not found")
    content = base64.b64decode(payload)
    filename = data.get("filename") or f"HDMC_Report_{date.today().isoformat()}.xlsx"
    return StreamingResponse(
        io.BytesIO(content),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# Legacy sync export
@router.get("/trips/excel")
def export_trips_excel_legacy(
    _admin: RequireAdmin,
    db: Annotated[Session, Depends(get_db)],
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
):
    from fastapi.responses import StreamingResponse
    from app.services.excel_service import generate_trip_report_excel
    buffer = generate_trip_report_excel(db, date_from=date_from, date_to=date_to)
    filename = f"HDMC_Trip_Report_{date.today().isoformat()}.xlsx"
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
