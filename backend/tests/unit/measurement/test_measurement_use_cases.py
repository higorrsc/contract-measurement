"""Unit tests for MeasurementBulletin lifecycle, SoD, and Invoice creation."""

from datetime import date
from types import TracebackType
from typing import Self
from uuid import UUID, uuid4

import pytest

from src._shared.application.audit import AuditEntry
from src._shared.domain.exceptions import ConflictError, ForbiddenError
from src._shared.domain.money import Money
from src._shared.domain.percentage import Percentage
from src.allocation.domain.entities import AllocationSnapshot
from src.allocation.domain.services import AllocationTargetInput
from src.contract.domain.entities import Contract, ContractStatus
from src.cost_center.domain.entities import CostCenter
from src.measurement.application.use_cases import (
    ApproveBulletinUseCase,
    CancelBulletinUseCase,
    CompleteBulletinUseCase,
    CreateBulletinUseCase,
    RejectBulletinUseCase,
    ReopenBulletinUseCase,
    SubmitBulletinUseCase,
    UpdateBulletinUseCase,
)
from src.measurement.domain.entities import BulletinStatus, MeasurementBulletin
from src.measurement.domain.invoice import Invoice, InvoiceStatus


class FakeBulletinRepo:
    def __init__(self) -> None:
        self.items: dict[UUID, MeasurementBulletin] = {}

    async def get_by_id(self, bulletin_id: UUID) -> MeasurementBulletin | None:
        return self.items.get(bulletin_id)

    async def get_by_id_for_update(
        self, bulletin_id: UUID
    ) -> MeasurementBulletin | None:
        return self.items.get(bulletin_id)

    async def get_by_number(self, bulletin_number: str) -> MeasurementBulletin | None:
        return next(
            (b for b in self.items.values() if b.bulletin_number == bulletin_number),
            None,
        )

    async def list_all(self) -> list[MeasurementBulletin]:
        return list(self.items.values())

    async def add(self, bulletin: MeasurementBulletin) -> None:
        self.items[bulletin.id] = bulletin

    async def save(self, bulletin: MeasurementBulletin) -> None:
        self.items[bulletin.id] = bulletin


class FakeContractRepo:
    def __init__(self, contracts: list[Contract]) -> None:
        self.items: dict[UUID, Contract] = {c.id: c for c in contracts}

    async def get_by_id(self, contract_id: UUID) -> Contract | None:
        return self.items.get(contract_id)

    async def get_by_id_for_update(self, contract_id: UUID) -> Contract | None:
        return self.items.get(contract_id)

    async def get_by_number(self, contract_number: str) -> Contract | None:
        return None

    async def list_all(self) -> list[Contract]:
        return list(self.items.values())

    async def add(self, contract: Contract) -> None:
        self.items[contract.id] = contract

    async def save(self, contract: Contract) -> None:
        self.items[contract.id] = contract


class FakeCostCenterRepo:
    def __init__(self, nodes: list[CostCenter]) -> None:
        self.items: dict[UUID, CostCenter] = {n.id: n for n in nodes}

    async def get_by_id(self, cost_center_id: UUID) -> CostCenter | None:
        return self.items.get(cost_center_id)

    async def get_by_id_for_update(self, cost_center_id: UUID) -> CostCenter | None:
        return self.items.get(cost_center_id)

    async def get_by_code(self, code: str) -> CostCenter | None:
        return None

    async def list_all(self, *, active_only: bool = False) -> list[CostCenter]:
        values = list(self.items.values())
        return [n for n in values if n.is_active] if active_only else values

    async def list_descendants_for_update(self, path_prefix: str) -> list[CostCenter]:
        return []

    async def has_children(self, cost_center_id: UUID) -> bool:
        return False

    async def is_referenced(self, cost_center_id: UUID) -> bool:
        return False

    async def add(self, cost_center: CostCenter) -> None:
        self.items[cost_center.id] = cost_center

    async def save(self, cost_center: CostCenter) -> None:
        self.items[cost_center.id] = cost_center

    async def delete(self, cost_center_id: UUID) -> None:
        self.items.pop(cost_center_id, None)


class FakeSnapshotRepo:
    def __init__(self) -> None:
        self.items: list[AllocationSnapshot] = []

    async def add_many(self, snapshots: list[AllocationSnapshot]) -> None:
        self.items.extend(snapshots)

    async def list_by_bulletin(self, bulletin_id: UUID) -> list[AllocationSnapshot]:
        return [s for s in self.items if s.bulletin_id == bulletin_id]


class FakeInvoiceRepo:
    def __init__(self) -> None:
        self.items: dict[UUID, Invoice] = {}

    async def get_by_bulletin_id(self, bulletin_id: UUID) -> Invoice | None:
        return self.items.get(bulletin_id)

    async def get_by_bulletin_id_for_update(self, bulletin_id: UUID) -> Invoice | None:
        return self.items.get(bulletin_id)

    async def add(self, invoice: Invoice) -> None:
        self.items[invoice.bulletin_id] = invoice

    async def save(self, invoice: Invoice) -> None:
        self.items[invoice.bulletin_id] = invoice


class FakeAuditLog:
    def __init__(self) -> None:
        self.entries: list[AuditEntry] = []

    async def record(self, entry: AuditEntry) -> None:
        self.entries.append(entry)


class FakeMeasurementUnitOfWork:
    def __init__(
        self,
        contracts: list[Contract],
        cost_centers: list[CostCenter],
    ) -> None:
        self.bulletins = FakeBulletinRepo()
        self.contracts = FakeContractRepo(contracts)
        self.cost_centers = FakeCostCenterRepo(cost_centers)
        self.allocation_snapshots = FakeSnapshotRepo()
        self.invoices = FakeInvoiceRepo()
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


def _setup_uow() -> tuple[FakeMeasurementUnitOfWork, Contract, UUID, UUID]:
    contract = Contract(
        id=uuid4(),
        supplier_id=uuid4(),
        contract_number="CT-001",
        total_value=Money.from_value("1000.00"),
        reserved_balance=Money.zero(),
        consumed_balance=Money.zero(),
        status=ContractStatus.ACTIVE,
        start_date=date(2026, 1, 1),
        end_date=date(2026, 12, 31),
    )
    root_id = uuid4()
    leaf_a = uuid4()
    leaf_b = uuid4()
    nodes = [
        CostCenter(root_id, "ENG", "Engineering", None, f"/{root_id}/"),
        CostCenter(leaf_a, "ENG-1", "Team 1", root_id, f"/{root_id}/{leaf_a}/"),
        CostCenter(leaf_b, "ENG-2", "Team 2", root_id, f"/{root_id}/{leaf_b}/"),
    ]
    return FakeMeasurementUnitOfWork([contract], nodes), contract, root_id, leaf_a


async def test_should_complete_full_bulletin_lifecycle_and_freeze_snapshots() -> None:
    uow, contract, root_id, _ = _setup_uow()
    operator_id = uuid4()
    approver_id = uuid4()

    bulletin = await CreateBulletinUseCase(uow).execute(
        actor_id=operator_id,
        contract_id=contract.id,
        bulletin_number="BM-001",
        period_start=date(2026, 1, 1),
        period_end=date(2026, 1, 31),
        total_amount=Money.from_value("400.00"),
        allocations=[AllocationTargetInput(root_id, Percentage.from_value("100.00"))],
    )
    assert bulletin.status == BulletinStatus.DRAFT

    submitted = await SubmitBulletinUseCase(uow).execute(
        actor_id=operator_id, bulletin_id=bulletin.id
    )
    assert submitted.status == BulletinStatus.SUBMITTED
    assert len(submitted.allocations) == 2
    assert all(a.amount == Money.from_value("200.00") for a in submitted.allocations)
    assert contract.reserved_balance == Money.from_value("400.00")
    assert contract.available_balance == Money.from_value("600.00")

    # Editing SUBMITTED bulletin must fail with ConflictError
    with pytest.raises(ConflictError):
        await UpdateBulletinUseCase(uow).execute(
            actor_id=operator_id,
            bulletin_id=bulletin.id,
            total_amount=Money.from_value("500.00"),
        )

    # Segregation of Duties: submitter cannot approve
    with pytest.raises(ForbiddenError):
        await ApproveBulletinUseCase(uow).execute(
            actor_id=operator_id, bulletin_id=bulletin.id
        )

    approved_pair = await ApproveBulletinUseCase(uow).execute(
        actor_id=approver_id, bulletin_id=bulletin.id
    )
    assert approved_pair.bulletin.status == BulletinStatus.APPROVED
    assert approved_pair.invoice is not None
    assert approved_pair.invoice.status == InvoiceStatus.PENDING_RECEIPT
    assert contract.reserved_balance == Money.zero()
    assert contract.consumed_balance == Money.from_value("400.00")
    assert len(await uow.allocation_snapshots.list_by_bulletin(bulletin.id)) == 2

    # Post-approval cancellation is strictly forbidden
    with pytest.raises(ConflictError):
        await CancelBulletinUseCase(uow).execute(
            actor_id=operator_id, bulletin_id=bulletin.id
        )

    completed_pair = await CompleteBulletinUseCase(uow).execute(
        actor_id=approver_id,
        bulletin_id=bulletin.id,
        invoice_number="NF-998877",
    )
    assert completed_pair.bulletin.status == BulletinStatus.COMPLETED
    assert completed_pair.invoice is not None
    assert completed_pair.invoice.status == InvoiceStatus.RECEIVED
    assert completed_pair.invoice.invoice_number == "NF-998877"


async def test_should_release_reservation_on_reject_cancel_and_resubmit() -> None:
    uow, contract, _, leaf_a = _setup_uow()
    operator_1 = uuid4()
    operator_2 = uuid4()
    approver = uuid4()

    bulletin = await CreateBulletinUseCase(uow).execute(
        actor_id=operator_1,
        contract_id=contract.id,
        bulletin_number="BM-002",
        period_start=date(2026, 2, 1),
        period_end=date(2026, 2, 28),
        total_amount=Money.from_value("600.00"),
        allocations=[AllocationTargetInput(leaf_a, Percentage.from_value("100.00"))],
    )
    await SubmitBulletinUseCase(uow).execute(
        actor_id=operator_1, bulletin_id=bulletin.id
    )
    assert contract.reserved_balance == Money.from_value("600.00")

    rejected = await RejectBulletinUseCase(uow).execute(
        actor_id=approver, bulletin_id=bulletin.id, reason="Missing timesheet"
    )
    assert rejected.status == BulletinStatus.REJECTED
    assert contract.reserved_balance == Money.zero()

    reopened = await ReopenBulletinUseCase(uow).execute(
        actor_id=operator_2, bulletin_id=bulletin.id
    )
    assert reopened.status == BulletinStatus.DRAFT

    await SubmitBulletinUseCase(uow).execute(
        actor_id=operator_2, bulletin_id=bulletin.id
    )
    assert contract.reserved_balance == Money.from_value("600.00")

    # Resubmitted by operator_2, so operator_2 cannot approve
    with pytest.raises(ForbiddenError):
        await ApproveBulletinUseCase(uow).execute(
            actor_id=operator_2, bulletin_id=bulletin.id
        )

    cancelled = await CancelBulletinUseCase(uow).execute(
        actor_id=operator_2, bulletin_id=bulletin.id
    )
    assert cancelled.status == BulletinStatus.CANCELLED
    assert contract.reserved_balance == Money.zero()
