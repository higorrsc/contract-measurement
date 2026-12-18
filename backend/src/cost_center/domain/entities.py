"""Hierarchical CostCenter entity and repository contract."""

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from src._shared.domain.exceptions import DomainValidationError


@dataclass(slots=True)
class CostCenter:
    """Hierarchical cost center using '/' Materialized Path."""

    id: UUID
    code: str
    name: str
    parent_id: UUID | None
    path: str
    is_active: bool = True

    def __post_init__(self) -> None:
        """Normalize code/name and validate Materialized Path format."""
        normalized_code = self.code.strip().upper()
        normalized_name = self.name.strip()
        if not normalized_code:
            raise DomainValidationError("CostCenter code must not be empty.")
        if not normalized_name:
            raise DomainValidationError("CostCenter name must not be empty.")
        if not self.path.startswith("/") or not self.path.endswith("/"):
            raise DomainValidationError("CostCenter path must start and end with '/'.")
        self.code = normalized_code
        self.name = normalized_name

    @staticmethod
    def build_path(parent_path: str | None, node_id: UUID) -> str:
        """Build canonical Materialized Path for a root or child node."""
        if parent_path is None:
            return f"/{node_id}/"
        return f"{parent_path}{node_id}/"

    def is_descendant_of(self, ancestor_path: str) -> bool:
        """Return True if this node is a strict descendant of ancestor_path."""
        return self.path.startswith(ancestor_path) and self.path != ancestor_path

    def update_details(
        self,
        *,
        code: str | None = None,
        name: str | None = None,
        is_active: bool | None = None,
    ) -> None:
        """Update cost center code, name, or active status."""
        if code is not None:
            normalized_code = code.strip().upper()
            if not normalized_code:
                raise DomainValidationError("CostCenter code must not be empty.")
            self.code = normalized_code
        if name is not None:
            normalized_name = name.strip()
            if not normalized_name:
                raise DomainValidationError("CostCenter name must not be empty.")
            self.name = normalized_name
        if is_active is not None:
            self.is_active = is_active

    def rebase_path(self, old_prefix: str, new_prefix: str) -> None:
        """Update Materialized Path when this node or an ancestor is reparented."""
        if not self.path.startswith(old_prefix):
            raise DomainValidationError(
                f"Path '{self.path}' does not start with '{old_prefix}'."
            )
        self.path = f"{new_prefix}{self.path[len(old_prefix) :]}"


class CostCenterRepository(Protocol):
    """Persistence contract for hierarchical CostCenter nodes."""

    async def get_by_id(self, cost_center_id: UUID) -> CostCenter | None:
        """Retrieve a cost center by ID."""
        ...

    async def get_by_id_for_update(self, cost_center_id: UUID) -> CostCenter | None:
        """Retrieve and lock a cost center row for update."""
        ...

    async def get_by_code(self, code: str) -> CostCenter | None:
        """Retrieve a cost center by normalized code."""
        ...

    async def list_all(self, *, active_only: bool = False) -> list[CostCenter]:
        """List all cost centers."""
        ...

    async def list_descendants_for_update(self, path_prefix: str) -> list[CostCenter]:
        """Lock and return all strict descendants matching path_prefix."""
        ...

    async def has_children(self, cost_center_id: UUID) -> bool:
        """Return True if any cost center references this node as parent."""
        ...

    async def is_referenced(self, cost_center_id: UUID) -> bool:
        """Return True if referenced by any bulletin allocation or snapshot."""
        ...

    async def add(self, cost_center: CostCenter) -> None:
        """Persist a new cost center."""
        ...

    async def save(self, cost_center: CostCenter) -> None:
        """Persist updates to an existing cost center."""
        ...

    async def delete(self, cost_center_id: UUID) -> None:
        """Hard-delete an unreferenced cost center."""
        ...
