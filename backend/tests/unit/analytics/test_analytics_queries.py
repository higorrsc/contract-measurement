"""Unit tests for analytics read-only query use cases."""

from uuid import uuid4

from src.analytics.application.queries import (
    ContractHealthSummary,
    CostCenterRollupSummary,
    GetContractHealthUseCase,
    GetCostCenterRollupsUseCase,
)
from src.analytics.infrastructure.sql_views import (
    CONTRACT_HEALTH_VIEW_SQL,
    COST_CENTER_ROLLUP_VIEW_SQL,
)


class FakeAnalyticsQueries:
    def __init__(self) -> None:
        self.contracts = [
            ContractHealthSummary(
                contract_id=uuid4(),
                contract_number="CT-001",
                supplier_name="Acme",
                status="ACTIVE",
                total_value="1000.00",
                consumed_balance="400.00",
                reserved_balance="100.00",
                available_balance="500.00",
                consumed_percentage="40.00",
            )
        ]
        root_id = uuid4()
        self.cost_centers = [
            CostCenterRollupSummary(
                cost_center_id=root_id,
                code="ENG",
                name="Engineering",
                parent_id=None,
                path=f"/{root_id}/",
                is_active=True,
                direct_allocated_amount="0.00",
                subtree_allocated_amount="400.00",
            )
        ]

    async def list_contract_health(self) -> list[ContractHealthSummary]:
        return self.contracts

    async def list_cost_center_rollups(self) -> list[CostCenterRollupSummary]:
        return self.cost_centers


async def test_should_return_contract_health_and_cost_center_rollups() -> None:
    queries = FakeAnalyticsQueries()

    contracts = await GetContractHealthUseCase(queries).execute()
    assert len(contracts) == 1
    assert contracts[0].consumed_percentage == "40.00"

    rollups = await GetCostCenterRollupsUseCase(queries).execute()
    assert len(rollups) == 1
    assert rollups[0].subtree_allocated_amount == "400.00"


def test_should_define_postgresql_views_with_materialized_path_like() -> None:
    assert "v_contract_health" in CONTRACT_HEALTH_VIEW_SQL
    assert "v_cost_center_rollups" in COST_CENTER_ROLLUP_VIEW_SQL
    assert "LIKE cc.path || '%'" in COST_CENTER_ROLLUP_VIEW_SQL
