"""kv_store — Postgres-backed key-value store used instead of Redis on Vercel.

Revision ID: 005
Revises: 004
Create Date: 2026-10-13
"""
from alembic import op
import sqlalchemy as sa

revision = "005"
down_revision = "004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "kv_store",
        sa.Column("key", sa.String(255), primary_key=True),
        sa.Column("value", sa.Text, nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_kv_store_expires_at", "kv_store", ["expires_at"])


def downgrade() -> None:
    op.drop_index("ix_kv_store_expires_at", table_name="kv_store")
    op.drop_table("kv_store")
