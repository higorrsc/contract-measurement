"""End-to-end API boundary tests through FastAPI TestClient."""

from dataclasses import dataclass, field
from types import TracebackType
from typing import Self
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from src._shared.application.audit import AuditEntry
from src._shared.infrastructure.config import Settings
from src.access.application.ports import RefreshTokenRecord
from src.access.domain.entities import User
from src.access.domain.roles import Role
from src.access.infrastructure.security import Argon2PasswordHasher
from src.allocation.domain.entities import AllocationSnapshot
from src.analytics.application.queries import (
    ContractHealthSummary,
    CostCenterRollupSummary,
)
from src.contract.domain.entities import Contract
from src.cost_center.domain.entities import CostCenter
from src.main import create_app
from src.measurement.domain.entities import MeasurementBulletin
from src.measurement.domain.invoice import Invoice
from src.vendor.domain.entities import Supplier


@dataclass
class InMemoryStore:
    users: dict[UUID, User] = field(default_factory=dict)
    refresh_tokens: dict[UUID, RefreshTokenRecord] = field(default_factory=dict)
    suppliers: dict[UUID, Supplier] = field(default_factory=dict)
    cost_centers: dict[UUID, CostCenter] = field(default_factory=dict)
    contracts: dict[UUID, Contract] = field(default_factory=dict)
    bulletins: dict[UUID, MeasurementBulletin] = field(default_factory=dict)
    snapshots: list[AllocationSnapshot] = field(default_factory=list)
    invoices: dict[UUID, Invoice] = field(default_factory=dict)
    audit_logs: list[AuditEntry] = field(default_factory=list)


class MemUserRepo:
    def __init__(self, store: InMemoryStore) -> None:
        self._s = store

    async def get_by_id(self, user_id: UUID) -> User | None:
        return self._s.users.get(user_id)

    async def get_by_id_for_update(self, user_id: UUID) -> User | None:
        return self._s.users.get(user_id)

    async def get_by_email(self, email: str) -> User | None:
        norm = email.strip().lower()
        return next((u for u in self._s.users.values() if u.email == norm), None)

    async def add(self, user: User) -> None:
        self._s.users[user.id] = user

    async def save(self, user: User) -> None:
        self._s.users[user.id] = user


class MemRefreshRepo:
    def __init__(self, store: InMemoryStore) -> None:
        self._s = store

    async def add(self, record: RefreshTokenRecord) -> None:
        self._s.refresh_tokens[record.jti] = record

    async def get_by_jti_for_update(self, jti: UUID) -> RefreshTokenRecord | None:
        return self._s.refresh_tokens.get(jti)

    async def revoke(self, jti: UUID) -> None:
        if jti in self._s.refresh_tokens:
            self._s.refresh_tokens[jti].revoked = True

    async def revoke_all_for_user(self, user_id: UUID) -> None:
        for r in self._s.refresh_tokens.values():
            if r.user_id == user_id:
                r.revoked = True


class MemSupplierRepo:
    def __init__(self, store: InMemoryStore) -> None:
        self._s = store

    async def get_by_id(self, supplier_id: UUID) -> Supplier | None:
        return self._s.suppliers.get(supplier_id)

    async def get_by_id_for_update(self, supplier_id: UUID) -> Supplier | None:
        return self._s.suppliers.get(supplier_id)

    async def get_by_tax_id(self, tax_id: str) -> Supplier | None:
        return next((s for s in self._s.suppliers.values() if s.tax_id == tax_id), None)

    async def list_all(self, *, active_only: bool = False) -> list[Supplier]:
        vals = list(self._s.suppliers.values())
        return [s for s in vals if s.is_active] if active_only else vals

    async def add(self, supplier: Supplier) -> None:
        self._s.suppliers[supplier.id] = supplier

    async def save(self, supplier: Supplier) -> None:
        self._s.suppliers[supplier.id] = supplier


class MemCostCenterRepo:
    def __init__(self, store: InMemoryStore) -> None:
        self._s = store

    async def get_by_id(self, cost_center_id: UUID) -> CostCenter | None:
        return self._s.cost_centers.get(cost_center_id)

    async def get_by_id_for_update(self, cost_center_id: UUID) -> CostCenter | None:
        return self._s.cost_centers.get(cost_center_id)

    async def get_by_code(self, code: str) -> CostCenter | None:
        return next((c for c in self._s.cost_centers.values() if c.code == code), None)

    async def list_all(self, *, active_only: bool = False) -> list[CostCenter]:
        vals = list(self._s.cost_centers.values())
        return [c for c in vals if c.is_active] if active_only else vals

    async def list_descendants_for_update(self, path_prefix: str) -> list[CostCenter]:
        return [
            c
            for c in self._s.cost_centers.values()
            if c.path.startswith(path_prefix) and c.path != path_prefix
        ]

    async def has_children(self, cost_center_id: UUID) -> bool:
        return any(c.parent_id == cost_center_id for c in self._s.cost_centers.values())

    async def is_referenced(self, cost_center_id: UUID) -> bool:
        return False

    async def add(self, cost_center: CostCenter) -> None:
        self._s.cost_centers[cost_center.id] = cost_center

    async def save(self, cost_center: CostCenter) -> None:
        self._s.cost_centers[cost_center.id] = cost_center

    async def delete(self, cost_center_id: UUID) -> None:
        self._s.cost_centers.pop(cost_center_id, None)


class MemContractRepo:
    def __init__(self, store: InMemoryStore) -> None:
        self._s = store

    async def get_by_id(self, contract_id: UUID) -> Contract | None:
        return self._s.contracts.get(contract_id)

    async def get_by_id_for_update(self, contract_id: UUID) -> Contract | None:
        return self._s.contracts.get(contract_id)

    async def get_by_number(self, contract_number: str) -> Contract | None:
        return next(
            (
                c
                for c in self._s.contracts.values()
                if c.contract_number == contract_number
            ),
            None,
        )

    async def list_all(self) -> list[Contract]:
        return list(self._s.contracts.values())

    async def add(self, contract: Contract) -> None:
        self._s.contracts[contract.id] = contract

    async def save(self, contract: Contract) -> None:
        self._s.contracts[contract.id] = contract


class MemBulletinRepo:
    def __init__(self, store: InMemoryStore) -> None:
        self._s = store

    async def get_by_id(self, bulletin_id: UUID) -> MeasurementBulletin | None:
        return self._s.bulletins.get(bulletin_id)

    async def get_by_id_for_update(
        self, bulletin_id: UUID
    ) -> MeasurementBulletin | None:
        return self._s.bulletins.get(bulletin_id)

    async def get_by_number(self, bulletin_number: str) -> MeasurementBulletin | None:
        return next(
            (
                b
                for b in self._s.bulletins.values()
                if b.bulletin_number == bulletin_number
            ),
            None,
        )

    async def list_all(self) -> list[MeasurementBulletin]:
        return list(self._s.bulletins.values())

    async def add(self, bulletin: MeasurementBulletin) -> None:
        self._s.bulletins[bulletin.id] = bulletin

    async def save(self, bulletin: MeasurementBulletin) -> None:
        self._s.bulletins[bulletin.id] = bulletin


class MemSnapshotRepo:
    def __init__(self, store: InMemoryStore) -> None:
        self._s = store

    async def add_many(self, snapshots: list[AllocationSnapshot]) -> None:
        self._s.snapshots.extend(snapshots)

    async def list_by_bulletin(self, bulletin_id: UUID) -> list[AllocationSnapshot]:
        return [s for s in self._s.snapshots if s.bulletin_id == bulletin_id]


class MemInvoiceRepo:
    def __init__(self, store: InMemoryStore) -> None:
        self._s = store

    async def get_by_bulletin_id(self, bulletin_id: UUID) -> Invoice | None:
        return self._s.invoices.get(bulletin_id)

    async def get_by_bulletin_id_for_update(self, bulletin_id: UUID) -> Invoice | None:
        return self._s.invoices.get(bulletin_id)

    async def add(self, invoice: Invoice) -> None:
        self._s.invoices[invoice.bulletin_id] = invoice

    async def save(self, invoice: Invoice) -> None:
        self._s.invoices[invoice.bulletin_id] = invoice


class MemAuditLog:
    def __init__(self, store: InMemoryStore) -> None:
        self._s = store

    async def record(self, entry: AuditEntry) -> None:
        self._s.audit_logs.append(entry)


class MemAnalyticsQueries:
    def __init__(self, store: InMemoryStore) -> None:
        self._s = store

    async def list_contract_health(self) -> list[ContractHealthSummary]:
        return []

    async def list_cost_center_rollups(self) -> list[CostCenterRollupSummary]:
        return []


class MemUoW:
    def __init__(self, store: InMemoryStore) -> None:
        self.users = MemUserRepo(store)
        self.refresh_tokens = MemRefreshRepo(store)
        self.suppliers = MemSupplierRepo(store)
        self.cost_centers = MemCostCenterRepo(store)
        self.contracts = MemContractRepo(store)
        self.bulletins = MemBulletinRepo(store)
        self.allocation_snapshots = MemSnapshotRepo(store)
        self.invoices = MemInvoiceRepo(store)
        self.audit_log = MemAuditLog(store)

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        return None

    async def commit(self) -> None:
        return None

    async def rollback(self) -> None:
        return None


def _build_client() -> tuple[TestClient, InMemoryStore]:
    store = InMemoryStore()
    hasher = Argon2PasswordHasher()
    for email, role in (
        ("admin@test.com", Role.ADMIN),
        ("operator@test.com", Role.OPERATOR),
        ("approver@test.com", Role.APPROVER),
    ):
        user = User(
            id=uuid4(),
            email=email,
            hashed_password=hasher.hash("Pass1234!"),
            role=role,
        )
        store.users[user.id] = user

    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        jwt_secret_key="api-test-secret-key-at-least-32-bytes",
    )
    app = create_app(settings)
    app.state.access_uow_factory = lambda: MemUoW(store)
    app.state.vendor_uow_factory = lambda: MemUoW(store)
    app.state.cost_center_uow_factory = lambda: MemUoW(store)
    app.state.contract_uow_factory = lambda: MemUoW(store)
    app.state.allocation_uow_factory = lambda: MemUoW(store)
    app.state.measurement_uow_factory = lambda: MemUoW(store)
    app.state.analytics_queries = MemAnalyticsQueries(store)

    from src.access.infrastructure.security import JwtTokenService
    from src.access.presentation.dependencies import get_token_service

    app.dependency_overrides[get_token_service] = lambda: JwtTokenService(settings)
    return TestClient(app), store


def _auth_header(client: TestClient, email: str) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/token",
        json={"email": email, "password": "Pass1234!"},
    )
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_should_enforce_rbac_and_execute_full_measurement_api_flow() -> None:
    client, _ = _build_client()

    admin_hdr = _auth_header(client, "admin@test.com")
    op_hdr = _auth_header(client, "operator@test.com")
    app_hdr = _auth_header(client, "approver@test.com")

    # OPERATOR cannot create suppliers (403)
    forbidden = client.post(
        "/api/v1/suppliers",
        json={"tax_id": "12345678000190", "legal_name": "Acme"},
        headers=op_hdr,
    )
    assert forbidden.status_code == 403

    # ADMIN creates supplier, hierarchical cost centers, and contract
    sup_resp = client.post(
        "/api/v1/suppliers",
        json={"tax_id": "12345678000190", "legal_name": "Acme"},
        headers=admin_hdr,
    )
    assert sup_resp.status_code == 201
    supplier_id = sup_resp.json()["id"]

    root_cc = client.post(
        "/api/v1/cost-centers",
        json={"code": "ENG", "name": "Engineering"},
        headers=admin_hdr,
    ).json()
    leaf_1 = client.post(
        "/api/v1/cost-centers",
        json={"code": "ENG-1", "name": "Team 1", "parent_id": root_cc["id"]},
        headers=admin_hdr,
    ).json()
    leaf_2 = client.post(
        "/api/v1/cost-centers",
        json={"code": "ENG-2", "name": "Team 2", "parent_id": root_cc["id"]},
        headers=admin_hdr,
    ).json()
    assert leaf_1["parent_id"] == root_cc["id"]
    assert leaf_2["parent_id"] == root_cc["id"]

    ct_resp = client.post(
        "/api/v1/contracts",
        json={
            "supplier_id": supplier_id,
            "contract_number": "CT-2026-01",
            "total_value": "1000.00",
            "start_date": "2026-01-01",
            "end_date": "2026-12-31",
        },
        headers=admin_hdr,
    )
    assert ct_resp.status_code == 201
    contract_id = ct_resp.json()["id"]

    # Preview hierarchical allocation
    preview_resp = client.post(
        "/api/v1/allocations/preview",
        json={
            "total_amount": "100.00",
            "allocations": [{"cost_center_id": root_cc["id"], "percentage": "100.00"}],
        },
        headers=op_hdr,
    )
    assert preview_resp.status_code == 200
    assert len(preview_resp.json()["items"]) == 2

    # OPERATOR creates and submits bulletin
    bm_resp = client.post(
        "/api/v1/bulletins",
        json={
            "contract_id": contract_id,
            "bulletin_number": "BM-01",
            "period_start": "2026-01-01",
            "period_end": "2026-01-31",
            "total_amount": "400.00",
            "allocations": [{"cost_center_id": root_cc["id"], "percentage": "100.00"}],
        },
        headers=op_hdr,
    )
    assert bm_resp.status_code == 201
    bulletin_id = bm_resp.json()["id"]

    sub_resp = client.post(f"/api/v1/bulletins/{bulletin_id}/submit", headers=op_hdr)
    assert sub_resp.status_code == 200
    assert sub_resp.json()["status"] == "SUBMITTED"

    # Contract reflects reserved balance
    ct_after_sub = client.get(f"/api/v1/contracts/{contract_id}", headers=op_hdr).json()
    assert ct_after_sub["reserved_balance"] == "400.00"
    assert ct_after_sub["available_balance"] == "600.00"

    # APPROVER approves bulletin -> creates PENDING_RECEIPT invoice
    app_resp = client.post(f"/api/v1/bulletins/{bulletin_id}/approve", headers=app_hdr)
    assert app_resp.status_code == 200
    assert app_resp.json()["status"] == "APPROVED"
    assert app_resp.json()["invoice"]["status"] == "PENDING_RECEIPT"

    # Post-approval cancellation returns 409 Conflict
    cancel_resp = client.post(f"/api/v1/bulletins/{bulletin_id}/cancel", headers=op_hdr)
    assert cancel_resp.status_code == 409

    # APPROVER completes bulletin with fiscal invoice number
    comp_resp = client.post(
        f"/api/v1/bulletins/{bulletin_id}/complete",
        json={"invoice_number": "NF-2026-999"},
        headers=app_hdr,
    )
    assert comp_resp.status_code == 200
    assert comp_resp.json()["status"] == "COMPLETED"
    assert comp_resp.json()["invoice"]["status"] == "RECEIVED"
    assert comp_resp.json()["invoice"]["invoice_number"] == "NF-2026-999"
