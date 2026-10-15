"""Audit log read endpoint."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Any, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import RequireAdmin
from app.core.pagination import PaginatedResponse
from app.repositories.audit_repo import list_audit_logs
from app.database import get_db

router = APIRouter(prefix="/audit-logs", tags=["Audit Log"])


class AuditLogRead(BaseModel):
    id: uuid.UUID
    user_id: Optional[uuid.UUID] = None
    user_name: Optional[str] = None
    action: str
    entity: str
    entity_id: Optional[str] = None
    old_value: Optional[Any] = None
    new_value: Optional[Any] = None
    description: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}

    @classmethod
    def from_orm_log(cls, log) -> "AuditLogRead":
        data = cls.model_validate(log).model_dump()
        data["user_name"] = log.user.full_name if log.user else None
        return cls(**data)


@router.get("", response_model=PaginatedResponse[AuditLogRead])
def list_audit_logs_endpoint(
    _admin: RequireAdmin,
    db: Annotated[Session, Depends(get_db)],
    entity: Optional[str] = None,
    entity_id: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    items, total = list_audit_logs(
        db,
        requesting_user=_admin,
        page=page,
        page_size=page_size,
        entity=entity,
        entity_id=entity_id,
    )
    return PaginatedResponse(
        items=[AuditLogRead.from_orm_log(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
    )
