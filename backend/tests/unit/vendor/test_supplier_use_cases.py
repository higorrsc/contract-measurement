"""Unit tests for Supplier domain and use cases."""

from types import TracebackType
from typing import Self
from uuid import UUID, uuid4

import pytest

from src._shared.application.audit import AuditAction, AuditEntry
from src._shared.domain.exceptions import (
    ConflictError,
    DomainValidationError,
    NotFoundError,
)
from src.vendor.application.use_cases import (
    CreateSupplierUseCase,
    GetSupplierUseCase,
    ListSuppliersUseCase,
    UpdateSupplierUseCase,
)
from src.vendor.domain.entities import Supplier


class FakeSupplierRepository:
    def __init__(self) -> None:
        self.items: dict[UUID, Supplier] = {}

    async def get_by_id(self, supplier_id: UUID) -> Supplier | None:
        return self.items.get(supplier_id)

    async def get_by_id_for_update(self, supplier_id: UUID) -> Supplier | None:
        return self.items.get(supplier_id)

    async def get_by_tax_id(self, tax_id: str) -> Supplier | None:
        return next((s for s in self.items.values() if s.tax_id == tax_id), None)

    async def list_all(self, *, active_only: bool = False) -> list[Supplier]:
        values = list(self.items.values())
        if active_only:
            values = [s for s in values if s.is_active]
        return sorted(values, key=lambda s: s.legal_name)

    async def add(self, supplier: Supplier) -> None:
        self.items[supplier.id] = supplier

    async def save(self, supplier: Supplier) -> None:
        self.items[supplier.id] = supplier


class FakeAuditLog:
    def __init__(self) -> None:
        self.entries: list[AuditEntry] = []

    async def record(self, entry: AuditEntry) -> None:
        self.entries.append(entry)


class FakeVendorUnitOfWork:
    def __init__(self) -> None:
        self.suppliers = FakeSupplierRepository()
        self.audit_log = FakeAuditLog()
        self.committed = False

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
        self.committed = True

    async def rollback(self) -> None:
        self.committed = False


async def test_should_create_update_and_deactivate_supplier() -> None:
    uow = FakeVendorUnitOfWork()
    actor_id = uuid4()

    created = await CreateSupplierUseCase(uow).execute(
        actor_id=actor_id,
        tax_id="12.345.678/0001-90",
        legal_name="Acme Engineering Ltd",
    )
    assert created.tax_id == "12345678000190"
    assert created.is_active is True
    assert uow.audit_log.entries[-1].action == AuditAction.CREATE

    with pytest.raises(ConflictError):
        await CreateSupplierUseCase(uow).execute(
            actor_id=actor_id,
            tax_id="12345678000190",
            legal_name="Duplicate",
        )

    updated = await UpdateSupplierUseCase(uow).execute(
        actor_id=actor_id,
        supplier_id=created.id,
        legal_name="Acme Engineering S.A.",
        is_active=False,
    )
    assert updated.legal_name == "Acme Engineering S.A."
    assert updated.is_active is False
    assert uow.audit_log.entries[-1].action == AuditAction.DEACTIVATE

    assert await ListSuppliersUseCase(uow).execute(active_only=True) == []
    fetched = await GetSupplierUseCase(uow).execute(created.id)
    assert fetched.id == created.id


async def test_should_reject_invalid_supplier_or_missing_id() -> None:
    uow = FakeVendorUnitOfWork()
    with pytest.raises(DomainValidationError):
        Supplier(id=uuid4(), tax_id="---", legal_name="Valid")
    with pytest.raises(NotFoundError):
        await GetSupplierUseCase(uow).execute(uuid4())
