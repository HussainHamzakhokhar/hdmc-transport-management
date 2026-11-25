"""API dependency injection helpers."""
import uuid
from typing import Annotated
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.auth.jwt import decode_access_token, sessions_revoked
from app.models.user import ApprovalStatus, User, UserRole

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    token_data = decode_access_token(token)
    if token_data is None:
        raise credentials_exception

    try:
        user_uuid = uuid.UUID(token_data.user_id)
    except (ValueError, TypeError):
        raise credentials_exception

    user = db.query(User).filter(User.id == user_uuid).first()
    if user is None:
        raise credentials_exception
    if sessions_revoked(user, token_data.issued_at):
        raise credentials_exception  # signed in before a password change
    if not user.is_active or user.deleted_at is not None or user.approval_status != ApprovalStatus.APPROVED:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled",
        )
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_role(*roles: UserRole):
    """Factory that returns a dependency requiring at least one of the listed roles."""
    def _check(current_user: CurrentUser) -> User:
        if current_user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Operation requires role: {[r.value for r in roles]}",
            )
        return current_user
    return _check


def require_admin(current_user: CurrentUser) -> User:
    """Shorthand: only SUPER_ADMIN can proceed."""
    if current_user.role != UserRole.SUPER_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Super admin access required",
        )
    return current_user


RequireAdmin = Annotated[User, Depends(require_admin)]


def forbid_roles(user: User, *roles: UserRole) -> None:
    """Hide an endpoint's data from roles that may see the trip but not this
    part of it (404, so the record's existence isn't confirmed)."""
    if user.role in roles:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
