"""Initial schema — creates all HDMC tables.

Revision ID: 001
Revises:
Create Date: 2024-01-01
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── users ──────────────────────────────────────────────────────────────────
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("phone", sa.String(50), nullable=True),
        sa.Column("role", sa.Enum("SUPER_ADMIN", "ADDA_MANAGER", "CONTRACTOR", "DUMPER_OWNER", name="userrole"), nullable=False),
        sa.Column("is_active", sa.Boolean, nullable=False, default=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"])

    # ── contractors ────────────────────────────────────────────────────────────
    op.create_table(
        "contractors",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("contact_person", sa.String(255), nullable=True),
        sa.Column("phone", sa.String(50), nullable=True),
        sa.Column("email", sa.String(255), nullable=True),
        sa.Column("address", sa.Text, nullable=True),
        sa.Column("ntn", sa.String(50), nullable=True),
        sa.Column("status", sa.Enum("ACTIVE", "INACTIVE", name="contractorstatus"), nullable=False, default="ACTIVE"),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ── addas ──────────────────────────────────────────────────────────────────
    op.create_table(
        "addas",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("location", sa.String(255), nullable=True),
        sa.Column("contact_person", sa.String(255), nullable=True),
        sa.Column("phone", sa.String(50), nullable=True),
        sa.Column("email", sa.String(255), nullable=True),
        sa.Column("status", sa.Enum("ACTIVE", "INACTIVE", name="addastatus"), nullable=False, default="ACTIVE"),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ── dumper_owners ──────────────────────────────────────────────────────────
    op.create_table(
        "dumper_owners",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("contact_person", sa.String(255), nullable=True),
        sa.Column("phone", sa.String(50), nullable=True),
        sa.Column("email", sa.String(255), nullable=True),
        sa.Column("address", sa.Text, nullable=True),
        sa.Column("cnic", sa.String(20), nullable=True),
        sa.Column("status", sa.Enum("ACTIVE", "INACTIVE", name="dumperownerstatus"), nullable=False, default="ACTIVE"),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ── drivers ────────────────────────────────────────────────────────────────
    op.create_table(
        "drivers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("dumper_owners.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("phone", sa.String(50), nullable=True),
        sa.Column("cnic", sa.String(20), nullable=True),
        sa.Column("license_number", sa.String(100), nullable=True),
        sa.Column("license_expiry", sa.Date, nullable=True),
        sa.Column("status", sa.Enum("AVAILABLE", "ON_TRIP", "INACTIVE", name="driverstatus"), nullable=False, default="AVAILABLE"),
        sa.Column("is_active", sa.Boolean, nullable=False, default=True),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ── dumpers ────────────────────────────────────────────────────────────────
    op.create_table(
        "dumpers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("vehicle_number", sa.String(50), nullable=False, unique=True),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("dumper_owners.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("driver_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("drivers.id", ondelete="SET NULL"), nullable=True),
        sa.Column("adda_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("addas.id", ondelete="SET NULL"), nullable=True),
        sa.Column("capacity_tons", sa.Numeric(8, 3), nullable=True),
        sa.Column("vehicle_type", sa.String(100), nullable=True),
        sa.Column("model", sa.String(100), nullable=True),
        sa.Column("registration_number", sa.String(100), nullable=True),
        sa.Column("registration_expiry", sa.Date, nullable=True),
        sa.Column("status", sa.Enum("AVAILABLE","ASSIGNED","LOADING","ON_ROUTE","DELIVERED","MAINTENANCE","INACTIVE", name="dumperstatus"), nullable=False, default="AVAILABLE"),
        sa.Column("current_location", sa.String(255), nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, default=True),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ── adda_managers ──────────────────────────────────────────────────────────
    op.create_table(
        "adda_managers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("adda_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("addas.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("phone", sa.String(50), nullable=True),
        sa.Column("is_primary", sa.Boolean, nullable=False, default=True),
        sa.Column("is_active", sa.Boolean, nullable=False, default=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ── materials ──────────────────────────────────────────────────────────────
    op.create_table(
        "materials",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False, unique=True),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("royalty_type", sa.Enum("PER_DUMPER","PER_TON","FIXED","CUSTOM","NONE", name="royaltytype"), nullable=False, default="NONE"),
        sa.Column("royalty_rate", sa.Numeric(12, 2), nullable=True),
        sa.Column("unit", sa.String(50), nullable=False, default="tons"),
        sa.Column("is_active", sa.Boolean, nullable=False, default=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ── material_suppliers ────────────────────────────────────────────────────
    op.create_table(
        "material_suppliers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("supplier_type", sa.Enum("SAND_SUPPLIER","CRUSH_PLANT","BOULDER_SUPPLIER","OTHER", name="suppliertype"), nullable=False, default="OTHER"),
        sa.Column("contact_person", sa.String(255), nullable=True),
        sa.Column("phone", sa.String(50), nullable=True),
        sa.Column("email", sa.String(255), nullable=True),
        sa.Column("address", sa.Text, nullable=True),
        sa.Column("location", sa.String(255), nullable=True),
        sa.Column("status", sa.Enum("ACTIVE","INACTIVE", name="supplierstatus"), nullable=False, default="ACTIVE"),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ── contracts ──────────────────────────────────────────────────────────────
    op.create_table(
        "contracts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("contract_number", sa.String(50), nullable=False, unique=True),
        sa.Column("contractor_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("contractors.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("adda_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("addas.id", ondelete="SET NULL"), nullable=True),
        sa.Column("project_name", sa.String(255), nullable=False),
        sa.Column("material_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("materials.id", ondelete="SET NULL"), nullable=True),
        sa.Column("supplier_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("material_suppliers.id", ondelete="SET NULL"), nullable=True),
        sa.Column("destination", sa.String(255), nullable=True),
        sa.Column("required_dumpers", sa.Integer, nullable=True),
        sa.Column("fare_per_trip", sa.Numeric(12, 2), nullable=True),
        sa.Column("start_date", sa.Date, nullable=True),
        sa.Column("end_date", sa.Date, nullable=True),
        sa.Column("status", sa.Enum("DRAFT","ACTIVE","COMPLETED","SUSPENDED","CANCELLED", name="contractstatus"), nullable=False, default="DRAFT"),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ── trips ──────────────────────────────────────────────────────────────────
    op.create_table(
        "trips",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("trip_number", sa.String(50), nullable=False, unique=True),
        sa.Column("builty_number", sa.String(50), nullable=True),
        sa.Column("trip_date", sa.Date, nullable=False),
        sa.Column("contractor_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("contractors.id", ondelete="SET NULL"), nullable=True),
        sa.Column("contract_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("contracts.id", ondelete="SET NULL"), nullable=True),
        sa.Column("adda_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("addas.id", ondelete="SET NULL"), nullable=True),
        sa.Column("adda_manager_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("adda_managers.id", ondelete="SET NULL"), nullable=True),
        sa.Column("dumper_owner_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("dumper_owners.id", ondelete="SET NULL"), nullable=True),
        sa.Column("dumper_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("dumpers.id", ondelete="SET NULL"), nullable=True),
        sa.Column("driver_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("drivers.id", ondelete="SET NULL"), nullable=True),
        sa.Column("material_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("materials.id", ondelete="SET NULL"), nullable=True),
        sa.Column("supplier_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("material_suppliers.id", ondelete="SET NULL"), nullable=True),
        sa.Column("loading_point", sa.String(255), nullable=True),
        sa.Column("destination", sa.String(255), nullable=True),
        sa.Column("gross_weight_kg", sa.Numeric(12, 3), nullable=True),
        sa.Column("tare_weight_kg", sa.Numeric(12, 3), nullable=True),
        sa.Column("net_weight_kg", sa.Numeric(12, 3), nullable=True),
        sa.Column("net_tons", sa.Numeric(10, 4), nullable=True),
        sa.Column("gross_fare", sa.Numeric(12, 2), nullable=True),
        sa.Column("royalty_amount", sa.Numeric(12, 2), nullable=True),
        sa.Column("royalty_paid_by", sa.Enum("ADDA_MANAGER","CONTRACTOR", name="royaltypaidby"), nullable=True),
        sa.Column("royalty_status", sa.Enum("PENDING","PAID","NOT_APPLICABLE", name="royaltystatus"), nullable=False, default="PENDING"),
        sa.Column("fuel_amount", sa.Numeric(12, 2), nullable=True),
        sa.Column("commission_amount", sa.Numeric(12, 2), nullable=True),
        sa.Column("net_dumper_payment", sa.Numeric(12, 2), nullable=True),
        sa.Column("reaching_status", sa.Enum("PENDING","REACHED","VERIFIED","REJECTED", name="reachingstatus"), nullable=False, default="PENDING"),
        sa.Column("payment_status", sa.Enum("PENDING","PARTIAL","PAID", name="paymentstatus"), nullable=False, default="PENDING"),
        sa.Column("trip_status", sa.Enum("DRAFT","ASSIGNED","BUILTY_ISSUED","LOADING","LOADED","ON_ROUTE","REACHED","MEASUREMENT_VERIFIED","PAYMENT_PENDING","PAID","COMPLETED","CANCELLED", name="tripstatus"), nullable=False, default="DRAFT"),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_trips_trip_status", "trips", ["trip_status"])
    op.create_index("ix_trips_trip_number", "trips", ["trip_number"])
    op.create_index("ix_trips_builty_number", "trips", ["builty_number"])

    # ── measurements ──────────────────────────────────────────────────────────
    op.create_table(
        "measurements",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("trip_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("trips.id", ondelete="CASCADE"), nullable=False),
        sa.Column("builty_number", sa.String(50), nullable=True),
        sa.Column("vehicle_number", sa.String(50), nullable=True),
        sa.Column("gross_weight_kg", sa.Numeric(12, 3), nullable=False),
        sa.Column("tare_weight_kg", sa.Numeric(12, 3), nullable=False),
        sa.Column("net_weight_kg", sa.Numeric(12, 3), nullable=False),
        sa.Column("net_tons", sa.Numeric(10, 4), nullable=False),
        sa.Column("measurement_date", sa.Date, nullable=True),
        sa.Column("weighbridge_name", sa.String(255), nullable=True),
        sa.Column("receipt_number", sa.String(100), nullable=True),
        sa.Column("verification_status", sa.Enum("PENDING","VERIFIED","REJECTED", name="verificationstatus"), nullable=False, default="PENDING"),
        sa.Column("verified_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ── royalties ─────────────────────────────────────────────────────────────
    op.create_table(
        "royalties",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("trip_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("trips.id", ondelete="CASCADE"), nullable=False),
        sa.Column("material_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("materials.id", ondelete="SET NULL"), nullable=True),
        sa.Column("royalty_type", sa.String(50), nullable=True),
        sa.Column("rate", sa.Numeric(12, 2), nullable=True),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("paid_by", sa.Enum("ADDA_MANAGER","CONTRACTOR", name="royaltypaidby"), nullable=True),
        sa.Column("status", sa.Enum("PENDING","PAID","NOT_APPLICABLE", name="royaltystatus"), nullable=False, default="PENDING"),
        sa.Column("receipt_number", sa.String(100), nullable=True),
        sa.Column("payment_date", sa.Date, nullable=True),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ── fuel_records ──────────────────────────────────────────────────────────
    op.create_table(
        "fuel_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("trip_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("trips.id", ondelete="CASCADE"), nullable=False),
        sa.Column("vehicle_number", sa.String(50), nullable=True),
        sa.Column("fuel_liters", sa.Numeric(10, 3), nullable=True),
        sa.Column("fuel_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("fuel_provider", sa.Enum("ADDA_MANAGER","OTHER", name="fuelprovider"), nullable=False, default="ADDA_MANAGER"),
        sa.Column("fuel_date", sa.Date, nullable=True),
        sa.Column("receipt_number", sa.String(100), nullable=True),
        sa.Column("deduct_from_fare", sa.Boolean, nullable=False, default=True),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ── commissions ───────────────────────────────────────────────────────────
    op.create_table(
        "commissions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("trip_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("trips.id", ondelete="CASCADE"), nullable=False),
        sa.Column("gross_fare", sa.Numeric(12, 2), nullable=False),
        sa.Column("commission_type", sa.Enum("FIXED_AMOUNT","PERCENTAGE", name="commissiontype"), nullable=False, default="FIXED_AMOUNT"),
        sa.Column("commission_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("commission_rate", sa.Numeric(6, 4), nullable=True),
        sa.Column("net_fare", sa.Numeric(12, 2), nullable=False),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ── reachings ─────────────────────────────────────────────────────────────
    op.create_table(
        "reachings",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("trip_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("trips.id", ondelete="CASCADE"), nullable=False),
        sa.Column("builty_number", sa.String(50), nullable=True),
        sa.Column("vehicle_number", sa.String(50), nullable=True),
        sa.Column("destination", sa.String(255), nullable=True),
        sa.Column("arrival_date", sa.Date, nullable=True),
        sa.Column("arrival_time", sa.Time, nullable=True),
        sa.Column("receiver_name", sa.String(255), nullable=True),
        sa.Column("received_quantity_tons", sa.Numeric(10, 4), nullable=True),
        sa.Column("status", sa.Enum("PENDING","REACHED","VERIFIED","REJECTED", name="reachingstatus"), nullable=False, default="PENDING"),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ── payments ──────────────────────────────────────────────────────────────
    op.create_table(
        "payments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("trip_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("trips.id", ondelete="CASCADE"), nullable=False),
        sa.Column("party_name", sa.String(255), nullable=True),
        sa.Column("party_type", sa.Enum("DUMPER_OWNER","CONTRACTOR","OTHER", name="partytype"), nullable=False, default="DUMPER_OWNER"),
        sa.Column("party_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("gross_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("deductions", sa.Numeric(12, 2), nullable=False, default=0),
        sa.Column("net_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("paid_amount", sa.Numeric(12, 2), nullable=False, default=0),
        sa.Column("remaining_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("payment_date", sa.Date, nullable=True),
        sa.Column("payment_method", sa.Enum("CASH","BANK_TRANSFER","CHEQUE","OTHER", name="paymentmethod"), nullable=True),
        sa.Column("reference_number", sa.String(100), nullable=True),
        sa.Column("status", sa.Enum("PENDING","PARTIAL","PAID", name="paymentstatus"), nullable=False, default="PENDING"),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("recorded_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ── documents ─────────────────────────────────────────────────────────────
    op.create_table(
        "documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("trip_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("trips.id", ondelete="SET NULL"), nullable=True),
        sa.Column("document_type", sa.Enum("BUILTY","WEIGHBRIDGE","ROYALTY_RECEIPT","FUEL_RECEIPT","REACHING_RECEIPT","PAYMENT_RECEIPT","OTHER", name="documenttype"), nullable=False, default="OTHER"),
        sa.Column("original_filename", sa.String(255), nullable=False),
        sa.Column("stored_filename", sa.String(255), nullable=False, unique=True),
        sa.Column("file_path", sa.String(500), nullable=False),
        sa.Column("file_type", sa.String(50), nullable=False),
        sa.Column("file_size_bytes", sa.Integer, nullable=True),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("uploaded_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # ── audit_logs ────────────────────────────────────────────────────────────
    op.create_table(
        "audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("entity", sa.String(100), nullable=False),
        sa.Column("entity_id", sa.String(100), nullable=True),
        sa.Column("old_value", sa.Text, nullable=True),
        sa.Column("new_value", sa.Text, nullable=True),
        sa.Column("ip_address", sa.String(50), nullable=True),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"])
    op.create_index("ix_audit_logs_entity", "audit_logs", ["entity"])


def downgrade() -> None:
    tables = [
        "audit_logs", "documents", "payments", "reachings",
        "commissions", "fuel_records", "royalties", "measurements",
        "trips", "contracts", "material_suppliers", "materials",
        "adda_managers", "dumpers", "drivers", "dumper_owners",
        "addas", "contractors", "users",
    ]
    for table in tables:
        op.drop_table(table)

    # Drop enums
    for enum_name in [
        "userrole", "contractorstatus", "addastatus", "dumperownerstatus",
        "driverstatus", "dumperstatus", "royaltytype", "suppliertype",
        "supplierstatus", "contractstatus", "tripstatus", "royaltypaidby",
        "royaltystatus", "reachingstatus", "paymentstatus", "verificationstatus",
        "fuelprovider", "commissiontype", "partytype", "paymentmethod", "documenttype",
    ]:
        op.execute(f"DROP TYPE IF EXISTS {enum_name} CASCADE")
