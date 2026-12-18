"""Use cases orchestrating MeasurementBulletin lifecycle and internal Invoices."""

from collections.abc import Sequence
from dataclasses import dataclass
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
from src._shared.domain.percentage import Percentage
from src.allocation.domain.entities import (
    AllocationSnapshot,
    AllocationSnapshotRepository,
)
from src.allocation.domain.services import (
    AllocationDomainService,
    AllocationTargetInput,
)
from src.contract.domain.entities import Contract, ContractRepository, ContractStatus
from src.cost_center.domain.entities import CostCenterRepository
from src.measurement.domain.entities import (
    BulletinAllocation,
    BulletinStatus,
    MeasurementBulletin,
    MeasurementBulletinRepository,
)
from src.measurement.domain.invoice import Invoice, InvoiceRepository


class MeasurementUnitOfWork(UnitOfWork, Protocol):
    """Unit of Work coordinating measurement, contract, allocation, and audit ports."""

    @property
    def bulletins(self) -> MeasurementBulletinRepository:
        """Return MeasurementBulletinRepository bound to this unit of work."""
        ...

    @property
    def contracts(self) -> ContractRepository:
        """Return ContractRepository bound to this unit of work."""
        ...

    @property
    def cost_centers(self) -> CostCenterRepository:
        """Return CostCenterRepository bound to this unit of work."""
        ...

    @property
    def allocation_snapshots(self) -> AllocationSnapshotRepository:
        """Return AllocationSnapshotRepository bound to this unit of work."""
        ...

    @property
    def invoices(self) -> InvoiceRepository:
        """Return InvoiceRepository bound to this unit of work."""
        ...

    @property
    def audit_log(self) -> AuditLogPort:
        """Return AuditLogPort bound to this unit of work."""
        ...


@dataclass(frozen=True, slots=True)
class BulletinWithInvoice:
    """Read/transition result pairing a bulletin with its optional invoice."""

    bulletin: MeasurementBulletin
    invoice: Invoice | None = None


def _build_draft_allocations(
    bulletin_id: UUID,
    targets: Sequence[AllocationTargetInput],
) -> list[BulletinAllocation]:
    if not targets:
        raise DomainValidationError("At least one allocation target is required.")
    return [
        BulletinAllocation(
            id=uuid4(),
            bulletin_id=bulletin_id,
            cost_center_id=t.cost_center_id,
            percentage=t.percentage,
            amount=None,
        )
        for t in targets
    ]


async def _lock_contract_then_bulletin(
    uow: MeasurementUnitOfWork,
    bulletin_id: UUID,
) -> tuple[Contract, MeasurementBulletin]:
    """Acquire row locks in canonical order (Contract -> MeasurementBulletin)."""
    existing = await uow.bulletins.get_by_id(bulletin_id)
    if existing is None:
        raise NotFoundError(f"MeasurementBulletin {bulletin_id} not found.")

    contract = await uow.contracts.get_by_id_for_update(existing.contract_id)
    if contract is None:
        raise NotFoundError(f"Contract {existing.contract_id} not found.")

    bulletin = await uow.bulletins.get_by_id_for_update(bulletin_id)
    if bulletin is None:
        raise NotFoundError(f"MeasurementBulletin {bulletin_id} not found.")
    return contract, bulletin


class CreateBulletinUseCase:
    """Create a measurement bulletin in DRAFT status."""

    def __init__(self, uow: MeasurementUnitOfWork) -> None:
        """Initialize with a MeasurementUnitOfWork."""
        self._uow = uow

    async def execute(
        self,
        *,
        actor_id: UUID,
        contract_id: UUID,
        bulletin_number: str,
        period_start: date,
        period_end: date,
        total_amount: Money,
        allocations: Sequence[AllocationTargetInput],
    ) -> MeasurementBulletin:
        """Validate contract and allocation targets, then persist DRAFT bulletin."""
        normalized_number = bulletin_number.strip().upper()
        bulletin_id = uuid4()

        async with self._uow as uow:
            contract = await uow.contracts.get_by_id(contract_id)
            if contract is None:
                raise NotFoundError(f"Contract {contract_id} not found.")
            if contract.status != ContractStatus.ACTIVE:
                raise ConflictError(
                    f"Cannot create bulletin for contract in status {contract.status}."
                )

            existing = await uow.bulletins.get_by_number(normalized_number)
            if existing is not None:
                raise ConflictError(
                    f"MeasurementBulletin '{normalized_number}' already exists."
                )

            cost_centers = await uow.cost_centers.list_all(active_only=False)
            AllocationDomainService.resolve_leaf_allocations(
                total_amount=total_amount,
                targets=allocations,
                cost_centers=cost_centers,
            )

            bulletin = MeasurementBulletin(
                id=bulletin_id,
                contract_id=contract_id,
                bulletin_number=normalized_number,
                period_start=period_start,
                period_end=period_end,
                total_amount=total_amount,
                status=BulletinStatus.DRAFT,
                allocations=_build_draft_allocations(bulletin_id, allocations),
                created_by=actor_id,
            )
            await uow.bulletins.add(bulletin)
            await uow.audit_log.record(
                AuditEntry(
                    actor_id=actor_id,
                    action=AuditAction.CREATE,
                    entity_type="measurement_bulletin",
                    entity_id=bulletin.id,
                    details={"bulletin_number": bulletin.bulletin_number},
                )
            )
            await uow.commit()
        return bulletin


class UpdateBulletinUseCase:
    """Update a measurement bulletin while it remains in DRAFT status."""

    def __init__(self, uow: MeasurementUnitOfWork) -> None:
        """Initialize with a MeasurementUnitOfWork."""
        self._uow = uow

    async def execute(
        self,
        *,
        actor_id: UUID,
        bulletin_id: UUID,
        period_start: date | None = None,
        period_end: date | None = None,
        total_amount: Money | None = None,
        allocations: Sequence[AllocationTargetInput] | None = None,
    ) -> MeasurementBulletin:
        """Apply edits to a DRAFT bulletin and record an audit entry."""
        async with self._uow as uow:
            bulletin = await uow.bulletins.get_by_id_for_update(bulletin_id)
            if bulletin is None:
                raise NotFoundError(f"MeasurementBulletin {bulletin_id} not found.")

            next_amount = (
                total_amount if total_amount is not None else bulletin.total_amount
            )
            next_allocations: list[BulletinAllocation] | None = None
            if allocations is not None:
                cost_centers = await uow.cost_centers.list_all(active_only=False)
                AllocationDomainService.resolve_leaf_allocations(
                    total_amount=next_amount,
                    targets=allocations,
                    cost_centers=cost_centers,
                )
                next_allocations = _build_draft_allocations(bulletin.id, allocations)

            bulletin.update_draft(
                period_start=period_start,
                period_end=period_end,
                total_amount=total_amount,
                allocations=next_allocations,
            )
            await uow.bulletins.save(bulletin)
            await uow.audit_log.record(
                AuditEntry(
                    actor_id=actor_id,
                    action=AuditAction.UPDATE,
                    entity_type="measurement_bulletin",
                    entity_id=bulletin.id,
                )
            )
            await uow.commit()
        return bulletin


class SubmitBulletinUseCase:
    """Submit a DRAFT bulletin, reserve contract balance, and freeze leaf splits."""

    def __init__(self, uow: MeasurementUnitOfWork) -> None:
        """Initialize with a MeasurementUnitOfWork."""
        self._uow = uow

    async def execute(
        self, *, actor_id: UUID, bulletin_id: UUID
    ) -> MeasurementBulletin:
        """Lock Contract -> Bulletin, reserve balance, and freeze leaf allocations."""
        async with self._uow as uow:
            contract, bulletin = await _lock_contract_then_bulletin(uow, bulletin_id)
            if bulletin.status != BulletinStatus.DRAFT:
                raise ConflictError(
                    f"Cannot submit bulletin in status {bulletin.status}; "
                    "expected DRAFT."
                )

            cost_centers = await uow.cost_centers.list_all(active_only=False)
            targets = [
                AllocationTargetInput(a.cost_center_id, a.percentage)
                for a in bulletin.allocations
            ]
            resolved = AllocationDomainService.resolve_leaf_allocations(
                total_amount=bulletin.total_amount,
                targets=targets,
                cost_centers=cost_centers,
            )
            frozen_allocations = [
                BulletinAllocation(
                    id=uuid4(),
                    bulletin_id=bulletin.id,
                    cost_center_id=r.cost_center_id,
                    percentage=r.percentage,
                    amount=r.amount,
                )
                for r in resolved
            ]

            contract.reserve(bulletin.total_amount)
            bulletin.submit(actor_id=actor_id, frozen_allocations=frozen_allocations)

            await uow.contracts.save(contract)
            await uow.bulletins.save(bulletin)
            await uow.audit_log.record(
                AuditEntry(
                    actor_id=actor_id,
                    action=AuditAction.SUBMIT,
                    entity_type="measurement_bulletin",
                    entity_id=bulletin.id,
                    details={"reserved_amount": bulletin.total_amount.as_str()},
                )
            )
            await uow.commit()
        return bulletin


class ApproveBulletinUseCase:
    """Approve a SUBMITTED bulletin, commit balance, and create snapshots + invoice."""

    def __init__(self, uow: MeasurementUnitOfWork) -> None:
        """Initialize with a MeasurementUnitOfWork."""
        self._uow = uow

    async def execute(
        self, *, actor_id: UUID, bulletin_id: UUID
    ) -> BulletinWithInvoice:
        """Atomically approve bulletin, commit contract balance, and emit invoice."""
        async with self._uow as uow:
            contract, bulletin = await _lock_contract_then_bulletin(uow, bulletin_id)
            bulletin.approve(actor_id=actor_id)
            contract.commit_reservation(bulletin.total_amount)

            cost_centers = await uow.cost_centers.list_all(active_only=False)
            cc_by_id = {cc.id: cc for cc in cost_centers}
            snapshots: list[AllocationSnapshot] = []
            for alloc in bulletin.allocations:
                cc = cc_by_id.get(alloc.cost_center_id)
                if cc is None or alloc.amount is None:
                    raise ConflictError(
                        "Submitted bulletin allocations are incomplete or missing."
                    )
                snapshots.append(
                    AllocationSnapshot(
                        id=uuid4(),
                        bulletin_id=bulletin.id,
                        cost_center_id=cc.id,
                        cost_center_code=cc.code,
                        cost_center_path=cc.path,
                        percentage=Percentage(alloc.percentage.value),
                        amount=alloc.amount,
                    )
                )

            invoice = Invoice(
                id=uuid4(),
                bulletin_id=bulletin.id,
                amount=bulletin.total_amount,
            )

            await uow.contracts.save(contract)
            await uow.bulletins.save(bulletin)
            await uow.allocation_snapshots.add_many(snapshots)
            await uow.invoices.add(invoice)
            await uow.audit_log.record(
                AuditEntry(
                    actor_id=actor_id,
                    action=AuditAction.APPROVE,
                    entity_type="measurement_bulletin",
                    entity_id=bulletin.id,
                    details={"invoice_id": str(invoice.id)},
                )
            )
            await uow.commit()
        return BulletinWithInvoice(bulletin=bulletin, invoice=invoice)


class RejectBulletinUseCase:
    """Reject a SUBMITTED bulletin and release its reserved contract balance."""

    def __init__(self, uow: MeasurementUnitOfWork) -> None:
        """Initialize with a MeasurementUnitOfWork."""
        self._uow = uow

    async def execute(
        self, *, actor_id: UUID, bulletin_id: UUID, reason: str
    ) -> MeasurementBulletin:
        """Lock Contract -> Bulletin, reject bulletin, and release reservation."""
        async with self._uow as uow:
            contract, bulletin = await _lock_contract_then_bulletin(uow, bulletin_id)
            bulletin.reject(reason=reason)
            contract.release_reservation(bulletin.total_amount)

            await uow.contracts.save(contract)
            await uow.bulletins.save(bulletin)
            await uow.audit_log.record(
                AuditEntry(
                    actor_id=actor_id,
                    action=AuditAction.REJECT,
                    entity_type="measurement_bulletin",
                    entity_id=bulletin.id,
                    details={"reason": bulletin.rejection_reason or ""},
                )
            )
            await uow.commit()
        return bulletin


class ReopenBulletinUseCase:
    """Reopen a REJECTED bulletin back to DRAFT for editing and resubmission."""

    def __init__(self, uow: MeasurementUnitOfWork) -> None:
        """Initialize with a MeasurementUnitOfWork."""
        self._uow = uow

    async def execute(
        self, *, actor_id: UUID, bulletin_id: UUID
    ) -> MeasurementBulletin:
        """Transition REJECTED -> DRAFT."""
        async with self._uow as uow:
            bulletin = await uow.bulletins.get_by_id_for_update(bulletin_id)
            if bulletin is None:
                raise NotFoundError(f"MeasurementBulletin {bulletin_id} not found.")
            bulletin.reopen()
            await uow.bulletins.save(bulletin)
            await uow.audit_log.record(
                AuditEntry(
                    actor_id=actor_id,
                    action=AuditAction.UPDATE,
                    entity_type="measurement_bulletin",
                    entity_id=bulletin.id,
                    details={"reopened": "true"},
                )
            )
            await uow.commit()
        return bulletin


class CancelBulletinUseCase:
    """Cancel a pre-approval bulletin, releasing reserved balance if SUBMITTED."""

    def __init__(self, uow: MeasurementUnitOfWork) -> None:
        """Initialize with a MeasurementUnitOfWork."""
        self._uow = uow

    async def execute(
        self, *, actor_id: UUID, bulletin_id: UUID
    ) -> MeasurementBulletin:
        """Cancel DRAFT/SUBMITTED/REJECTED bulletin; reject APPROVED/COMPLETED."""
        async with self._uow as uow:
            contract, bulletin = await _lock_contract_then_bulletin(uow, bulletin_id)
            was_submitted = bulletin.status == BulletinStatus.SUBMITTED
            bulletin.cancel()
            if was_submitted:
                contract.release_reservation(bulletin.total_amount)
                await uow.contracts.save(contract)

            await uow.bulletins.save(bulletin)
            await uow.audit_log.record(
                AuditEntry(
                    actor_id=actor_id,
                    action=AuditAction.CANCEL,
                    entity_type="measurement_bulletin",
                    entity_id=bulletin.id,
                )
            )
            await uow.commit()
        return bulletin


class CompleteBulletinUseCase:
    """Mark an APPROVED bulletin COMPLETED when supplier fiscal invoice arrives."""

    def __init__(self, uow: MeasurementUnitOfWork) -> None:
        """Initialize with a MeasurementUnitOfWork."""
        self._uow = uow

    async def execute(
        self,
        *,
        actor_id: UUID,
        bulletin_id: UUID,
        invoice_number: str,
    ) -> BulletinWithInvoice:
        """Transition APPROVED -> COMPLETED and invoice PENDING_RECEIPT -> RECEIVED."""
        async with self._uow as uow:
            bulletin = await uow.bulletins.get_by_id_for_update(bulletin_id)
            if bulletin is None:
                raise NotFoundError(f"MeasurementBulletin {bulletin_id} not found.")
            invoice = await uow.invoices.get_by_bulletin_id_for_update(bulletin_id)
            if invoice is None:
                raise ConflictError(
                    f"Invoice for MeasurementBulletin {bulletin_id} does not exist."
                )

            bulletin.complete()
            invoice.mark_received(invoice_number)

            await uow.bulletins.save(bulletin)
            await uow.invoices.save(invoice)
            await uow.audit_log.record(
                AuditEntry(
                    actor_id=actor_id,
                    action=AuditAction.COMPLETE,
                    entity_type="measurement_bulletin",
                    entity_id=bulletin.id,
                    details={"invoice_number": invoice.invoice_number or ""},
                )
            )
            await uow.commit()
        return BulletinWithInvoice(bulletin=bulletin, invoice=invoice)


class ListBulletinsUseCase:
    """List measurement bulletins with optional invoices."""

    def __init__(self, uow: MeasurementUnitOfWork) -> None:
        """Initialize with a MeasurementUnitOfWork."""
        self._uow = uow

    async def execute(self) -> list[BulletinWithInvoice]:
        """Return all bulletins paired with their invoices when present."""
        async with self._uow as uow:
            bulletins = await uow.bulletins.list_all()
            results: list[BulletinWithInvoice] = []
            for bulletin in bulletins:
                invoice = await uow.invoices.get_by_bulletin_id(bulletin.id)
                results.append(BulletinWithInvoice(bulletin=bulletin, invoice=invoice))
            return results


class GetBulletinUseCase:
    """Retrieve a single measurement bulletin and its invoice."""

    def __init__(self, uow: MeasurementUnitOfWork) -> None:
        """Initialize with a MeasurementUnitOfWork."""
        self._uow = uow

    async def execute(self, bulletin_id: UUID) -> BulletinWithInvoice:
        """Return bulletin + optional invoice or raise NotFoundError."""
        async with self._uow as uow:
            bulletin = await uow.bulletins.get_by_id(bulletin_id)
            if bulletin is None:
                raise NotFoundError(f"MeasurementBulletin {bulletin_id} not found.")
            invoice = await uow.invoices.get_by_bulletin_id(bulletin.id)
            return BulletinWithInvoice(bulletin=bulletin, invoice=invoice)
