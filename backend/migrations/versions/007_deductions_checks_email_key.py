"""Royalty / material deducted from the transporter's fare, pump and material
source checks, one account per email.

- trips get royalty_deducted / material_deducted; net_dumper_payment becomes
  gross − commission − fuel − royalty − material (recomputed for every trip).
- royalties / material_loadings get deduct_from_fare (royalty the contractor
  pays directly is not deducted).
- fuel_records / material_loadings get confirmed_by / confirmed_at — records
  the pump / source entered themselves count as confirmed.
- users get email_key (gmail dots and +tags removed), unique, and
  email_verified_at (6-digit code by email).
- reachings get the contractor's delivery check (material OK, weight OK).
- contracts get the contractor / HDMC payment ticks.

Revision ID: 007
Revises: 006
Create Date: 2026-10-14
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "007"
down_revision = "006"
branch_labels = None
depends_on = None

UUID = postgresql.UUID(as_uuid=True)


def _email_key(email: str) -> str:
    email = (email or "").strip().lower()
    local, _, domain = email.partition("@")
    if domain in {"gmail.com", "googlemail.com"}:
        local = local.split("+", 1)[0].replace(".", "")
        domain = "gmail.com"
    return f"{local}@{domain}"


def upgrade() -> None:
    op.add_column("trips", sa.Column("royalty_deducted", sa.Numeric(12, 2), nullable=True))
    op.add_column("trips", sa.Column("material_deducted", sa.Numeric(12, 2), nullable=True))
    op.add_column("royalties", sa.Column("deduct_from_fare", sa.Boolean(), server_default=sa.true(), nullable=False))
    op.add_column("material_loadings", sa.Column("deduct_from_fare", sa.Boolean(), server_default=sa.true(), nullable=False))
    for table in ("fuel_records", "material_loadings"):
        op.add_column(table, sa.Column("confirmed_by", UUID, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True))
        op.add_column(table, sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("email_key", sa.String(255), nullable=True))
    op.add_column("users", sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True))
    # Accounts that already exist were vouched for by HDMC (or Google).
    op.execute("UPDATE users SET email_verified_at = COALESCE(last_login_at, created_at) "
               "WHERE approval_status = 'APPROVED' OR google_sub IS NOT NULL")
    op.add_column("reachings", sa.Column("material_ok", sa.Boolean(), nullable=True))
    op.add_column("reachings", sa.Column("weight_ok", sa.Boolean(), nullable=True))
    op.add_column("reachings", sa.Column("contractor_remarks", sa.Text(), nullable=True))
    op.add_column("reachings", sa.Column("contractor_confirmed_by", UUID, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True))
    op.add_column("reachings", sa.Column("contractor_confirmed_at", sa.DateTime(timezone=True), nullable=True))
    for side in ("contractor_paid", "admin_received"):
        op.add_column("contracts", sa.Column(f"{side}_confirmed_at", sa.DateTime(timezone=True), nullable=True))
        op.add_column("contracts", sa.Column(f"{side}_confirmed_by", UUID, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True))

    op.execute("UPDATE royalties SET deduct_from_fare = false WHERE paid_by = 'CONTRACTOR'")
    op.execute("UPDATE material_loadings SET deduct_from_fare = false WHERE payer = 'CONTRACTOR'")
    op.execute("""
        UPDATE fuel_records f SET confirmed_by = f.recorded_by, confirmed_at = f.created_at
        FROM users u WHERE u.id = f.recorded_by AND u.role = 'FUEL_PROVIDER'
    """)
    op.execute("""
        UPDATE material_loadings m SET confirmed_by = m.recorded_by, confirmed_at = m.created_at
        FROM users u WHERE u.id = m.recorded_by AND u.role = 'MATERIAL_PROVIDER'
    """)
    op.execute("""
        UPDATE trips t SET
          royalty_deducted = COALESCE((
            SELECT SUM(r.amount) FROM royalties r
            WHERE r.trip_id = t.id AND r.deleted_at IS NULL AND r.deduct_from_fare
              AND (r.paid_by IS NULL OR r.paid_by <> 'CONTRACTOR') AND r.status <> 'NOT_APPLICABLE'), 0),
          material_deducted = COALESCE((
            SELECT SUM(m.amount) FROM material_loadings m
            WHERE m.trip_id = t.id AND m.deleted_at IS NULL AND m.deduct_from_fare
              AND m.payer <> 'CONTRACTOR' AND m.amount IS NOT NULL), 0)
    """)
    op.execute("""
        UPDATE trips SET net_dumper_payment = gross_fare - COALESCE(commission_amount, 0) - COALESCE(fuel_amount, 0)
          - COALESCE(royalty_deducted, 0) - COALESCE(material_deducted, 0)
        WHERE gross_fare IS NOT NULL
    """)

    conn = op.get_bind()
    seen = set()
    for uid, email in conn.execute(sa.text("SELECT id, email FROM users ORDER BY created_at")).fetchall():
        key = _email_key(email)
        if key in seen:
            continue  # an older account already owns this mailbox
        seen.add(key)
        conn.execute(sa.text("UPDATE users SET email_key = :k WHERE id = :i"), {"k": key, "i": uid})
    op.create_unique_constraint("uq_users_email_key", "users", ["email_key"])


def downgrade() -> None:
    op.drop_constraint("uq_users_email_key", "users", type_="unique")
    op.drop_column("users", "email_key")
    op.drop_column("users", "email_verified_at")
    for side in ("contractor_paid", "admin_received"):
        op.drop_column("contracts", f"{side}_confirmed_by")
        op.drop_column("contracts", f"{side}_confirmed_at")
    for col in ("contractor_confirmed_at", "contractor_confirmed_by", "contractor_remarks", "weight_ok", "material_ok"):
        op.drop_column("reachings", col)
    for table in ("fuel_records", "material_loadings"):
        op.drop_column(table, "confirmed_at")
        op.drop_column(table, "confirmed_by")
    op.drop_column("material_loadings", "deduct_from_fare")
    op.drop_column("royalties", "deduct_from_fare")
    op.drop_column("trips", "material_deducted")
    op.drop_column("trips", "royalty_deducted")
    op.execute("""
        UPDATE trips SET net_dumper_payment = gross_fare - COALESCE(commission_amount, 0) - COALESCE(fuel_amount, 0)
        WHERE gross_fare IS NOT NULL
    """)
