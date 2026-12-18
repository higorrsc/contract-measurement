"""Stateless AllocationDomainService implementing hierarchical Hamilton splitting."""

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from uuid import UUID

from src._shared.domain.exceptions import DomainValidationError, NotFoundError
from src._shared.domain.money import Money
from src._shared.domain.percentage import Percentage
from src.cost_center.domain.entities import CostCenter


@dataclass(frozen=True, slots=True)
class AllocationTargetInput:
    """Requested allocation target (root, branch, or leaf) with percentage."""

    cost_center_id: UUID
    percentage: Percentage


@dataclass(frozen=True, slots=True)
class ResolvedLeafAllocation:
    """Resolved leaf-level monetary allocation after hierarchical split."""

    cost_center_id: UUID
    cost_center_code: str
    cost_center_name: str
    cost_center_path: str
    percentage: Percentage
    amount: Money


class AllocationDomainService:
    """Resolve hierarchical cost-center allocations into exact leaf splits."""

    @staticmethod
    def resolve_leaf_allocations(
        *,
        total_amount: Money,
        targets: Sequence[AllocationTargetInput],
        cost_centers: Sequence[CostCenter],
    ) -> list[ResolvedLeafAllocation]:
        """Distribute total_amount across active descendant leaves via Hamilton method.

        1. Validates total_amount > 0, non-empty targets, and percentages summing to
           exactly 100.00%.
        2. Expands each target node equally across its active descendant leaves,
           rejecting targets with zero active leaf descendants.
        3. Sums duplicate leaf weights when overlapping parent and descendant targets
           are both specified.
        4. Distributes integer cents via Largest-Remainder (Hamilton) with canonical
           string ``cost_center_id`` tie-breaking.
        """
        if not total_amount.is_positive():
            raise DomainValidationError("Total allocation amount must be positive.")
        if not targets:
            raise DomainValidationError("At least one allocation target is required.")

        total_percentage = sum(
            (t.percentage.value for t in targets),
            start=Decimal("0.00"),
        )
        if total_percentage != Decimal("100.00"):
            raise DomainValidationError(
                f"Allocation percentages must sum to 100.00%, got {total_percentage}."
            )

        by_id: dict[UUID, CostCenter] = {cc.id: cc for cc in cost_centers}
        parent_ids: set[UUID] = {
            cc.parent_id for cc in cost_centers if cc.parent_id is not None
        }
        active_leaves: list[CostCenter] = [
            cc for cc in cost_centers if cc.is_active and cc.id not in parent_ids
        ]

        leaf_weights: dict[UUID, Fraction] = {}
        for target in targets:
            if target.percentage.value <= Decimal("0.00"):
                raise DomainValidationError(
                    "Each allocation percentage must be greater than 0.00."
                )
            node = by_id.get(target.cost_center_id)
            if node is None:
                raise NotFoundError(f"CostCenter {target.cost_center_id} not found.")
            if not node.is_active:
                raise DomainValidationError(
                    f"CostCenter '{node.code}' is inactive and cannot be allocated."
                )

            descendant_leaves = [
                leaf for leaf in active_leaves if leaf.path.startswith(node.path)
            ]
            if not descendant_leaves:
                raise DomainValidationError(
                    f"CostCenter '{node.code}' has zero active descendant leaves."
                )

            weight_per_leaf = Fraction(target.percentage.value) / len(descendant_leaves)
            for leaf in descendant_leaves:
                leaf_weights[leaf.id] = (
                    leaf_weights.get(leaf.id, Fraction(0)) + weight_per_leaf
                )

        return AllocationDomainService._hamilton_distribute(
            total_amount=total_amount,
            leaf_weights=leaf_weights,
            by_id=by_id,
        )

    @staticmethod
    def _allocate_integer_units(
        total_units: int,
        weights: dict[UUID, Fraction],
        total_weight: Fraction,
    ) -> dict[UUID, int]:
        floors: dict[UUID, int] = {}
        remainders: dict[UUID, Fraction] = {}
        for leaf_id, weight in weights.items():
            exact = Fraction(total_units) * weight / total_weight
            floor_val = exact.numerator // exact.denominator
            floors[leaf_id] = floor_val
            remainders[leaf_id] = exact - floor_val

        leftover = total_units - sum(floors.values())
        for lid in sorted(
            weights.keys(),
            key=lambda lid: (-remainders[lid], str(lid)),
        )[:leftover]:
            floors[lid] += 1
        return floors

    @staticmethod
    def _hamilton_distribute(
        *,
        total_amount: Money,
        leaf_weights: dict[UUID, Fraction],
        by_id: dict[UUID, CostCenter],
    ) -> list[ResolvedLeafAllocation]:
        total_weight = sum(leaf_weights.values(), start=Fraction(0))
        cents_by_leaf = AllocationDomainService._allocate_integer_units(
            total_amount.to_cents(), leaf_weights, total_weight
        )
        bp_by_leaf = AllocationDomainService._allocate_integer_units(
            10000, leaf_weights, total_weight
        )

        results: list[ResolvedLeafAllocation] = []
        for leaf_id in sorted(leaf_weights.keys(), key=lambda lid: str(lid)):
            leaf = by_id[leaf_id]
            pct_decimal = (Decimal(bp_by_leaf[leaf_id]) / Decimal(100)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            results.append(
                ResolvedLeafAllocation(
                    cost_center_id=leaf.id,
                    cost_center_code=leaf.code,
                    cost_center_name=leaf.name,
                    cost_center_path=leaf.path,
                    percentage=Percentage(pct_decimal),
                    amount=Money.from_cents(cents_by_leaf[leaf_id]),
                )
            )
        return results
