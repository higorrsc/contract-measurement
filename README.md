# Contract Measurement & Hierarchical Cost Allocation

Fullstack platform focused on contract measurement management and exact financial cost allocation across hierarchical organizational structures, built with **DDD**, **Clean Architecture**, and **SOLID** principles.

## Core Capabilities

- **Exact Monetary Ledger:** All financial calculations use `decimal.Decimal` (`NUMERIC(19, 2)` in PostgreSQL) with zero floating-point drift, serialized as strings across JSON contracts.
- **Balance Reservation & Commitment:** Submitting a measurement bulletin reserves `reserved_balance` on the contract under row-level `SELECT ... FOR UPDATE` locks; approval converts it atomically into `consumed_balance`; rejection or pre-approval cancellation releases the reservation.
- **Hierarchical Cost Centers:** `/` Materialized Path hierarchy with `text_pattern_ops` indexing, cycle-safe reparenting, equal-split expansion over active descendant leaves, and Largest-Remainder (Hamilton) cent distribution.
- **Strict Post-Approval Immutability & SoD:** Edits allowed only in `DRAFT`; `SUBMITTED` freezes resolved leaf splits; `APPROVED` emits immutable `AllocationSnapshot` records and an internal `Invoice` (`PENDING_RECEIPT` -> `RECEIVED` on `COMPLETED`); `approved_by != submitted_by` enforced at domain level.
- **Fixed-Role RBAC & BFF Security:** `OPERATOR`, `APPROVER`, `ADMIN` enforced in FastAPI; Next.js App Router BFF stores short-lived access/refresh JWTs in `HttpOnly`, `SameSite=Lax` cookies with `Origin`/`Host` verification.

## Architecture

```text
frontend/  (Next.js App Router + BFF + OpenAPI TypeScript client)
   ↓  HttpOnly session cookies / Bearer JWT
backend/   (FastAPI + Async SQLAlchemy 2.x + PostgreSQL 17 + Alembic)
   ├── src/_shared/         (Money, Percentage, UnitOfWork, AuditLogPort, Settings)
   ├── src/access/          (RBAC roles, JWT auth, refresh rotation)
   ├── src/vendor/          (Supplier master data)
   ├── src/cost_center/     (Hierarchical CostCenter & Materialized Path)
   ├── src/contract/        (Contract aggregate & balance ledger)
   ├── src/allocation/      (AllocationDomainService & Hamilton distribution)
   ├── src/measurement/     (MeasurementBulletin lifecycle & Invoice)
   ├── src/analytics/       (Read-only PostgreSQL views for contract health & rollups)
   └── src/infrastructure/  (Async session, ORM models, Alembic migrations)
```

## Getting Started

### Prerequisites

- `asdf` (managing `python 3.15.3`, `uv 0.13.15`, `nodejs 26.15.0` via `.tool-versions`)
- Docker & Docker Compose (for PostgreSQL 17 and full-stack containers)

### Run with Docker Compose

```bash
cp .env.example .env
docker compose up -d --build
docker compose exec backend alembic upgrade head
```

- **Frontend:** `http://localhost:3000`
- **Backend Swagger UI:** `http://localhost:8000/docs`
- **Health Readiness:** `http://localhost:8000/health/ready`

### Local Development & Verification

**Backend:**

```bash
uv sync --directory backend
uv run --directory backend ruff format --check .
uv run --directory backend ruff check .
uv run --directory backend pyrefly check
uv run --directory backend pytest -m "not integration"
uv run --directory backend pytest -m integration   # requires Docker for testcontainers
```

**Frontend:**

```bash
npm --prefix frontend install
npm --prefix frontend run typecheck
npm --prefix frontend run build
```

## Documentation

- [Design Specification (`contract_measurement_platform.md`)](./docs/designs/contract_measurement_platform.md)
- [Concepts Brief (`concepts_brief.md`)](./docs/designs/concepts_brief.md)
- [EGM Architecture Blueprint](./docs/architecture/EGM_BLUEPRINT.md)
- [EGM Drift Report (2026-12-18)](./docs/reports/2026-12-18_DRIFT_REPORT.md)
