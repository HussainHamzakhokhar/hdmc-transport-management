"""Google ID-token verification and the short-lived sign-up token.

Google only proves *who* someone is. It never grants a Jeevay Rana Brothers role: a person
without an approved Jeevay Rana Brothers account is sent to the access-request form."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

import httpx
import jwt
from jwt import PyJWTError as JWTError

from app.config import settings

GOOGLE_ISSUERS = {"accounts.google.com", "https://accounts.google.com"}
SIGNUP_TOKEN_TYPE = "google_signup"


class GoogleAuthError(Exception):
    pass


def verify_google_id_token(credential: str) -> dict:
    """Validate a Google Identity Services credential (ID token) with Google
    and return {sub, email, name}. Raises GoogleAuthError."""
    if not settings.GOOGLE_CLIENT_ID:
        raise GoogleAuthError("Google sign-in is not configured")
    try:
        resp = httpx.get("https://oauth2.googleapis.com/tokeninfo", params={"id_token": credential}, timeout=10)
    except httpx.HTTPError as exc:
        raise GoogleAuthError("Could not reach Google to verify sign-in") from exc
    if resp.status_code != 200:
        raise GoogleAuthError("Invalid Google sign-in")
    info = resp.json()
    if info.get("aud") != settings.GOOGLE_CLIENT_ID:
        raise GoogleAuthError("Google sign-in was issued for a different app")
    if info.get("iss") not in GOOGLE_ISSUERS:
        raise GoogleAuthError("Invalid Google issuer")
    if str(info.get("email_verified")).lower() != "true" or not info.get("email"):
        raise GoogleAuthError("Your Google email address is not verified")
    try:
        if int(info.get("exp", 0)) < datetime.now(timezone.utc).timestamp():
            raise GoogleAuthError("Google sign-in expired, try again")
    except (TypeError, ValueError) as exc:
        raise GoogleAuthError("Invalid Google sign-in") from exc
    return {"sub": info["sub"], "email": info["email"].lower(), "name": info.get("name") or info["email"]}


def create_signup_token(identity: dict) -> str:
    """Carries a verified Google identity from /auth/google to /auth/register
    (30 min). Typed so it can never be used as an access token."""
    return jwt.encode(
        {
            "typ": SIGNUP_TOKEN_TYPE,
            "gsub": identity["sub"],
            "email": identity["email"],
            "name": identity["name"],
            "exp": datetime.now(timezone.utc) + timedelta(minutes=30),
        },
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )


def read_signup_token(token: str) -> Optional[dict]:
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except JWTError:
        return None
    if payload.get("typ") != SIGNUP_TOKEN_TYPE:
        return None
    return {"sub": payload["gsub"], "email": payload["email"], "name": payload["name"]}
