"""Background report export tasks."""
from __future__ import annotations

import base64
import os
import uuid
from datetime import date
from typing import Any, Dict, Optional

from app.celery_app import celery_app
from app.core.redis_client import cache_set
from app.database import SessionLocal
from app.services.excel_service import generate_report_excel

# Vercel serverless functions have no persistent process to run a Celery
# worker in — Vercel sets this env var on every deployed function, so we
# detect it and run the export inline instead of enqueuing it to a worker
# that will never exist. Docker Compose (which does run a worker) is
# unaffected — VERCEL is unset there, so the normal .delay() path is used.
ON_VERCEL = bool(os.environ.get("VERCEL"))


@celery_app.task(bind=True, name="reports.export_trips_excel")
def export_trips_excel_task(
    self,
    job_id: str,
    filters: Optional[Dict[str, Any]] = None,
    requesting_user_id: Optional[str] = None,
) -> str:
    """Generate Excel report and store job result in Redis, scoped to the
    requesting user's tenant exactly like the synchronous preview endpoint."""
    cache_set(
        f"export_job:{job_id}",
        {"status": "processing", "requesting_user_id": requesting_user_id},
        ttl_seconds=3600,
    )
    db = SessionLocal()
    try:
        from app.models.user import User

        f = filters or {}
        report_type = f.get("report_type", "complete-financial")
        requesting_user = (
            db.query(User).filter(User.id == requesting_user_id).first()
            if requesting_user_id else None
        )
        buffer = generate_report_excel(
            db,
            report_type,
            requesting_user=requesting_user,
            date_from=f.get("date_from"),
            date_to=f.get("date_to"),
            contractor_id=f.get("contractor_id"),
            adda_id=f.get("adda_id"),
            trip_status=f.get("trip_status"),
        )
        encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
        filename = f"HDMC_{report_type}_{date.today().isoformat()}.xlsx"
        download_url = f"/api/v1/reports/export-jobs/{job_id}/download"
        cache_set(
            f"export_job:{job_id}",
            {
                "status": "completed",
                "report_type": report_type,
                "filename": filename,
                "download_url": download_url,
                "data_b64": encoded,
                "requesting_user_id": requesting_user_id,
            },
            ttl_seconds=3600,
        )
        return job_id
    except Exception as exc:
        cache_set(
            f"export_job:{job_id}",
            {"status": "failed", "message": str(exc), "requesting_user_id": requesting_user_id},
            ttl_seconds=3600,
        )
        raise
    finally:
        db.close()


def queue_export_job(filters: Optional[Dict[str, Any]] = None, *, requesting_user_id: Optional[str] = None) -> str:
    job_id = str(uuid.uuid4())
    cache_set(
        f"export_job:{job_id}",
        {"status": "queued", "requesting_user_id": requesting_user_id},
        ttl_seconds=3600,
    )
    if ON_VERCEL:
        # No worker will ever consume a .delay()'d task here — run it in
        # this same request instead. The job_id/cache contract is unchanged
        # so the frontend's poll-then-download flow needs no special-casing;
        # its first poll just finds the job already completed.
        export_trips_excel_task(job_id, filters, requesting_user_id)
    else:
        export_trips_excel_task.delay(job_id, filters, requesting_user_id)
    return job_id
