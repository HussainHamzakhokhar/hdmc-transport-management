"""Audit log repository."""
from __future__ import annotations

from typing import List, Optional

from sqlalchemy.orm import Session, joinedload

from app.core.pagination import paginate_query
from app.models.audit_log import AuditLog
from app.models.user import User


def list_audit_logs(
    db: Session,
    *,
    requesting_user: User,
    page: int = 1,
    page_size: int = 20,
    entity: Optional[str] = None,
    entity_id: Optional[str] = None,
) -> tuple[List[AuditLog], int]:
    q = db.query(AuditLog).options(joinedload(AuditLog.user)).order_by(AuditLog.created_at.desc())
    if entity:
        q = q.filter(AuditLog.entity == entity)
    if entity_id:
        q = q.filter(AuditLog.entity_id == entity_id)
    return paginate_query(q, page, page_size)
