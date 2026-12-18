"""Read-only query ports and DTOs for contract-health analytics."""

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True, slots=True)
class ContractHealthSummary:
    """Read-only contract balance and consumption summary."""

    contract_id: UUID
    contract_number: str
    supplier_name: str
    status: str
    total_value: str
    consumed_balance: str
    reserved_balance: str
    available_balance: str
    consumed_percentage: str


@dataclass(frozen=True, slots=True)
class CostCenterRollupSummary:
    """Read-only Materialized Path rollup of allocated amounts per cost center."""

    cost_center_id: UUID
    code: str
    name: str
    parent_id: UUID | None
    path: str
    is_active: bool
    direct_allocated_amount: str
    subtree_allocated_amount: str


class AnalyticsQueryPort(Protocol):
    """Read-only query port for analytics dashboards."""

    async def list_contract_health(self) -> list[ContractHealthSummary]:
        """Return contract-health rows ordered by contract_number."""
        ...

    async def list_cost_center_rollups(self) -> list[CostCenterRollupSummary]:
        """Return cost-center subtree allocation rollups ordered by code."""
        ...


class GetContractHealthUseCase:
    """Retrieve read-only contract health metrics."""

    def __init__(self, queries: AnalyticsQueryPort) -> None:
        """Initialize with an AnalyticsQueryPort."""
        self._queries = queries

    async def execute(self) -> list[ContractHealthSummary]:
        """Return contract health summaries."""
        return await self._queries.list_contract_health()


class GetCostCenterRollupsUseCase:
    """Retrieve read-only hierarchical cost-center allocation rollups."""

    def __init__(self, queries: AnalyticsQueryPort) -> None:
        """Initialize with an AnalyticsQueryPort."""
        self._queries = queries

    async def execute(self) -> list[CostCenterRollupSummary]:
        """Return cost-center subtree rollups."""
        return await self._queries.list_cost_center_rollups()
