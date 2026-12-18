"""Import all ORM models so Base.metadata registers every table."""

from src.infrastructure.database.models.access import RefreshTokenModel, UserModel
from src.infrastructure.database.models.allocation import AllocationSnapshotModel
from src.infrastructure.database.models.contract import ContractModel
from src.infrastructure.database.models.master_data import (
    AuditLogModel,
    CostCenterModel,
    SupplierModel,
)
from src.infrastructure.database.models.measurement import (
    BulletinAllocationModel,
    InvoiceModel,
    MeasurementBulletinModel,
)

__all__ = [
    "AllocationSnapshotModel",
    "AuditLogModel",
    "BulletinAllocationModel",
    "ContractModel",
    "CostCenterModel",
    "InvoiceModel",
    "MeasurementBulletinModel",
    "RefreshTokenModel",
    "SupplierModel",
    "UserModel",
]
