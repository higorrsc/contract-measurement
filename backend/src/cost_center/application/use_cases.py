"""Use cases for hierarchical CostCenter management."""

from typing import Protocol
from uuid import UUID, uuid4

from src._shared.application.audit import AuditAction, AuditEntry, AuditLogPort
from src._shared.application.uow import UnitOfWork
from src._shared.domain.exceptions import (
    ConflictError,
    DomainValidationError,
    NotFoundError,
)
from src.cost_center.domain.entities import CostCenter, CostCenterRepository


class CostCenterUnitOfWork(UnitOfWork, Protocol):
    """Unit of Work exposing cost center repository and audit log."""

    @property
    def cost_centers(self) -> CostCenterRepository:
        """Return CostCenterRepository bound to this unit of work."""
        ...

    @property
    def audit_log(self) -> AuditLogPort:
        """Return AuditLogPort bound to this unit of work."""
        ...


class CreateCostCenterUseCase:
    """Create a new cost center node under an optional active parent."""

    def __init__(self, uow: CostCenterUnitOfWork) -> None:
        """Initialize with a CostCenterUnitOfWork."""
        self._uow = uow

    async def execute(
        self,
        *,
        actor_id: UUID,
        code: str,
        name: str,
        parent_id: UUID | None = None,
    ) -> CostCenter:
        """Create and persist a hierarchical cost center."""
        node_id = uuid4()
        normalized_code = code.strip().upper()
        async with self._uow as uow:
            existing = await uow.cost_centers.get_by_code(normalized_code)
            if existing is not None:
                raise ConflictError(
                    f"CostCenter with code '{normalized_code}' already exists."
                )

            parent_path: str | None = None
            if parent_id is not None:
                parent = await uow.cost_centers.get_by_id(parent_id)
                if parent is None:
                    raise NotFoundError(f"Parent CostCenter {parent_id} not found.")
                if not parent.is_active:
                    raise DomainValidationError(
                        "Cannot create a child under an inactive parent CostCenter."
                    )
                parent_path = parent.path

            cost_center = CostCenter(
                id=node_id,
                code=normalized_code,
                name=name,
                parent_id=parent_id,
                path=CostCenter.build_path(parent_path, node_id),
            )
            await uow.cost_centers.add(cost_center)
            await uow.audit_log.record(
                AuditEntry(
                    actor_id=actor_id,
                    action=AuditAction.CREATE,
                    entity_type="cost_center",
                    entity_id=cost_center.id,
                    details={"code": cost_center.code, "path": cost_center.path},
                )
            )
            await uow.commit()
        return cost_center


class UpdateCostCenterUseCase:
    """Update cost center metadata or soft-deactivate/reactivate it."""

    def __init__(self, uow: CostCenterUnitOfWork) -> None:
        """Initialize with a CostCenterUnitOfWork."""
        self._uow = uow

    async def execute(
        self,
        *,
        actor_id: UUID,
        cost_center_id: UUID,
        code: str | None = None,
        name: str | None = None,
        is_active: bool | None = None,
    ) -> CostCenter:
        """Update cost center attributes and emit an audit log entry."""
        async with self._uow as uow:
            cost_center = await uow.cost_centers.get_by_id_for_update(cost_center_id)
            if cost_center is None:
                raise NotFoundError(f"CostCenter {cost_center_id} not found.")

            if code is not None:
                normalized_code = code.strip().upper()
                if normalized_code != cost_center.code:
                    existing = await uow.cost_centers.get_by_code(normalized_code)
                    if existing is not None:
                        raise ConflictError(
                            f"CostCenter with code '{normalized_code}' already exists."
                        )

            was_active = cost_center.is_active
            cost_center.update_details(code=code, name=name, is_active=is_active)
            await uow.cost_centers.save(cost_center)

            action = (
                AuditAction.DEACTIVATE
                if was_active and not cost_center.is_active
                else AuditAction.UPDATE
            )
            await uow.audit_log.record(
                AuditEntry(
                    actor_id=actor_id,
                    action=action,
                    entity_type="cost_center",
                    entity_id=cost_center.id,
                )
            )
            await uow.commit()
        return cost_center


class ReparentCostCenterUseCase:
    """Move a cost center subtree under a new parent with deterministic locking."""

    def __init__(self, uow: CostCenterUnitOfWork) -> None:
        """Initialize with a CostCenterUnitOfWork."""
        self._uow = uow

    async def execute(
        self,
        *,
        actor_id: UUID,
        cost_center_id: UUID,
        new_parent_id: UUID | None,
    ) -> CostCenter:
        """Reparent a cost center and update all descendant Materialized Paths."""
        if new_parent_id == cost_center_id:
            raise ConflictError("A CostCenter cannot be its own parent.")

        async with self._uow as uow:
            # Lock target and new_parent in UUID order to prevent deadlocks.
            lock_ids = (
                sorted([cost_center_id, new_parent_id])
                if new_parent_id is not None
                else [cost_center_id]
            )
            locked: dict[UUID, CostCenter] = {}
            for uid in lock_ids:
                loaded = await uow.cost_centers.get_by_id_for_update(uid)
                if loaded is not None:
                    locked[uid] = loaded

            node = locked.get(cost_center_id)
            if node is None:
                raise NotFoundError(f"CostCenter {cost_center_id} not found.")

            new_parent: CostCenter | None = None
            if new_parent_id is not None:
                new_parent = locked.get(new_parent_id)
                if new_parent is None:
                    raise NotFoundError(
                        f"Target parent CostCenter {new_parent_id} not found."
                    )
                if not new_parent.is_active:
                    raise DomainValidationError(
                        "Cannot reparent under an inactive parent CostCenter."
                    )
                if new_parent.is_descendant_of(node.path):
                    raise ConflictError(
                        "Cannot reparent a CostCenter under one of its descendants."
                    )

            old_path = node.path
            new_path = CostCenter.build_path(
                new_parent.path if new_parent is not None else None,
                node.id,
            )
            if new_path == old_path and node.parent_id == new_parent_id:
                return node

            descendants = await uow.cost_centers.list_descendants_for_update(old_path)
            node.parent_id = new_parent_id
            node.path = new_path
            await uow.cost_centers.save(node)

            for descendant in descendants:
                descendant.rebase_path(old_path, new_path)
                await uow.cost_centers.save(descendant)

            await uow.audit_log.record(
                AuditEntry(
                    actor_id=actor_id,
                    action=AuditAction.REPARENT,
                    entity_type="cost_center",
                    entity_id=node.id,
                    details={"old_path": old_path, "new_path": new_path},
                )
            )
            await uow.commit()
        return node


class DeleteCostCenterUseCase:
    """Hard-delete a cost center only if it has no children and no references."""

    def __init__(self, uow: CostCenterUnitOfWork) -> None:
        """Initialize with a CostCenterUnitOfWork."""
        self._uow = uow

    async def execute(self, *, actor_id: UUID, cost_center_id: UUID) -> None:
        """Delete an unreferenced leaf cost center or raise 409 Conflict."""
        async with self._uow as uow:
            node = await uow.cost_centers.get_by_id_for_update(cost_center_id)
            if node is None:
                raise NotFoundError(f"CostCenter {cost_center_id} not found.")

            if await uow.cost_centers.has_children(cost_center_id):
                raise ConflictError(
                    "Cannot delete CostCenter that still has child cost centers."
                )
            if await uow.cost_centers.is_referenced(cost_center_id):
                raise ConflictError(
                    "Cannot delete CostCenter referenced by bulletins or snapshots."
                )

            await uow.cost_centers.delete(cost_center_id)
            await uow.audit_log.record(
                AuditEntry(
                    actor_id=actor_id,
                    action=AuditAction.DEACTIVATE,
                    entity_type="cost_center",
                    entity_id=cost_center_id,
                    details={"deleted": "true"},
                )
            )
            await uow.commit()


class ListCostCentersUseCase:
    """List cost centers ordered by Materialized Path."""

    def __init__(self, uow: CostCenterUnitOfWork) -> None:
        """Initialize with a CostCenterUnitOfWork."""
        self._uow = uow

    async def execute(self, *, active_only: bool = False) -> list[CostCenter]:
        """Return cost centers."""
        async with self._uow as uow:
            return await uow.cost_centers.list_all(active_only=active_only)


class GetCostCenterUseCase:
    """Retrieve a single cost center by ID."""

    def __init__(self, uow: CostCenterUnitOfWork) -> None:
        """Initialize with a CostCenterUnitOfWork."""
        self._uow = uow

    async def execute(self, cost_center_id: UUID) -> CostCenter:
        """Return cost center or raise NotFoundError."""
        async with self._uow as uow:
            node = await uow.cost_centers.get_by_id(cost_center_id)
            if node is None:
                raise NotFoundError(f"CostCenter {cost_center_id} not found.")
            return node
