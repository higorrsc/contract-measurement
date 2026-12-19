"""Unit tests for AllocationDomainService and PreviewAllocationUseCase."""

from types import TracebackType
from typing import Self
from uuid import UUID

import pytest

from src._shared.domain.exceptions import DomainValidationError, NotFoundError
from src._shared.domain.money import Money
from src._shared.domain.percentage import Percentage
from src.allocation.application.use_cases import PreviewAllocationUseCase
from src.allocation.domain.services import (
    AllocationDomainService,
    AllocationTargetInput,
)
from src.cost_center.domain.entities import CostCenter


def _uuid(suffix: str) -> UUID:
    return UUID(f"00000000-0000-0000-0000-{suffix.zfill(12)}")


class FakeCostCenterRepo:
    def __init__(self, nodes: list[CostCenter]) -> None:
        self._nodes = {n.id: n for n in nodes}

    async def get_by_id(self, cost_center_id: UUID) -> CostCenter | None:
        return self._nodes.get(cost_center_id)

    async def get_by_id_for_update(self, cost_center_id: UUID) -> CostCenter | None:
        return self._nodes.get(cost_center_id)

    async def get_by_code(self, code: str) -> CostCenter | None:
        return next((n for n in self._nodes.values() if n.code == code), None)

    async def list_all(self, *, active_only: bool = False) -> list[CostCenter]:
        values = list(self._nodes.values())
        return [n for n in values if n.is_active] if active_only else values

    async def list_descendants_for_update(self, path_prefix: str) -> list[CostCenter]:
        return []

    async def has_children(self, cost_center_id: UUID) -> bool:
        return any(n.parent_id == cost_center_id for n in self._nodes.values())

    async def is_referenced(self, cost_center_id: UUID) -> bool:
        return False

    async def add(self, cost_center: CostCenter) -> None:
        self._nodes[cost_center.id] = cost_center

    async def save(self, cost_center: CostCenter) -> None:
        self._nodes[cost_center.id] = cost_center

    async def delete(self, cost_center_id: UUID) -> None:
        self._nodes.pop(cost_center_id, None)


class FakeAllocationUnitOfWork:
    def __init__(self, nodes: list[CostCenter]) -> None:
        self.cost_centers = FakeCostCenterRepo(nodes)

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


def test_should_split_equally_across_active_leaves_with_hamilton_tie_breaker() -> None:
    root_id = _uuid("1")
    leaf_a_id = _uuid("10")
    leaf_b_id = _uuid("20")
    leaf_c_id = _uuid("30")
    inactive_id = _uuid("40")

    nodes = [
        CostCenter(root_id, "ENG", "Engineering", None, f"/{root_id}/"),
        CostCenter(leaf_a_id, "ENG-A", "Team A", root_id, f"/{root_id}/{leaf_a_id}/"),
        CostCenter(leaf_b_id, "ENG-B", "Team B", root_id, f"/{root_id}/{leaf_b_id}/"),
        CostCenter(leaf_c_id, "ENG-C", "Team C", root_id, f"/{root_id}/{leaf_c_id}/"),
        CostCenter(
            inactive_id,
            "ENG-OLD",
            "Legacy",
            root_id,
            f"/{root_id}/{inactive_id}/",
            is_active=False,
        ),
    ]

    result = AllocationDomainService.resolve_leaf_allocations(
        total_amount=Money.from_value("100.00"),
        targets=[AllocationTargetInput(root_id, Percentage.from_value("100.00"))],
        cost_centers=nodes,
    )

    assert len(result) == 3
    by_id = {r.cost_center_id: r for r in result}
    # Canonical UUID tie-breaker gives the extra cent to the lowest string UUID (leaf_a)
    assert by_id[leaf_a_id].amount == Money.from_value("33.34")
    assert by_id[leaf_b_id].amount == Money.from_value("33.33")
    assert by_id[leaf_c_id].amount == Money.from_value("33.33")
    assert sum((r.amount for r in result), Money.zero()) == Money.from_value("100.00")


def test_should_sum_duplicate_leaf_weights_for_overlapping_parent_and_child() -> None:
    root_id = _uuid("1")
    leaf_a_id = _uuid("2")
    leaf_b_id = _uuid("3")
    nodes = [
        CostCenter(root_id, "OPS", "Ops", None, f"/{root_id}/"),
        CostCenter(leaf_a_id, "OPS-1", "Ops 1", root_id, f"/{root_id}/{leaf_a_id}/"),
        CostCenter(leaf_b_id, "OPS-2", "Ops 2", root_id, f"/{root_id}/{leaf_b_id}/"),
    ]

    # Parent 60% -> 30% each; plus direct 40% to leaf_a -> 70% leaf_a, 30% leaf_b
    result = AllocationDomainService.resolve_leaf_allocations(
        total_amount=Money.from_value("1000.00"),
        targets=[
            AllocationTargetInput(root_id, Percentage.from_value("60.00")),
            AllocationTargetInput(leaf_a_id, Percentage.from_value("40.00")),
        ],
        cost_centers=nodes,
    )
    by_id = {r.cost_center_id: r for r in result}
    assert by_id[leaf_a_id].amount == Money.from_value("700.00")
    assert by_id[leaf_b_id].amount == Money.from_value("300.00")


def test_should_reject_target_with_zero_active_leaves_and_invalid_totals() -> None:
    root_id = _uuid("1")
    inactive_leaf_id = _uuid("2")
    nodes = [
        CostCenter(root_id, "FIN", "Finance", None, f"/{root_id}/"),
        CostCenter(
            inactive_leaf_id,
            "FIN-1",
            "Fin 1",
            root_id,
            f"/{root_id}/{inactive_leaf_id}/",
            is_active=False,
        ),
    ]

    with pytest.raises(DomainValidationError):
        AllocationDomainService.resolve_leaf_allocations(
            total_amount=Money.from_value("100.00"),
            targets=[AllocationTargetInput(root_id, Percentage.from_value("100.00"))],
            cost_centers=nodes,
        )

    with pytest.raises(DomainValidationError):
        AllocationDomainService.resolve_leaf_allocations(
            total_amount=Money.from_value("100.00"),
            targets=[AllocationTargetInput(root_id, Percentage.from_value("99.99"))],
            cost_centers=nodes,
        )

    with pytest.raises(NotFoundError):
        AllocationDomainService.resolve_leaf_allocations(
            total_amount=Money.from_value("100.00"),
            targets=[
                AllocationTargetInput(_uuid("999"), Percentage.from_value("100.00"))
            ],
            cost_centers=nodes,
        )


async def test_should_preview_allocation_via_use_case() -> None:
    leaf_id = _uuid("10")
    uow = FakeAllocationUnitOfWork(
        [CostCenter(leaf_id, "IT", "IT", None, f"/{leaf_id}/")]
    )
    resolved = await PreviewAllocationUseCase(uow).execute(
        total_amount=Money.from_value("250.00"),
        targets=[AllocationTargetInput(leaf_id, Percentage.from_value("100.00"))],
    )
    assert len(resolved) == 1
    assert resolved[0].amount == Money.from_value("250.00")
