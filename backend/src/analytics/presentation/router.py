"""FastAPI router and Pydantic schemas for read-only analytics endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict

from src.access.domain.entities import User
from src.access.presentation.dependencies import get_current_user
from src.analytics.application.queries import (
    AnalyticsQueryPort,
    GetContractHealthUseCase,
    GetCostCenterRollupsUseCase,
)


class ContractHealthResponse(BaseModel):
    """Read-only contract health metrics with string-encoded decimals."""

    model_config = ConfigDict(from_attributes=True)

    contract_id: UUID
    contract_number: str
    supplier_name: str
    status: str
    total_value: str
    consumed_balance: str
    reserved_balance: str
    available_balance: str
    consumed_percentage: str


class CostCenterRollupResponse(BaseModel):
    """Read-only hierarchical cost-center allocation rollup."""

    model_config = ConfigDict(from_attributes=True)

    cost_center_id: UUID
    code: str
    name: str
    parent_id: UUID | None
    path: str
    is_active: bool
    direct_allocated_amount: str
    subtree_allocated_amount: str


def get_analytics_queries(request: Request) -> AnalyticsQueryPort:
    """Resolve AnalyticsQueryPort from FastAPI application state."""
    queries = getattr(request.app.state, "analytics_queries", None)
    if queries is None:
        raise RuntimeError("analytics_queries is not configured on app.state.")
    return queries  # type: ignore[no-any-return]


router = APIRouter(prefix="/api/v1/analytics", tags=["analytics"])


@router.get("/contracts", response_model=list[ContractHealthResponse])
async def list_contract_health(
    _: Annotated[User, Depends(get_current_user)],
    queries: Annotated[AnalyticsQueryPort, Depends(get_analytics_queries)],
) -> list[ContractHealthResponse]:
    """Return contract-health metrics for all authenticated roles."""
    rows = await GetContractHealthUseCase(queries).execute()
    return [ContractHealthResponse.model_validate(r) for r in rows]


@router.get("/cost-centers", response_model=list[CostCenterRollupResponse])
async def list_cost_center_rollups(
    _: Annotated[User, Depends(get_current_user)],
    queries: Annotated[AnalyticsQueryPort, Depends(get_analytics_queries)],
) -> list[CostCenterRollupResponse]:
    """Return hierarchical cost-center allocation rollups."""
    rows = await GetCostCenterRollupsUseCase(queries).execute()
    return [CostCenterRollupResponse.model_validate(r) for r in rows]
