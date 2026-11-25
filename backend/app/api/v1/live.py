"""GET /live — the cheap "has anything changed?" check open screens poll."""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser
from app.core.live import get_version
from app.database import get_db
from app.models.notification import Notification

router = APIRouter(prefix="/live", tags=["Live updates"])


@router.get("")
def live_status(current_user: CurrentUser, db: Annotated[Session, Depends(get_db)], response: Response):
    response.headers["Cache-Control"] = "no-store"
    unread = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id, Notification.is_read == False)  # noqa: E712
        .count()
    )
    return {"version": get_version(), "unread_count": unread}
