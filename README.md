# Contract Measurement & Hierarchical Cost Allocation

[![Python](https://img.shields.io/badge/python-3.15.3-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/fastapi-async-009688.svg)](https://fastapi.tiangolo.com/)
[![SQLAlchemy](https://img.shields.io/badge/sqlalchemy-2.0%20(async)-red.svg)](https://www.sqlalchemy.org/)
[![Alembic](https://img.shields.io/badge/alembic-migrations-orange.svg)](https://alembic.sqlalchemy.org/)
[![PostgreSQL](https://img.shields.io/badge/postgres-17-blue.svg)](https://www.postgresql.org/)
[![Next.js](https://img.shields.io/badge/next.js-16-black.svg)](https://nextjs.org/)
[![Docker](https://img.shields.io/badge/docker--compose-2496ED.svg)](https://www.docker.com/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![Architecture](https://img.shields.io/badge/architecture-Clean%20%2B%20DDD-orange.svg)]()

A fullstack corporate contract measurement and exact financial cost allocation platform engineered in Python (**FastAPI**) and TypeScript (**Next.js App Router**) following **SOLID**, **Domain-Driven Design (DDD)**, and **Clean Architecture** principles.

The platform enables organizations to register suppliers and contracts, structure hierarchical cost centers with cycle-safe reparenting, preview and execute exact-cent cost allocations (*rateios*) across active descendant leaves using the **Hamilton (Largest Remainder) Method**, enforce balance reservation and Segregation of Duties (SoD) across the measurement bulletin lifecycle, emit immutable post-approval snapshots and internal invoices, and monitor contract health through read-only PostgreSQL analytical views.

---

## Table of Contents

- [Architectural Overview](#architectural-overview)
- [Key Features](#key-features)
- [Domain Concepts](#domain-concepts)
- [Database Persistence & Migrations](#database-persistence--migrations)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
  - [Prerequisites](#prerequisites)
  - [Running with Docker Compose (Recommended)](#running-with-docker-compose-recommended)
  - [Local Installation](#local-installation)
  - [Environment Configuration](#environment-configuration)
  - [Database Migrations](#database-migrations)
  - [Running the Development Servers](#running-the-development-servers)
- [API Documentation](#api-documentation)
- [Dependency Injection & Composition Root](#dependency-injection--composition-root)
- [Design & Architecture Documentation](#design--architecture-documentation)
- [Development & Quality Assurance](#development--quality-assurance)

---

## Architectural Overview

The core domain logic is strictly decoupled from web frameworks, persistence drivers, and UI layers. FastAPI, SQLAlchemy, and Next.js operate exclusively as outer-layer delivery, BFF, and infrastructure adapters.

```mermaid
flowchart TD
    subgraph Frontend ["Presentation — Frontend (Next.js 16 App Router + BFF)"]
        UI["Pages (/contracts, /bulletins, /approvals, /admin, /login)"]
        BFF["BFF Routes (/api/auth/*, /api/proxy/*) + HttpOnly Cookies"]
        TypedClient["OpenAPI Generated TypeScript Client"]
    end

    subgraph Presentation ["Presentation — Backend (FastAPI /api/v1)"]
        API["Modular Routers (auth, suppliers, cost-centers, contracts, allocations, bulletins, analytics)"]
        OpenAPI["Swagger UI & ReDoc Schema"]
        Schemas["Pydantic v2 Request/Response Schemas"]
        Handlers["Domain Exception Handlers"]
    end

    subgraph Application ["Application Layer"]
        UC["Use Cases & Analytical Queries"]
        Ports["UnitOfWork, AuditLogPort & Repository Protocols"]
        DI["Composition Root (backend/src/main.py)"]
    end

    subgraph Domain ["Domain Layer (Framework-Independent)"]
        Entities["Aggregates & Entities (Contract, CostCenter, MeasurementBulletin, Invoice, Supplier, User)"]
        VO["Value Objects (Money, Percentage)"]
        Services["Domain Services (AllocationDomainService)"]
        DomainExceptions["Domain Business Invariants & Exceptions"]
    end

    subgraph Infrastructure ["Infrastructure Layer"]
        PG["PostgreSQL 17 (Production / Docker Compose / Testcontainers)"]
        SARepos["Async SQLAlchemy 2.x Repositories & Unit of Work"]
        Views["Read-Only SQL Views (v_contract_health, v_cost_center_rollups)"]
        Security["JWT (Access/Refresh Rotation) & Argon2 Password Hashing"]
    end

    UI --> BFF
    UI --> TypedClient
    BFF -->|Bearer JWT| API
    Presentation --> Application
    Application --> Domain
    Infrastructure -.->|Implements Ports| Application
    Infrastructure -.->|Maps to| Domain
    SARepos --> PG
    Views --> PG
```

### Dependency Rules

1. **Domain**: Pure Python with **zero framework dependencies**. Encapsulates domain invariants, exact `Decimal` arithmetic (`Money`, `Percentage`), state transitions, and entity behavior with zero FastAPI or SQLAlchemy imports.
2. **Application**: Orchestrates use cases and transactions via `UnitOfWork` and repository `Protocol` abstractions. Independently testable using in-memory fakes.
3. **Infrastructure**: Implements persistence protocols using asynchronous SQLAlchemy 2.x, Alembic migrations, PostgreSQL analytical views, structured audit logging, and Argon2/JWT security adapters.
4. **Presentation**: Exposes versioned FastAPI `/api/v1` endpoints, maps domain exceptions to consistent HTTP status codes, and serves a Next.js App Router UI backed by a BFF proxy with `HttpOnly`, `SameSite=Lax` cookies and `Origin`/`Host` CSRF protection.

---

## Key Features

- **Exact Monetary Ledger (Zero Floating-Point Drift)**:
  - All monetary values use `decimal.Decimal` quantized to `0.01` (`ROUND_HALF_UP`) via the `Money` value object, explicitly rejecting `float` and `bool` inputs.
  - Stored in PostgreSQL as `NUMERIC(19, 2)` and serialized as strings across JSON API contracts.

- **Balance Reservation, Commitment & Concurrency Control**:
  - `MeasurementBulletin` follows a strict lifecycle: `DRAFT` &rarr; `SUBMITTED` &rarr; `APPROVED` &rarr; `COMPLETED`, with `SUBMITTED` &rarr; `REJECTED` &rarr; `DRAFT` (reopen) and pre-approval `CANCELLED`.
  - Submitting a bulletin reserves `reserved_balance` on the contract; approval atomically commits it into `consumed_balance`; rejection or pre-approval cancellation releases the reservation.
  - Mutating workflows acquire row-level `SELECT ... FOR UPDATE` locks in canonical `Contract -> MeasurementBulletin` order to prevent race conditions and deadlocks.

- **Hierarchical Cost Centers & Hamilton Allocation Engine**:
  - Cost centers use a `/` Materialized Path hierarchy indexed with `text_pattern_ops`, supporting cycle-safe `FOR UPDATE` reparenting.
  - Parent node allocations automatically expand across active descendant leaves (equal split), and fractional cents are reconciled via the **Largest Remainder (Hamilton) Method** with deterministic `cost_center_id` tie-breaking.

- **Segregation of Duties (SoD) & Post-Approval Immutability**:
  - Approval enforces `approved_by != submitted_by` at the domain level.
  - Edits are permitted only in `DRAFT`; `SUBMITTED` freezes resolved leaf splits; `APPROVED` emits immutable `AllocationSnapshot` records and creates an internal `Invoice` (`PENDING_RECEIPT` &rarr; `RECEIVED` on `COMPLETED`).

- **Fixed-Role RBAC & Next.js BFF Security**:
  - Fixed roles (`OPERATOR`, `APPROVER`, `ADMIN`) enforced across backend dependencies and use cases, with refresh token rotation and revocation.
  - Next.js App Router BFF stores access/refresh JWTs in `HttpOnly`, `SameSite=Lax` cookies and verifies `Origin`/`Host` on mutating requests.

- **Read-Only Analytical Views**:
  - PostgreSQL views (`v_contract_health` and `v_cost_center_rollups`) expose real-time contract balance utilization and hierarchical cost center spend rollups without external BI dependencies.

---

## Domain Concepts

```text
Supplier
   └── Contract (contract_number, total_value: Money, reserved_balance: Money, consumed_balance: Money)
            ▲
            │ (reserves / commits balance under FOR UPDATE lock)
MeasurementBulletin (DRAFT -> SUBMITTED -> APPROVED -> COMPLETED | REJECTED | CANCELLED)
   ├── gross_amount (Money)
   ├── BulletinAllocation (cost_center_id, percentage: Percentage)
   ├── AllocationSnapshot (immutable post-approval leaf amounts, sum == gross_amount)
   └── Invoice (PENDING_RECEIPT -> RECEIVED on COMPLETED)

CostCenter (Hierarchical Tree via '/' Materialized Path)
   ├── parent_id (cycle-safe reparenting)
   └── active leaf expansion + Hamilton Largest-Remainder distribution
```

---

## Database Persistence & Migrations

- **Isolated ORM Models**: SQLAlchemy models reside in `backend/src/infrastructure/database/models/` (`access.py`, `master_data.py`, `contract.py`, `allocation.py`, `measurement.py`). Domain entities never inherit from SQLAlchemy classes.
- **Explicit Unit of Work**: `SqlAlchemyUnitOfWork` coordinates atomic commits across repositories within a single `AsyncSession`.
- **Asynchronous Alembic Migrations**: Managed via `backend/alembic.ini` and `backend/src/infrastructure/database/migrations/env.py` targeting PostgreSQL 17 via `postgresql+asyncpg://`.
- **Real PostgreSQL Integration Tests**: Verified against ephemeral PostgreSQL 17 containers via `testcontainers`.

---

## Tech Stack

- **Runtime & Tooling**: `asdf` (Python `3.15.3`, `uv 0.13.15`, Node.js `26.15.0`)
- **Backend**: FastAPI, Uvicorn, SQLAlchemy 2.x (async), `asyncpg`, Alembic, Pydantic v2, `pydantic-settings`, `pyjwt`, `pwdlib[argon2]`, OpenTelemetry SDK
- **Frontend**: Next.js 16 (App Router), React 19, TypeScript 5.7, `openapi-typescript`
- **Database**: PostgreSQL 17 (`postgres:17-alpine`)
- **Containerization**: Docker & Docker Compose
- **Code Quality & Testing**: `ruff`, `pyrefly`, `pytest`, `pytest-asyncio`, `httpx`, `testcontainers`, ESLint

---

## Project Structure

```text
.
├── compose.yml                     # PostgreSQL 17 + Backend + Frontend orchestration
├── .env.example                    # Environment configuration template
├── .tool-versions                  # asdf runtime pins (uv, python, nodejs)
│
├── backend/
│   ├── Dockerfile                  # Backend container image
│   ├── alembic.ini                 # Alembic configuration
│   ├── pyproject.toml              # Dependencies, Ruff, Pyrefly, and Pytest config
│   ├── src/
│   │   ├── main.py                 # FastAPI composition root, middleware, health probes
│   │   ├── _shared/                # Money, Percentage, exceptions, UnitOfWork, AuditLogPort, Settings
│   │   ├── access/                 # RBAC roles, User, JWT auth, refresh rotation
│   │   ├── vendor/                 # Supplier master data & CRUD
│   │   ├── cost_center/            # Hierarchical CostCenter & Materialized Path
│   │   ├── contract/               # Contract aggregate & balance ledger
│   │   ├── allocation/             # AllocationDomainService & Hamilton distribution preview
│   │   ├── measurement/            # MeasurementBulletin state machine, SoD, AllocationSnapshot, Invoice
│   │   ├── analytics/              # Read-only PostgreSQL views (v_contract_health, v_cost_center_rollups)
│   │   └── infrastructure/         # Async engine, session factory, ORM models, Alembic migrations
│   └── tests/
│       ├── unit/                   # Framework-independent domain and application tests
│       ├── api/                    # FastAPI TestClient end-to-end API workflow tests
│       └── integration/            # PostgreSQL 17 ledger & concurrency integration tests
│
├── frontend/
│   ├── Dockerfile                  # Frontend container image
│   ├── openapi.json                # Exported OpenAPI schema for type generation
│   ├── package.json                # Next.js 16 scripts and dependencies
│   └── src/
│       ├── app/                    # App Router pages (/login, /contracts, /bulletins, /approvals, /admin)
│       │   └── api/                # BFF route handlers (/api/auth/*, /api/proxy/*)
│       ├── components/             # Shared UI shell (AppShell)
│       └── lib/
│           ├── api/                # OpenAPI-generated TypeScript types & typed client
│           └── bff/                # Backend proxy, cookie management, CSRF origin checks
│
└── docs/
    ├── architecture/               # EGM Architecture Blueprint
    ├── designs/                    # Concepts brief & Contract Measurement design specification
    └── reports/                    # Design review and drift reports
```

---

## Getting Started

### Prerequisites

- [asdf](https://asdf-vm.com/) (managing `python 3.15.3`, `uv 0.13.15`, `nodejs 26.15.0` via `.tool-versions`)
- [Docker](https://www.docker.com/) and [Docker Compose](https://docs.docker.com/compose/)

### Running with Docker Compose (Recommended)

Launch PostgreSQL 17, the FastAPI backend, and the Next.js frontend:

```bash
cp .env.example .env
docker compose up -d --build
docker compose exec backend alembic upgrade head
```

Access the services:

- **Frontend**: `http://localhost:3000`
- **Backend Swagger UI**: `http://localhost:8000/docs`
- **Backend ReDoc**: `http://localhost:8000/redoc`
- **Health Readiness**: `http://localhost:8000/health/ready`

To stop the stack:

```bash
docker compose down
```

### Local Installation

1. **Clone the repository**:

   ```bash
   git clone git@github.com:higorrsc/contract-measurement.git
   cd contract-measurement
   ```

2. **Install backend & frontend dependencies**:

   ```bash
   uv sync --directory backend
   npm --prefix frontend install
   ```

### Environment Configuration

Copy the example environment file:

```bash
cp .env.example .env
```

Default variables in `.env.example`:

```env
# PostgreSQL
POSTGRES_USER=contract_user
POSTGRES_PASSWORD=change_me_postgres_password
POSTGRES_DB=contract_measurement
POSTGRES_PORT=5432

# Backend (FastAPI / pydantic-settings)
DATABASE_URL=postgresql+asyncpg://contract_user:change_me_postgres_password@localhost:5432/contract_measurement
JWT_SECRET_KEY=change_me_jwt_secret_at_least_32_bytes_long
JWT_ACCESS_TTL_MINUTES=15
JWT_REFRESH_TTL_DAYS=7
BACKEND_PORT=8000

# Frontend (Next.js App Router + BFF)
NEXT_PUBLIC_APP_URL=http://localhost:3000
BACKEND_INTERNAL_URL=http://backend:8000
SESSION_COOKIE_SECRET=change_me_session_cookie_secret_32_bytes
FRONTEND_PORT=3000
```

### Database Migrations

Apply migrations to the configured PostgreSQL database:

```bash
# Upgrade database to head revision
uv run --directory backend alembic upgrade head

# Roll back all migrations
uv run --directory backend alembic downgrade base
```

### Running the Development Servers

Start the backend ASGI server and frontend dev server in separate terminals:

```bash
# Backend (FastAPI + Uvicorn)
uv run --directory backend uvicorn src.main:app --reload --host 0.0.0.0 --port 8000

# Frontend (Next.js)
npm --prefix frontend run dev
```

---

## API Documentation

### Documentation & Health Endpoints

| Interface | Endpoint | Description |
| --- | --- | --- |
| **Swagger UI** | `/docs` | Interactive OpenAPI explorer and testing client |
| **ReDoc** | `/redoc` | Structured API reference and schema browser |
| **OpenAPI Schema** | `/openapi.json` | Raw OpenAPI JSON specification |
| **Liveness Probe** | `/health/live` | Process liveness check |
| **Readiness Probe** | `/health/ready` | Database connectivity readiness check |

### Main Endpoints

| Resource | HTTP Method | Endpoint | Description |
| --- | --- | --- | --- |
| **Auth** | `POST` | `/api/v1/auth/token` | Authenticate user and issue access + refresh JWTs |
| **Auth** | `POST` | `/api/v1/auth/refresh` | Rotate refresh token and issue new access token |
| **Auth** | `POST` | `/api/v1/auth/logout` | Revoke active refresh session |
| **Auth** | `GET` | `/api/v1/auth/me` | Retrieve authenticated user profile and role |
| **Suppliers** | `GET` / `POST` | `/api/v1/suppliers` | List or register suppliers |
| **Suppliers** | `GET` / `PATCH` | `/api/v1/suppliers/{supplier_id}` | Retrieve or update supplier details |
| **Cost Centers** | `GET` / `POST` | `/api/v1/cost-centers` | List or create hierarchical cost centers |
| **Cost Centers** | `GET` / `PATCH` / `DELETE` | `/api/v1/cost-centers/{cost_center_id}` | Retrieve, update, or deactivate a cost center |
| **Cost Centers** | `POST` | `/api/v1/cost-centers/{cost_center_id}/reparent` | Cycle-safe reparenting of a cost center subtree |
| **Contracts** | `GET` / `POST` | `/api/v1/contracts` | List or register contracts with monetary balance |
| **Contracts** | `GET` / `PATCH` | `/api/v1/contracts/{contract_id}` | Retrieve or update contract details |
| **Allocations** | `POST` | `/api/v1/allocations/preview` | Preview hierarchical expansion and Hamilton cent split |
| **Bulletins** | `GET` / `POST` | `/api/v1/bulletins` | List or create measurement bulletins in `DRAFT` |
| **Bulletins** | `GET` / `PATCH` | `/api/v1/bulletins/{bulletin_id}` | Retrieve or update `DRAFT` bulletin and allocations |
| **Bulletins** | `POST` | `/api/v1/bulletins/{bulletin_id}/submit` | Reserve contract balance and freeze leaf splits |
| **Bulletins** | `POST` | `/api/v1/bulletins/{bulletin_id}/approve` | Enforce SoD, commit balance, emit snapshot & invoice |
| **Bulletins** | `POST` | `/api/v1/bulletins/{bulletin_id}/reject` | Release reserved balance (`SUBMITTED` &rarr; `REJECTED`) |
| **Bulletins** | `POST` | `/api/v1/bulletins/{bulletin_id}/reopen` | Return rejected bulletin to `DRAFT` |
| **Bulletins** | `POST` | `/api/v1/bulletins/{bulletin_id}/cancel` | Cancel pre-approval bulletin and release reservation |
| **Bulletins** | `POST` | `/api/v1/bulletins/{bulletin_id}/complete` | Mark invoice received (`APPROVED` &rarr; `COMPLETED`) |
| **Analytics** | `GET` | `/api/v1/analytics/contracts` | Query read-only `v_contract_health` view |
| **Analytics** | `GET` | `/api/v1/analytics/cost-centers` | Query read-only `v_cost_center_rollups` view |

---

## Dependency Injection & Composition Root

The application follows the **Dependency Inversion Principle (DIP)**. Use cases receive `UnitOfWork` and repository abstractions via constructor injection and never instantiate SQLAlchemy sessions directly.

The Composition Root is implemented in `backend/src/main.py` (`create_app`), which wires async SQLAlchemy engine/session factories and Unit of Work factories onto `app.state` during application lifespan, allowing routers and tests to resolve or override dependencies cleanly.

---

## Design & Architecture Documentation

- [Design Specification (`contract_measurement_platform.md`)](./docs/designs/contract_measurement_platform.md)
- [Concepts Brief (`concepts_brief.md`)](./docs/designs/concepts_brief.md)
- [EGM Architecture Blueprint](./docs/architecture/EGM_BLUEPRINT.md)
- [EGM Drift Report (2026-12-18)](./docs/reports/2026-12-18_DRIFT_REPORT.md)

---

## Development & Quality Assurance

### Backend Checks

```bash
# Format code (Ruff)
uv run --directory backend ruff format .

# Check formatting compliance
uv run --directory backend ruff format --check .

# Run linter checks
uv run --directory backend ruff check .

# Run static type checking (Pyrefly)
uv run --directory backend pyrefly check

# Run unit and API tests (no Docker required)
uv run --directory backend pytest -m "not integration"

# Run PostgreSQL 17 integration tests (requires Docker for testcontainers)
uv run --directory backend pytest -m integration
```

### Frontend Checks

```bash
# Typecheck TypeScript
npm --prefix frontend run typecheck

# Run ESLint
npm --prefix frontend run lint

# Build production bundle
npm --prefix frontend run build

# Regenerate OpenAPI TypeScript types from frontend/openapi.json
npm --prefix frontend run generate:types
```
