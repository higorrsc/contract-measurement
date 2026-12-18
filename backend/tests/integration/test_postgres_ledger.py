"""PostgreSQL 17 integration tests for migrations, concurrency, and views."""

import asyncio
from datetime import date
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from testcontainers.postgres import PostgresContainer

from src._shared.domain.exceptions import ConflictError
from src._shared.domain.money import Money
from src._shared.domain.percentage import Percentage
from src.allocation.domain.services import AllocationTargetInput
from src.analytics.infrastructure.sql_views import SqlAlchemyAnalyticsQueryAdapter
from src.contract.domain.entities import Contract, ContractStatus
from src.contract.infrastructure.repositories import SqlAlchemyContractUnitOfWork
from src.cost_center.application.use_cases import (
    CreateCostCenterUseCase,
    ReparentCostCenterUseCase,
)
from src.cost_center.infrastructure.repositories import SqlAlchemyCostCenterUnitOfWork
from src.infrastructure.database.session import create_engine, create_session_factory
from src.measurement.application.use_cases import (
    ApproveBulletinUseCase,
    CreateBulletinUseCase,
    SubmitBulletinUseCase,
)
from src.measurement.infrastructure.repositories import (
    SqlAlchemyMeasurementUnitOfWork,
)
from src.vendor.application.use_cases import CreateSupplierUseCase
from src.vendor.infrastructure.repositories import SqlAlchemyVendorUnitOfWork


def _run_migrations(sync_url: str) -> None:
    backend_dir = Path(__file__).resolve().parents[2]
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option(
        "script_location",
        str(backend_dir / "src" / "infrastructure" / "database" / "migrations"),
    )
    alembic_cfg.set_main_option("sqlalchemy.url", sync_url)
    command.upgrade(alembic_cfg, "head")


@pytest.mark.integration
async def test_should_enforce_concurrent_reservations_reparent_and_views() -> None:
    with PostgresContainer("postgres:17-alpine") as pg:
        sync_url = pg.get_connection_url()
        async_url = sync_url.replace("postgresql+psycopg2://", "postgresql+asyncpg://")
        if async_url == sync_url:
            async_url = sync_url.replace("postgresql://", "postgresql+asyncpg://")

        await asyncio.to_thread(_run_migrations, async_url)

        engine = create_engine(async_url)
        session_factory: async_sessionmaker[AsyncSession] = create_session_factory(
            engine
        )
        try:
            actor_admin = uuid4()
            actor_op = uuid4()
            actor_app = uuid4()

            vendor_uow = SqlAlchemyVendorUnitOfWork(session_factory)
            supplier = await CreateSupplierUseCase(vendor_uow).execute(
                actor_id=actor_admin,
                tax_id="12345678000190",
                legal_name="Postgres Test Supplier",
            )

            cc_uow = SqlAlchemyCostCenterUnitOfWork(session_factory)
            root = await CreateCostCenterUseCase(cc_uow).execute(
                actor_id=actor_admin, code="ENG", name="Engineering"
            )
            ops = await CreateCostCenterUseCase(cc_uow).execute(
                actor_id=actor_admin, code="OPS", name="Operations"
            )
            leaf = await CreateCostCenterUseCase(cc_uow).execute(
                actor_id=actor_admin,
                code="ENG-1",
                name="Platform",
                parent_id=root.id,
            )

            # Reparent leaf under OPS and verify path update
            moved = await ReparentCostCenterUseCase(cc_uow).execute(
                actor_id=actor_admin,
                cost_center_id=leaf.id,
                new_parent_id=ops.id,
            )
            assert moved.path == f"/{ops.id}/{leaf.id}/"

            contract = Contract(
                id=uuid4(),
                supplier_id=supplier.id,
                contract_number="CT-PG-001",
                total_value=Money.from_value("100.00"),
                reserved_balance=Money.zero(),
                consumed_balance=Money.zero(),
                status=ContractStatus.ACTIVE,
                start_date=date(2026, 1, 1),
                end_date=date(2026, 12, 31),
            )
            async with SqlAlchemyContractUnitOfWork(session_factory) as ct_uow:
                await ct_uow.contracts.add(contract)
                await ct_uow.commit()

            # Create two 60.00 bulletins and submit concurrently -> only one may win
            b1 = await CreateBulletinUseCase(
                SqlAlchemyMeasurementUnitOfWork(session_factory)
            ).execute(
                actor_id=actor_op,
                contract_id=contract.id,
                bulletin_number="BM-PG-1",
                period_start=date(2026, 1, 1),
                period_end=date(2026, 1, 31),
                total_amount=Money.from_value("60.00"),
                allocations=[
                    AllocationTargetInput(ops.id, Percentage.from_value("100.00"))
                ],
            )
            b2 = await CreateBulletinUseCase(
                SqlAlchemyMeasurementUnitOfWork(session_factory)
            ).execute(
                actor_id=actor_op,
                contract_id=contract.id,
                bulletin_number="BM-PG-2",
                period_start=date(2026, 2, 1),
                period_end=date(2026, 2, 28),
                total_amount=Money.from_value("60.00"),
                allocations=[
                    AllocationTargetInput(ops.id, Percentage.from_value("100.00"))
                ],
            )

            results = await asyncio.gather(
                SubmitBulletinUseCase(
                    SqlAlchemyMeasurementUnitOfWork(session_factory)
                ).execute(actor_id=actor_op, bulletin_id=b1.id),
                SubmitBulletinUseCase(
                    SqlAlchemyMeasurementUnitOfWork(session_factory)
                ).execute(actor_id=actor_op, bulletin_id=b2.id),
                return_exceptions=True,
            )
            successes = [r for r in results if not isinstance(r, Exception)]
            conflicts = [r for r in results if isinstance(r, ConflictError)]
            assert len(successes) == 1
            assert len(conflicts) == 1

            winner = successes[0]
            assert not isinstance(winner, BaseException)
            await ApproveBulletinUseCase(
                SqlAlchemyMeasurementUnitOfWork(session_factory)
            ).execute(actor_id=actor_app, bulletin_id=winner.id)

            analytics = SqlAlchemyAnalyticsQueryAdapter(session_factory)
            health = await analytics.list_contract_health()
            assert len(health) == 1
            assert health[0].consumed_balance == "60.00"
            assert health[0].available_balance == "40.00"
            assert health[0].consumed_percentage == "60.00"

            rollups = {r.code: r for r in await analytics.list_cost_center_rollups()}
            assert rollups["OPS"].subtree_allocated_amount == "60.00"
            assert rollups["ENG-1"].direct_allocated_amount == "60.00"
        finally:
            await engine.dispose()
