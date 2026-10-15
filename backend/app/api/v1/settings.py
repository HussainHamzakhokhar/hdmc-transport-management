"""Settings endpoints — branding and defaults.

DB-backed (system_settings table) is the source of truth; Redis is a read
cache in front of it with explicit invalidation on write, per architecture.md
§3.3 ("do not cache anything as the only copy"). A Redis flush/eviction can
never lose company config — it just repopulates from the DB on next read."""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import RequireAdmin
from app.core.redis_client import cache_get, cache_set
from app.database import get_db
from app.models.system_setting import SystemSetting

router = APIRouter(prefix="/settings", tags=["Settings"])

SETTINGS_BRANDING_KEY = "settings:branding"
SETTINGS_DEFAULTS_KEY = "settings:defaults"


class BrandingSettings(BaseModel):
    company_name: str = "HDMC - Hussain Digital Material Carriage Company"
    logo_url: str | None = None


class DefaultSettings(BaseModel):
    default_commission_type: str = "FIXED_AMOUNT"
    default_royalty_paid_by: str = "ADDA_MANAGER"


def _read_setting(db: Session, cache_key: str, db_key: str, model_cls):
    cached = cache_get(cache_key)
    if cached:
        return model_cls(**cached)
    row = db.query(SystemSetting).filter(SystemSetting.key == db_key).first()
    if row:
        cache_set(cache_key, row.value, ttl_seconds=3600)
        return model_cls(**row.value)
    return model_cls()


def _write_setting(db: Session, cache_key: str, db_key: str, payload: BaseModel):
    data = payload.model_dump()
    row = db.query(SystemSetting).filter(SystemSetting.key == db_key).first()
    if row:
        row.value = data
    else:
        row = SystemSetting(key=db_key, value=data)
        db.add(row)
    db.commit()
    cache_set(cache_key, data, ttl_seconds=3600)
    return payload


@router.get("/branding", response_model=BrandingSettings)
def get_branding(_admin: RequireAdmin, db: Annotated[Session, Depends(get_db)]):
    return _read_setting(db, SETTINGS_BRANDING_KEY, "branding", BrandingSettings)


@router.patch("/branding", response_model=BrandingSettings)
def update_branding(payload: BrandingSettings, _admin: RequireAdmin, db: Annotated[Session, Depends(get_db)]):
    return _write_setting(db, SETTINGS_BRANDING_KEY, "branding", payload)


@router.get("/defaults", response_model=DefaultSettings)
def get_defaults(_admin: RequireAdmin, db: Annotated[Session, Depends(get_db)]):
    return _read_setting(db, SETTINGS_DEFAULTS_KEY, "defaults", DefaultSettings)


@router.patch("/defaults", response_model=DefaultSettings)
def update_defaults(payload: DefaultSettings, _admin: RequireAdmin, db: Annotated[Session, Depends(get_db)]):
    return _write_setting(db, SETTINGS_DEFAULTS_KEY, "defaults", payload)
