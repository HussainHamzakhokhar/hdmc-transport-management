"""The signed-in user's in-app notifications (bell icon)."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser
from app.database import get_db
from app.models.notification import Notification

router = APIRouter(prefix="/notifications", tags=["Notifications"])


class NotificationRead(BaseModel):
    id: uuid.UUID
    title: str
    body: Optional[str] = None
    link: Optional[str] = None
    category: Optional[str] = None
    is_read: bool
    created_at: datetime

    model_config = {"from_attributes": True}


@router.get("")
def list_notifications(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    limit: int = Query(30, ge=1, le=100),
    unread_only: bool = False,
):
    q = db.query(Notification).filter(Notification.user_id == current_user.id)
    unread = q.filter(Notification.is_read == False).count()  # noqa: E712
    if unread_only:
        q = q.filter(Notification.is_read == False)  # noqa: E712
    items = q.order_by(Notification.created_at.desc()).limit(limit).all()
    return {"unread_count": unread, "items": [NotificationRead.model_validate(n) for n in items]}


@router.post("/{notification_id}/read", status_code=204)
def mark_read(notification_id: uuid.UUID, current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    n = db.query(Notification).filter(
        Notification.id == notification_id, Notification.user_id == current_user.id
    ).first()
    if not n:
        raise HTTPException(status_code=404, detail="Notification not found")
    n.is_read = True
    db.commit()


@router.post("/read-all", status_code=204)
def mark_all_read(current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    db.query(Notification).filter(
        Notification.user_id == current_user.id, Notification.is_read == False  # noqa: E712
    ).update({"is_read": True})
    db.commit()
