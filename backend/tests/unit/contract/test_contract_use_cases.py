"""Unit tests for Contract aggregate and use cases."""

from datetime import date
from types import TracebackType
from typing import Self
from uuid import UUID, uuid4

import pytest

from src._shared.application.audit import AuditEntry
from src._shared.domain.exceptions import (
    ConflictError,
    DomainValidationError,
    NotFoundError,
)
from src._shared.domain.money import Money
from src.contract.application.use_cases import (
    CreateContractUseCase,
    GetContractUseCase,
    UpdateContractUseCase,
)
from src.contract.domain.entities import Contract, ContractStatus
from src.vendor.domain.entities import Supplier


class FakeContractRepository:
    def __init__(self) -> None:
        self.items: dict[UUID, Contract] = {}

    async def get_by_id(self, contract_id: UUID) -> Contract | None:
        return self.items.get(contract_id)

    async def get_by_id_for_update(self, contract_id: UUID) -> Contract | None:
        return self.items.get(contract_id)

    async def get_by_number(self, contract_number: str) -> Contract | None:
        return next(
            (c for c in self.items.values() if c.contract_number == contract_number),
            None,
        )

    async def list_all(self) -> list[Contract]:
        return sorted(self.items.values(), key=lambda c: c.contract_number)

    async def add(self, contract: Contract) -> None:
        self.items[contract.id] = contract

    async def save(self, contract: Contract) -> None:
        self.items[contract.id] = contract


class FakeSupplierRepository:
    def __init__(self, suppliers: list[Supplier] | None = None) -> None:
        self.items: dict[UUID, Supplier] = {s.id: s for s in (suppliers or [])}

    async def get_by_id(self, supplier_id: UUID) -> Supplier | None:
        return self.items.get(supplier_id)

    async def get_by_id_for_update(self, supplier_id: UUID) -> Supplier | None:
        return self.items.get(supplier_id)

    async def get_by_tax_id(self, tax_id: str) -> Supplier | None:
        return next((s for s in self.items.values() if s.tax_id == tax_id), None)

    async def list_all(self, *, active_only: bool = False) -> list[Supplier]:
        values = list(self.items.values())
        return [s for s in values if s.is_active] if active_only else values

    async def add(self, supplier: Supplier) -> None:
        self.items[supplier.id] = supplier

    async def save(self, supplier: Supplier) -> None:
        self.items[supplier.id] = supplier


class FakeAuditLog:
    def __init__(self) -> None:
        self.entries: list[AuditEntry] = []

    async def record(self, entry: AuditEntry) -> None:
        self.entries.append(entry)


class FakeContractUnitOfWork:
    def __init__(self, suppliers: list[Supplier] | None = None) -> None:
        self.contracts = FakeContractRepository()
        self.suppliers = FakeSupplierRepository(suppliers)
        self.audit_log = FakeAuditLog()

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        return None

    async def commit(self) -> None:
        return None

    async def rollback(self) -> None:
        return None


def test_should_enforce_contract_ledger_reservations_and_commits() -> None:
    contract = Contract(
        id=uuid4(),
        supplier_id=uuid4(),
        contract_number="CT-2026-001",
        total_value=Money.from_value("1000.00"),
        reserved_balance=Money.zero(),
        consumed_balance=Money.zero(),
        status=ContractStatus.ACTIVE,
        start_date=date(2026, 1, 1),
        end_date=date(2026, 12, 31),
    )

    contract.reserve(Money.from_value("400.00"))
    assert contract.reserved_balance == Money.from_value("400.00")
    assert contract.available_balance == Money.from_value("600.00")

    with pytest.raises(ConflictError):
        contract.reserve(Money.from_value("600.01"))

    contract.commit_reservation(Money.from_value("400.00"))
    assert contract.reserved_balance == Money.zero()
    assert contract.consumed_balance == Money.from_value("400.00")
    assert contract.available_balance == Money.from_value("600.00")

    contract.reserve(Money.from_value("200.00"))
    contract.release_reservation(Money.from_value("200.00"))
    assert contract.reserved_balance == Money.zero()
    assert contract.available_balance == Money.from_value("600.00")


async def test_should_create_contract_and_block_reduction_below_committed_floor() -> (
    None
):
    supplier = Supplier(id=uuid4(), tax_id="12345678000190", legal_name="Acme")
    uow = FakeContractUnitOfWork([supplier])
    actor_id = uuid4()

    contract = await CreateContractUseCase(uow).execute(
        actor_id=actor_id,
        supplier_id=supplier.id,
        contract_number="ct-001",
        total_value=Money.from_value("1000.00"),
        start_date=date(2026, 1, 1),
        end_date=date(2026, 12, 31),
    )
    assert contract.contract_number == "CT-001"

    contract.reserve(Money.from_value("300.00"))
    await uow.contracts.save(contract)

    # Reducing total_value below reserved + consumed (300.00) must raise ConflictError
    with pytest.raises(ConflictError):
        await UpdateContractUseCase(uow).execute(
            actor_id=actor_id,
            contract_id=contract.id,
            total_value=Money.from_value("299.99"),
        )

    updated = await UpdateContractUseCase(uow).execute(
        actor_id=actor_id,
        contract_id=contract.id,
        total_value=Money.from_value("300.00"),
    )
    assert updated.available_balance == Money.zero()


async def test_should_reject_invalid_contract_inputs() -> None:
    inactive_supplier = Supplier(
        id=uuid4(),
        tax_id="99999999000199",
        legal_name="Inactive",
        is_active=False,
    )
    uow = FakeContractUnitOfWork([inactive_supplier])

    with pytest.raises(DomainValidationError):
        await CreateContractUseCase(uow).execute(
            actor_id=uuid4(),
            supplier_id=inactive_supplier.id,
            contract_number="CT-002",
            total_value=Money.from_value("500.00"),
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
        )

    with pytest.raises(NotFoundError):
        await GetContractUseCase(uow).execute(uuid4())
