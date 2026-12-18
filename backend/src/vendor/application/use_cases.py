"""Use cases for Supplier master data."""

from typing import Protocol
from uuid import UUID, uuid4

from src._shared.application.audit import AuditAction, AuditEntry, AuditLogPort
from src._shared.application.uow import UnitOfWork
from src._shared.domain.exceptions import ConflictError, NotFoundError
from src.vendor.domain.entities import Supplier, SupplierRepository


class VendorUnitOfWork(UnitOfWork, Protocol):
    """Unit of Work exposing supplier repository and audit log."""

    @property
    def suppliers(self) -> SupplierRepository:
        """Return SupplierRepository bound to this unit of work."""
        ...

    @property
    def audit_log(self) -> AuditLogPort:
        """Return AuditLogPort bound to this unit of work."""
        ...


class CreateSupplierUseCase:
    """Create a new supplier enforcing tax_id uniqueness."""

    def __init__(self, uow: VendorUnitOfWork) -> None:
        """Initialize with a VendorUnitOfWork."""
        self._uow = uow

    async def execute(
        self,
        *,
        actor_id: UUID,
        tax_id: str,
        legal_name: str,
    ) -> Supplier:
        """Create and persist a new supplier."""
        supplier = Supplier(id=uuid4(), tax_id=tax_id, legal_name=legal_name)
        async with self._uow as uow:
            existing = await uow.suppliers.get_by_tax_id(supplier.tax_id)
            if existing is not None:
                raise ConflictError(
                    f"Supplier with tax_id '{supplier.tax_id}' already exists."
                )
            await uow.suppliers.add(supplier)
            await uow.audit_log.record(
                AuditEntry(
                    actor_id=actor_id,
                    action=AuditAction.CREATE,
                    entity_type="supplier",
                    entity_id=supplier.id,
                    details={"tax_id": supplier.tax_id},
                )
            )
            await uow.commit()
        return supplier


class UpdateSupplierUseCase:
    """Update supplier legal name or soft-deactivate/reactivate it."""

    def __init__(self, uow: VendorUnitOfWork) -> None:
        """Initialize with a VendorUnitOfWork."""
        self._uow = uow

    async def execute(
        self,
        *,
        actor_id: UUID,
        supplier_id: UUID,
        legal_name: str | None = None,
        is_active: bool | None = None,
    ) -> Supplier:
        """Update supplier details and emit an audit entry."""
        async with self._uow as uow:
            supplier = await uow.suppliers.get_by_id_for_update(supplier_id)
            if supplier is None:
                raise NotFoundError(f"Supplier {supplier_id} not found.")
            was_active = supplier.is_active
            supplier.update_details(legal_name=legal_name, is_active=is_active)
            await uow.suppliers.save(supplier)

            action = (
                AuditAction.DEACTIVATE
                if was_active and not supplier.is_active
                else AuditAction.UPDATE
            )
            await uow.audit_log.record(
                AuditEntry(
                    actor_id=actor_id,
                    action=action,
                    entity_type="supplier",
                    entity_id=supplier.id,
                )
            )
            await uow.commit()
        return supplier


class ListSuppliersUseCase:
    """List suppliers for read-only views."""

    def __init__(self, uow: VendorUnitOfWork) -> None:
        """Initialize with a VendorUnitOfWork."""
        self._uow = uow

    async def execute(self, *, active_only: bool = False) -> list[Supplier]:
        """Return suppliers ordered by legal name."""
        async with self._uow as uow:
            return await uow.suppliers.list_all(active_only=active_only)


class GetSupplierUseCase:
    """Retrieve a single supplier by ID."""

    def __init__(self, uow: VendorUnitOfWork) -> None:
        """Initialize with a VendorUnitOfWork."""
        self._uow = uow

    async def execute(self, supplier_id: UUID) -> Supplier:
        """Return supplier or raise NotFoundError."""
        async with self._uow as uow:
            supplier = await uow.suppliers.get_by_id(supplier_id)
            if supplier is None:
                raise NotFoundError(f"Supplier {supplier_id} not found.")
            return supplier
