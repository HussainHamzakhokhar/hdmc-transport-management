"""Outgoing email over SMTP (Gmail with an App Password works). Email is
optional: with no SMTP settings, email_enabled() is False and callers skip
the email step."""
from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
import smtplib
import ssl
from email.message import EmailMessage
from typing import Optional

from app.config import settings

log = logging.getLogger(__name__)

CODE_TTL_SECONDS = 15 * 60
MAX_CODE_ATTEMPTS = 5


def email_enabled() -> bool:
    return bool(settings.SMTP_HOST and settings.SMTP_USER and settings.SMTP_PASSWORD)


def send_email(to: str, subject: str, text: str, html: Optional[str] = None) -> bool:
    """Send one email. Returns False (and logs) instead of raising, so a mail
    outage never breaks sign-up — the user can ask for a new code."""
    if not email_enabled():
        return False
    msg = EmailMessage()
    msg["From"] = settings.SMTP_FROM or f"HDMC <{settings.SMTP_USER}>"
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(text)
    if html:
        msg.add_alternative(html, subtype="html")
    try:
        if settings.SMTP_PORT == 465:
            with smtplib.SMTP_SSL(settings.SMTP_HOST, 465, context=ssl.create_default_context(), timeout=15) as s:
                s.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                s.send_message(msg)
        else:
            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as s:
                s.starttls(context=ssl.create_default_context())
                s.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                s.send_message(msg)
        return True
    except Exception as exc:  # noqa: BLE001 — never break the request
        log.error("Email to %s failed: %s", to, exc)
        return False


def _hash(code: str) -> str:
    return hmac.new(settings.SECRET_KEY.encode(), code.encode(), hashlib.sha256).hexdigest()


def _wrap(title: str, body_html: str) -> str:
    return f"""<div style="font-family:Arial,sans-serif;max-width:480px;margin:auto;border:1px solid #e5e7eb;border-radius:12px;overflow:hidden">
<div style="background:#0b2a4a;color:#fff;padding:16px 20px"><b style="font-size:18px">Jeevay Rana Brothers</b>
<div style="font-size:12px;color:#f6b26b">Jeevay Rana Brothers Stone Suppliers</div></div>
<div style="padding:20px;color:#111827"><h2 style="margin:0 0 12px;font-size:18px">{title}</h2>{body_html}
<p style="color:#6b7280;font-size:12px;margin-top:24px">If you did not ask for this, ignore this email.</p></div></div>"""


def send_verification_code(user_id: str, email: str, name: str) -> bool:
    """Create a fresh 6-digit code (15 minutes, 5 tries) and email it."""
    from app.core.redis_client import cache_set
    code = f"{secrets.randbelow(1_000_000):06d}"
    cache_set(f"verify:{user_id}", {"h": _hash(code), "tries": 0}, ttl_seconds=CODE_TTL_SECONDS)
    return send_email(
        email, f"HDMC verification code: {code}",
        f"Assalam o Alaikum {name},\n\nYour Jeevay Rana Brothers verification code is {code}\nIt is valid for 15 minutes.\n\nHDMC",
        _wrap("Verify your email",
              f"<p>Assalam o Alaikum {name},</p><p>Your Jeevay Rana Brothers verification code is:</p>"
              f"<p style='font-size:32px;letter-spacing:8px;font-weight:bold;color:#0b2a4a'>{code}</p>"
              f"<p>It is valid for 15 minutes.</p>"),
    )


def check_verification_code(user_id: str, code: str) -> str:
    """'ok' | 'wrong' | 'expired' (no code, expired, or too many tries)."""
    from app.core.redis_client import cache_delete, cache_get, cache_set
    entry = cache_get(f"verify:{user_id}")
    if not entry or entry.get("tries", 0) >= MAX_CODE_ATTEMPTS:
        return "expired"
    if hmac.compare_digest(entry["h"], _hash(code.strip())):
        cache_delete(f"verify:{user_id}")
        return "ok"
    entry["tries"] = entry.get("tries", 0) + 1
    cache_set(f"verify:{user_id}", entry, ttl_seconds=CODE_TTL_SECONDS)
    return "wrong"


def send_password_reset(email: str, name: str, token: str) -> bool:
    link = f"{settings.FRONTEND_URL.rstrip('/')}/reset-password?token={token}"
    return send_email(
        email, "Reset your Jeevay Rana Brothers password",
        f"Assalam o Alaikum {name},\n\nOpen this link to set a new password (valid 1 hour):\n{link}\n\nHDMC",
        _wrap("Reset your password",
              f"<p>Assalam o Alaikum {name},</p><p>Tap the button to set a new password. The link works for 1 hour.</p>"
              f"<p><a href='{link}' style='display:inline-block;background:#f28c28;color:#fff;padding:10px 18px;"
              f"border-radius:8px;text-decoration:none;font-weight:bold'>Set new password</a></p>"),
    )
