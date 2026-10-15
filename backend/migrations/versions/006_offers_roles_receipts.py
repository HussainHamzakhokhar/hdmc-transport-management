"""Offer workflow, new roles, access requests, fuel stations, material
loadings, notifications, receipts on financial records.

- userrole += DRIVER, MATERIAL_PROVIDER, FUEL_PROVIDER; users get access-request
  fields and google_sub. Existing never-logged-in inactive users become
  PENDING access requests; everyone else stays APPROVED.
- contractstatus += submission/review/offer states; contracts get loading
  point, quantity, royalty payer and review fields.
- transport_offers / offer_recipients (offer -> accept/decline -> allocation).
- trips get offer linkage, dispatch code, fuel station/limit and fare-rate
  snapshot, plus a partial unique index so one dumper can't be on two
  in-progress trips.
- fuel_stations, material_loadings, notifications tables.

Postgres can't drop enum values, so downgrade leaves added values in place.

Revision ID: 006
Revises: 005
Create Date: 2026-10-13
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "006"
down_revision = "005"
branch_labels = None
depends_on = None

UUID = postgresql.UUID(as_uuid=True)

ENUM_ADDITIONS = {
    "userrole": ["DRIVER", "MATERIAL_PROVIDER", "FUEL_PROVIDER"],
    "contractstatus": [
        "SUBMITTED", "UNDER_REVIEW", "CLARIFICATION_REQUESTED", "APPROVED",
        "REJECTED", "PUBLISHED", "ASSIGNED", "IN_PROGRESS",
    ],
    "royaltypaidby": ["HDMC"],
    "fuelprovider": ["FUEL_STATION"],
    "partytype": ["FUEL_PROVIDER", "MATERIAL_PROVIDER"],
    "documenttype": ["MATERIAL_RECEIPT"],
    "suppliertype": ["BRICK_PLANT", "SOIL_SUPPLIER"],
}

ACTIVE_TRIP_STATUSES = "('DRAFT','ASSIGNED','BUILTY_ISSUED','LOADING','LOADED','ON_ROUTE')"


def _existing_enum(name: str) -> postgresql.ENUM:
    return postgresql.ENUM(name=name, create_type=False)


def _timestamps():
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    ]


def upgrade() -> None:
    # ALTER TYPE ... ADD VALUE must commit before the new value is usable.
    with op.get_context().autocommit_block():
        for enum_name, values in ENUM_ADDITIONS.items():
            for value in values:
                op.execute(f"ALTER TYPE {enum_name} ADD VALUE IF NOT EXISTS '{value}'")

    bind = op.get_bind()
    new_enums = {
        "approvalstatus": ["PENDING", "APPROVED", "REJECTED"],
        "fuelpayer": ["HDMC", "DUMPER_OWNER", "ADDA_MANAGER"],
        "offerstatus": ["OPEN", "PARTIALLY_ALLOCATED", "FULLY_ALLOCATED", "CLOSED", "CANCELLED"],
        "offerrateunit": ["PER_DUMPER", "PER_TON"],
        "offerrecipienttype": ["ADDA", "DUMPER_OWNER"],
        "offerresponsestatus": ["PENDING", "ACCEPTED", "DECLINED", "CONFIRMED", "NOT_SELECTED"],
    }
    for name, values in new_enums.items():
        postgresql.ENUM(*values, name=name).create(bind, checkfirst=True)

    # ── users ────────────────────────────────────────────────────────────────
    op.add_column("users", sa.Column(
        "approval_status", _existing_enum("approvalstatus"), nullable=False, server_default="APPROVED"))
    op.add_column("users", sa.Column("requested_role", _existing_enum("userrole"), nullable=True))
    op.add_column("users", sa.Column("organization_name", sa.String(255), nullable=True))
    op.add_column("users", sa.Column("request_details", sa.Text, nullable=True))
    op.add_column("users", sa.Column("rejection_reason", sa.Text, nullable=True))
    op.add_column("users", sa.Column("google_sub", sa.String(255), nullable=True))
    op.create_unique_constraint("uq_users_google_sub", "users", ["google_sub"])
    op.execute(
        "UPDATE users SET approval_status = 'PENDING', requested_role = role "
        "WHERE is_active = false AND last_login_at IS NULL AND deleted_at IS NULL"
    )

    # ── fuel stations ────────────────────────────────────────────────────────
    op.create_table(
        "fuel_stations",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("location", sa.String(255), nullable=True),
        sa.Column("contact_person", sa.String(255), nullable=True),
        sa.Column("phone", sa.String(50), nullable=True),
        sa.Column("email", sa.String(255), nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("user_id", UUID, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        *_timestamps(),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_fuel_stations_id", "fuel_stations", ["id"])
    op.create_index("ix_fuel_stations_name", "fuel_stations", ["name"])

    # ── profile <-> login links ──────────────────────────────────────────────
    op.add_column("drivers", sa.Column("user_id", UUID, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True))
    op.add_column("material_suppliers", sa.Column("user_id", UUID, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True))

    # ── contracts ────────────────────────────────────────────────────────────
    op.add_column("contracts", sa.Column("loading_point", sa.String(255), nullable=True))
    op.add_column("contracts", sa.Column("quantity", sa.Numeric(12, 2), nullable=True))
    op.add_column("contracts", sa.Column("quantity_unit", sa.String(30), nullable=True))
    op.add_column("contracts", sa.Column("royalty_payer", _existing_enum("royaltypaidby"), nullable=True))
    op.add_column("contracts", sa.Column("admin_notes", sa.Text, nullable=True))
    op.add_column("contracts", sa.Column("review_note", sa.Text, nullable=True))
    op.add_column("contracts", sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("contracts", sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("contracts", sa.Column("reviewed_by", UUID, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True))

    # ── offers ───────────────────────────────────────────────────────────────
    op.create_table(
        "transport_offers",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("offer_number", sa.String(50), nullable=False, unique=True),
        sa.Column("contract_id", UUID, sa.ForeignKey("contracts.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("material_id", UUID, sa.ForeignKey("materials.id", ondelete="SET NULL"), nullable=True),
        sa.Column("supplier_id", UUID, sa.ForeignKey("material_suppliers.id", ondelete="SET NULL"), nullable=True),
        sa.Column("fuel_station_id", UUID, sa.ForeignKey("fuel_stations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("loading_point", sa.String(255), nullable=True),
        sa.Column("destination", sa.String(255), nullable=True),
        sa.Column("quantity", sa.Numeric(12, 2), nullable=True),
        sa.Column("quantity_unit", sa.String(30), nullable=True),
        sa.Column("required_dumpers", sa.Integer, nullable=False),
        sa.Column("rate", sa.Numeric(12, 2), nullable=False),
        sa.Column("rate_unit", _existing_enum("offerrateunit"), nullable=False, server_default="PER_DUMPER"),
        sa.Column("commission_type", _existing_enum("commissiontype"), nullable=True),
        sa.Column("commission_amount", sa.Numeric(12, 2), nullable=True),
        sa.Column("commission_rate", sa.Numeric(6, 4), nullable=True),
        sa.Column("distance_km", sa.Numeric(10, 2), nullable=True),
        sa.Column("fuel_limit_liters", sa.Numeric(10, 3), nullable=True),
        sa.Column("expected_loading_date", sa.Date, nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("terms", sa.Text, nullable=True),
        sa.Column("status", _existing_enum("offerstatus"), nullable=False, server_default="OPEN"),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", UUID, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        *_timestamps(),
        sa.CheckConstraint("required_dumpers > 0", name="ck_offer_required_dumpers_positive"),
        sa.CheckConstraint("rate >= 0", name="ck_offer_rate_non_negative"),
    )
    op.create_index("ix_transport_offers_id", "transport_offers", ["id"])
    op.create_index("ix_transport_offers_offer_number", "transport_offers", ["offer_number"])
    op.create_index("ix_transport_offers_contract_id", "transport_offers", ["contract_id"])
    op.create_index("ix_transport_offers_status", "transport_offers", ["status"])

    op.create_table(
        "offer_recipients",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("offer_id", UUID, sa.ForeignKey("transport_offers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("recipient_type", _existing_enum("offerrecipienttype"), nullable=False),
        sa.Column("adda_id", UUID, sa.ForeignKey("addas.id", ondelete="CASCADE"), nullable=True),
        sa.Column("dumper_owner_id", UUID, sa.ForeignKey("dumper_owners.id", ondelete="CASCADE"), nullable=True),
        sa.Column("status", _existing_enum("offerresponsestatus"), nullable=False, server_default="PENDING"),
        sa.Column("dumpers_offered", sa.Integer, nullable=True),
        sa.Column("dumpers_confirmed", sa.Integer, nullable=False, server_default="0"),
        sa.Column("response_note", sa.Text, nullable=True),
        sa.Column("responded_by", UUID, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("confirmed_by", UUID, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
        sa.UniqueConstraint("offer_id", "adda_id", name="uq_offer_recipient_adda"),
        sa.UniqueConstraint("offer_id", "dumper_owner_id", name="uq_offer_recipient_owner"),
        sa.CheckConstraint(
            "(recipient_type = 'ADDA' AND adda_id IS NOT NULL AND dumper_owner_id IS NULL) OR "
            "(recipient_type = 'DUMPER_OWNER' AND dumper_owner_id IS NOT NULL AND adda_id IS NULL)",
            name="ck_offer_recipient_target",
        ),
        sa.CheckConstraint("dumpers_confirmed >= 0", name="ck_offer_recipient_confirmed_non_negative"),
    )
    op.create_index("ix_offer_recipients_id", "offer_recipients", ["id"])
    op.create_index("ix_offer_recipients_offer_id", "offer_recipients", ["offer_id"])
    op.create_index("ix_offer_recipients_adda_id", "offer_recipients", ["adda_id"])
    op.create_index("ix_offer_recipients_dumper_owner_id", "offer_recipients", ["dumper_owner_id"])

    # ── trips ────────────────────────────────────────────────────────────────
    op.add_column("trips", sa.Column("offer_id", UUID, sa.ForeignKey("transport_offers.id", ondelete="SET NULL"), nullable=True))
    op.add_column("trips", sa.Column("offer_recipient_id", UUID, sa.ForeignKey("offer_recipients.id", ondelete="SET NULL"), nullable=True))
    op.add_column("trips", sa.Column("dispatch_code", sa.String(20), nullable=True))
    op.add_column("trips", sa.Column("fuel_station_id", UUID, sa.ForeignKey("fuel_stations.id", ondelete="SET NULL"), nullable=True))
    op.add_column("trips", sa.Column("fuel_limit_liters", sa.Numeric(10, 3), nullable=True))
    op.add_column("trips", sa.Column("fare_rate", sa.Numeric(12, 2), nullable=True))
    op.add_column("trips", sa.Column("fare_rate_unit", sa.String(20), nullable=True))
    op.create_unique_constraint("uq_trips_dispatch_code", "trips", ["dispatch_code"])
    op.create_index("ix_trips_offer_id", "trips", ["offer_id"])
    op.create_index("ix_trips_offer_recipient_id", "trips", ["offer_recipient_id"])
    op.create_index("ix_trips_fuel_station_id", "trips", ["fuel_station_id"])
    op.create_index(
        "ux_trips_dumper_active", "trips", ["dumper_id"], unique=True,
        postgresql_where=sa.text(
            f"dumper_id IS NOT NULL AND deleted_at IS NULL AND trip_status IN {ACTIVE_TRIP_STATUSES}"
        ),
    )

    # ── fuel records ─────────────────────────────────────────────────────────
    op.add_column("fuel_records", sa.Column("fuel_station_id", UUID, sa.ForeignKey("fuel_stations.id", ondelete="SET NULL"), nullable=True))
    op.add_column("fuel_records", sa.Column("fuel_unit", sa.String(20), nullable=False, server_default="LITERS"))
    op.add_column("fuel_records", sa.Column("payer", _existing_enum("fuelpayer"), nullable=False, server_default="HDMC"))
    op.add_column("fuel_records", sa.Column("payment_status", _existing_enum("paymentstatus"), nullable=False, server_default="PENDING"))
    op.add_column("fuel_records", sa.Column("paid_amount", sa.Numeric(12, 2), nullable=False, server_default="0"))
    op.add_column("fuel_records", sa.Column("paid_date", sa.Date, nullable=True))
    op.add_column("fuel_records", sa.Column("document_id", UUID, sa.ForeignKey("documents.id", ondelete="SET NULL"), nullable=True))
    op.add_column("fuel_records", sa.Column("recorded_by", UUID, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True))
    op.create_index("ix_fuel_records_fuel_station_id", "fuel_records", ["fuel_station_id"])

    # ── royalties / payments ─────────────────────────────────────────────────
    op.add_column("royalties", sa.Column("supplier_id", UUID, sa.ForeignKey("material_suppliers.id", ondelete="SET NULL"), nullable=True))
    op.add_column("royalties", sa.Column("document_id", UUID, sa.ForeignKey("documents.id", ondelete="SET NULL"), nullable=True))
    op.add_column("royalties", sa.Column("recorded_by", UUID, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True))
    op.create_index("ix_royalties_supplier_id", "royalties", ["supplier_id"])
    op.add_column("payments", sa.Column("document_id", UUID, sa.ForeignKey("documents.id", ondelete="SET NULL"), nullable=True))

    # ── material loadings ────────────────────────────────────────────────────
    op.create_table(
        "material_loadings",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("trip_id", UUID, sa.ForeignKey("trips.id", ondelete="CASCADE"), nullable=False),
        sa.Column("supplier_id", UUID, sa.ForeignKey("material_suppliers.id", ondelete="SET NULL"), nullable=True),
        sa.Column("material_id", UUID, sa.ForeignKey("materials.id", ondelete="SET NULL"), nullable=True),
        sa.Column("quantity", sa.Numeric(12, 3), nullable=True),
        sa.Column("quantity_unit", sa.String(30), nullable=True),
        sa.Column("amount", sa.Numeric(12, 2), nullable=True),
        sa.Column("payer", _existing_enum("royaltypaidby"), nullable=False, server_default="HDMC"),
        sa.Column("payment_status", _existing_enum("paymentstatus"), nullable=False, server_default="PENDING"),
        sa.Column("paid_amount", sa.Numeric(12, 2), nullable=False, server_default="0"),
        sa.Column("paid_date", sa.Date, nullable=True),
        sa.Column("receipt_number", sa.String(100), nullable=True),
        sa.Column("loading_date", sa.Date, nullable=True),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("document_id", UUID, sa.ForeignKey("documents.id", ondelete="SET NULL"), nullable=True),
        sa.Column("recorded_by", UUID, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        *_timestamps(),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("quantity IS NULL OR quantity >= 0", name="ck_material_loading_quantity"),
        sa.CheckConstraint("amount IS NULL OR amount >= 0", name="ck_material_loading_amount"),
    )
    op.create_index("ix_material_loadings_id", "material_loadings", ["id"])
    op.create_index("ix_material_loadings_trip_id", "material_loadings", ["trip_id"])
    op.create_index("ix_material_loadings_supplier_id", "material_loadings", ["supplier_id"])

    # ── notifications ────────────────────────────────────────────────────────
    op.create_table(
        "notifications",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("user_id", UUID, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("body", sa.Text, nullable=True),
        sa.Column("link", sa.String(500), nullable=True),
        sa.Column("category", sa.String(50), nullable=True),
        sa.Column("is_read", sa.Boolean, nullable=False, server_default=sa.false()),
        *_timestamps(),
    )
    op.create_index("ix_notifications_id", "notifications", ["id"])
    op.create_index("ix_notifications_user_id", "notifications", ["user_id"])
    op.create_index("ix_notifications_is_read", "notifications", ["is_read"])


def downgrade() -> None:
    op.drop_table("notifications")
    op.drop_table("material_loadings")
    op.drop_column("payments", "document_id")
    op.drop_index("ix_royalties_supplier_id", table_name="royalties")
    for col in ("recorded_by", "document_id", "supplier_id"):
        op.drop_column("royalties", col)
    op.drop_index("ix_fuel_records_fuel_station_id", table_name="fuel_records")
    for col in ("recorded_by", "document_id", "paid_date", "paid_amount", "payment_status",
                "payer", "fuel_unit", "fuel_station_id"):
        op.drop_column("fuel_records", col)
    op.drop_index("ux_trips_dumper_active", table_name="trips")
    op.drop_index("ix_trips_fuel_station_id", table_name="trips")
    op.drop_index("ix_trips_offer_recipient_id", table_name="trips")
    op.drop_index("ix_trips_offer_id", table_name="trips")
    op.drop_constraint("uq_trips_dispatch_code", "trips", type_="unique")
    for col in ("fare_rate_unit", "fare_rate", "fuel_limit_liters", "fuel_station_id",
                "dispatch_code", "offer_recipient_id", "offer_id"):
        op.drop_column("trips", col)
    op.drop_table("offer_recipients")
    op.drop_table("transport_offers")
    for col in ("reviewed_by", "reviewed_at", "submitted_at", "review_note", "admin_notes",
                "royalty_payer", "quantity_unit", "quantity", "loading_point"):
        op.drop_column("contracts", col)
    op.drop_column("material_suppliers", "user_id")
    op.drop_column("drivers", "user_id")
    op.drop_table("fuel_stations")
    op.drop_constraint("uq_users_google_sub", "users", type_="unique")
    for col in ("google_sub", "rejection_reason", "request_details", "organization_name",
                "requested_role", "approval_status"):
        op.drop_column("users", col)
    bind = op.get_bind()
    for name in ("offerresponsestatus", "offerrecipienttype", "offerrateunit", "offerstatus",
                 "fuelpayer", "approvalstatus"):
        postgresql.ENUM(name=name).drop(bind, checkfirst=True)
