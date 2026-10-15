"""Input rules shared by every form — names, phones, CNIC, vehicle numbers,
emails and passwords. Used on Create/Update schemas only (never on Read
schemas, so older stored values can still be displayed)."""
from __future__ import annotations

import re
from typing import Annotated, Optional

from pydantic import AfterValidator, BeforeValidator, StringConstraints

_GMAIL_DOMAINS = {"gmail.com", "googlemail.com"}


def email_key(email: str) -> str:
    """Identity of a mailbox, so one inbox can't sign up twice under spelling
    variants. Gmail ignores dots and anything after "+" in the name part
    (a.b+x@gmail.com is ab@gmail.com)."""
    email = (email or "").strip().lower()
    local, _, domain = email.partition("@")
    if domain in _GMAIL_DOMAINS:
        local = local.split("+", 1)[0].replace(".", "")
        domain = "gmail.com"
    return f"{local}@{domain}"


_COMMON_PASSWORDS = {
    "password", "password1", "password123", "12345678", "123456789", "1234567890", "11111111",
    "qwerty123", "abc12345", "pakistan", "pakistan1", "pakistan123", "hdmc1234", "admin123", "welcome1",
}


def password_problem(password: str, *, email: Optional[str] = None, name: Optional[str] = None) -> Optional[str]:
    """Why a password is not acceptable, or None when it is fine."""
    if not password or len(password) < 8:
        return "Password must be at least 8 characters"
    if len(password) > 72:
        return "Password must be at most 72 characters"
    if password != password.strip():
        return "Password can't start or end with a space"
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return "Password must contain both letters and numbers"
    low = password.lower()
    if low in _COMMON_PASSWORDS:
        return "This password is too common — choose another"
    if email:
        local = email.split("@")[0].lower()
        if len(local) >= 4 and local in low:
            return "Password can't contain your email name"
    if name and len(name.strip()) >= 4 and name.strip().lower().replace(" ", "") in low.replace(" ", ""):
        return "Password can't contain your name"
    return None


def _blank_to_none(v):
    if isinstance(v, str) and not v.strip():
        return None
    return v


def _person_name(v: str) -> str:
    v = re.sub(r"\s+", " ", v.strip())
    if len(v) < 2:
        raise ValueError("Name must be at least 2 characters")
    if not any(c.isalpha() for c in v):
        raise ValueError("Name must contain letters")
    if re.search(r"[<>{}\[\]\\/@#$%^*=|~`]", v):
        raise ValueError("Name contains characters that are not allowed")
    return v


def _org_name(v: str) -> str:
    v = re.sub(r"\s+", " ", v.strip())
    if len(v) < 2:
        raise ValueError("Name must be at least 2 characters")
    if not any(c.isalpha() for c in v):
        raise ValueError("Name must contain letters")
    if re.search(r"[<>{}\[\]\\|~`^]", v):
        raise ValueError("Name contains characters that are not allowed")
    return v


def _phone(v: str) -> str:
    raw = v.strip()
    digits = re.sub(r"[\s\-()]", "", raw)
    if digits.startswith("+92"):
        digits = "0" + digits[3:]
    elif digits.startswith("0092"):
        digits = "0" + digits[4:]
    elif digits.startswith("92") and len(digits) == 12:
        digits = "0" + digits[2:]
    if not re.fullmatch(r"0\d{9,10}", digits):
        raise ValueError("Phone must be a Pakistani number like 03001234567")
    if digits.startswith("03") and len(digits) != 11:
        raise ValueError("Mobile number must be 11 digits, like 03001234567")
    return digits


def _cnic(v: str) -> str:
    digits = re.sub(r"\D", "", v)
    if len(digits) != 13:
        raise ValueError("CNIC must be 13 digits, like 35202-1234567-1")
    return f"{digits[:5]}-{digits[5:12]}-{digits[12]}"


def _vehicle(v: str) -> str:
    v = re.sub(r"\s+", " ", v.strip().upper())
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9 \-]{1,19}", v) or not re.search(r"\d", v):
        raise ValueError("Vehicle number should look like LES-1234 (letters, numbers and dashes)")
    return v


def _plain_text(max_len: int):
    def check(v: str) -> str:
        v = v.strip()
        if len(v) > max_len:
            raise ValueError(f"Must be at most {max_len} characters")
        return v
    return check


PersonName = Annotated[str, StringConstraints(max_length=120), AfterValidator(_person_name)]
OptName = Annotated[Optional[str], BeforeValidator(_blank_to_none),
                    AfterValidator(lambda v: _person_name(v) if v is not None else None)]
OrgName = Annotated[str, StringConstraints(max_length=200), AfterValidator(_org_name)]
OptOrgName = Annotated[Optional[str], BeforeValidator(_blank_to_none),
                       AfterValidator(lambda v: _org_name(v) if v is not None else None)]
OptPhone = Annotated[Optional[str], BeforeValidator(_blank_to_none),
                     AfterValidator(lambda v: _phone(v) if v is not None else None)]
OptCNIC = Annotated[Optional[str], BeforeValidator(_blank_to_none),
                    AfterValidator(lambda v: _cnic(v) if v is not None else None)]
VehicleNumber = Annotated[str, AfterValidator(_vehicle)]
OptVehicleNumber = Annotated[Optional[str], BeforeValidator(_blank_to_none),
                             AfterValidator(lambda v: _vehicle(v) if v is not None else None)]
ShortText = Annotated[Optional[str], BeforeValidator(_blank_to_none),
                      AfterValidator(lambda v: _plain_text(255)(v) if v is not None else None)]
LongText = Annotated[Optional[str], BeforeValidator(_blank_to_none),
                     AfterValidator(lambda v: _plain_text(2000)(v) if v is not None else None)]


def _email(v: str) -> str:
    from pydantic import TypeAdapter, EmailStr
    return TypeAdapter(EmailStr).validate_python(v.strip()).lower()


OptEmail = Annotated[Optional[str], BeforeValidator(_blank_to_none),
                     AfterValidator(lambda v: _email(v) if v is not None else None)]
