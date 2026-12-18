"""PostgreSQL read-only views and SQLAlchemy query adapter for analytics."""

from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.analytics.application.queries import (
    ContractHealthSummary,
    CostCenterRollupSummary,
)

CONTRACT_HEALTH_VIEW_SQL = """
CREATE OR REPLACE VIEW v_contract_health AS
SELECT
    c.id AS contract_id,
    c.contract_number,
    s.legal_name AS supplier_name,
    c.status,
    c.total_value,
    c.consumed_balance,
    c.reserved_balance,
    (c.total_value - c.reserved_balance - c.consumed_balance) AS available_balance,
    COALESCE(
        ROUND((c.consumed_balance / NULLIF(c.total_value, 0)) * 100, 2),
        0.00
    ) AS consumed_percentage
FROM contracts c
JOIN suppliers s ON s.id = c.supplier_id
ORDER BY c.contract_number;
"""

COST_CENTER_ROLLUP_VIEW_SQL = """
CREATE OR REPLACE VIEW v_cost_center_rollups AS
SELECT
    cc.id AS cost_center_id,
    cc.code,
    cc.name,
    cc.parent_id,
    cc.path,
    cc.is_active,
    COALESCE(
        SUM(
            CASE
                WHEN snap.cost_center_id = cc.id THEN snap.amount
                ELSE 0.00
            END
        ),
        0.00
    ) AS direct_allocated_amount,
    COALESCE(SUM(snap.amount), 0.00) AS subtree_allocated_amount
FROM cost_centers cc
LEFT JOIN allocation_snapshots snap
    ON snap.cost_center_path LIKE cc.path || '%'
GROUP BY cc.id, cc.code, cc.name, cc.parent_id, cc.path, cc.is_active
ORDER BY cc.code;
"""


def _fmt_decimal(value: object) -> str:
    return (
        f"{Decimal(str(value)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):.2f}"
    )


class SqlAlchemyAnalyticsQueryAdapter:
    """Read-only PostgreSQL query adapter backed by analytics views."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        """Initialize with an async session factory."""
        self._session_factory = session_factory

    async def list_contract_health(self) -> list[ContractHealthSummary]:
        """Query v_contract_health and serialize numeric columns as exact strings."""
        async with self._session_factory() as session:
            result = await session.execute(
                text(
                    """
                    SELECT
                        contract_id,
                        contract_number,
                        supplier_name,
                        status,
                        total_value,
                        consumed_balance,
                        reserved_balance,
                        available_balance,
                        consumed_percentage
                    FROM v_contract_health
                    """
                )
            )
            rows = result.mappings().all()
            return [
                ContractHealthSummary(
                    contract_id=UUID(str(row["contract_id"])),
                    contract_number=str(row["contract_number"]),
                    supplier_name=str(row["supplier_name"]),
                    status=str(row["status"]),
                    total_value=_fmt_decimal(row["total_value"]),
                    consumed_balance=_fmt_decimal(row["consumed_balance"]),
                    reserved_balance=_fmt_decimal(row["reserved_balance"]),
                    available_balance=_fmt_decimal(row["available_balance"]),
                    consumed_percentage=_fmt_decimal(row["consumed_percentage"]),
                )
                for row in rows
            ]

    async def list_cost_center_rollups(self) -> list[CostCenterRollupSummary]:
        """Query v_cost_center_rollups using Materialized Path subtree sums."""
        async with self._session_factory() as session:
            result = await session.execute(
                text(
                    """
                    SELECT
                        cost_center_id,
                        code,
                        name,
                        parent_id,
                        path,
                        is_active,
                        direct_allocated_amount,
                        subtree_allocated_amount
                    FROM v_cost_center_rollups
                    """
                )
            )
            rows = result.mappings().all()
            return [
                CostCenterRollupSummary(
                    cost_center_id=UUID(str(row["cost_center_id"])),
                    code=str(row["code"]),
                    name=str(row["name"]),
                    parent_id=(
                        UUID(str(row["parent_id"]))
                        if row["parent_id"] is not None
                        else None
                    ),
                    path=str(row["path"]),
                    is_active=bool(row["is_active"]),
                    direct_allocated_amount=_fmt_decimal(
                        row["direct_allocated_amount"]
                    ),
                    subtree_allocated_amount=_fmt_decimal(
                        row["subtree_allocated_amount"]
                    ),
                )
                for row in rows
            ]
