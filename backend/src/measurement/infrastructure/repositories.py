"""SQLAlchemy repositories and Unit of Work for measurement bulletins and invoices."""

from types import TracebackType
from typing import Self
from uuid import UUID

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src._shared.domain.money import Money
from src._shared.domain.percentage import Percentage
from src._shared.infrastructure.audit import SqlAlchemyAuditLog
from src._shared.infrastructure.uow import SqlAlchemyUnitOfWork
from src.allocation.infrastructure.repositories import (
    SqlAlchemyAllocationSnapshotRepository,
)
from src.contract.infrastructure.repositories import SqlAlchemyContractRepository
from src.cost_center.infrastructure.repositories import SqlAlchemyCostCenterRepository
from src.infrastructure.database.models.measurement import (
    BulletinAllocationModel,
    InvoiceModel,
    MeasurementBulletinModel,
)
from src.measurement.domain.entities import (
    BulletinAllocation,
    BulletinStatus,
    MeasurementBulletin,
)
from src.measurement.domain.invoice import Invoice, InvoiceStatus


class SqlAlchemyMeasurementBulletinRepository:
    """SQLAlchemy repository for MeasurementBulletin aggregates."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize with an active AsyncSession."""
        self._session = session

    async def _load_allocations(self, bulletin_id: UUID) -> list[BulletinAllocation]:
        stmt = (
            select(BulletinAllocationModel)
            .where(BulletinAllocationModel.bulletin_id == bulletin_id)
            .order_by(BulletinAllocationModel.cost_center_id)
        )
        result = await self._session.execute(stmt)
        return [
            BulletinAllocation(
                id=m.id,
                bulletin_id=m.bulletin_id,
                cost_center_id=m.cost_center_id,
                percentage=Percentage(m.percentage),
                amount=Money(m.amount) if m.amount is not None else None,
            )
            for m in result.scalars().all()
        ]

    @staticmethod
    def _to_domain(
        model: MeasurementBulletinModel,
        allocations: list[BulletinAllocation],
    ) -> MeasurementBulletin:
        return MeasurementBulletin(
            id=model.id,
            contract_id=model.contract_id,
            bulletin_number=model.bulletin_number,
            period_start=model.period_start,
            period_end=model.period_end,
            total_amount=Money(model.total_amount),
            status=BulletinStatus(model.status),
            allocations=allocations,
            created_by=model.created_by,
            submitted_by=model.submitted_by,
            approved_by=model.approved_by,
            rejection_reason=model.rejection_reason,
            submitted_at=model.submitted_at,
            approved_at=model.approved_at,
            completed_at=model.completed_at,
            cancelled_at=model.cancelled_at,
        )

    async def get_by_id(self, bulletin_id: UUID) -> MeasurementBulletin | None:
        """Retrieve a bulletin and its allocations by ID."""
        stmt = select(MeasurementBulletinModel).where(
            MeasurementBulletinModel.id == bulletin_id
        )
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        if model is None:
            return None
        allocations = await self._load_allocations(model.id)
        return self._to_domain(model, allocations)

    async def get_by_id_for_update(
        self, bulletin_id: UUID
    ) -> MeasurementBulletin | None:
        """Retrieve and lock a bulletin row using SELECT ... FOR UPDATE."""
        stmt = (
            select(MeasurementBulletinModel)
            .where(MeasurementBulletinModel.id == bulletin_id)
            .with_for_update()
        )
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        if model is None:
            return None
        allocations = await self._load_allocations(model.id)
        return self._to_domain(model, allocations)

    async def get_by_number(self, bulletin_number: str) -> MeasurementBulletin | None:
        """Retrieve a bulletin by normalized bulletin number."""
        stmt = select(MeasurementBulletinModel).where(
            MeasurementBulletinModel.bulletin_number == bulletin_number
        )
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        if model is None:
            return None
        allocations = await self._load_allocations(model.id)
        return self._to_domain(model, allocations)

    async def list_all(self) -> list[MeasurementBulletin]:
        """List all measurement bulletins ordered by bulletin number."""
        stmt = select(MeasurementBulletinModel).order_by(
            MeasurementBulletinModel.bulletin_number
        )
        result = await self._session.execute(stmt)
        models = result.scalars().all()
        bulletins: list[MeasurementBulletin] = []
        for model in models:
            allocations = await self._load_allocations(model.id)
            bulletins.append(self._to_domain(model, allocations))
        return bulletins

    async def add(self, bulletin: MeasurementBulletin) -> None:
        """Persist a new bulletin and its allocations."""
        self._session.add(
            MeasurementBulletinModel(
                id=bulletin.id,
                contract_id=bulletin.contract_id,
                bulletin_number=bulletin.bulletin_number,
                period_start=bulletin.period_start,
                period_end=bulletin.period_end,
                total_amount=bulletin.total_amount.amount,
                status=bulletin.status.value,
                created_by=bulletin.created_by,
                submitted_by=bulletin.submitted_by,
                approved_by=bulletin.approved_by,
                rejection_reason=bulletin.rejection_reason,
                submitted_at=bulletin.submitted_at,
                approved_at=bulletin.approved_at,
                completed_at=bulletin.completed_at,
                cancelled_at=bulletin.cancelled_at,
            )
        )
        for alloc in bulletin.allocations:
            self._session.add(
                BulletinAllocationModel(
                    id=alloc.id,
                    bulletin_id=bulletin.id,
                    cost_center_id=alloc.cost_center_id,
                    percentage=alloc.percentage.value,
                    amount=alloc.amount.amount if alloc.amount is not None else None,
                )
            )

    async def save(self, bulletin: MeasurementBulletin) -> None:
        """Persist state and allocation changes on an existing bulletin."""
        stmt = (
            update(MeasurementBulletinModel)
            .where(MeasurementBulletinModel.id == bulletin.id)
            .values(
                period_start=bulletin.period_start,
                period_end=bulletin.period_end,
                total_amount=bulletin.total_amount.amount,
                status=bulletin.status.value,
                submitted_by=bulletin.submitted_by,
                approved_by=bulletin.approved_by,
                rejection_reason=bulletin.rejection_reason,
                submitted_at=bulletin.submitted_at,
                approved_at=bulletin.approved_at,
                completed_at=bulletin.completed_at,
                cancelled_at=bulletin.cancelled_at,
            )
        )
        await self._session.execute(stmt)
        await self._session.execute(
            delete(BulletinAllocationModel).where(
                BulletinAllocationModel.bulletin_id == bulletin.id
            )
        )
        for alloc in bulletin.allocations:
            self._session.add(
                BulletinAllocationModel(
                    id=alloc.id,
                    bulletin_id=bulletin.id,
                    cost_center_id=alloc.cost_center_id,
                    percentage=alloc.percentage.value,
                    amount=alloc.amount.amount if alloc.amount is not None else None,
                )
            )


class SqlAlchemyInvoiceRepository:
    """SQLAlchemy repository for internal Invoice records."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize with an active AsyncSession."""
        self._session = session

    @staticmethod
    def _to_domain(model: InvoiceModel) -> Invoice:
        return Invoice(
            id=model.id,
            bulletin_id=model.bulletin_id,
            invoice_number=model.invoice_number,
            amount=Money(model.amount),
            status=InvoiceStatus(model.status),
            issued_at=model.issued_at,
            received_at=model.received_at,
        )

    async def get_by_bulletin_id(self, bulletin_id: UUID) -> Invoice | None:
        """Retrieve the invoice associated with a measurement bulletin."""
        stmt = select(InvoiceModel).where(InvoiceModel.bulletin_id == bulletin_id)
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_domain(model) if model is not None else None

    async def get_by_bulletin_id_for_update(self, bulletin_id: UUID) -> Invoice | None:
        """Retrieve and lock the invoice associated with a bulletin."""
        stmt = (
            select(InvoiceModel)
            .where(InvoiceModel.bulletin_id == bulletin_id)
            .with_for_update()
        )
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_domain(model) if model is not None else None

    async def add(self, invoice: Invoice) -> None:
        """Persist a new invoice."""
        self._session.add(
            InvoiceModel(
                id=invoice.id,
                bulletin_id=invoice.bulletin_id,
                invoice_number=invoice.invoice_number,
                amount=invoice.amount.amount,
                status=invoice.status.value,
                issued_at=invoice.issued_at,
                received_at=invoice.received_at,
            )
        )

    async def save(self, invoice: Invoice) -> None:
        """Persist state changes on an existing invoice."""
        stmt = (
            update(InvoiceModel)
            .where(InvoiceModel.id == invoice.id)
            .values(
                invoice_number=invoice.invoice_number,
                status=invoice.status.value,
                received_at=invoice.received_at,
            )
        )
        await self._session.execute(stmt)


class SqlAlchemyMeasurementUnitOfWork(SqlAlchemyUnitOfWork):
    """Concrete Unit of Work for the measurement bounded context."""

    bulletins: SqlAlchemyMeasurementBulletinRepository
    contracts: SqlAlchemyContractRepository
    cost_centers: SqlAlchemyCostCenterRepository
    allocation_snapshots: SqlAlchemyAllocationSnapshotRepository
    invoices: SqlAlchemyInvoiceRepository
    audit_log: SqlAlchemyAuditLog

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        """Initialize with an async session factory."""
        super().__init__(session_factory)

    async def __aenter__(self) -> Self:
        """Open session and bind measurement repositories."""
        await super().__aenter__()
        self.bulletins = SqlAlchemyMeasurementBulletinRepository(self.session)
        self.contracts = SqlAlchemyContractRepository(self.session)
        self.cost_centers = SqlAlchemyCostCenterRepository(self.session)
        self.allocation_snapshots = SqlAlchemyAllocationSnapshotRepository(self.session)
        self.invoices = SqlAlchemyInvoiceRepository(self.session)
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
