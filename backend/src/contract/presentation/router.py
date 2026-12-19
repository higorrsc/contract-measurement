"""Pydantic schemas and FastAPI router for contracts."""

from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel

from src._shared.domain.money import Money
from src.access.domain.entities import User
from src.access.domain.roles import Role
from src.access.presentation.dependencies import get_current_user, require_roles
from src.contract.application.use_cases import (
    ContractUnitOfWork,
    CreateContractUseCase,
    GetContractUseCase,
    ListContractsUseCase,
    UpdateContractUseCase,
)
from src.contract.domain.entities import Contract, ContractStatus


class CreateContractRequest(BaseModel):
    """Request payload for creating a contract."""

    supplier_id: UUID
    contract_number: str
    total_value: str
    start_date: date
    end_date: date


class UpdateContractRequest(BaseModel):
    """Request payload for updating contract terms."""

    total_value: str | None = None
    status: ContractStatus | None = None
    start_date: date | None = None
    end_date: date | None = None


class ContractResponse(BaseModel):
    """Serialized contract representation with string-encoded decimal amounts."""

    id: UUID
    supplier_id: UUID
    contract_number: str
    total_value: str
    reserved_balance: str
    consumed_balance: str
    available_balance: str
    status: ContractStatus
    start_date: date
    end_date: date

    @classmethod
    def from_domain(cls, contract: Contract) -> ContractResponse:
        """Map a Contract domain entity to ContractResponse."""
        return cls(
            id=contract.id,
            supplier_id=contract.supplier_id,
            contract_number=contract.contract_number,
            total_value=contract.total_value.as_str(),
            reserved_balance=contract.reserved_balance.as_str(),
            consumed_balance=contract.consumed_balance.as_str(),
            available_balance=contract.available_balance.as_str(),
            status=contract.status,
            start_date=contract.start_date,
            end_date=contract.end_date,
        )


def get_contract_uow(request: Request) -> ContractUnitOfWork:
    """Resolve ContractUnitOfWork from FastAPI application state."""
    factory = getattr(request.app.state, "contract_uow_factory", None)
    if factory is None:
        raise RuntimeError("contract_uow_factory is not configured on app.state.")
    uow: ContractUnitOfWork = factory()
    return uow


router = APIRouter(prefix="/api/v1/contracts", tags=["contracts"])


@router.get("", response_model=list[ContractResponse])
async def list_contracts(
    _: Annotated[User, Depends(get_current_user)],
    uow: Annotated[ContractUnitOfWork, Depends(get_contract_uow)],
) -> list[ContractResponse]:
    """List contracts for all authenticated roles."""
    contracts = await ListContractsUseCase(uow).execute()
    return [ContractResponse.from_domain(c) for c in contracts]


@router.get("/{contract_id}", response_model=ContractResponse)
async def get_contract(
    contract_id: UUID,
    _: Annotated[User, Depends(get_current_user)],
    uow: Annotated[ContractUnitOfWork, Depends(get_contract_uow)],
) -> ContractResponse:
    """Retrieve a contract by ID."""
    contract = await GetContractUseCase(uow).execute(contract_id)
    return ContractResponse.from_domain(contract)


@router.post("", response_model=ContractResponse, status_code=status.HTTP_201_CREATED)
async def create_contract(
    payload: CreateContractRequest,
    actor: Annotated[User, Depends(require_roles(Role.ADMIN))],
    uow: Annotated[ContractUnitOfWork, Depends(get_contract_uow)],
) -> ContractResponse:
    """Create a new contract (ADMIN only)."""
    contract = await CreateContractUseCase(uow).execute(
        actor_id=actor.id,
        supplier_id=payload.supplier_id,
        contract_number=payload.contract_number,
        total_value=Money.from_value(payload.total_value),
        start_date=payload.start_date,
        end_date=payload.end_date,
    )
    return ContractResponse.from_domain(contract)


@router.patch("/{contract_id}", response_model=ContractResponse)
async def update_contract(
    contract_id: UUID,
    payload: UpdateContractRequest,
    actor: Annotated[User, Depends(require_roles(Role.ADMIN))],
    uow: Annotated[ContractUnitOfWork, Depends(get_contract_uow)],
) -> ContractResponse:
    """Update contract terms (ADMIN only)."""
    contract = await UpdateContractUseCase(uow).execute(
        actor_id=actor.id,
        contract_id=contract_id,
        total_value=(
            Money.from_value(payload.total_value)
            if payload.total_value is not None
            else None
        ),
        status=payload.status,
        start_date=payload.start_date,
        end_date=payload.end_date,
    )
    return ContractResponse.from_domain(contract)
