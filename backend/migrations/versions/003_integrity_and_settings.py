"""Integrity and settings — measurement CHECK constraint, reaching receiver_phone,
DB-backed system_settings table.

Revision ID: 003
Revises: 002
Create Date: 2026-08-24
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "003"
down_revision = "002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── measurements: DB-level weight validation (database-schema.md §13) ───────
    op.create_check_constraint(
        "ck_measurements_weight_valid",
        "measurements",
        "tare_weight_kg <= gross_weight_kg AND gross_weight_kg >= 0",
    )

    # ── reachings: receiver_phone (prd.md §7.8 — receiver info) ─────────────────
    op.add_column("reachings", sa.Column("receiver_phone", sa.String(50), nullable=True))

    # ── system_settings: DB-backed source of truth for branding/defaults ────────
    op.create_table(
        "system_settings",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("key", sa.String(100), nullable=False, unique=True),
        sa.Column("value", sa.JSON().with_variant(postgresql.JSONB, "postgresql"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("system_settings")
    op.drop_column("reachings", "receiver_phone")
    op.drop_constraint("ck_measurements_weight_valid", "measurements", type_="check")
