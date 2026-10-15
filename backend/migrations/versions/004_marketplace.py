"""Marketplace — rate zones, material rates, contractor request workflow.

Revision ID: 004
Revises: 003
Create Date: 2026-08-25
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "004"
down_revision = "003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "rate_zones",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False, unique=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )
    op.create_index("ix_rate_zones_name", "rate_zones", ["name"])

    op.create_table(
        "material_rates",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("material_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("materials.id", ondelete="CASCADE"), nullable=False),
        sa.Column("zone_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("rate_zones.id", ondelete="CASCADE"), nullable=False),
        sa.Column("rate", sa.Numeric(12, 2), nullable=False),
        sa.Column("unit", sa.String(20), nullable=False, server_default="ft"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
        sa.UniqueConstraint("material_id", "zone_id", name="uq_material_rate_zone"),
    )

    op.create_table(
        "marketplace_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("request_number", sa.String(50), nullable=False, unique=True),
        sa.Column("contractor_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("contractors.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("material_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("materials.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("zone_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("rate_zones.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("quantity", sa.Numeric(12, 2), nullable=False),
        sa.Column("unit", sa.String(20), nullable=False),
        sa.Column("rate_snapshot", sa.Numeric(12, 2), nullable=False),
        sa.Column("total_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "PENDING_ADMIN", "ADMIN_APPROVED", "ADMIN_REJECTED", "LOCKED", "FULFILLED", "CANCELLED",
                name="marketplacerequeststatus",
            ),
            nullable=False,
            server_default="PENDING_ADMIN",
        ),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("rejection_reason", sa.Text, nullable=True),
        sa.Column("locked_by_type", sa.Enum("ADDA", "DUMPER_OWNER", name="lockedbytype"), nullable=True),
        sa.Column("locked_by_adda_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("addas.id", ondelete="SET NULL"), nullable=True),
        sa.Column("locked_by_dumper_owner_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("dumper_owners.id", ondelete="SET NULL"), nullable=True),
        sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewed_by_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )
    op.create_index("ix_marketplace_requests_contractor_id", "marketplace_requests", ["contractor_id"])
    op.create_index("ix_marketplace_requests_status", "marketplace_requests", ["status"])
    op.create_index("ix_marketplace_requests_request_number", "marketplace_requests", ["request_number"])


def downgrade() -> None:
    op.drop_index("ix_marketplace_requests_request_number", table_name="marketplace_requests")
    op.drop_index("ix_marketplace_requests_status", table_name="marketplace_requests")
    op.drop_index("ix_marketplace_requests_contractor_id", table_name="marketplace_requests")
    op.drop_table("marketplace_requests")
    op.drop_table("material_rates")
    op.drop_index("ix_rate_zones_name", table_name="rate_zones")
    op.drop_table("rate_zones")
    sa.Enum(name="lockedbytype").drop(op.get_bind(), checkfirst=True)
    sa.Enum(name="marketplacerequeststatus").drop(op.get_bind(), checkfirst=True)
