"""Initial database schema and analytics views.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-18 15:20:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from src.analytics.infrastructure.sql_views import (
    CONTRACT_HEALTH_VIEW_SQL,
    COST_CENTER_ROLLUP_VIEW_SQL,
)

revision: str = "0001_initial_schema"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create initial tables, indexes, constraints, and analytics views."""
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(length=255), nullable=False, unique=True),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("token_version", sa.Integer(), nullable=False, server_default="1"),
    )

    op.create_table(
        "refresh_tokens",
        sa.Column("jti", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked", sa.Boolean(), nullable=False, server_default="false"),
    )
    op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"])

    op.create_table(
        "suppliers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tax_id", sa.String(length=32), nullable=False, unique=True),
        sa.Column("legal_name", sa.String(length=255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
    )

    op.create_table(
        "cost_centers",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("code", sa.String(length=64), nullable=False, unique=True),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column(
            "parent_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("cost_centers.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column("path", sa.String(length=1024), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
    )
    op.create_index("ix_cost_centers_parent_id", "cost_centers", ["parent_id"])
    op.create_index(
        "ix_cost_centers_path_pattern",
        "cost_centers",
        ["path"],
        postgresql_ops={"path": "text_pattern_ops"},
    )

    op.create_table(
        "audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("action", sa.String(length=32), nullable=False),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "contracts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "supplier_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("suppliers.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("contract_number", sa.String(length=64), nullable=False, unique=True),
        sa.Column("total_value", sa.Numeric(19, 2), nullable=False),
        sa.Column(
            "reserved_balance",
            sa.Numeric(19, 2),
            nullable=False,
            server_default="0.00",
        ),
        sa.Column(
            "consumed_balance",
            sa.Numeric(19, 2),
            nullable=False,
            server_default="0.00",
        ),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.CheckConstraint(
            "reserved_balance >= 0 AND consumed_balance >= 0 "
            "AND reserved_balance + consumed_balance <= total_value",
            name="ck_contracts_balance_ledger",
        ),
    )
    op.create_index("ix_contracts_supplier_id", "contracts", ["supplier_id"])

    op.create_table(
        "measurement_bulletins",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "contract_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("contracts.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("bulletin_number", sa.String(length=64), nullable=False, unique=True),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("total_amount", sa.Numeric(19, 2), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("submitted_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("approved_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_measurement_bulletins_contract_id",
        "measurement_bulletins",
        ["contract_id"],
    )
    op.create_index(
        "ix_measurement_bulletins_status",
        "measurement_bulletins",
        ["status"],
    )

    op.create_table(
        "bulletin_allocations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "bulletin_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("measurement_bulletins.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "cost_center_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("cost_centers.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("percentage", sa.Numeric(5, 2), nullable=False),
        sa.Column("amount", sa.Numeric(19, 2), nullable=True),
    )
    op.create_index(
        "ix_bulletin_allocations_bulletin_id",
        "bulletin_allocations",
        ["bulletin_id"],
    )
    op.create_index(
        "ix_bulletin_allocations_cost_center_id",
        "bulletin_allocations",
        ["cost_center_id"],
    )

    op.create_table(
        "allocation_snapshots",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "bulletin_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("measurement_bulletins.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "cost_center_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("cost_centers.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("cost_center_code", sa.String(length=64), nullable=False),
        sa.Column("cost_center_path", sa.String(length=1024), nullable=False),
        sa.Column("percentage", sa.Numeric(5, 2), nullable=False),
        sa.Column("amount", sa.Numeric(19, 2), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_allocation_snapshots_bulletin_id",
        "allocation_snapshots",
        ["bulletin_id"],
    )
    op.create_index(
        "ix_allocation_snapshots_cost_center_id",
        "allocation_snapshots",
        ["cost_center_id"],
    )

    op.create_table(
        "invoices",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "bulletin_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("measurement_bulletins.id", ondelete="RESTRICT"),
            nullable=False,
            unique=True,
        ),
        sa.Column("invoice_number", sa.String(length=64), nullable=True),
        sa.Column("amount", sa.Numeric(19, 2), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.execute(sa.text(CONTRACT_HEALTH_VIEW_SQL))
    op.execute(sa.text(COST_CENTER_ROLLUP_VIEW_SQL))


def downgrade() -> None:
    """Drop analytics views and initial tables in reverse dependency order."""
    op.execute(sa.text("DROP VIEW IF EXISTS v_cost_center_rollups;"))
    op.execute(sa.text("DROP VIEW IF EXISTS v_contract_health;"))
    op.drop_table("invoices")
    op.drop_table("allocation_snapshots")
    op.drop_table("bulletin_allocations")
    op.drop_table("measurement_bulletins")
    op.drop_table("contracts")
    op.drop_table("audit_logs")
    op.drop_table("cost_centers")
    op.drop_table("suppliers")
    op.drop_table("refresh_tokens")
    op.drop_table("users")
