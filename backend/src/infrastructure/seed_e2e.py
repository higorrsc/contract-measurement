"""Idempotent E2E database bootstrap and seed script for PostgreSQL."""

from __future__ import annotations

import asyncio
import os
from datetime import date
from decimal import Decimal
from urllib.parse import urlparse
from uuid import UUID

import asyncpg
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

DEFAULT_E2E_DATABASE_URL = (
    "postgresql+asyncpg://contract_user:change_me_postgres_password"
    "@127.0.0.1:5432/contract_measurement_e2e"
)


async def _ensure_database_exists(database_url: str) -> None:
    parsed = urlparse(database_url.replace("postgresql+asyncpg://", "postgresql://"))
    target_db = parsed.path.lstrip("/") or "contract_measurement_e2e"
    admin_dsn = (
        f"postgresql://{parsed.username}:{parsed.password}"
        f"@{parsed.hostname}:{parsed.port or 5432}/postgres"
    )
    conn = await asyncpg.connect(admin_dsn)
    try:
        exists = await conn.fetchval(
            "SELECT 1 FROM pg_database WHERE datname = $1", target_db
        )
        if not exists:
            await conn.execute(f'CREATE DATABASE "{target_db}"')
    finally:
        await conn.close()


async def seed_e2e(database_url: str) -> None:
    """Create schema/views if needed, truncate all tables, and insert E2E data."""
    await _ensure_database_exists(database_url)

    engine = create_async_engine(database_url, pool_pre_ping=True, future=True)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.execute(text(CONTRACT_HEALTH_VIEW_SQL))
        await conn.execute(text(COST_CENTER_ROLLUP_VIEW_SQL))
        await conn.execute(
            text(
                "TRUNCATE TABLE bulletin_allocations, measurement_bulletins, "
                "contracts, cost_centers, suppliers, refresh_tokens, "
                "audit_logs, users RESTART IDENTITY CASCADE"
            )
        )

    hasher = Argon2PasswordHasher()
    password_hash = hasher.hash("E2ePassword123!")

    async with session_factory() as session:
        admin_id = UUID("00000000-0000-0000-0000-000000000001")
        operator_id = UUID("00000000-0000-0000-0000-000000000002")
        approver_id = UUID("00000000-0000-0000-0000-000000000003")
        supplier_id = UUID("10000000-0000-0000-0000-000000000001")
        cc_root_id = UUID("20000000-0000-0000-0000-000000000001")
        cc_child_id = UUID("20000000-0000-0000-0000-000000000002")
        cc_leaf_id = UUID("20000000-0000-0000-0000-000000000003")
        contract_id = UUID("30000000-0000-0000-0000-000000000001")

        session.add_all(
            [
                UserModel(
                    id=admin_id,
                    email="admin@e2e.local",
                    hashed_password=password_hash,
                    role="ADMIN",
                    is_active=True,
                    token_version=1,
                ),
                UserModel(
                    id=operator_id,
                    email="operator@e2e.local",
                    hashed_password=password_hash,
                    role="OPERATOR",
                    is_active=True,
                    token_version=1,
                ),
                UserModel(
                    id=approver_id,
                    email="approver@e2e.local",
                    hashed_password=password_hash,
                    role="APPROVER",
                    is_active=True,
                    token_version=1,
                ),
                SupplierModel(
                    id=supplier_id,
                    tax_id="12345678000199",
                    legal_name="Acme Engineering Ltd",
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

        session.add(
            CostCenterModel(
                id=cc_child_id,
                code="CC-110",
                name="North Plant",
                parent_id=cc_root_id,
                path=f"/{cc_root_id}/{cc_child_id}/",
                is_active=True,
            )
        )
        await session.flush()

        session.add_all(
            [
                CostCenterModel(
                    id=cc_leaf_id,
                    code="CC-111",
                    name="Maintenance",
                    parent_id=cc_child_id,
                    path=f"/{cc_root_id}/{cc_child_id}/{cc_leaf_id}/",
                    is_active=True,
                ),
                ContractModel(
                    id=contract_id,
                    supplier_id=supplier_id,
                    contract_number="CT-2026-001",
                    total_value=Decimal("100000.00"),
                    reserved_balance=Decimal("0.00"),
                    consumed_balance=Decimal("0.00"),
                    status="ACTIVE",
                    start_date=date(2026, 1, 1),
                    end_date=date(2026, 12, 31),
                ),
            ]
        )
        await session.commit()

    await engine.dispose()


if __name__ == "__main__":
    db_url = os.getenv("E2E_DATABASE_URL", DEFAULT_E2E_DATABASE_URL)
    asyncio.run(seed_e2e(db_url))
    print(f"E2E seed completed on {db_url}")
