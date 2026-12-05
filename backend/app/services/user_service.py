"""Linking login accounts to Jeevay Rana Brothers entities, and access-request approval."""
from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from app.core.errors import api_error
from app.models.adda import Adda, AddaManager
from app.models.contractor import Contractor, ContractorStatus
from app.models.driver import Driver
from app.models.dumper_owner import DumperOwner
from app.models.fuel_station import FuelStation
from app.models.material_supplier import MaterialSupplier, SupplierType
from app.models.user import ApprovalStatus, User, UserRole
from app.schemas.user import ApproveUserRequest, ProfileLink
from app.utils.audit import log_action


def profile_link(db: Session, user: User) -> Optional[ProfileLink]:
    role = user.role
    if role == UserRole.CONTRACTOR:
        row = db.query(Contractor).filter(Contractor.user_id == user.id, Contractor.deleted_at.is_(None)).first()
        return ProfileLink(type="CONTRACTOR", id=row.id, name=row.name) if row else None
    if role == UserRole.ADDA_MANAGER:
        row = db.query(AddaManager).filter(AddaManager.user_id == user.id, AddaManager.is_active == True).first()  # noqa: E712
        if row:
            adda = db.query(Adda).filter(Adda.id == row.adda_id).first()
            return ProfileLink(type="ADDA", id=row.adda_id, name=adda.name if adda else "Adda")
        return None
    model = {
        UserRole.DUMPER_OWNER: (DumperOwner, "DUMPER_OWNER"),
        UserRole.DRIVER: (Driver, "DRIVER"),
        UserRole.MATERIAL_PROVIDER: (MaterialSupplier, "MATERIAL_SUPPLIER"),
        UserRole.FUEL_PROVIDER: (FuelStation, "FUEL_STATION"),
    }.get(role)
    if not model:
        return None
    cls, label = model
    row = db.query(cls).filter(cls.user_id == user.id, cls.deleted_at.is_(None)).first()
    return ProfileLink(type=label, id=row.id, name=row.name) if row else None


def _unlink_others(db: Session, user: User) -> None:
    """A login acts for exactly one entity — drop any previous links."""
    for cls in (Contractor, DumperOwner, Driver, MaterialSupplier, FuelStation):
        db.query(cls).filter(cls.user_id == user.id).update({"user_id": None})
    db.query(AddaManager).filter(AddaManager.user_id == user.id).update({"is_active": False})


def _take(db: Session, cls, entity_id, user: User, label: str):
    row = db.query(cls).filter(cls.id == entity_id, cls.deleted_at.is_(None)).first()
    if not row:
        raise api_error(404, "NOT_FOUND", f"{label} not found")
    if row.user_id and row.user_id != user.id:
        raise api_error(409, "ALREADY_LINKED", f"That {label.lower()} is already linked to another login")
    row.user_id = user.id
    return row


def link_profile(db: Session, user: User, req: ApproveUserRequest) -> Optional[str]:
    """Attach `user` (now with role req.role) to its entity. Returns the
    entity's name for the audit trail."""
    role = req.role
    name = req.new_name or user.organization_name or user.full_name
    _unlink_others(db, user)

    if role == UserRole.SUPER_ADMIN:
        return None

    if role == UserRole.CONTRACTOR:
        if req.contractor_id:
            return _take(db, Contractor, req.contractor_id, user, "Contractor").name
        existing = db.query(Contractor).filter(Contractor.email == user.email, Contractor.user_id.is_(None)).first()
        row = existing or Contractor(
            name=name, company_name=user.organization_name, contact_person=user.full_name,
            phone=user.phone, email=user.email, status=ContractorStatus.ACTIVE,
        )
        row.user_id = user.id
        db.add(row)
        return row.name

    if role == UserRole.ADDA_MANAGER:
        if req.adda_id:
            adda = db.query(Adda).filter(Adda.id == req.adda_id, Adda.deleted_at.is_(None)).first()
            if not adda:
                raise api_error(404, "NOT_FOUND", "Adda not found")
        elif req.create_new:
            adda = Adda(name=name, location=req.new_location, contact_person=user.full_name,
                        phone=user.phone, email=user.email)
            db.add(adda)
            db.flush()
        else:
            raise api_error(400, "LINK_REQUIRED", "Choose the Adda this manager runs, or create a new one")
        mgr = db.query(AddaManager).filter(AddaManager.adda_id == adda.id, AddaManager.user_id == user.id).first()
        if mgr:
            mgr.is_active, mgr.deleted_at = True, None
        else:
            db.add(AddaManager(adda_id=adda.id, user_id=user.id, name=user.full_name, phone=user.phone))
        return adda.name

    if role == UserRole.DUMPER_OWNER:
        if req.dumper_owner_id:
            return _take(db, DumperOwner, req.dumper_owner_id, user, "Dumper owner").name
        row = DumperOwner(name=name, contact_person=user.full_name, phone=user.phone, email=user.email, user_id=user.id)
        db.add(row)
        return row.name

    if role == UserRole.DRIVER:
        if req.driver_id:
            return _take(db, Driver, req.driver_id, user, "Driver").name
        if not req.dumper_owner_id:
            raise api_error(400, "LINK_REQUIRED", "Choose the driver record, or the dumper owner the new driver works for")
        owner = db.query(DumperOwner).filter(DumperOwner.id == req.dumper_owner_id, DumperOwner.deleted_at.is_(None)).first()
        if not owner:
            raise api_error(404, "NOT_FOUND", "Dumper owner not found")
        row = Driver(owner_id=owner.id, name=user.full_name, phone=user.phone, user_id=user.id)
        db.add(row)
        return row.name

    if role == UserRole.MATERIAL_PROVIDER:
        if req.supplier_id:
            return _take(db, MaterialSupplier, req.supplier_id, user, "Material source").name
        row = MaterialSupplier(
            name=name, supplier_type=req.supplier_type or SupplierType.OTHER, contact_person=user.full_name,
            phone=user.phone, email=user.email, location=req.new_location, user_id=user.id,
        )
        db.add(row)
        return row.name

    if role == UserRole.FUEL_PROVIDER:
        if req.fuel_station_id:
            return _take(db, FuelStation, req.fuel_station_id, user, "Fuel station").name
        row = FuelStation(name=name, location=req.new_location, contact_person=user.full_name,
                          phone=user.phone, email=user.email, user_id=user.id)
        db.add(row)
        return row.name

    raise api_error(400, "INVALID_ROLE", "Unknown role")


def approve_user(db: Session, admin: User, user: User, req: ApproveUserRequest) -> None:
    old = {"role": user.role.value, "approval_status": user.approval_status.value, "is_active": user.is_active}
    user.role = req.role
    entity = link_profile(db, user, req)
    user.approval_status = ApprovalStatus.APPROVED
    user.rejection_reason = None
    user.is_active = True
    db.flush()
    log_action(db, admin.id, "APPROVE", "user", str(user.id), old,
               {"role": req.role.value, "approval_status": "APPROVED", "is_active": True},
               description=f"Linked to {entity}" if entity else None)


EMAIL_USED_MESSAGE = "This email has already been used for a Jeevay Rana Brothers account. Please use a different email."


def email_taken(db: Session, email: str) -> bool:
    """True if any account — active, pending, rejected or deleted — ever used
    this mailbox. Emails are never reused."""
    from sqlalchemy import or_
    from app.utils.validation import email_key
    return db.query(User.id).filter(
        or_(User.email == email.strip().lower(), User.email_key == email_key(email))
    ).first() is not None
