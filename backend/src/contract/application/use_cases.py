"""Use cases for Contract aggregate management."""

from datetime import date
from typing import Protocol
from uuid import UUID, uuid4

from src._shared.application.audit import AuditAction, AuditEntry, AuditLogPort
from src._shared.application.uow import UnitOfWork
from src._shared.domain.exceptions import (
    ConflictError,
    DomainValidationError,
    NotFoundError,
)
from src._shared.domain.money import Money
from src.contract.domain.entities import (
    Contract,
    ContractRepository,
    ContractStatus,
)
from src.vendor.domain.entities import SupplierRepository


class ContractUnitOfWork(UnitOfWork, Protocol):
    """Unit of Work exposing contract, supplier, and audit log ports."""

    @property
    def contracts(self) -> ContractRepository:
        """Return ContractRepository bound to this unit of work."""
        ...

    @property
    def suppliers(self) -> SupplierRepository:
        """Return SupplierRepository bound to this unit of work."""
        ...

    @property
    def audit_log(self) -> AuditLogPort:
        """Return AuditLogPort bound to this unit of work."""
        ...


class CreateContractUseCase:
    """Create a new contract linked to an active supplier."""

    def __init__(self, uow: ContractUnitOfWork) -> None:
        """Initialize with a ContractUnitOfWork."""
        self._uow = uow

    async def execute(
        self,
        *,
        actor_id: UUID,
        supplier_id: UUID,
        contract_number: str,
        total_value: Money,
        start_date: date,
        end_date: date,
    ) -> Contract:
        """Validate supplier and contract uniqueness, then persist the contract."""
        normalized_number = contract_number.strip().upper()
        async with self._uow as uow:
            supplier = await uow.suppliers.get_by_id(supplier_id)
            if supplier is None:
                raise NotFoundError(f"Supplier {supplier_id} not found.")
            if not supplier.is_active:
                raise DomainValidationError(
                    "Cannot create a contract for an inactive supplier."
                )

            existing = await uow.contracts.get_by_number(normalized_number)
            if existing is not None:
                raise ConflictError(
                    f"Contract with number '{normalized_number}' already exists."
                )

            contract = Contract(
                id=uuid4(),
                supplier_id=supplier_id,
                contract_number=normalized_number,
                total_value=total_value,
                reserved_balance=Money.zero(),
                consumed_balance=Money.zero(),
                status=ContractStatus.ACTIVE,
                start_date=start_date,
                end_date=end_date,
            )
            await uow.contracts.add(contract)
            await uow.audit_log.record(
                AuditEntry(
                    actor_id=actor_id,
                    action=AuditAction.CREATE,
                    entity_type="contract",
                    entity_id=contract.id,
                    details={"contract_number": contract.contract_number},
                )
            )
            await uow.commit()
        return contract


class UpdateContractUseCase:
    """Update contract terms while enforcing reserved + consumed floor invariant."""

    def __init__(self, uow: ContractUnitOfWork) -> None:
        """Initialize with a ContractUnitOfWork."""
        self._uow = uow

    async def execute(
        self,
        *,
        actor_id: UUID,
        contract_id: UUID,
        total_value: Money | None = None,
        status: ContractStatus | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> Contract:
        """Lock contract FOR UPDATE, apply updates, and record audit entry."""
        async with self._uow as uow:
            contract = await uow.contracts.get_by_id_for_update(contract_id)
            if contract is None:
                raise NotFoundError(f"Contract {contract_id} not found.")

            contract.update_terms(
                total_value=total_value,
                status=status,
                start_date=start_date,
                end_date=end_date,
            )
            await uow.contracts.save(contract)
            await uow.audit_log.record(
                AuditEntry(
                    actor_id=actor_id,
                    action=AuditAction.UPDATE,
                    entity_type="contract",
                    entity_id=contract.id,
                )
            )
            await uow.commit()
        return contract


class ListContractsUseCase:
    """List contracts for read-only views."""

    def __init__(self, uow: ContractUnitOfWork) -> None:
        """Initialize with a ContractUnitOfWork."""
        self._uow = uow

    async def execute(self) -> list[Contract]:
        """Return all contracts."""
        async with self._uow as uow:
            return await uow.contracts.list_all()


class GetContractUseCase:
    """Retrieve a single contract by ID."""

    def __init__(self, uow: ContractUnitOfWork) -> None:
        """Initialize with a ContractUnitOfWork."""
        self._uow = uow

    async def execute(self, contract_id: UUID) -> Contract:
        """Return contract or raise NotFoundError."""
        async with self._uow as uow:
            contract = await uow.contracts.get_by_id(contract_id)
            if contract is None:
                raise NotFoundError(f"Contract {contract_id} not found.")
            return contract
