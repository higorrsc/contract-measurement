"""SQLAlchemy repository and Unit of Work for suppliers."""

from types import TracebackType
from typing import Self
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src._shared.infrastructure.audit import SqlAlchemyAuditLog
from src._shared.infrastructure.uow import SqlAlchemyUnitOfWork
from src.infrastructure.database.models.master_data import SupplierModel
from src.vendor.domain.entities import Supplier


class SqlAlchemySupplierRepository:
    """SQLAlchemy repository for Supplier entities."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize with an active AsyncSession."""
        self._session = session

    @staticmethod
    def _to_domain(model: SupplierModel) -> Supplier:
        return Supplier(
            id=model.id,
            tax_id=model.tax_id,
            legal_name=model.legal_name,
            is_active=model.is_active,
        )

    async def get_by_id(self, supplier_id: UUID) -> Supplier | None:
        """Retrieve a supplier by ID."""
        stmt = select(SupplierModel).where(SupplierModel.id == supplier_id)
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_domain(model) if model is not None else None

    async def get_by_id_for_update(self, supplier_id: UUID) -> Supplier | None:
        """Retrieve and lock a supplier row for update."""
        stmt = (
            select(SupplierModel)
            .where(SupplierModel.id == supplier_id)
            .with_for_update()
        )
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_domain(model) if model is not None else None

    async def get_by_tax_id(self, tax_id: str) -> Supplier | None:
        """Retrieve a supplier by normalized tax ID."""
        stmt = select(SupplierModel).where(SupplierModel.tax_id == tax_id)
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_domain(model) if model is not None else None

    async def list_all(self, *, active_only: bool = False) -> list[Supplier]:
        """List suppliers ordered by legal name."""
        stmt = select(SupplierModel).order_by(SupplierModel.legal_name)
        if active_only:
            stmt = stmt.where(SupplierModel.is_active.is_(True))
        result = await self._session.execute(stmt)
        return [self._to_domain(m) for m in result.scalars().all()]

    async def add(self, supplier: Supplier) -> None:
        """Persist a new supplier."""
        self._session.add(
            SupplierModel(
                id=supplier.id,
                tax_id=supplier.tax_id,
                legal_name=supplier.legal_name,
                is_active=supplier.is_active,
            )
        )

    async def save(self, supplier: Supplier) -> None:
        """Persist updates to an existing supplier."""
        stmt = (
            update(SupplierModel)
            .where(SupplierModel.id == supplier.id)
            .values(
                legal_name=supplier.legal_name,
                is_active=supplier.is_active,
            )
        )
        await self._session.execute(stmt)


class SqlAlchemyVendorUnitOfWork(SqlAlchemyUnitOfWork):
    """Concrete Unit of Work for the vendor bounded context."""

    suppliers: SqlAlchemySupplierRepository
    audit_log: SqlAlchemyAuditLog

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        """Initialize with an async session factory."""
        super().__init__(session_factory)

    async def __aenter__(self) -> Self:
        """Open session and bind vendor repositories."""
        await super().__aenter__()
        self.suppliers = SqlAlchemySupplierRepository(self.session)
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
