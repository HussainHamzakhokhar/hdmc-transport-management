"""Sign users out everywhere after a password change.

- users get tokens_valid_after: access / refresh tokens issued before it are
  rejected (set on password change, password reset, admin password reset).

Revision ID: 008
Revises: 007
Create Date: 2026-11-24
"""
from alembic import op
import sqlalchemy as sa

revision = "008"
down_revision = "007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("tokens_valid_after", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "tokens_valid_after")
