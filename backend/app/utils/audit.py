"""Audit log helper — same-transaction writes with JSON values."""
from __future__ import annotations

import enum
import json
import uuid
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog


def _default(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, enum.Enum):
        return value.value
    return str(value)


def _serialize(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, (int, float, bool)):
        return value
    if isinstance(value, str):
        try:
            return json.loads(value)
        except (json.JSONDecodeError, TypeError):
            return value
    # dicts/lists may hold Decimal / Enum / date values — make them JSON-safe
    return json.loads(json.dumps(value, default=_default))


def log_action(
    db: Session,
    user_id: Optional[uuid.UUID],
    action: str,
    entity: str,
    entity_id: Optional[str] = None,
    old_value: Any = None,
    new_value: Any = None,
    description: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> None:
    log = AuditLog(
        user_id=user_id,
        action=action,
        entity=entity,
        entity_id=entity_id,
        old_value=_serialize(old_value),
        new_value=_serialize(new_value),
        description=description,
        ip_address=ip_address,
    )
    db.add(log)
