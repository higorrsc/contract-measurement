"""Pydantic schemas and FastAPI router for suppliers."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import BaseModel, ConfigDict

from src.access.domain.entities import User
from src.access.domain.roles import Role
from src.access.presentation.dependencies import get_current_user, require_roles
from src.vendor.application.use_cases import (
    CreateSupplierUseCase,
    GetSupplierUseCase,
    ListSuppliersUseCase,
    UpdateSupplierUseCase,
    VendorUnitOfWork,
)


class CreateSupplierRequest(BaseModel):
    """Request payload for creating a supplier."""

    tax_id: str
    legal_name: str


class UpdateSupplierRequest(BaseModel):
    """Request payload for updating or soft-deactivating a supplier."""

    legal_name: str | None = None
    is_active: bool | None = None


class SupplierResponse(BaseModel):
    """Serialized supplier representation."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tax_id: str
    legal_name: str
    is_active: bool


def get_vendor_uow(request: Request) -> VendorUnitOfWork:
    """Resolve VendorUnitOfWork from FastAPI application state."""
    factory = getattr(request.app.state, "vendor_uow_factory", None)
    if factory is None:
        raise RuntimeError("vendor_uow_factory is not configured on app.state.")
    uow: VendorUnitOfWork = factory()
    return uow


router = APIRouter(prefix="/api/v1/suppliers", tags=["suppliers"])


@router.get("", response_model=list[SupplierResponse])
async def list_suppliers(
    _: Annotated[User, Depends(get_current_user)],
    uow: Annotated[VendorUnitOfWork, Depends(get_vendor_uow)],
    active_only: Annotated[bool, Query()] = False,
) -> list[SupplierResponse]:
    """List suppliers for all authenticated roles."""
    suppliers = await ListSuppliersUseCase(uow).execute(active_only=active_only)
    return [SupplierResponse.model_validate(s) for s in suppliers]


@router.get("/{supplier_id}", response_model=SupplierResponse)
async def get_supplier(
    supplier_id: UUID,
    _: Annotated[User, Depends(get_current_user)],
    uow: Annotated[VendorUnitOfWork, Depends(get_vendor_uow)],
) -> SupplierResponse:
    """Retrieve a supplier by ID."""
    supplier = await GetSupplierUseCase(uow).execute(supplier_id)
    return SupplierResponse.model_validate(supplier)


@router.post("", response_model=SupplierResponse, status_code=status.HTTP_201_CREATED)
async def create_supplier(
    payload: CreateSupplierRequest,
    actor: Annotated[User, Depends(require_roles(Role.ADMIN))],
    uow: Annotated[VendorUnitOfWork, Depends(get_vendor_uow)],
) -> SupplierResponse:
    """Create a new supplier (ADMIN only)."""
    supplier = await CreateSupplierUseCase(uow).execute(
        actor_id=actor.id,
        tax_id=payload.tax_id,
        legal_name=payload.legal_name,
    )
    return SupplierResponse.model_validate(supplier)


@router.patch("/{supplier_id}", response_model=SupplierResponse)
async def update_supplier(
    supplier_id: UUID,
    payload: UpdateSupplierRequest,
    actor: Annotated[User, Depends(require_roles(Role.ADMIN))],
    uow: Annotated[VendorUnitOfWork, Depends(get_vendor_uow)],
) -> SupplierResponse:
    """Update supplier details or active status (ADMIN only)."""
    supplier = await UpdateSupplierUseCase(uow).execute(
        actor_id=actor.id,
        supplier_id=supplier_id,
        legal_name=payload.legal_name,
        is_active=payload.is_active,
    )
    return SupplierResponse.model_validate(supplier)
