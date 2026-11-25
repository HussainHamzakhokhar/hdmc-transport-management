"""Auth endpoints — login, refresh, logout, password reset."""

import secrets
import uuid
from datetime import datetime, timezone
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.auth.password import hash_password, verify_password
from app.auth.refresh import REFRESH_COOKIE, issue_token_pair, revoke_refresh, rotate_refresh
from app.core.limiter import limiter
from app.core import security as sec
from app.auth.jwt import revoke_all_sessions, sessions_revoked
from app.auth.refresh import read_refresh
from app.core.redis_client import cache_get, cache_set
from app.models.user import ApprovalStatus, User, UserRole
from app.auth.google import GoogleAuthError, create_signup_token, read_signup_token, verify_google_id_token
from app.services.notification_service import admin_user_ids, notify
from app.models.contractor import Contractor, ContractorStatus
from app.schemas.auth import TokenResponse
from app.schemas.user import UserReadMe
from app.api.deps import CurrentUser
from app.utils.audit import log_action

from app.services.email_service import (
    check_verification_code, email_enabled, send_password_reset, send_verification_code,
)
from app.services.user_service import EMAIL_USED_MESSAGE, email_taken
from app.utils.validation import LongText, OptOrgName, OptPhone, PersonName, email_key, password_problem

router = APIRouter(prefix="/auth", tags=["Authentication"])


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str


# bcrypt hash of a random string: checked when the email is unknown so a
# wrong email takes as long as a wrong password.
_DUMMY_HASH = hash_password(secrets.token_urlsafe(16))

SELF_SIGNUP_ROLES = {
    UserRole.CONTRACTOR, UserRole.ADDA_MANAGER, UserRole.DUMPER_OWNER,
    UserRole.DRIVER, UserRole.MATERIAL_PROVIDER, UserRole.FUEL_PROVIDER,
}


class ContractorRegisterRequest(BaseModel):
    """Access request. Kept under its old name — it now serves every role
    except SUPER_ADMIN, which only an existing administrator can grant."""
    full_name: PersonName
    company_name: OptOrgName = None  # organisation: company / adda / pump / plant
    email: Optional[EmailStr] = None
    phone: OptPhone = None
    password: Optional[str] = None
    requested_role: UserRole = UserRole.CONTRACTOR
    details: LongText = None  # city, location, CNIC, vehicle count…
    google_signup_token: Optional[str] = None


class GoogleLoginRequest(BaseModel):
    credential: str


class GoogleLoginResponse(BaseModel):
    status: str  # "ok" | "registration_required"
    access_token: Optional[str] = None
    token_type: str = "bearer"
    signup_token: Optional[str] = None
    email: Optional[str] = None
    full_name: Optional[str] = None


class RegisterResponse(BaseModel):
    message: str
    verification_required: bool = False
    email: Optional[str] = None


class VerifyEmailRequest(BaseModel):
    email: EmailStr
    code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class ResendCodeRequest(BaseModel):
    email: EmailStr


def _set_refresh_cookie(response: Response, refresh_id: str) -> None:
    # Frontend and backend are deployed as separate Vercel projects (different
    # origins), so the refresh cookie must be usable cross-site — SameSite=Lax
    # is not sent on cross-origin fetch/XHR at all, only Lax's exempted
    # top-level navigations. SameSite=None requires Secure=true, which is
    # only valid over HTTPS, so it's tied to COOKIE_SECURE (false only for
    # local http:// dev, where Lax is fine since same-origin).
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=refresh_id,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="none" if settings.COOKIE_SECURE else "lax",
        max_age=7 * 86400,
        path="/api/v1/auth",
    )


def _ensure_can_sign_in(user: User) -> None:
    if user.approval_status == ApprovalStatus.PENDING:
        raise HTTPException(status_code=403, detail="Your access request is waiting for HDMC administrator approval.")
    if user.approval_status == ApprovalStatus.REJECTED:
        raise HTTPException(status_code=403, detail="Your access request was not approved. Contact HDMC.")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Your account has been deactivated. Contact HDMC.")


@router.get("/config")
def auth_config():
    """Public sign-in options for the login screen."""
    return {"google_client_id": settings.GOOGLE_CLIENT_ID or None}


@router.post("/login", response_model=TokenResponse)
@limiter.limit("5/minute")
def login(
    request: Request,
    response: Response,
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    db: Annotated[Session, Depends(get_db)],
):
    ip = sec.client_ip(request)
    account = email_key(form_data.username) or form_data.username.strip().lower()
    sec.check_blocked("login-ip", ip, sec.LOCKED_MESSAGE)
    sec.check_blocked("login-acct", account, sec.LOCKED_MESSAGE)

    user = db.query(User).filter(User.email == form_data.username.strip().lower(), User.deleted_at.is_(None)).first()
    if user is None:  # e.g. "a.b@gmail.com" typed for an account saved as "ab@gmail.com"
        user = db.query(User).filter(User.email_key == email_key(form_data.username), User.deleted_at.is_(None)).first()
    # Always run bcrypt, so the response time doesn't reveal whether the email exists.
    ok = verify_password(form_data.password, user.password_hash if user else _DUMMY_HASH)
    if not user or not ok:
        sec.record_attempt("login-acct", account, sec.LOGIN_ACCOUNT_LIMIT, sec.LOGIN_WINDOW, sec.LOGIN_LOCK)
        sec.record_attempt("login-ip", ip, sec.LOGIN_IP_LIMIT, sec.LOGIN_WINDOW, sec.LOGIN_LOCK)
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    sec.clear("login-acct", account)
    _ensure_can_sign_in(user)

    user.last_login_at = datetime.now(timezone.utc)
    db.commit()

    access, refresh_id = issue_token_pair(user)
    _set_refresh_cookie(response, refresh_id)
    return TokenResponse(access_token=access)


@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("3/minute")
def register_contractor(
    request: Request,
    payload: ContractorRegisterRequest,
    db: Annotated[Session, Depends(get_db)],
):
    """Public access request for Contractors, Adda Managers, Dumper Owners,
    Drivers, Material Providers and Fuel Providers. The account stays inactive
    and PENDING until a SUPER_ADMIN approves it, confirms the role and links
    it to its Adda / owner / station / source."""
    sec.hit(request, "register-ip", 10, 3600, "Too many sign-ups from this network. Please try again in {minutes} min.")
    if payload.requested_role not in SELF_SIGNUP_ROLES:
        raise HTTPException(status_code=400, detail="This role can't be requested")

    google = None
    if payload.google_signup_token:
        google = read_signup_token(payload.google_signup_token)
        if google is None:
            raise HTTPException(status_code=400, detail="Google sign-up expired — sign in with Google again")
        email = google["email"]
        password_hash = hash_password(secrets.token_urlsafe(32))  # Google-only: no usable password
        if payload.password:
            problem = password_problem(payload.password, email=email, name=payload.full_name)
            if problem:
                raise HTTPException(status_code=400, detail=problem)
            password_hash = hash_password(payload.password)
    else:
        if not payload.email or not payload.password:
            raise HTTPException(status_code=400, detail="Email and password are required")
        email = payload.email.lower()
        problem = password_problem(payload.password, email=email, name=payload.full_name)
        if problem:
            raise HTTPException(status_code=400, detail=problem)
        password_hash = hash_password(payload.password)

    if email_taken(db, email):
        raise HTTPException(status_code=400, detail=EMAIL_USED_MESSAGE)
    if google and db.query(User).filter(User.google_sub == google["sub"]).first():
        raise HTTPException(status_code=400, detail="This Google account is already registered")

    user = User(
        email=email,
        password_hash=password_hash,
        full_name=payload.full_name,
        phone=payload.phone,
        role=payload.requested_role,
        requested_role=payload.requested_role,
        approval_status=ApprovalStatus.PENDING,
        organization_name=payload.company_name,
        request_details=payload.details,
        google_sub=google["sub"] if google else None,
        email_verified_at=datetime.now(timezone.utc) if google else None,  # Google already verified it
        is_active=False,
    )
    db.add(user)
    db.flush()

    if payload.requested_role == UserRole.CONTRACTOR:
        db.add(Contractor(
            name=payload.company_name or payload.full_name,
            company_name=payload.company_name,
            contact_person=payload.full_name,
            phone=payload.phone,
            email=email,
            status=ContractorStatus.ACTIVE,
            user_id=user.id,
        ))
        db.flush()

    role_label = payload.requested_role.value.replace("_", " ").title()
    log_action(
        db, user.id, "CREATE", "user", str(user.id), None, "access-request",
        description=f"{role_label} access request" + (" via Google" if google else ""),
    )
    notify(
        db, admin_user_ids(db), f"New access request: {payload.full_name} ({role_label})",
        payload.company_name or email, link="/access-requests", category="access",
    )
    db.commit()
    if not google and email_enabled():
        send_verification_code(str(user.id), user.email, user.full_name)
        return RegisterResponse(
            message="We emailed you a 6-digit code. Enter it to confirm your email.",
            verification_required=True, email=user.email,
        )
    return RegisterResponse(message="Request received. An HDMC administrator will review it and approve your access.")


def _unverified_user(db: Session, email: str) -> Optional[User]:
    return db.query(User).filter(
        User.email_key == email_key(email), User.deleted_at.is_(None), User.email_verified_at.is_(None),
    ).first()


@router.post("/verify-email")
@limiter.limit("10/minute")
def verify_email(request: Request, payload: VerifyEmailRequest, db: Annotated[Session, Depends(get_db)]):
    """Confirm the sign-up email with the 6-digit code we sent."""
    ip = sec.client_ip(request)
    sec.check_blocked("verify-ip", ip, "Too many wrong codes. Please try again in {minutes} min.")
    user = _unverified_user(db, payload.email)
    if user is None:
        exists = db.query(User.id).filter(User.email_key == email_key(payload.email)).first()
        if exists:
            return {"message": "Email already verified. HDMC will review your request."}
        raise HTTPException(status_code=400, detail="Wrong or expired code")
    result = check_verification_code(str(user.id), payload.code)
    if result == "expired":
        raise HTTPException(status_code=400, detail="This code has expired — tap \"Send a new code\"")
    if result == "wrong":
        sec.record_attempt("verify-ip", ip, 20, 3600, 3600)
        raise HTTPException(status_code=400, detail="Wrong code — please check the email and try again")
    user.email_verified_at = datetime.now(timezone.utc)
    log_action(db, user.id, "VERIFY_EMAIL", "user", str(user.id))
    notify(db, admin_user_ids(db), f"Email verified: {user.full_name}", user.email,
           link="/access-requests", category="access")
    db.commit()
    return {"message": "Email verified. An HDMC administrator will review and approve your access."}


@router.post("/resend-code", status_code=202)
@limiter.limit("3/minute")
def resend_code(request: Request, payload: ResendCodeRequest, db: Annotated[Session, Depends(get_db)]):
    wait = "Too many codes requested. Please try again in {minutes} min."
    sec.hit(request, "resend-ip", 10, 3600, wait)
    sec.hit(request, "resend-acct", 5, 3600, wait, ident=email_key(payload.email))
    user = _unverified_user(db, payload.email)
    if user is not None and email_enabled():
        send_verification_code(str(user.id), user.email, user.full_name)
    return {"message": "If this email is waiting for verification, a new code was sent."}


@router.post("/google", response_model=GoogleLoginResponse)
@limiter.limit("10/minute")
def google_login(
    request: Request,
    response: Response,
    payload: GoogleLoginRequest,
    db: Annotated[Session, Depends(get_db)],
):
    ip = sec.client_ip(request)
    sec.check_blocked("google-ip", ip, "Too many failed Google sign-ins. Please try again in {minutes} min.")
    try:
        identity = verify_google_id_token(payload.credential)
    except GoogleAuthError as exc:
        sec.record_attempt("google-ip", ip, 20, 900, 900)
        raise HTTPException(status_code=401, detail=str(exc))

    user = db.query(User).filter(User.google_sub == identity["sub"], User.deleted_at.is_(None)).first()
    if user is None:
        user = db.query(User).filter(User.email == identity["email"], User.deleted_at.is_(None)).first()
        if user is not None and user.google_sub and user.google_sub != identity["sub"]:
            raise HTTPException(status_code=403, detail="This email is linked to a different Google account")
    if user is None:
        return GoogleLoginResponse(
            status="registration_required", signup_token=create_signup_token(identity),
            email=identity["email"], full_name=identity["name"],
        )

    _ensure_can_sign_in(user)
    if not user.google_sub:
        user.google_sub = identity["sub"]  # Google-verified email matches an existing account
        log_action(db, user.id, "LINK_GOOGLE", "user", str(user.id))
    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    access, refresh_id = issue_token_pair(user)
    _set_refresh_cookie(response, refresh_id)
    return GoogleLoginResponse(status="ok", access_token=access)


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
):
    refresh_id = request.cookies.get(REFRESH_COOKIE)
    if not refresh_id:
        raise HTTPException(status_code=401, detail="Refresh token missing")

    found = read_refresh(refresh_id)
    if not found:
        raise HTTPException(status_code=401, detail="Invalid refresh token")
    user_id, issued_at = found

    try:
        user = db.query(User).filter(User.id == uuid.UUID(user_id)).first()
    except ValueError:
        user = None
    if (not user or not user.is_active or user.deleted_at is not None
            or user.approval_status != ApprovalStatus.APPROVED or sessions_revoked(user, issued_at)):
        revoke_refresh(refresh_id)
        response.delete_cookie(REFRESH_COOKIE, path="/api/v1/auth")
        raise HTTPException(status_code=401, detail="Session expired — please sign in again")

    result = rotate_refresh(refresh_id, user.role.value)
    if not result:
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    access, new_refresh, _ = result
    _set_refresh_cookie(response, new_refresh)
    return TokenResponse(access_token=access)


@router.post("/logout", status_code=204)
def logout(response: Response, request: Request):
    refresh_id = request.cookies.get(REFRESH_COOKIE)
    if refresh_id:
        revoke_refresh(refresh_id)
    response.delete_cookie(REFRESH_COOKIE, path="/api/v1/auth")
    return None


@router.post("/forgot-password", status_code=202)
def forgot_password(request: Request, payload: ForgotPasswordRequest, db: Annotated[Session, Depends(get_db)]):
    wait = "Too many reset requests. Please try again in {minutes} min."
    sec.hit(request, "forgot-ip", 10, 3600, wait)
    sec.hit(request, "forgot-acct", 3, 3600, wait, ident=email_key(payload.email))
    user = db.query(User).filter(User.email_key == email_key(payload.email), User.deleted_at.is_(None)).first()
    if user and user.is_active:
        token = secrets.token_urlsafe(32)
        cache_set(f"reset:{token}", str(user.id), ttl_seconds=3600)
        send_password_reset(user.email, user.full_name, token)  # never log the token
    return {"message": "If the email exists, a reset link was sent"}


@router.post("/reset-password", status_code=204)
def reset_password(request: Request, payload: ResetPasswordRequest, db: Annotated[Session, Depends(get_db)]):
    ip = sec.client_ip(request)
    sec.check_blocked("reset-ip", ip, "Too many attempts. Please try again in {minutes} min.")
    user_id = cache_get(f"reset:{payload.token[:200]}")
    if not user_id:
        sec.record_attempt("reset-ip", ip, 20, 3600, 3600)
        raise HTTPException(status_code=400, detail="Invalid or expired reset token")
    user = db.query(User).filter(User.id == uuid.UUID(user_id)).first()
    if not user:
        raise HTTPException(status_code=400, detail="User not found")
    problem = password_problem(payload.new_password, email=user.email, name=user.full_name)
    if problem:
        raise HTTPException(status_code=400, detail=problem)
    if verify_password(payload.new_password, user.password_hash):
        raise HTTPException(status_code=400, detail="New password must be different from your old password")
    user.password_hash = hash_password(payload.new_password)
    revoke_all_sessions(user)  # whoever had the old password is signed out
    sec.clear("login-acct", user.email_key)
    log_action(db, user.id, "RESET_PASSWORD", "user", str(user.id))
    from app.core.redis_client import cache_delete
    cache_delete(f"reset:{payload.token[:200]}")  # single use
    db.commit()
    return None


@router.get("/me", response_model=UserReadMe)
def get_me(current_user: CurrentUser, db: Annotated[Session, Depends(get_db)]):
    from app.services.user_service import profile_link
    me = UserReadMe.model_validate(current_user)
    me.profile = profile_link(db, current_user)
    return me
