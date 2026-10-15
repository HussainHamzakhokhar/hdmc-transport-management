"""Schema alignment — soft delete, builtys, indexes, JSONB audit, supplier_materials.

Revision ID: 002
Revises: 001
Create Date: 2026-01-01
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "002"
down_revision = "001"
branch_labels = None
depends_on = None

# All tables that receive deleted_at (audit_logs excluded — append-only)
TABLES_WITH_SOFT_DELETE = [
    "users", "contractors", "addas", "adda_managers", "dumper_owners",
    "dumpers", "drivers", "materials", "material_suppliers", "contracts",
    "trips", "measurements", "royalties", "fuel_records", "commissions",
    "reachings", "payments", "documents",
]


def upgrade() -> None:
    # ── deleted_at on all applicable tables ───────────────────────────────────
    for table in TABLES_WITH_SOFT_DELETE:
        op.add_column(
            table,
            sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        )

    # ── users.last_login_at ─────────────────────────────────────────────────────
    op.add_column(
        "users",
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
    )

    # ── contractors.company_name ────────────────────────────────────────────────
    op.add_column(
        "contractors",
        sa.Column("company_name", sa.String(160), nullable=True),
    )

    # ── trips.is_demo ───────────────────────────────────────────────────────────
    op.add_column(
        "trips",
        sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.false()),
    )

    # ── supplier_materials join table ───────────────────────────────────────────
    op.create_table(
        "supplier_materials",
        sa.Column(
            "supplier_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("material_suppliers.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "material_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("materials.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )

    # ── builtys table (1:1 with trips) ──────────────────────────────────────────
    op.create_table(
        "builtys",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "trip_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("trips.id", ondelete="RESTRICT"),
            nullable=False,
            unique=True,
        ),
        sa.Column("builty_number", sa.String(30), nullable=False),
        sa.Column("date", sa.Date(), nullable=True),
        sa.Column("vehicle_number", sa.String(30), nullable=True),
        sa.Column(
            "document_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("documents.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_builtys_builty_number", "builtys", ["builty_number"])

    # ── payments: add ADDA_MANAGER to partytype enum ────────────────────────────
    op.execute("ALTER TYPE partytype ADD VALUE IF NOT EXISTS 'ADDA_MANAGER'")

    # ── audit_logs: Text → JSONB for old/new values ─────────────────────────────
    op.alter_column(
        "audit_logs",
        "old_value",
        type_=postgresql.JSONB(astext_type=sa.Text()),
        postgresql_using="CASE WHEN old_value IS NULL THEN NULL ELSE old_value::jsonb END",
    )
    op.alter_column(
        "audit_logs",
        "new_value",
        type_=postgresql.JSONB(astext_type=sa.Text()),
        postgresql_using="CASE WHEN new_value IS NULL THEN NULL ELSE new_value::jsonb END",
    )

    # ── Widen money/weight columns to spec precision ────────────────────────────
    money_cols = [
        ("trips", "gross_fare"), ("trips", "royalty_amount"), ("trips", "fuel_amount"),
        ("trips", "commission_amount"), ("trips", "net_dumper_payment"),
        ("contracts", "fare_per_trip"),
        ("materials", "royalty_rate"),
        ("royalties", "rate"), ("royalties", "amount"),
        ("fuel_records", "fuel_amount"),
        ("commissions", "gross_fare"), ("commissions", "commission_amount"), ("commissions", "net_fare"),
        ("payments", "gross_amount"), ("payments", "deductions"), ("payments", "net_amount"),
        ("payments", "paid_amount"), ("payments", "remaining_amount"),
    ]
    for table, col in money_cols:
        op.alter_column(table, col, type_=sa.Numeric(14, 2))

    weight_cols = [
        ("trips", "gross_weight_kg"), ("trips", "tare_weight_kg"), ("trips", "net_weight_kg"),
        ("measurements", "gross_weight_kg"), ("measurements", "tare_weight_kg"),
        ("measurements", "net_weight_kg"),
    ]
    for table, col in weight_cols:
        op.alter_column(table, col, type_=sa.Numeric(10, 2))

    # ── Key indexes from database-schema.md §21 ───────────────────────────────────
    op.create_index(
        "ux_builty_number_per_adda",
        "trips",
        ["adda_id", "builty_number"],
        unique=True,
        postgresql_where=sa.text("builty_number IS NOT NULL"),
    )
    op.create_index("ix_trips_status_created", "trips", ["trip_status", "created_at"])
    op.create_index("ix_trips_contractor", "trips", ["contractor_id", "trip_status"])
    op.create_index("ix_trips_dumper_owner", "trips", ["dumper_owner_id", "trip_status"])
    op.create_index("ix_trips_adda", "trips", ["adda_id", "trip_status"])
    op.create_index("ix_audit_entity", "audit_logs", ["entity", "entity_id"])
    op.create_index("ix_payments_trip_status", "payments", ["trip_id", "status"])
    op.create_index("ix_dumpers_vehicle_number", "dumpers", ["vehicle_number"])


def downgrade() -> None:
    op.drop_index("ix_dumpers_vehicle_number", table_name="dumpers")
    op.drop_index("ix_payments_trip_status", table_name="payments")
    op.drop_index("ix_audit_entity", table_name="audit_logs")
    op.drop_index("ix_trips_adda", table_name="trips")
    op.drop_index("ix_trips_dumper_owner", table_name="trips")
    op.drop_index("ix_trips_contractor", table_name="trips")
    op.drop_index("ix_trips_status_created", table_name="trips")
    op.drop_index("ux_builty_number_per_adda", table_name="trips")
    op.drop_index("ix_builtys_builty_number", table_name="builtys")
    op.drop_table("builtys")
    op.drop_table("supplier_materials")
    op.drop_column("trips", "is_demo")
    op.drop_column("contractors", "company_name")
    op.drop_column("users", "last_login_at")
    for table in reversed(TABLES_WITH_SOFT_DELETE):
        op.drop_column(table, "deleted_at")
    # Note: enum value ADDA_MANAGER and JSONB columns are not reverted on downgrade
