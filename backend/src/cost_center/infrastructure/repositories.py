"""SQLAlchemy repository and Unit of Work for hierarchical CostCenters."""

from types import TracebackType
from typing import Self
from uuid import UUID

from sqlalchemy import delete, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src._shared.infrastructure.audit import SqlAlchemyAuditLog
from src._shared.infrastructure.uow import SqlAlchemyUnitOfWork
from src.cost_center.domain.entities import CostCenter
from src.infrastructure.database.models.master_data import CostCenterModel


class SqlAlchemyCostCenterRepository:
    """SQLAlchemy repository for CostCenter nodes."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize with an active AsyncSession."""
        self._session = session

    @staticmethod
    def _to_domain(model: CostCenterModel) -> CostCenter:
        return CostCenter(
            id=model.id,
            code=model.code,
            name=model.name,
            parent_id=model.parent_id,
            path=model.path,
            is_active=model.is_active,
        )

    async def get_by_id(self, cost_center_id: UUID) -> CostCenter | None:
        """Retrieve a cost center by ID."""
        stmt = select(CostCenterModel).where(CostCenterModel.id == cost_center_id)
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_domain(model) if model is not None else None

    async def get_by_id_for_update(self, cost_center_id: UUID) -> CostCenter | None:
        """Retrieve and lock a cost center row for update."""
        stmt = (
            select(CostCenterModel)
            .where(CostCenterModel.id == cost_center_id)
            .with_for_update()
        )
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_domain(model) if model is not None else None

    async def get_by_code(self, code: str) -> CostCenter | None:
        """Retrieve a cost center by normalized code."""
        stmt = select(CostCenterModel).where(CostCenterModel.code == code)
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_domain(model) if model is not None else None

    async def list_all(self, *, active_only: bool = False) -> list[CostCenter]:
        """List all cost centers ordered by code."""
        stmt = select(CostCenterModel).order_by(CostCenterModel.code)
        if active_only:
            stmt = stmt.where(CostCenterModel.is_active.is_(True))
        result = await self._session.execute(stmt)
        return [self._to_domain(m) for m in result.scalars().all()]

    async def list_descendants_for_update(self, path_prefix: str) -> list[CostCenter]:
        """Lock and return all strict descendants matching path_prefix."""
        stmt = (
            select(CostCenterModel)
            .where(
                CostCenterModel.path.like(f"{path_prefix}%"),
                CostCenterModel.path != path_prefix,
            )
            .order_by(CostCenterModel.path)
            .with_for_update()
        )
        result = await self._session.execute(stmt)
        return [self._to_domain(m) for m in result.scalars().all()]

    async def has_children(self, cost_center_id: UUID) -> bool:
        """Return True if any cost center references this node as parent."""
        stmt = (
            select(CostCenterModel.id)
            .where(CostCenterModel.parent_id == cost_center_id)
            .limit(1)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def is_referenced(self, cost_center_id: UUID) -> bool:
        """Return True if referenced by bulletin_allocations or allocation_snapshots."""
        stmt = text(
            """
            SELECT (
                EXISTS (
                    SELECT 1 FROM bulletin_allocations
                    WHERE cost_center_id = :cost_center_id
                )
                OR EXISTS (
                    SELECT 1 FROM allocation_snapshots
                    WHERE cost_center_id = :cost_center_id
                )
            )
            """
        )
        result = await self._session.execute(stmt, {"cost_center_id": cost_center_id})
        return bool(result.scalar_one())

    async def add(self, cost_center: CostCenter) -> None:
        """Persist a new cost center."""
        self._session.add(
            CostCenterModel(
                id=cost_center.id,
                code=cost_center.code,
                name=cost_center.name,
                parent_id=cost_center.parent_id,
                path=cost_center.path,
                is_active=cost_center.is_active,
            )
        )

    async def save(self, cost_center: CostCenter) -> None:
        """Persist updates to an existing cost center."""
        stmt = (
            update(CostCenterModel)
            .where(CostCenterModel.id == cost_center.id)
            .values(
                code=cost_center.code,
                name=cost_center.name,
                parent_id=cost_center.parent_id,
                path=cost_center.path,
                is_active=cost_center.is_active,
            )
        )
        await self._session.execute(stmt)

    async def delete(self, cost_center_id: UUID) -> None:
        """Hard-delete an unreferenced cost center."""
        stmt = delete(CostCenterModel).where(CostCenterModel.id == cost_center_id)
        await self._session.execute(stmt)


class SqlAlchemyCostCenterUnitOfWork(SqlAlchemyUnitOfWork):
    """Concrete Unit of Work for the cost_center bounded context."""

    cost_centers: SqlAlchemyCostCenterRepository
    audit_log: SqlAlchemyAuditLog

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        """Initialize with an async session factory."""
        super().__init__(session_factory)

    async def __aenter__(self) -> Self:
        """Open session and bind cost center repositories."""
        await super().__aenter__()
        self.cost_centers = SqlAlchemyCostCenterRepository(self.session)
        self.audit_log = SqlAlchemyAuditLog(self.session)
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        """Exit transactional context."""
        await super().__aexit__(exc_type, exc, tb)
