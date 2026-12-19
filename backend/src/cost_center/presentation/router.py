"""Pydantic schemas and FastAPI router for hierarchical cost centers."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import BaseModel, ConfigDict

from src.access.domain.entities import User
from src.access.domain.roles import Role
from src.access.presentation.dependencies import get_current_user, require_roles
from src.cost_center.application.use_cases import (
    CostCenterUnitOfWork,
    CreateCostCenterUseCase,
    DeleteCostCenterUseCase,
    GetCostCenterUseCase,
    ListCostCentersUseCase,
    ReparentCostCenterUseCase,
    UpdateCostCenterUseCase,
)


class CreateCostCenterRequest(BaseModel):
    """Request payload for creating a cost center."""

    code: str
    name: str
    parent_id: UUID | None = None


class UpdateCostCenterRequest(BaseModel):
    """Request payload for updating or soft-deactivating a cost center."""

    code: str | None = None
    name: str | None = None
    is_active: bool | None = None


class ReparentCostCenterRequest(BaseModel):
    """Request payload for reparenting a cost center subtree."""

    new_parent_id: UUID | None = None


class CostCenterResponse(BaseModel):
    """Serialized cost center representation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    parent_id: UUID | None
    path: str
    is_active: bool


def get_cost_center_uow(request: Request) -> CostCenterUnitOfWork:
    """Resolve CostCenterUnitOfWork from FastAPI application state."""
    factory = getattr(request.app.state, "cost_center_uow_factory", None)
    if factory is None:
        raise RuntimeError("cost_center_uow_factory is not configured on app.state.")
    uow: CostCenterUnitOfWork = factory()
    return uow


router = APIRouter(prefix="/api/v1/cost-centers", tags=["cost-centers"])


@router.get("", response_model=list[CostCenterResponse])
async def list_cost_centers(
    _: Annotated[User, Depends(get_current_user)],
    uow: Annotated[CostCenterUnitOfWork, Depends(get_cost_center_uow)],
    active_only: Annotated[bool, Query()] = False,
) -> list[CostCenterResponse]:
    """List cost centers for all authenticated roles."""
    nodes = await ListCostCentersUseCase(uow).execute(active_only=active_only)
    return [CostCenterResponse.model_validate(n) for n in nodes]


@router.get("/{cost_center_id}", response_model=CostCenterResponse)
async def get_cost_center(
    cost_center_id: UUID,
    _: Annotated[User, Depends(get_current_user)],
    uow: Annotated[CostCenterUnitOfWork, Depends(get_cost_center_uow)],
) -> CostCenterResponse:
    """Retrieve a cost center by ID."""
    node = await GetCostCenterUseCase(uow).execute(cost_center_id)
    return CostCenterResponse.model_validate(node)


@router.post("", response_model=CostCenterResponse, status_code=status.HTTP_201_CREATED)
async def create_cost_center(
    payload: CreateCostCenterRequest,
    actor: Annotated[User, Depends(require_roles(Role.ADMIN))],
    uow: Annotated[CostCenterUnitOfWork, Depends(get_cost_center_uow)],
) -> CostCenterResponse:
    """Create a new cost center (ADMIN only)."""
    node = await CreateCostCenterUseCase(uow).execute(
        actor_id=actor.id,
        code=payload.code,
        name=payload.name,
        parent_id=payload.parent_id,
    )
    return CostCenterResponse.model_validate(node)


@router.patch("/{cost_center_id}", response_model=CostCenterResponse)
async def update_cost_center(
    cost_center_id: UUID,
    payload: UpdateCostCenterRequest,
    actor: Annotated[User, Depends(require_roles(Role.ADMIN))],
    uow: Annotated[CostCenterUnitOfWork, Depends(get_cost_center_uow)],
) -> CostCenterResponse:
    """Update cost center metadata or soft-deactivate it (ADMIN only)."""
    node = await UpdateCostCenterUseCase(uow).execute(
        actor_id=actor.id,
        cost_center_id=cost_center_id,
        code=payload.code,
        name=payload.name,
        is_active=payload.is_active,
    )
    return CostCenterResponse.model_validate(node)


@router.post("/{cost_center_id}/reparent", response_model=CostCenterResponse)
async def reparent_cost_center(
    cost_center_id: UUID,
    payload: ReparentCostCenterRequest,
    actor: Annotated[User, Depends(require_roles(Role.ADMIN))],
    uow: Annotated[CostCenterUnitOfWork, Depends(get_cost_center_uow)],
) -> CostCenterResponse:
    """Reparent a cost center subtree and update descendant paths (ADMIN only)."""
    node = await ReparentCostCenterUseCase(uow).execute(
        actor_id=actor.id,
        cost_center_id=cost_center_id,
        new_parent_id=payload.new_parent_id,
    )
    return CostCenterResponse.model_validate(node)


@router.delete("/{cost_center_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_cost_center(
    cost_center_id: UUID,
    actor: Annotated[User, Depends(require_roles(Role.ADMIN))],
    uow: Annotated[CostCenterUnitOfWork, Depends(get_cost_center_uow)],
) -> None:
    """Hard-delete an unreferenced cost center (ADMIN only)."""
    await DeleteCostCenterUseCase(uow).execute(
        actor_id=actor.id,
        cost_center_id=cost_center_id,
    )
