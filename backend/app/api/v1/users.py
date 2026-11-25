"""User management and access-request approval (SUPER_ADMIN only, except
the self-service /me endpoints)."""
import uuid
from datetime import datetime, timezone
from typing import Annotated, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import ApprovalStatus, User, UserRole
from app.schemas.user import (
    ApproveUserRequest, RejectUserRequest, UserCreate, UserUpdate, UserRead,
    UserPasswordUpdate, UserSelfUpdate,
)
from app.auth.password import hash_password, verify_password
from app.auth.jwt import revoke_all_sessions
from app.api.deps import CurrentUser, RequireAdmin
from app.core.pagination import PaginatedResponse, paginate_query
from app.services.notification_service import notify
from app.services.user_service import EMAIL_USED_MESSAGE, approve_user, email_taken, profile_link
from app.utils.validation import password_problem
from app.utils.audit import log_action

router = APIRouter(prefix="/users", tags=["Users"])


def _read(db: Session, user: User) -> UserRead:
    out = UserRead.model_validate(user)
    out.profile = profile_link(db, user)
    return out


def _get(db: Session, user_id: uuid.UUID) -> User:
    user = db.query(User).filter(User.id == user_id, User.deleted_at.is_(None)).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


def _active_admin_count(db: Session) -> int:
    return db.query(User).filter(
        User.role == UserRole.SUPER_ADMIN, User.is_active == True, User.deleted_at.is_(None)  # noqa: E712
    ).count()


@router.get("/", response_model=PaginatedResponse[UserRead])
def list_users(
    _admin: RequireAdmin,
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    approval_status: Optional[ApprovalStatus] = None,
    role: Optional[UserRole] = None,
    search: Optional[str] = None,
):
    q = db.query(User).filter(User.deleted_at.is_(None))
    if approval_status:
        q = q.filter(User.approval_status == approval_status)
    if role:
        q = q.filter(User.role == role)
    if search:
        q = q.filter(or_(User.email.ilike(f"%{search}%"), User.full_name.ilike(f"%{search}%"),
                         User.organization_name.ilike(f"%{search}%")))
    order = User.created_at.desc() if approval_status == ApprovalStatus.PENDING else User.email
    items, total = paginate_query(q.order_by(order), page, page_size)
    return PaginatedResponse(items=[_read(db, u) for u in items], total=total, page=page, page_size=page_size)


@router.post("/", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    _admin: RequireAdmin,
    db: Annotated[Session, Depends(get_db)],
):
    if email_taken(db, payload.email):
        raise HTTPException(status_code=400, detail=EMAIL_USED_MESSAGE)
    problem = password_problem(payload.password, email=payload.email, name=payload.full_name)
    if problem:
        raise HTTPException(status_code=400, detail=problem)
    user = User(
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        phone=payload.phone,
        role=payload.role,
        approval_status=ApprovalStatus.APPROVED,
        email_verified_at=datetime.now(timezone.utc),  # created by HDMC
    )
    db.add(user)
    db.flush()
    log_action(db, _admin.id, "CREATE", "user", str(user.id), None, {"email": user.email, "role": user.role.value})
    db.commit()
    db.refresh(user)
    return _read(db, user)


@router.get("/{user_id}", response_model=UserRead)
def get_user(user_id: uuid.UUID, _admin: RequireAdmin, db: Annotated[Session, Depends(get_db)]):
    return _read(db, _get(db, user_id))


@router.patch("/me", response_model=UserRead)
def update_own_profile(
    payload: UserSelfUpdate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    """Self-profile update — name/phone only. Role, email, and is_active can only
    be changed by a SUPER_ADMIN via PATCH /users/{id}."""
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(current_user, field, value)
    db.commit()
    db.refresh(current_user)
    return _read(db, current_user)


@router.patch("/{user_id}", response_model=UserRead)
def update_user(
    user_id: uuid.UUID,
    payload: UserUpdate,
    _admin: RequireAdmin,
    db: Annotated[Session, Depends(get_db)],
):
    user = _get(db, user_id)
    data = payload.model_dump(exclude_unset=True)
    removing_admin = user.role == UserRole.SUPER_ADMIN and (
        data.get("is_active") is False or ("role" in data and data["role"] != UserRole.SUPER_ADMIN)
    )
    if user.id == _admin.id and removing_admin:
        raise HTTPException(status_code=400, detail="You can't deactivate or demote your own admin account")
    if removing_admin and _active_admin_count(db) <= 1:
        raise HTTPException(status_code=400, detail="At least one active HDMC administrator must remain")
    if data.get("is_active") and user.approval_status != ApprovalStatus.APPROVED:
        raise HTTPException(status_code=400, detail="Approve this access request (and link the account) instead")

    new_password = data.pop("password", None)
    if new_password:
        problem = password_problem(new_password, email=user.email, name=user.full_name)
        if problem:
            raise HTTPException(status_code=400, detail=problem)
        user.password_hash = hash_password(new_password)
        revoke_all_sessions(user)  # the person must sign in with the new password
        log_action(db, _admin.id, "RESET_PASSWORD", "user", str(user.id))
    old = {"role": user.role.value, "is_active": user.is_active}
    for field, value in data.items():
        setattr(user, field, value)
    if "role" in data or "is_active" in data:
        log_action(db, _admin.id, "UPDATE", "user", str(user.id), old, {"role": user.role.value, "is_active": user.is_active})
    db.commit()
    db.refresh(user)
    return _read(db, user)


@router.post("/{user_id}/approve", response_model=UserRead)
def approve(user_id: uuid.UUID, payload: ApproveUserRequest, admin: RequireAdmin, db: Annotated[Session, Depends(get_db)]):
    """Approve an access request — or re-assign the role / linked entity of an
    existing user. Only an administrator can ever grant SUPER_ADMIN."""
    user = _get(db, user_id)
    was_pending = user.approval_status != ApprovalStatus.APPROVED
    if user.id == admin.id and payload.role != UserRole.SUPER_ADMIN:
        raise HTTPException(status_code=400, detail="You can't change your own admin role")
    if user.role == UserRole.SUPER_ADMIN and payload.role != UserRole.SUPER_ADMIN and _active_admin_count(db) <= 1:
        raise HTTPException(status_code=400, detail="At least one active HDMC administrator must remain")
    from app.services.email_service import email_enabled
    if was_pending and email_enabled() and user.email_verified_at is None:
        raise HTTPException(status_code=400, detail="This person has not verified their email yet (6-digit code). Ask them to check their inbox.")
    approve_user(db, admin, user, payload)
    if was_pending:
        notify(db, [user.id], "Welcome to HDMC — your access was approved",
               f"Role: {payload.role.value.replace('_', ' ').title()}", link="/dashboard", category="access")
    db.commit()
    db.refresh(user)
    return _read(db, user)


@router.post("/{user_id}/reject", response_model=UserRead)
def reject(user_id: uuid.UUID, payload: RejectUserRequest, admin: RequireAdmin, db: Annotated[Session, Depends(get_db)]):
    user = _get(db, user_id)
    if user.approval_status != ApprovalStatus.PENDING:
        raise HTTPException(status_code=400, detail="Only pending requests can be rejected; deactivate approved users instead")
    user.approval_status = ApprovalStatus.REJECTED
    user.rejection_reason = payload.reason
    user.is_active = False
    log_action(db, admin.id, "REJECT", "user", str(user.id), "PENDING", "REJECTED", description=payload.reason)
    db.commit()
    db.refresh(user)
    return _read(db, user)


@router.post("/me/change-password")
def change_password(
    payload: UserPasswordUpdate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    response: Response,
):
    """Change your password. Every other device is signed out; this one gets
    a fresh session (returned access token + new refresh cookie)."""
    from app.core import security as sec
    locked = "Too many wrong attempts. Please try again in {minutes} min."
    sec.check_blocked("chpw", str(current_user.id), locked)
    if not verify_password(payload.current_password, current_user.password_hash):
        sec.record_attempt("chpw", str(current_user.id), 5, 900, 900)
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    problem = password_problem(payload.new_password, email=current_user.email, name=current_user.full_name)
    if problem:
        raise HTTPException(status_code=400, detail=problem)
    if payload.new_password == payload.current_password:
        raise HTTPException(status_code=400, detail="New password must be different from your old password")
    current_user.password_hash = hash_password(payload.new_password)
    revoke_all_sessions(current_user)
    log_action(db, current_user.id, "CHANGE_PASSWORD", "user", str(current_user.id))
    db.commit()
    from app.api.v1.auth import _set_refresh_cookie
    from app.auth.refresh import issue_token_pair
    access, refresh_id = issue_token_pair(current_user)
    _set_refresh_cookie(response, refresh_id)
    return {"access_token": access, "token_type": "bearer"}
