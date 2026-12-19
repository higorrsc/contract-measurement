"""Unit tests for hierarchical CostCenter domain and use cases."""

from types import TracebackType
from typing import Self
from uuid import UUID, uuid4

import pytest

from src._shared.application.audit import AuditAction, AuditEntry
from src._shared.domain.exceptions import ConflictError, DomainValidationError
from src.cost_center.application.use_cases import (
    CreateCostCenterUseCase,
    DeleteCostCenterUseCase,
    ReparentCostCenterUseCase,
    UpdateCostCenterUseCase,
)
from src.cost_center.domain.entities import CostCenter


class FakeCostCenterRepository:
    def __init__(self) -> None:
        self.items: dict[UUID, CostCenter] = {}
        self.referenced_ids: set[UUID] = set()

    async def get_by_id(self, cost_center_id: UUID) -> CostCenter | None:
        return self.items.get(cost_center_id)

    async def get_by_id_for_update(self, cost_center_id: UUID) -> CostCenter | None:
        return self.items.get(cost_center_id)

    async def get_by_code(self, code: str) -> CostCenter | None:
        return next((c for c in self.items.values() if c.code == code), None)

    async def list_all(self, *, active_only: bool = False) -> list[CostCenter]:
        values = list(self.items.values())
        if active_only:
            values = [c for c in values if c.is_active]
        return sorted(values, key=lambda c: c.code)

    async def list_descendants_for_update(self, path_prefix: str) -> list[CostCenter]:
        return [
            c
            for c in self.items.values()
            if c.path.startswith(path_prefix) and c.path != path_prefix
        ]

    async def has_children(self, cost_center_id: UUID) -> bool:
        return any(c.parent_id == cost_center_id for c in self.items.values())

    async def is_referenced(self, cost_center_id: UUID) -> bool:
        return cost_center_id in self.referenced_ids

    async def add(self, cost_center: CostCenter) -> None:
        self.items[cost_center.id] = cost_center

    async def save(self, cost_center: CostCenter) -> None:
        self.items[cost_center.id] = cost_center

    async def delete(self, cost_center_id: UUID) -> None:
        self.items.pop(cost_center_id, None)


class FakeAuditLog:
    def __init__(self) -> None:
        self.entries: list[AuditEntry] = []

    async def record(self, entry: AuditEntry) -> None:
        self.entries.append(entry)


class FakeCostCenterUnitOfWork:
    def __init__(self) -> None:
        self.cost_centers = FakeCostCenterRepository()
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


async def test_should_build_hierarchy_reparent_subtree_and_detect_cycles() -> None:
    uow = FakeCostCenterUnitOfWork()
    actor_id = uuid4()

    root_a = await CreateCostCenterUseCase(uow).execute(
        actor_id=actor_id, code="ENG", name="Engineering"
    )
    root_b = await CreateCostCenterUseCase(uow).execute(
        actor_id=actor_id, code="OPS", name="Operations"
    )
    child = await CreateCostCenterUseCase(uow).execute(
        actor_id=actor_id, code="ENG-PLAT", name="Platform", parent_id=root_a.id
    )
    grandchild = await CreateCostCenterUseCase(uow).execute(
        actor_id=actor_id, code="ENG-PLAT-DB", name="Database", parent_id=child.id
    )

    assert grandchild.path == f"/{root_a.id}/{child.id}/{grandchild.id}/"

    # Self-parenting and descendant cycle must raise ConflictError
    with pytest.raises(ConflictError):
        await ReparentCostCenterUseCase(uow).execute(
            actor_id=actor_id, cost_center_id=root_a.id, new_parent_id=root_a.id
        )
    with pytest.raises(ConflictError):
        await ReparentCostCenterUseCase(uow).execute(
            actor_id=actor_id, cost_center_id=root_a.id, new_parent_id=grandchild.id
        )

    # Reparent child under root_b and verify grandchild path updated
    moved = await ReparentCostCenterUseCase(uow).execute(
        actor_id=actor_id, cost_center_id=child.id, new_parent_id=root_b.id
    )
    assert moved.path == f"/{root_b.id}/{child.id}/"
    assert grandchild.path == f"/{root_b.id}/{child.id}/{grandchild.id}/"
    assert uow.audit_log.entries[-1].action == AuditAction.REPARENT


async def test_should_soft_deactivate_referenced_node_but_reject_hard_delete() -> None:
    uow = FakeCostCenterUnitOfWork()
    actor_id = uuid4()

    parent = await CreateCostCenterUseCase(uow).execute(
        actor_id=actor_id, code="FIN", name="Finance"
    )
    leaf = await CreateCostCenterUseCase(uow).execute(
        actor_id=actor_id, code="FIN-TAX", name="Tax", parent_id=parent.id
    )
    uow.cost_centers.referenced_ids.add(leaf.id)

    # Hard delete blocked by children and by references
    with pytest.raises(ConflictError):
        await DeleteCostCenterUseCase(uow).execute(
            actor_id=actor_id, cost_center_id=parent.id
        )
    with pytest.raises(ConflictError):
        await DeleteCostCenterUseCase(uow).execute(
            actor_id=actor_id, cost_center_id=leaf.id
        )

    # Soft deactivation is permitted on referenced nodes
    deactivated = await UpdateCostCenterUseCase(uow).execute(
        actor_id=actor_id, cost_center_id=leaf.id, is_active=False
    )
    assert deactivated.is_active is False

    # Cannot create child under inactive parent
    with pytest.raises(DomainValidationError):
        await CreateCostCenterUseCase(uow).execute(
            actor_id=actor_id, code="FIN-TAX-SUB", name="Sub", parent_id=leaf.id
        )

    # Unreferenced leaf without children can be hard-deleted
    unreferenced = await CreateCostCenterUseCase(uow).execute(
        actor_id=actor_id, code="TEMP", name="Temp"
    )
    await DeleteCostCenterUseCase(uow).execute(
        actor_id=actor_id, cost_center_id=unreferenced.id
    )
    assert await uow.cost_centers.get_by_id(unreferenced.id) is None
