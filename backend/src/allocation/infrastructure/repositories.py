"""SQLAlchemy repository and Unit of Work for allocations and snapshots."""

from types import TracebackType
from typing import Self
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src._shared.domain.money import Money
from src._shared.domain.percentage import Percentage
from src._shared.infrastructure.uow import SqlAlchemyUnitOfWork
from src.allocation.domain.entities import AllocationSnapshot
from src.cost_center.infrastructure.repositories import SqlAlchemyCostCenterRepository
from src.infrastructure.database.models.allocation import AllocationSnapshotModel


class SqlAlchemyAllocationSnapshotRepository:
    """SQLAlchemy repository for immutable AllocationSnapshot records."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize with an active AsyncSession."""
        self._session = session

    @staticmethod
    def _to_domain(model: AllocationSnapshotModel) -> AllocationSnapshot:
        return AllocationSnapshot(
            id=model.id,
            bulletin_id=model.bulletin_id,
            cost_center_id=model.cost_center_id,
            cost_center_code=model.cost_center_code,
            cost_center_path=model.cost_center_path,
            percentage=Percentage(model.percentage),
            amount=Money(model.amount),
            created_at=model.created_at,
        )

    async def add_many(self, snapshots: list[AllocationSnapshot]) -> None:
        """Persist a batch of immutable allocation snapshots."""
        for snapshot in snapshots:
            self._session.add(
                AllocationSnapshotModel(
                    id=snapshot.id,
                    bulletin_id=snapshot.bulletin_id,
                    cost_center_id=snapshot.cost_center_id,
                    cost_center_code=snapshot.cost_center_code,
                    cost_center_path=snapshot.cost_center_path,
                    percentage=snapshot.percentage.value,
                    amount=snapshot.amount.amount,
                    created_at=snapshot.created_at,
                )
            )

    async def list_by_bulletin(self, bulletin_id: UUID) -> list[AllocationSnapshot]:
        """List allocation snapshots for a given measurement bulletin."""
        stmt = (
            select(AllocationSnapshotModel)
            .where(AllocationSnapshotModel.bulletin_id == bulletin_id)
            .order_by(AllocationSnapshotModel.cost_center_code)
        )
        result = await self._session.execute(stmt)
        return [self._to_domain(m) for m in result.scalars().all()]


class SqlAlchemyAllocationUnitOfWork(SqlAlchemyUnitOfWork):
    """Concrete Unit of Work for allocation previews."""

    cost_centers: SqlAlchemyCostCenterRepository

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        """Initialize with an async session factory."""
        super().__init__(session_factory)

    async def __aenter__(self) -> Self:
        """Open session and bind cost center repository."""
        await super().__aenter__()
        self.cost_centers = SqlAlchemyCostCenterRepository(self.session)
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        """Exit transactional context."""
        await super().__aexit__(exc_type, exc, tb)
