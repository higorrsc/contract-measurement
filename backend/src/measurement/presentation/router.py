"""Pydantic schemas and FastAPI router for measurement bulletins and invoices."""

from datetime import date, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel

from src._shared.domain.money import Money
from src._shared.domain.percentage import Percentage
from src.access.domain.entities import User
from src.access.domain.roles import Role
from src.access.presentation.dependencies import get_current_user, require_roles
from src.allocation.domain.services import AllocationTargetInput
from src.measurement.application.use_cases import (
    ApproveBulletinUseCase,
    BulletinWithInvoice,
    CancelBulletinUseCase,
    CompleteBulletinUseCase,
    CreateBulletinUseCase,
    GetBulletinUseCase,
    ListBulletinsUseCase,
    MeasurementUnitOfWork,
    RejectBulletinUseCase,
    ReopenBulletinUseCase,
    SubmitBulletinUseCase,
    UpdateBulletinUseCase,
)
from src.measurement.domain.entities import BulletinStatus, MeasurementBulletin
from src.measurement.domain.invoice import Invoice, InvoiceStatus


class BulletinAllocationInputSchema(BaseModel):
    """Cost-center percentage input line for creating/updating a draft bulletin."""

    cost_center_id: UUID
    percentage: str


class CreateBulletinRequest(BaseModel):
    """Request payload for creating a DRAFT measurement bulletin."""

    contract_id: UUID
    bulletin_number: str
    period_start: date
    period_end: date
    total_amount: str
    allocations: list[BulletinAllocationInputSchema]


class UpdateBulletinRequest(BaseModel):
    """Request payload for editing a DRAFT measurement bulletin."""

    period_start: date | None = None
    period_end: date | None = None
    total_amount: str | None = None
    allocations: list[BulletinAllocationInputSchema] | None = None


class RejectBulletinRequest(BaseModel):
    """Request payload for rejecting a SUBMITTED bulletin."""

    reason: str


class CompleteBulletinRequest(BaseModel):
    """Request payload for marking an APPROVED bulletin COMPLETED."""

    invoice_number: str


class BulletinAllocationResponse(BaseModel):
    """Serialized allocation line on a measurement bulletin."""

    id: UUID
    cost_center_id: UUID
    percentage: str
    amount: str | None = None


class InvoiceResponse(BaseModel):
    """Serialized internal invoice representation."""

    id: UUID
    bulletin_id: UUID
    invoice_number: str | None = None
    amount: str
    status: InvoiceStatus
    issued_at: datetime
    received_at: datetime | None = None

    @classmethod
    def from_domain(cls, invoice: Invoice) -> InvoiceResponse:
        """Map an Invoice domain entity to InvoiceResponse."""
        return cls(
            id=invoice.id,
            bulletin_id=invoice.bulletin_id,
            invoice_number=invoice.invoice_number,
            amount=invoice.amount.as_str(),
            status=invoice.status,
            issued_at=invoice.issued_at,
            received_at=invoice.received_at,
        )


class BulletinResponse(BaseModel):
    """Serialized measurement bulletin representation."""

    id: UUID
    contract_id: UUID
    bulletin_number: str
    period_start: date
    period_end: date
    total_amount: str
    status: BulletinStatus
    created_by: UUID
    submitted_by: UUID | None = None
    approved_by: UUID | None = None
    rejection_reason: str | None = None
    submitted_at: datetime | None = None
    approved_at: datetime | None = None
    completed_at: datetime | None = None
    cancelled_at: datetime | None = None
    allocations: list[BulletinAllocationResponse]
    invoice: InvoiceResponse | None = None

    @classmethod
    def from_domain(
        cls,
        bulletin: MeasurementBulletin,
        invoice: Invoice | None = None,
    ) -> BulletinResponse:
        """Map a MeasurementBulletin (and optional Invoice) to BulletinResponse."""
        return cls(
            id=bulletin.id,
            contract_id=bulletin.contract_id,
            bulletin_number=bulletin.bulletin_number,
            period_start=bulletin.period_start,
            period_end=bulletin.period_end,
            total_amount=bulletin.total_amount.as_str(),
            status=bulletin.status,
            created_by=bulletin.created_by,
            submitted_by=bulletin.submitted_by,
            approved_by=bulletin.approved_by,
            rejection_reason=bulletin.rejection_reason,
            submitted_at=bulletin.submitted_at,
            approved_at=bulletin.approved_at,
            completed_at=bulletin.completed_at,
            cancelled_at=bulletin.cancelled_at,
            allocations=[
                BulletinAllocationResponse(
                    id=a.id,
                    cost_center_id=a.cost_center_id,
                    percentage=a.percentage.as_str(),
                    amount=a.amount.as_str() if a.amount is not None else None,
                )
                for a in bulletin.allocations
            ],
            invoice=InvoiceResponse.from_domain(invoice)
            if invoice is not None
            else None,
        )

    @classmethod
    def from_pair(cls, pair: BulletinWithInvoice) -> BulletinResponse:
        """Map a BulletinWithInvoice pair to BulletinResponse."""
        return cls.from_domain(pair.bulletin, pair.invoice)


def get_measurement_uow(request: Request) -> MeasurementUnitOfWork:
    """Resolve MeasurementUnitOfWork from FastAPI application state."""
    factory = getattr(request.app.state, "measurement_uow_factory", None)
    if factory is None:
        raise RuntimeError("measurement_uow_factory is not configured on app.state.")
    uow: MeasurementUnitOfWork = factory()
    return uow


router = APIRouter(prefix="/api/v1/bulletins", tags=["bulletins"])


@router.get("", response_model=list[BulletinResponse])
async def list_bulletins(
    _: Annotated[User, Depends(get_current_user)],
    uow: Annotated[MeasurementUnitOfWork, Depends(get_measurement_uow)],
) -> list[BulletinResponse]:
    """List measurement bulletins for all authenticated roles."""
    pairs = await ListBulletinsUseCase(uow).execute()
    return [BulletinResponse.from_pair(pair) for pair in pairs]


@router.get("/{bulletin_id}", response_model=BulletinResponse)
async def get_bulletin(
    bulletin_id: UUID,
    _: Annotated[User, Depends(get_current_user)],
    uow: Annotated[MeasurementUnitOfWork, Depends(get_measurement_uow)],
) -> BulletinResponse:
    """Retrieve a measurement bulletin by ID."""
    pair = await GetBulletinUseCase(uow).execute(bulletin_id)
    return BulletinResponse.from_pair(pair)


@router.post("", response_model=BulletinResponse, status_code=status.HTTP_201_CREATED)
async def create_bulletin(
    payload: CreateBulletinRequest,
    actor: Annotated[User, Depends(require_roles(Role.OPERATOR))],
    uow: Annotated[MeasurementUnitOfWork, Depends(get_measurement_uow)],
) -> BulletinResponse:
    """Create a DRAFT measurement bulletin (OPERATOR only)."""
    bulletin = await CreateBulletinUseCase(uow).execute(
        actor_id=actor.id,
        contract_id=payload.contract_id,
        bulletin_number=payload.bulletin_number,
        period_start=payload.period_start,
        period_end=payload.period_end,
        total_amount=Money.from_value(payload.total_amount),
        allocations=[
            AllocationTargetInput(
                cost_center_id=a.cost_center_id,
                percentage=Percentage.from_value(a.percentage),
            )
            for a in payload.allocations
        ],
    )
    return BulletinResponse.from_domain(bulletin)


@router.patch("/{bulletin_id}", response_model=BulletinResponse)
async def update_bulletin(
    bulletin_id: UUID,
    payload: UpdateBulletinRequest,
    actor: Annotated[User, Depends(require_roles(Role.OPERATOR))],
    uow: Annotated[MeasurementUnitOfWork, Depends(get_measurement_uow)],
) -> BulletinResponse:
    """Edit a DRAFT measurement bulletin (OPERATOR only)."""
    bulletin = await UpdateBulletinUseCase(uow).execute(
        actor_id=actor.id,
        bulletin_id=bulletin_id,
        period_start=payload.period_start,
        period_end=payload.period_end,
        total_amount=(
            Money.from_value(payload.total_amount)
            if payload.total_amount is not None
            else None
        ),
        allocations=(
            [
                AllocationTargetInput(
                    cost_center_id=a.cost_center_id,
                    percentage=Percentage.from_value(a.percentage),
                )
                for a in payload.allocations
            ]
            if payload.allocations is not None
            else None
        ),
    )
    return BulletinResponse.from_domain(bulletin)


@router.post("/{bulletin_id}/submit", response_model=BulletinResponse)
async def submit_bulletin(
    bulletin_id: UUID,
    actor: Annotated[User, Depends(require_roles(Role.OPERATOR))],
    uow: Annotated[MeasurementUnitOfWork, Depends(get_measurement_uow)],
) -> BulletinResponse:
    """Submit a DRAFT bulletin, reserve balance, and freeze leaf splits (OPERATOR)."""
    bulletin = await SubmitBulletinUseCase(uow).execute(
        actor_id=actor.id,
        bulletin_id=bulletin_id,
    )
    return BulletinResponse.from_domain(bulletin)


@router.post("/{bulletin_id}/reopen", response_model=BulletinResponse)
async def reopen_bulletin(
    bulletin_id: UUID,
    actor: Annotated[User, Depends(require_roles(Role.OPERATOR))],
    uow: Annotated[MeasurementUnitOfWork, Depends(get_measurement_uow)],
) -> BulletinResponse:
    """Reopen a REJECTED bulletin back to DRAFT (OPERATOR)."""
    bulletin = await ReopenBulletinUseCase(uow).execute(
        actor_id=actor.id,
        bulletin_id=bulletin_id,
    )
    return BulletinResponse.from_domain(bulletin)


@router.post("/{bulletin_id}/cancel", response_model=BulletinResponse)
async def cancel_bulletin(
    bulletin_id: UUID,
    actor: Annotated[User, Depends(require_roles(Role.OPERATOR))],
    uow: Annotated[MeasurementUnitOfWork, Depends(get_measurement_uow)],
) -> BulletinResponse:
    """Cancel a pre-approval bulletin (OPERATOR)."""
    bulletin = await CancelBulletinUseCase(uow).execute(
        actor_id=actor.id,
        bulletin_id=bulletin_id,
    )
    return BulletinResponse.from_domain(bulletin)


@router.post("/{bulletin_id}/approve", response_model=BulletinResponse)
async def approve_bulletin(
    bulletin_id: UUID,
    actor: Annotated[User, Depends(require_roles(Role.APPROVER))],
    uow: Annotated[MeasurementUnitOfWork, Depends(get_measurement_uow)],
) -> BulletinResponse:
    """Approve a SUBMITTED bulletin and create snapshots + invoice (APPROVER)."""
    pair = await ApproveBulletinUseCase(uow).execute(
        actor_id=actor.id,
        bulletin_id=bulletin_id,
    )
    return BulletinResponse.from_pair(pair)


@router.post("/{bulletin_id}/reject", response_model=BulletinResponse)
async def reject_bulletin(
    bulletin_id: UUID,
    payload: RejectBulletinRequest,
    actor: Annotated[User, Depends(require_roles(Role.APPROVER))],
    uow: Annotated[MeasurementUnitOfWork, Depends(get_measurement_uow)],
) -> BulletinResponse:
    """Reject a SUBMITTED bulletin and release reserved balance (APPROVER)."""
    bulletin = await RejectBulletinUseCase(uow).execute(
        actor_id=actor.id,
        bulletin_id=bulletin_id,
        reason=payload.reason,
    )
    return BulletinResponse.from_domain(bulletin)


@router.post("/{bulletin_id}/complete", response_model=BulletinResponse)
async def complete_bulletin(
    bulletin_id: UUID,
    payload: CompleteBulletinRequest,
    actor: Annotated[User, Depends(require_roles(Role.APPROVER))],
    uow: Annotated[MeasurementUnitOfWork, Depends(get_measurement_uow)],
) -> BulletinResponse:
    """Mark an APPROVED bulletin COMPLETED when supplier invoice arrives (APPROVER)."""
    pair = await CompleteBulletinUseCase(uow).execute(
        actor_id=actor.id,
        bulletin_id=bulletin_id,
        invoice_number=payload.invoice_number,
    )
    return BulletinResponse.from_pair(pair)
