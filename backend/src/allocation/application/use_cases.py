"""Use cases for previewing hierarchical cost-center allocations."""

from collections.abc import Sequence
from typing import Protocol

from src._shared.application.uow import UnitOfWork
from src._shared.domain.money import Money
from src.allocation.domain.services import (
    AllocationDomainService,
    AllocationTargetInput,
    ResolvedLeafAllocation,
)
from src.cost_center.domain.entities import CostCenterRepository


class AllocationUnitOfWork(UnitOfWork, Protocol):
    """Unit of Work exposing cost centers for allocation resolution."""

    @property
    def cost_centers(self) -> CostCenterRepository:
        """Return CostCenterRepository bound to this unit of work."""
        ...


class PreviewAllocationUseCase:
    """Resolve hierarchical allocation targets into exact leaf splits."""

    def __init__(self, uow: AllocationUnitOfWork) -> None:
        """Initialize with an AllocationUnitOfWork."""
        self._uow = uow

    async def execute(
        self,
        *,
        total_amount: Money,
        targets: Sequence[AllocationTargetInput],
    ) -> list[ResolvedLeafAllocation]:
        """Load cost center tree and return Hamilton-distributed leaf splits."""
        async with self._uow as uow:
            cost_centers = await uow.cost_centers.list_all(active_only=False)
        return AllocationDomainService.resolve_leaf_allocations(
            total_amount=total_amount,
            targets=targets,
            cost_centers=cost_centers,
        )
