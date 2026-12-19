"""ORM model for contracts and balance ledger constraints."""

from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import CheckConstraint, Date, ForeignKey, Numeric, String
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from src.infrastructure.database.base import Base


class ContractModel(Base):
    """SQLAlchemy ORM model for contracts with database-level ledger checks."""

    __tablename__ = "contracts"
    __table_args__ = (
        CheckConstraint(
            "reserved_balance >= 0 AND consumed_balance >= 0 "
            "AND reserved_balance + consumed_balance <= total_value",
            name="ck_contracts_balance_ledger",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    supplier_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("suppliers.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    contract_number: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False
    )
    total_value: Mapped[Decimal] = mapped_column(Numeric(19, 2), nullable=False)
    reserved_balance: Mapped[Decimal] = mapped_column(
        Numeric(19, 2), nullable=False, default=Decimal("0.00")
    )
    consumed_balance: Mapped[Decimal] = mapped_column(
        Numeric(19, 2), nullable=False, default=Decimal("0.00")
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
