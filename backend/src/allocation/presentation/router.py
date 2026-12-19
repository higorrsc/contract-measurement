"""Pydantic schemas and FastAPI router for allocation previews."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from src._shared.domain.money import Money
from src._shared.domain.percentage import Percentage
from src.access.domain.entities import User
from src.access.domain.roles import Role
from src.access.presentation.dependencies import require_roles
from src.allocation.application.use_cases import (
    AllocationUnitOfWork,
    PreviewAllocationUseCase,
)
from src.allocation.domain.services import AllocationTargetInput


class AllocationTargetSchema(BaseModel):
    """Single hierarchical allocation target input."""

    cost_center_id: UUID
    percentage: str


class PreviewAllocationRequest(BaseModel):
    """Payload for previewing hierarchical cost-center splits."""

    total_amount: str
    allocations: list[AllocationTargetSchema]


class ResolvedLeafAllocationSchema(BaseModel):
    """Serialized leaf-level split returned by preview."""

    cost_center_id: UUID
    cost_center_code: str
    cost_center_name: str
    cost_center_path: str
    percentage: str
    amount: str


class PreviewAllocationResponse(BaseModel):
    """Preview response with string-encoded decimal leaf splits."""

    total_amount: str
    items: list[ResolvedLeafAllocationSchema]


def get_allocation_uow(request: Request) -> AllocationUnitOfWork:
    """Resolve AllocationUnitOfWork from FastAPI application state."""
    factory = getattr(request.app.state, "allocation_uow_factory", None)
    if factory is None:
        raise RuntimeError("allocation_uow_factory is not configured on app.state.")
    uow: AllocationUnitOfWork = factory()
    return uow


router = APIRouter(prefix="/api/v1/allocations", tags=["allocations"])


@router.post("/preview", response_model=PreviewAllocationResponse)
async def preview_allocations(
    payload: PreviewAllocationRequest,
    _: Annotated[
        User, Depends(require_roles(Role.OPERATOR, Role.APPROVER, Role.ADMIN))
    ],
    uow: Annotated[AllocationUnitOfWork, Depends(get_allocation_uow)],
) -> PreviewAllocationResponse:
    """Preview exact leaf-level cost-center splits without persisting."""
    total_amount = Money.from_value(payload.total_amount)
    targets = [
        AllocationTargetInput(
            cost_center_id=item.cost_center_id,
            percentage=Percentage.from_value(item.percentage),
        )
        for item in payload.allocations
    ]
    resolved = await PreviewAllocationUseCase(uow).execute(
        total_amount=total_amount,
        targets=targets,
    )
    return PreviewAllocationResponse(
        total_amount=total_amount.as_str(),
        items=[
            ResolvedLeafAllocationSchema(
                cost_center_id=r.cost_center_id,
                cost_center_code=r.cost_center_code,
                cost_center_name=r.cost_center_name,
                cost_center_path=r.cost_center_path,
                percentage=r.percentage.as_str(),
                amount=r.amount.as_str(),
            )
            for r in resolved
        ],
    )
