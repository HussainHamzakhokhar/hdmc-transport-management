"""Shared repository helpers — soft delete and active-only filtering."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional, Type, TypeVar

from sqlalchemy.orm import Query, Session

T = TypeVar("T")


def active_only(query: Query, model: Type) -> Query:
    """Exclude soft-deleted rows when the model supports deleted_at."""
    if hasattr(model, "deleted_at"):
        return query.filter(model.deleted_at.is_(None))
    return query


def soft_delete_entity(
    entity: Any,
    *,
    status_field: Optional[str] = "status",
    inactive_value: Any = None,
) -> None:
    """Mark entity as soft-deleted; set status INACTIVE when applicable."""
    entity.deleted_at = datetime.now(timezone.utc)
    if inactive_value is not None and status_field and hasattr(entity, status_field):
        setattr(entity, status_field, inactive_value)
    elif hasattr(entity, "is_active"):
        entity.is_active = False


def get_by_id_scoped(
    db: Session,
    model: Type[T],
    entity_id,
    *,
    visible: bool,
) -> Optional[T]:
    if not visible:
        return None
    q = active_only(db.query(model), model)
    return q.filter(model.id == entity_id).first()
