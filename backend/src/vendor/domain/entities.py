"""Supplier entity and repository contract."""

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from src._shared.domain.exceptions import DomainValidationError


@dataclass(slots=True)
class Supplier:
    """Supplier master-data aggregate."""

    id: UUID
    tax_id: str
    legal_name: str
    is_active: bool = True

    def __post_init__(self) -> None:
        """Normalize and validate supplier identifiers."""
        normalized_tax_id = "".join(ch for ch in self.tax_id.strip() if ch.isalnum())
        normalized_name = self.legal_name.strip()
        if not normalized_tax_id:
            raise DomainValidationError("Supplier tax_id must not be empty.")
        if not normalized_name:
            raise DomainValidationError("Supplier legal_name must not be empty.")
        self.tax_id = normalized_tax_id
        self.legal_name = normalized_name

    def update_details(
        self,
        *,
        legal_name: str | None = None,
        is_active: bool | None = None,
    ) -> None:
        """Update supplier legal name and/or active state."""
        if legal_name is not None:
            normalized_name = legal_name.strip()
            if not normalized_name:
                raise DomainValidationError("Supplier legal_name must not be empty.")
            self.legal_name = normalized_name
        if is_active is not None:
            self.is_active = is_active


class SupplierRepository(Protocol):
    """Persistence contract for Supplier master data."""

    async def get_by_id(self, supplier_id: UUID) -> Supplier | None:
        """Retrieve a supplier by ID."""
        ...

    async def get_by_id_for_update(self, supplier_id: UUID) -> Supplier | None:
        """Retrieve and lock a supplier row for update."""
        ...

    async def get_by_tax_id(self, tax_id: str) -> Supplier | None:
        """Retrieve a supplier by normalized tax ID."""
        ...

    async def list_all(self, *, active_only: bool = False) -> list[Supplier]:
        """List all suppliers, optionally filtering to active ones."""
        ...

    async def add(self, supplier: Supplier) -> None:
        """Persist a new supplier."""
        ...

    async def save(self, supplier: Supplier) -> None:
        """Persist updates to an existing supplier."""
        ...
