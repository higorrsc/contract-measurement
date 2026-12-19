"""Internal Invoice entity and repository contract."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Protocol
from uuid import UUID

from src._shared.domain.exceptions import ConflictError, DomainValidationError
from src._shared.domain.money import Money


class InvoiceStatus(StrEnum):
    """Lifecycle status of an internal invoice awaiting supplier fiscal receipt."""

    PENDING_RECEIPT = "PENDING_RECEIPT"
    RECEIVED = "RECEIVED"


@dataclass(slots=True)
class Invoice:
    """Internal invoice created atomically when a bulletin is approved."""

    id: UUID
    bulletin_id: UUID
    amount: Money
    invoice_number: str | None = None
    status: InvoiceStatus = InvoiceStatus.PENDING_RECEIPT
    issued_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    received_at: datetime | None = None

    def mark_received(self, invoice_number: str) -> None:
        """Transition invoice from PENDING_RECEIPT to RECEIVED."""
        if self.status != InvoiceStatus.PENDING_RECEIPT:
            raise ConflictError(
                f"Cannot mark invoice as received in status {self.status}."
            )
        normalized = invoice_number.strip()
        if not normalized:
            raise DomainValidationError("Invoice number must not be empty.")
        self.invoice_number = normalized
        self.status = InvoiceStatus.RECEIVED
        self.received_at = datetime.now(UTC)


class InvoiceRepository(Protocol):
    """Persistence contract for internal Invoice entities."""

    async def get_by_bulletin_id(self, bulletin_id: UUID) -> Invoice | None:
        """Retrieve the invoice associated with a measurement bulletin."""
        ...

    async def get_by_bulletin_id_for_update(self, bulletin_id: UUID) -> Invoice | None:
        """Retrieve and lock the invoice associated with a bulletin."""
        ...

    async def add(self, invoice: Invoice) -> None:
        """Persist a new invoice."""
        ...

    async def save(self, invoice: Invoice) -> None:
        """Persist state changes on an existing invoice."""
        ...
