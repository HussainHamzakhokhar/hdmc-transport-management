"""JWT token creation and validation."""
from datetime import datetime, timedelta, timezone
from typing import Optional
import jwt
from jwt import PyJWTError as JWTError

from app.config import settings
from app.schemas.auth import TokenData


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    now = datetime.now(timezone.utc)
    expire = now + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire, "iat": int(now.timestamp()), "typ": "access"})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> Optional[TokenData]:
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM],
            options={"require": ["exp", "sub"]},
        )
        if payload.get("typ") != "access":
            return None  # e.g. a Google sign-up token is never a session
        user_id: str = payload.get("sub")
        role: str = payload.get("role")
        if user_id is None:
            return None
        return TokenData(user_id=user_id, role=role, issued_at=int(payload.get("iat") or 0))
    except JWTError:
        return None


def sessions_revoked(user, issued_at: int) -> bool:
    """True if a token issued at `issued_at` (unix seconds) predates the
    user's last password change / forced sign-out."""
    after = getattr(user, "tokens_valid_after", None)
    if after is None:
        return False
    if after.tzinfo is None:  # SQLite drops the timezone
        after = after.replace(tzinfo=timezone.utc)
    return issued_at < int(after.timestamp())


def revoke_all_sessions(user) -> None:
    """Sign the user out everywhere (call before db.commit())."""
    user.tokens_valid_after = datetime.now(timezone.utc).replace(microsecond=0)
