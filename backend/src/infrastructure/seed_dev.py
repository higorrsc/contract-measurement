"""Idempotent development database seed script for PostgreSQL."""

from __future__ import annotations

import asyncio
import os
from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from src.access.infrastructure.security import Argon2PasswordHasher
from src.analytics.infrastructure.sql_views import (
    CONTRACT_HEALTH_VIEW_SQL,
    COST_CENTER_ROLLUP_VIEW_SQL,
)
from src.infrastructure.database.base import Base
import src.infrastructure.database.models  # noqa: F401
from src.infrastructure.database.models.access import UserModel
from src.infrastructure.database.models.contract import ContractModel
from src.infrastructure.database.models.master_data import (
    CostCenterModel,
    SupplierModel,
)
from src.infrastructure.database.models.measurement import (
    BulletinAllocationModel,
    InvoiceModel,
    MeasurementBulletinModel,
)

DEFAULT_DEV_DATABASE_URL = (
    "postgresql+asyncpg://contract_user:change_me_postgres_password"
    "@127.0.0.1:5432/contract_measurement"
)


async def seed_dev(database_url: str) -> None:
    """Reset and populate the development database with users, master data, contracts, and bulletins."""
    engine = create_async_engine(database_url, pool_pre_ping=True, future=True)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.execute(text(CONTRACT_HEALTH_VIEW_SQL))
        await conn.execute(text(COST_CENTER_ROLLUP_VIEW_SQL))
        await conn.execute(
            text(
                "TRUNCATE TABLE invoices, bulletin_allocations, measurement_bulletins, "
                "contracts, cost_centers, suppliers, refresh_tokens, "
                "audit_logs, users RESTART IDENTITY CASCADE"
            )
        )

    hasher = Argon2PasswordHasher()
    password_hash = hasher.hash("Secret123!")
    now = datetime(2026, 2, 1, 12, 0, tzinfo=UTC)

    async with session_factory() as session:
        admin_id = UUID("00000000-0000-0000-0000-000000000101")
        operator_id = UUID("00000000-0000-0000-0000-000000000102")
        approver_id = UUID("00000000-0000-0000-0000-000000000103")

        sup1_id = UUID("10000000-0000-0000-0000-000000000101")
        sup2_id = UUID("10000000-0000-0000-0000-000000000102")

        cc_root_id = UUID("20000000-0000-0000-0000-000000000101")
        cc_north_id = UUID("20000000-0000-0000-0000-000000000102")
        cc_south_id = UUID("20000000-0000-0000-0000-000000000103")
        cc_maint_id = UUID("20000000-0000-0000-0000-000000000104")
        cc_log_id = UUID("20000000-0000-0000-0000-000000000105")

        ct1_id = UUID("30000000-0000-0000-0000-000000000101")
        ct2_id = UUID("30000000-0000-0000-0000-000000000102")

        bm1_id = UUID("40000000-0000-0000-0000-000000000101")
        bm2_id = UUID("40000000-0000-0000-0000-000000000102")
        bm3_id = UUID("40000000-0000-0000-0000-000000000103")
        bm4_id = UUID("40000000-0000-0000-0000-000000000104")
        bm5_id = UUID("40000000-0000-0000-0000-000000000105")

        session.add_all(
            [
                UserModel(
                    id=admin_id,
                    email="admin@example.com",
                    hashed_password=password_hash,
                    role="ADMIN",
                    is_active=True,
                    token_version=1,
                ),
                UserModel(
                    id=operator_id,
                    email="operator@example.com",
                    hashed_password=password_hash,
                    role="OPERATOR",
                    is_active=True,
                    token_version=1,
                ),
                UserModel(
                    id=approver_id,
                    email="approver@example.com",
                    hashed_password=password_hash,
                    role="APPROVER",
                    is_active=True,
                    token_version=1,
                ),
                SupplierModel(
                    id=sup1_id,
                    tax_id="12345678000199",
                    legal_name="Acme Engineering Ltd",
                    is_active=True,
                ),
                SupplierModel(
                    id=sup2_id,
                    tax_id="98765432000188",
                    legal_name="TechBuild Solutions S.A.",
                    is_active=True,
                ),
            ]
        )
        await session.flush()

        session.add(
            CostCenterModel(
                id=cc_root_id,
                code="CC-100",
                name="Operations",
                parent_id=None,
                path=f"/{cc_root_id}/",
                is_active=True,
            )
        )
        await session.flush()

        session.add_all(
            [
                CostCenterModel(
                    id=cc_north_id,
                    code="CC-110",
                    name="North Plant",
                    parent_id=cc_root_id,
                    path=f"/{cc_root_id}/{cc_north_id}/",
                    is_active=True,
                ),
                CostCenterModel(
                    id=cc_south_id,
                    code="CC-120",
                    name="South Plant",
                    parent_id=cc_root_id,
                    path=f"/{cc_root_id}/{cc_south_id}/",
                    is_active=True,
                ),
            ]
        )
        await session.flush()

        session.add_all(
            [
                CostCenterModel(
                    id=cc_maint_id,
                    code="CC-111",
                    name="Maintenance",
                    parent_id=cc_north_id,
                    path=f"/{cc_root_id}/{cc_north_id}/{cc_maint_id}/",
                    is_active=True,
                ),
                CostCenterModel(
                    id=cc_log_id,
                    code="CC-112",
                    name="Logistics",
                    parent_id=cc_north_id,
                    path=f"/{cc_root_id}/{cc_north_id}/{cc_log_id}/",
                    is_active=True,
                ),
                ContractModel(
                    id=ct1_id,
                    supplier_id=sup1_id,
                    contract_number="CT-2026-001",
                    total_value=Decimal("100000.00"),
                    reserved_balance=Decimal("15000.00"),
                    consumed_balance=Decimal("25000.00"),
                    status="ACTIVE",
                    start_date=date(2026, 1, 1),
                    end_date=date(2026, 12, 31),
                ),
                ContractModel(
                    id=ct2_id,
                    supplier_id=sup2_id,
                    contract_number="CT-2026-002",
                    total_value=Decimal("50000.00"),
                    reserved_balance=Decimal("5000.00"),
                    consumed_balance=Decimal("0.00"),
                    status="ACTIVE",
                    start_date=date(2026, 1, 1),
                    end_date=date(2026, 12, 31),
                ),
            ]
        )
        await session.flush()

        session.add_all(
            [
                MeasurementBulletinModel(
                    id=bm1_id,
                    contract_id=ct1_id,
                    bulletin_number="BM-2026-001",
                    period_start=date(2026, 1, 1),
                    period_end=date(2026, 1, 31),
                    total_amount=Decimal("25000.00"),
                    status="COMPLETED",
                    created_by=operator_id,
                    submitted_by=operator_id,
                    approved_by=approver_id,
                    submitted_at=now,
                    approved_at=now,
                    completed_at=now,
                ),
                MeasurementBulletinModel(
                    id=bm2_id,
                    contract_id=ct1_id,
                    bulletin_number="BM-2026-002",
                    period_start=date(2026, 2, 1),
                    period_end=date(2026, 2, 28),
                    total_amount=Decimal("10000.00"),
                    status="APPROVED",
                    created_by=operator_id,
                    submitted_by=operator_id,
                    approved_by=approver_id,
                    submitted_at=now,
                    approved_at=now,
                ),
                MeasurementBulletinModel(
                    id=bm3_id,
                    contract_id=ct1_id,
                    bulletin_number="BM-2026-003",
                    period_start=date(2026, 3, 1),
                    period_end=date(2026, 3, 31),
                    total_amount=Decimal("5000.00"),
                    status="SUBMITTED",
                    created_by=operator_id,
                    submitted_by=operator_id,
                    submitted_at=now,
                ),
                MeasurementBulletinModel(
                    id=bm4_id,
                    contract_id=ct2_id,
                    bulletin_number="BM-2026-004",
                    period_start=date(2026, 3, 1),
                    period_end=date(2026, 3, 31),
                    total_amount=Decimal("5000.00"),
                    status="SUBMITTED",
                    created_by=operator_id,
                    submitted_by=operator_id,
                    submitted_at=now,
                ),
                MeasurementBulletinModel(
                    id=bm5_id,
                    contract_id=ct2_id,
                    bulletin_number="BM-2026-005",
                    period_start=date(2026, 4, 1),
                    period_end=date(2026, 4, 30),
                    total_amount=Decimal("3000.00"),
                    status="DRAFT",
                    created_by=operator_id,
                ),
            ]
        )
        await session.flush()

        session.add_all(
            [
                BulletinAllocationModel(
                    id=UUID("50000000-0000-0000-0000-000000000101"),
                    bulletin_id=bm1_id,
                    cost_center_id=cc_maint_id,
                    percentage=Decimal("60.00"),
                    amount=Decimal("15000.00"),
                ),
                BulletinAllocationModel(
                    id=UUID("50000000-0000-0000-0000-000000000102"),
                    bulletin_id=bm1_id,
                    cost_center_id=cc_log_id,
                    percentage=Decimal("40.00"),
                    amount=Decimal("10000.00"),
                ),
                BulletinAllocationModel(
                    id=UUID("50000000-0000-0000-0000-000000000103"),
                    bulletin_id=bm2_id,
                    cost_center_id=cc_maint_id,
                    percentage=Decimal("100.00"),
                    amount=Decimal("10000.00"),
                ),
                BulletinAllocationModel(
                    id=UUID("50000000-0000-0000-0000-000000000104"),
                    bulletin_id=bm3_id,
                    cost_center_id=cc_south_id,
                    percentage=Decimal("100.00"),
                    amount=Decimal("5000.00"),
                ),
                BulletinAllocationModel(
                    id=UUID("50000000-0000-0000-0000-000000000105"),
                    bulletin_id=bm4_id,
                    cost_center_id=cc_log_id,
                    percentage=Decimal("100.00"),
                    amount=Decimal("5000.00"),
                ),
                BulletinAllocationModel(
                    id=UUID("50000000-0000-0000-0000-000000000106"),
                    bulletin_id=bm5_id,
                    cost_center_id=cc_maint_id,
                    percentage=Decimal("100.00"),
                    amount=None,
                ),
                InvoiceModel(
                    id=UUID("60000000-0000-0000-0000-000000000101"),
                    bulletin_id=bm1_id,
                    invoice_number="NF-2026-0001",
                    amount=Decimal("25000.00"),
                    status="RECEIVED",
                    issued_at=now,
                    received_at=now,
                ),
                InvoiceModel(
                    id=UUID("60000000-0000-0000-0000-000000000102"),
                    bulletin_id=bm2_id,
                    invoice_number=None,
                    amount=Decimal("10000.00"),
                    status="PENDING_RECEIPT",
                    issued_at=now,
                    received_at=None,
                ),
            ]
        )
        await session.commit()

    await engine.dispose()


if __name__ == "__main__":
    db_url = os.getenv("DATABASE_URL", DEFAULT_DEV_DATABASE_URL)
    asyncio.run(seed_dev(db_url))
    print(f"Development seed completed on {db_url}")
