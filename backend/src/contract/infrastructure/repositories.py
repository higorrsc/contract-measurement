"""SQLAlchemy repository and Unit of Work for contracts."""

from types import TracebackType
from typing import Self
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src._shared.domain.money import Money
from src._shared.infrastructure.audit import SqlAlchemyAuditLog
from src._shared.infrastructure.uow import SqlAlchemyUnitOfWork
from src.contract.domain.entities import Contract, ContractStatus
from src.infrastructure.database.models.contract import ContractModel
from src.vendor.infrastructure.repositories import SqlAlchemySupplierRepository


class SqlAlchemyContractRepository:
    """SQLAlchemy repository for Contract aggregates."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize with an active AsyncSession."""
        self._session = session

    @staticmethod
    def _to_domain(model: ContractModel) -> Contract:
        return Contract(
            id=model.id,
            supplier_id=model.supplier_id,
            contract_number=model.contract_number,
            total_value=Money(model.total_value),
            reserved_balance=Money(model.reserved_balance),
            consumed_balance=Money(model.consumed_balance),
            status=ContractStatus(model.status),
            start_date=model.start_date,
            end_date=model.end_date,
        )

    async def get_by_id(self, contract_id: UUID) -> Contract | None:
        """Retrieve a contract by ID."""
        stmt = select(ContractModel).where(ContractModel.id == contract_id)
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_domain(model) if model is not None else None

    async def get_by_id_for_update(self, contract_id: UUID) -> Contract | None:
        """Retrieve and lock a contract row using SELECT ... FOR UPDATE."""
        stmt = (
            select(ContractModel)
            .where(ContractModel.id == contract_id)
            .with_for_update()
        )
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_domain(model) if model is not None else None

    async def get_by_number(self, contract_number: str) -> Contract | None:
        """Retrieve a contract by normalized contract number."""
        stmt = select(ContractModel).where(
            ContractModel.contract_number == contract_number
        )
        result = await self._session.execute(stmt)
        model = result.scalar_one_or_none()
        return self._to_domain(model) if model is not None else None

    async def list_all(self) -> list[Contract]:
        """List all contracts ordered by contract number."""
        stmt = select(ContractModel).order_by(ContractModel.contract_number)
        result = await self._session.execute(stmt)
        return [self._to_domain(m) for m in result.scalars().all()]

    async def add(self, contract: Contract) -> None:
        """Persist a new contract."""
        self._session.add(
            ContractModel(
                id=contract.id,
                supplier_id=contract.supplier_id,
                contract_number=contract.contract_number,
                total_value=contract.total_value.amount,
                reserved_balance=contract.reserved_balance.amount,
                consumed_balance=contract.consumed_balance.amount,
                status=contract.status.value,
                start_date=contract.start_date,
                end_date=contract.end_date,
            )
        )

    async def save(self, contract: Contract) -> None:
        """Persist state changes on an existing contract."""
        stmt = (
            update(ContractModel)
            .where(ContractModel.id == contract.id)
            .values(
                total_value=contract.total_value.amount,
                reserved_balance=contract.reserved_balance.amount,
                consumed_balance=contract.consumed_balance.amount,
                status=contract.status.value,
                start_date=contract.start_date,
                end_date=contract.end_date,
            )
        )
        await self._session.execute(stmt)


class SqlAlchemyContractUnitOfWork(SqlAlchemyUnitOfWork):
    """Concrete Unit of Work for the contract bounded context."""

    contracts: SqlAlchemyContractRepository
    suppliers: SqlAlchemySupplierRepository
    audit_log: SqlAlchemyAuditLog

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        """Initialize with an async session factory."""
        super().__init__(session_factory)

    async def __aenter__(self) -> Self:
        """Open session and bind contract repositories."""
        await super().__aenter__()
        self.contracts = SqlAlchemyContractRepository(self.session)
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
