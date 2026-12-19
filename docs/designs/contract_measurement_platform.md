# Contract Measurement & Hierarchical Cost Allocation Platform

* **Author:** Higor Rodrigues dos Santos Cruz
* **Status:** Approved
* **Date:** 2026-12-18

--------------------------------------------------------------------------------

## Overview

This document specifies the v1 design for a client-server web application that manages contract measurements, approval workflows, and financial cost allocation across hierarchical cost centers. The system consists of a **FastAPI** backend (Python 3.15.3 with 3.14.7 fallback, `uv`, Clean Architecture and Domain-Driven Design per `AGENTS.md`, async SQLAlchemy, Alembic, Unit of Work) and a **Next.js** frontend for interactive measurement entry, hierarchical allocation previews, approvals, and in-app contract-health views.

Three fixed roles operate the system under Role-Based Access Control (RBAC):

* **`OPERATOR`**: Creates and edits `DRAFT` measurement bulletins and cost allocations, submits them, and cancels `DRAFT`, `SUBMITTED`, or `REJECTED` bulletins.
* **`APPROVER`**: Reviews submitted bulletins, approves or rejects them (enforcing Segregation of Duties), and transitions approved bulletins to `COMPLETED` once the supplier invoice arrives.
* **`ADMIN`**: Manages master data (Suppliers, Contracts, and Hierarchical Cost Centers).

## The Problem

Managing service and supply contracts across multi-level organizational structures requires tracking periodic measurement bulletins against finite contract balances while splitting each measurement's cost across hierarchical cost centers. Without strict domain invariants and transactional controls, teams face four recurring failure modes:

1. **Floating-Point & Rounding Drift**: Splitting monetary amounts across multi-level cost-center trees using floating-point math or level-by-level rounding causes allocated child totals to diverge from the bulletin total.
2. **Contract Over-Commitment (Race Conditions)**: Concurrent bulletin submissions or approvals against the same contract can exceed the remaining contract balance if balance checks are performed in memory without reservation or row-level serialization.
3. **Post-Approval Mutation & Audit Loss**: Modifying an approved bulletin after supplier invoice issuance begins—or mutating the live cost-center hierarchy retroactively—corrupts financial auditability and historical cost-center reporting.
4. **Disconnected UI & Backend Rules**: Re-implementing allocation math in browser JavaScript risks discrepancies between what the user previews in the browser and what the backend persists.

The proposed solution isolates all monetary arithmetic, state transitions, and allocation logic inside framework-independent Python domain services, serializes balance-mutating operations per contract within a Unit of Work, snapshots approved allocations, and exposes a stateless preview endpoint to the Next.js frontend.

## Goals

* **Exact Monetary & Allocation Math**: Eliminate floating-point arithmetic for all monetary values and enforce deterministic penny-remainder distribution across flattened hierarchical cost-center weights.
* **Strict Contract Balance Enforcement**: Reserve balance when a bulletin moves to `SUBMITTED`, convert reservation to consumed balance on `APPROVED`, release reservation on `REJECTED` or pre-approval `CANCELLED`, and prevent over-commitment under concurrent requests.
* **Post-Approval Immutability & Auditability**: Freeze approved bulletins, their cost-center allocation snapshots (`AllocationSnapshot`), and an internal `Invoice` record created atomically on approval; allow only `APPROVED -> COMPLETED` when the supplier invoice is received.
* **Segregation of Duties (SoD)**: Prevent an `Approver` from approving a bulletin they submitted (`approved_by != submitted_by`).
* **Single Source of Truth Across API & UI**: Keep all financial calculations on the FastAPI backend, serialize money as string-encoded decimals (e.g., `"2500.00"`) in OpenAPI/JSON, and generate TypeScript types for Next.js.
* **In-App Contract-Health Views**: Provide read-only tabular contract-health summaries (`total_value`, `consumed_balance`, `reserved_balance`, `available_balance`, `consumed_percentage`, and cost-center subtree breakdown) backed by SQL views or CTEs.

## Non-Goals

* **External ERP or Corporate Data-Source Integrations**: Automated synchronization with external ERPs or accounting systems is deferred to post-v1.
* **Public Third-Party Integration API**: Exposing versioned external partner APIs or webhooks is out of scope for v1.
* **External BI Tools & Streamlit Dashboards**: Power BI, Metabase, and Streamlit analytical apps are deferred to future phases.
* **Post-Approval Partial Adjustments or Reversals**: Credit/debit adjustment bulletins and post-approval cancellations are excluded from v1; all edits or cancellations must occur before `APPROVED`.
* **Dynamic RBAC Permission Builder & Multi-Currency**: Custom permission-matrix UIs, per-contract dynamic ACLs, and multi-currency FX conversion are out of scope for v1 (single-currency only).
* **External Supplier Self-Service Portal**: Suppliers do not log into the v1 application to submit bulletins or upload invoices.

## Open Questions

* **Runtime Wheel Verification**: Confirm that `uv` resolves and installs binary wheels for `fastapi`, `sqlalchemy[asyncio]`, `asyncpg` (primary driver), `pydantic-core`, and `alembic` on Python `3.15.3`. If any extension fails to resolve on `3.15.3`, update `requires-python` to `>=3.14.7` and adjust tool target versions in `pyproject.toml` to use the `3.14.7` fallback.

## Critical User Journeys (CUJs)

### CUJ 1: Submit Measurement Bulletin with Hierarchical Cost Allocation

* **Given**: An `OPERATOR` is authenticated, an active `Contract` has `10,000.00` `available_balance`, and active hierarchical `CostCenter` nodes exist.
* **When**: The `OPERATOR` creates a `DRAFT` bulletin for `2,500.00`, assigns allocation percentages summing to `100.00%` across cost centers, previews the exact cent distribution via the backend preview endpoint, and submits the bulletin.
* **Then**: Inside a Unit of Work transaction with a row lock on the target `Contract` (`FOR UPDATE`), the backend validates the allocation sum and `available_balance`, freezes the resolved leaf allocation breakdown, transitions the bulletin to `SUBMITTED` (recording `submitted_by`), increases the contract's `reserved_balance` by `2,500.00`, and returns the persisted bulletin.

### CUJ 2: Approve Measurement Bulletin and Trigger Internal Invoice Record

* **Given**: A `SUBMITTED` bulletin for `2,500.00` exists on a contract, submitted by User A.
* **When**: User B (holding the `APPROVER` role, `User B != User A`) approves the bulletin.
* **Then**: Within a single Unit of Work transaction, the backend locks `Contract` then `MeasurementBulletin` (`FOR UPDATE`), transitions the bulletin to `APPROVED`, converts `2,500.00` from `reserved_balance` to `consumed_balance`, persists an immutable `AllocationSnapshot` from the frozen submitted breakdown, and creates an internal `Invoice` record awaiting supplier invoice arrival.

### CUJ 3: Reject or Cancel Pre-Approval Bulletin

* **Given**: A `SUBMITTED` bulletin for `2,500.00` is reserving contract balance.
* **When**: An `APPROVER` rejects the bulletin (or an `OPERATOR` cancels it before approval).
* **Then**: The backend transitions the bulletin to `REJECTED` (which can be moved back to `DRAFT` and resubmitted, updating `submitted_by`) or `CANCELLED` (terminal), and atomically releases the `2,500.00` from `reserved_balance` back to `available_balance`.

### CUJ 4: Mark Approved Bulletin Completed on Invoice Arrival

* **Given**: An `APPROVED` bulletin has an associated pending internal `Invoice` record.
* **When**: An `APPROVER` records the supplier invoice reference/receipt and marks the bulletin completed.
* **Then**: The backend locks `MeasurementBulletin` (`FOR UPDATE`), transitions it from `APPROVED` to `COMPLETED`, and marks the internal `Invoice` as received without altering monetary totals, allocation snapshots, or `consumed_balance`.

### CUJ 5: Inspect In-App Contract-Health Ledger View

* **Given**: Contracts have `DRAFT`, `SUBMITTED`, `APPROVED`, and `COMPLETED` bulletins across cost centers.
* **When**: An authenticated user (`OPERATOR`, `APPROVER`, or `ADMIN`) opens the contract-health view in Next.js.
* **Then**: The backend queries a read-only SQL view/CTE and returns exact totals for `total_value`, `consumed_balance`, `reserved_balance`, `available_balance`, `consumed_percentage`, and historical net spend per cost-center subtree.

### CUJ 6: Administer Cost-Center Hierarchy & Master Data

* **Given**: An `ADMIN` is authenticated.
* **When**: The `ADMIN` creates, reparents, or soft-deactivates a `CostCenter` (or manages `Supplier`/`Contract` master data).
* **Then**: Reparenting acquires deterministic `FOR UPDATE` locks on affected nodes, rejects cycles, and updates descendant Materialized Paths atomically; soft-deactivation (`is_active = false`) is permitted on referenced nodes to block future allocations while hard deletion of any referenced `CostCenter` is rejected.

## Technical Plan (Architecture)

### 1. System Topology & Auth Boundary (Next.js BFF + FastAPI)

The system separates presentation from business execution across two runtimes:

* **Next.js Frontend & BFF**: Renders interactive measurement entry, hierarchical cost-center allocation grids, approval queues, and contract-health ledger views. Authentication uses a Next.js BFF pattern: FastAPI issues short-lived access JWTs (15-minute TTL) and refresh tokens; Next.js Route Handlers / Server Actions store them in `HttpOnly`, `SameSite=Lax` cookies, verify `Origin`/`Host` headers on mutating BFF routes, and forward requests server-to-server to FastAPI with the Bearer JWT and propagated `X-Request-ID` / W3C `traceparent` headers.
* **FastAPI Backend**: Exposes versioned REST endpoints (`/api/v1/...`), validates boundary payloads via Pydantic, enforces RBAC policies (`OPERATOR`, `APPROVER`, `ADMIN`) with `is_active`/`token_version` checks on sensitive transitions, and delegates all business rules to Application Use Cases and Domain Services. OpenAPI schemas generated by FastAPI are used to generate TypeScript types for Next.js.

```text
Browser (Next.js UI)
   │  HttpOnly Session Cookie
   ▼
Next.js BFF (Route Handlers / Server Actions)
   │  Signed Bearer JWT + X-Request-ID + traceparent
   ▼
FastAPI Presentation Layer (Routers, Pydantic Schemas, Dependencies)
   │  Application DTOs
   ▼
Application Layer (Use Cases + Unit of Work Port + Query Ports)
   │
   ├──► Domain Layer (Entities, Value Objects, Allocation Service — zero framework imports)
   │
   └──► Infrastructure Layer (Async SQLAlchemy, PostgreSQL, Alembic, Structured Logging)
```

### 2. Backend Bounded Contexts (`backend/src/`)

Following `AGENTS.md` (Clean Architecture and DDD), the FastAPI backend is organized into explicit bounded contexts with unidirectional dependencies (`Presentation -> Application -> Domain <- Infrastructure`):

* **`_shared`**: `Money` value object (`Decimal` quantized to `0.01`, `ROUND_HALF_UP`), `Percentage` value object (`0.00` to `100.00`), domain exceptions, append-only `AuditLogPort` for recording state transitions, and shared `UnitOfWork` protocol (composed with context-specific repository ports per use case).
* **`access`**: Fixed-role RBAC (`OPERATOR`, `APPROVER`, `ADMIN`), user identity, `token_version`/`is_active` state, password hashing, and JWT issuance/verification.
* **`vendor`**: `Supplier` entity and repository port (tax ID, legal name, active/inactive status).
* **`contract`**: `Contract` aggregate owning `total_value`, `reserved_balance`, and `consumed_balance` (`available_balance = total_value - reserved_balance - consumed_balance`), enforcing balance invariants under pessimistic row-level locking (`SELECT ... FOR UPDATE`).
* **`cost_center`**: `CostCenter` entity with `parent_id` and `TEXT` Materialized Path (`path` with `/` delimiter and B-tree `text_pattern_ops` index), cycle prevention, soft-deactivation (`is_active = false`, allowed on referenced nodes to block future allocations), and hard-deletion blocked if referenced by any bulletin or snapshot.
* **`measurement`**: `MeasurementBulletin` aggregate (shared among `OPERATOR`s for `DRAFT`/`SUBMITTED` edits/cancellations), state machine (`DRAFT -> SUBMITTED -> APPROVED -> COMPLETED`, `SUBMITTED -> REJECTED -> DRAFT`, pre-approval `CANCELLED`), Segregation of Duties (`approved_by != submitted_by`, updating `submitted_by` on every `SUBMITTED` transition), and internal `Invoice` record created atomically on `APPROVED`.
* **`allocation`**: Stateless Domain Service implementing Flatten-Then-Allocate Largest-Remainder (Hamilton) distribution, plus `AllocationSnapshot` persisted on approval.
* **`analytics`**: Read-only query ports backed by PostgreSQL views/CTEs returning contract-health summaries and point-in-time historical cost-center subtree rollups (aggregated by frozen `allocation_snapshots.cost_center_path`) without loading domain aggregates into memory.

### 3. Data Model, Exact Money & Hierarchy Storage

* **Monetary Representation**: All monetary columns use PostgreSQL `NUMERIC(19, 2)` mapped to Python `decimal.Decimal` (quantized to `0.01`). All JSON/OpenAPI payloads serialize money as string-encoded decimals (e.g., `"2500.00"`), never JSON `number` floats.
* **Cost-Center Hierarchy**: Stored in `cost_centers` with `parent_id` (referential integrity) and a `TEXT` Materialized Path column (`path`, `/` delimiter, indexed with PostgreSQL B-tree `text_pattern_ops`). Reparenting acquires deterministic `FOR UPDATE` locks on affected nodes and updates descendant paths inside a single Unit of Work transaction.
* **Deterministic Allocation & Snapshot**:
  1. Allocation weights targeting any active node in the hierarchy are flattened to active leaf descendants using an equal split across active descendant leaves (nodes with zero active leaves are rejected) with unquantized `Decimal` ratios before rounding.
  2. Leaf amounts are rounded to `0.01` using the **Largest-Remainder (Hamilton)** method with ascending `cost_center_id` as the deterministic tie-breaker, guaranteeing `sum(entries) == bulletin_amount`.
  3. Next.js calls `POST /api/v1/allocations/preview` (debounced, with client-side request cancellation) to display exact cent previews without duplicating allocation math in TypeScript.
  4. The resolved leaf allocation is frozen on `SUBMITTED` so concurrent `ADMIN` tree edits cannot alter in-flight bulletins; upon `APPROVED`, `allocation_snapshots` persists `cost_center_id`, frozen `cost_center_path`, `percentage`, and `allocated_amount` so later hierarchy changes never alter historical reports.

### 4. Concurrency Control, State Machine & Atomicity

* **Canonical Lock Ordering**: Every balance-changing or bulletin-transition use case (`submit`, `approve`, `reject`, `cancel`, `complete`, and `ADMIN` contract edits) acquires pessimistic row locks inside the async SQLAlchemy Unit of Work in strict order: `contracts` (`SELECT ... FOR UPDATE`) first, then `measurement_bulletins` (`SELECT ... FOR UPDATE` with explicit status precondition), backed by a database `CHECK (reserved_balance >= 0 AND consumed_balance >= 0 AND reserved_balance + consumed_balance <= total_value)` constraint.
* **Deterministic Transition Guards**: State transitions rely on `FOR UPDATE` status preconditions (returning `409 Conflict` on duplicate/invalid transitions) and `UNIQUE (bulletin_id)` on `invoices` so retries never duplicate `SUBMITTED` reservations or `Invoice` records.
* **Approval Atomicity**: Transitioning `SUBMITTED -> APPROVED` atomically updates `reserved_balance` -> `consumed_balance`, writes `allocation_snapshots`, creates the internal `invoices` row (`status = PENDING_RECEIPT`), and appends an immutable `audit_logs` entry in one commit.

### 5. Observability, Health & Error Contracts

* **Correlation & Logging**: FastAPI middleware binds `request_id`, `trace_id`, `actor_id`, `actor_role`, `contract_id`, and `bulletin_id` to structured JSON logs, redacting auth tokens and supplier PII.
* **Error Envelope**: All domain/application errors (and defense-in-depth PostgreSQL `CheckViolation`/`UniqueViolation` errors) translate to sanitized HTTP responses (`400`, `403`, `404`, `409`, `422`) with `{ "error_code": "...", "message": "...", "correlation_id": "..." }` (omitting internal stack traces and SQL error details).
* **Health Probes**: `/health/live` (process liveness) and `/health/ready` (verifies async PostgreSQL connectivity and Alembic head revision).

--------------------------------------------------------------------------------

## Alternatives Considered

### Alternative A: Django + Django Templates (Server-Rendered Monolith)

* **Pros**: Single runtime, built-in Admin, Auth, ORM, and migrations out of the box; no CORS or API/BFF boundary.
* **Cons**: Couples domain logic to synchronous Django ORM/templates against `AGENTS.md` async SQLAlchemy and framework-isolation guidelines, and limits rich interactive hierarchical cost-allocation UI without adding a separate JS layer anyway.
* **Reason for Rejection**: Rejected because v1 requires rich client-side interactivity in Next.js and a framework-independent domain layer backed by async SQLAlchemy.

### Alternative B: Django Rest Framework (DRF) + Next.js

* **Pros**: Mature Django ecosystem for auth and migrations paired with a Next.js frontend.
* **Cons**: Using Django purely as a JSON API adds synchronous ORM and serializer coupling without benefiting from Django Templates or Admin.
* **Reason for Rejection**: Rejected in favor of FastAPI + async SQLAlchemy, which aligns with the repository's async database stack and Clean Architecture boundaries.

### Alternative C: Client-Side TypeScript Monetary & Allocation Calculation

* **Pros**: Zero network round-trip for interactive allocation previews.
* **Cons**: JavaScript `number` uses IEEE-754 floating-point math, risking penny-rounding discrepancies against Python `Decimal` and duplicating Largest-Remainder logic across two languages.
* **Reason for Rejection**: Rejected to preserve a single source of truth in Python Domain Services via the stateless `/api/v1/allocations/preview` endpoint.

### Alternative D: Speculative Event Bus / Outbox Infrastructure in v1

* **Pros**: Pre-built async decoupling for future ERP invoice dispatch.
* **Cons**: Adds background workers, outbox polling, and failure-recovery complexity for external integrations that do not exist in v1.
* **Reason for Rejection**: Rejected because v1 has no external event consumers; synchronous internal `Invoice` creation inside the approval Unit of Work guarantees atomicity in v1 without extra infrastructure.

### Alternative E: Integer Minor Units (`BIGINT` cents), Closure Table, & Direct Browser JWT

* **Pros**: `BIGINT` avoids decimal scale concerns; Closure Table avoids path rewrites on reparenting; direct JWT removes the Next.js BFF hop.
* **Cons**: `BIGINT` requires `÷ 100` conversion in SQL views; Closure Table adds write-side maintenance; direct browser JWT exposes tokens to browser JS/CORS complexity.
* **Reason for Rejection**: Rejected in favor of `NUMERIC(19, 2)` + `Decimal` (direct SQL readability), `TEXT` Materialized Path (single-table subtree reads), and Next.js BFF `HttpOnly` session cookies (prevents browser scripts from reading session tokens).

--------------------------------------------------------------------------------

## Non-Functional Requirements

* **Security & Privacy**: Next.js BFF keeps JWTs out of browser JS via `HttpOnly`, `SameSite=Lax` cookies with `Origin`/`Host` CSRF verification on mutating routes; FastAPI enforces fixed-role RBAC (`OPERATOR`, `APPROVER`, `ADMIN`), `is_active`/`token_version` checks, and Segregation of Duties (`approved_by != submitted_by`). Structured logs redact authorization headers and supplier PII.
* **Data Integrity & Concurrency**: PostgreSQL `NUMERIC(19, 2)` + `CHECK` constraints, canonical `Contract` -> `MeasurementBulletin` `SELECT ... FOR UPDATE` row locks in the Unit of Work, and deterministic state-transition guards prevent race-condition over-commitments and duplicate invoices.
* **Performance & Observability**: Subtree analytics run via indexed SQL views/CTEs on Materialized Path; OpenTelemetry `traceparent` and `X-Request-ID` propagate end-to-end across Next.js, FastAPI, and SQLAlchemy; `/health/live` and `/health/ready` support Docker health checks.
* **Runtime Compatibility**: Target Python `3.15.3` (`uv` + `asdf`), with documented fallback to Python `3.14.7` if any C/Rust extension (`asyncpg`/`psycopg`, `pydantic-core`, `greenlet`) lacks 3.15.3 wheels.

--------------------------------------------------------------------------------

## Detailed Implementation Plan

### Target Files to Create/Modify

#### 1. `.tool-versions` (Root, Modify) & `backend/` Relocation (`pyproject.toml`, `uv.lock`, `.python-version`, `src/`, `test/` -> `backend/tests/`) (Move / Modify)

* **Type / Scope**: Build & Toolchain Configuration
* **Proposed Changes**: Keep `.tool-versions` at repository root (adding `nodejs` alongside `uv` and `python 3.15.3` for `asdf`). Relocate `pyproject.toml`, `uv.lock`, `.python-version`, `src/`, and `test/` (renamed to `tests/`) into `backend/`. In `backend/pyproject.toml`, add runtime dependencies (`fastapi`, `uvicorn`, `sqlalchemy[asyncio]`, `asyncpg`, `alembic`, `pydantic-settings`, `pyjwt`, `pwdlib[argon2]`, `opentelemetry-api`, `opentelemetry-sdk`) and dev dependencies (`httpx`, `pytest-asyncio`, `testcontainers`), remove `--reuse-db` from `[tool.pytest.ini_options].addopts` (keeping `--strict-markers --tb=short` and setting `asyncio_mode = "auto"`), and remove the unused `[tool.mypy]` block. Verify wheel resolution on Python `3.15.3`; if the `3.14.7` fallback is triggered, update `requires-python`, `[tool.pyrefly].python-version`, `[tool.ruff].target-version`, `[tool.pyright].pythonVersion` in `backend/pyproject.toml`, `.python-version`, `.tool-versions`, and `uv.lock` together.

#### 2. `compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile`, `.env.example` (Create)

* **Type / Scope**: Local Infrastructure & Environment
* **Proposed Changes**: Define reproducible PostgreSQL 17, FastAPI (`backend/`), and Next.js (`frontend/`) services with health checks (`/health/ready` and `pg_isready`), named volumes, and `.env.example` keys (`DATABASE_URL`, `JWT_SECRET_KEY`, `JWT_ACCESS_TTL_MINUTES`, `JWT_REFRESH_TTL_DAYS`, `NEXT_PUBLIC_APP_URL`, `BACKEND_INTERNAL_URL`, `SESSION_COOKIE_SECRET`) consumed by `pydantic-settings`.

#### 3. `backend/src/_shared/` (`domain/money.py`, `domain/percentage.py`, `domain/exceptions.py`, `application/uow.py`, `application/audit.py`, `infrastructure/config.py`, `infrastructure/uow.py`) (Create)

* **Type / Scope**: Shared Kernel (Domain, Application Ports & Infrastructure Helpers)
* **Proposed Changes**: Define `Money` (`Decimal` quantized to `0.01`, `ROUND_HALF_UP`, rejecting `float` inputs), `Percentage` (`0.00`–`100.00`), base domain exceptions (`DomainValidationError`, `ConflictError`, `ForbiddenError`, `NotFoundError`), `UnitOfWork` protocol (`__aenter__`, `__aexit__`, `commit`, `rollback`), `AuditLogPort` (recording `SUBMIT`, `APPROVE`, `REJECT`, `CANCEL`, `COMPLETE`, and `ADMIN` master-data mutations), centralized `Settings` (`pydantic-settings`), and concrete `SqlAlchemyUnitOfWork`.

#### 4. `backend/src/access/` (`domain/entities.py`, `domain/roles.py`, `application/use_cases.py`, `infrastructure/repositories.py`, `presentation/router.py`) (Create)

* **Type / Scope**: Bounded Context — Identity & Fixed-Role RBAC
* **Proposed Changes**: Implement `Role` enum (`OPERATOR`, `APPROVER`, `ADMIN`), `User` entity (`id`, `email`, `hashed_password`, `role`, `is_active`, `token_version`), password hashing, short-lived access JWT (15-minute TTL, claims `sub`, `role`, `token_version`, `type`, `exp`) + refresh token rotation/revocation (`POST /api/v1/auth/token`, `POST /api/v1/auth/refresh`, `POST /api/v1/auth/logout`, `GET /api/v1/auth/me`), and FastAPI RBAC dependency guards enforcing `is_active` and `token_version` checks.

#### 5. `backend/src/vendor/` & `backend/src/cost_center/` (`domain/`, `application/`, `infrastructure/`, `presentation/`) (Create)

* **Type / Scope**: Bounded Contexts — Master Data (Suppliers & Hierarchical Cost Centers)
* **Proposed Changes**: Implement `Supplier` CRUD (`id`, `tax_id`, `legal_name`, `is_active`; `tax_id` uniqueness, soft-deactivation) and `CostCenter` hierarchy (`id`, `code`, `name`, `parent_id`, `path`, `is_active`) with `/` Materialized Path, cycle detection, deterministic `FOR UPDATE` reparenting with descendant path updates, soft-deactivation (`is_active = false`, permitted on referenced nodes to block future allocations), and hard-deletion rejection (`409 Conflict` if referenced by any bulletin or `AllocationSnapshot`). Expose `GET /api/v1/suppliers` and `GET /api/v1/cost-centers` to all authenticated roles; restrict `POST`, `PATCH`, `DELETE`, and `POST /api/v1/cost-centers/{id}/reparent` to `ADMIN`.

#### 6. `backend/src/contract/` (`domain/entities.py`, `application/use_cases.py`, `infrastructure/repositories.py`, `presentation/router.py`) (Create)

* **Type / Scope**: Bounded Context — Contract Aggregate & Balance Ledger
* **Proposed Changes**: Implement `Contract` aggregate (`id`, `supplier_id`, `contract_number`, `total_value`, `reserved_balance`, `consumed_balance`, `status`, `start_date`, `end_date`), enforcing `available_balance >= 0`, `reserve(amount)`, `commit_reservation(amount)`, `release_reservation(amount)`, and `ADMIN` update invariant (`new_total_value >= reserved_balance + consumed_balance`, returning `409 Conflict` otherwise). Infrastructure repository provides `get_by_id_for_update()` using `SELECT ... FOR UPDATE`. Expose `GET /api/v1/contracts` and `GET /api/v1/contracts/{id}` to all authenticated roles, and `POST /api/v1/contracts` / `PATCH /api/v1/contracts/{id}` to `ADMIN`.

#### 7. `backend/src/allocation/` (`domain/services.py`, `domain/entities.py`, `application/use_cases.py`, `presentation/router.py`) (Create)

* **Type / Scope**: Bounded Context — Hierarchical Cost Allocation & Snapshots
* **Proposed Changes**: Implement stateless `AllocationDomainService` (equal split across active descendant leaves, rejecting targets with zero active leaf descendants, summing duplicate leaf weights if both parent and descendant are targeted before Largest-Remainder Hamilton distribution with canonical string `cost_center_id` tie-breaker), `AllocationSnapshot` entity, and `PreviewAllocationUseCase`. Expose `POST /api/v1/allocations/preview` (`OPERATOR`, `APPROVER`, `ADMIN`) accepting `{ "total_amount": "...", "allocations": [{ "cost_center_id": "...", "percentage": "..." }] }` and returning string-encoded decimal leaf splits.

#### 8. `backend/src/measurement/` (`domain/entities.py`, `domain/invoice.py`, `application/use_cases.py`, `infrastructure/repositories.py`, `presentation/router.py`) (Create)

* **Type / Scope**: Bounded Context — Measurement Bulletin Lifecycle & Internal Invoice
* **Proposed Changes**: Implement `MeasurementBulletin` state machine (`DRAFT -> SUBMITTED -> APPROVED -> COMPLETED`, `SUBMITTED -> REJECTED -> DRAFT`, pre-approval `CANCELLED` from `DRAFT`/`SUBMITTED`/`REJECTED`), `DRAFT`-only editing (must reject/reopen or cancel `SUBMITTED` bulletins to modify), Segregation of Duties (`approved_by != submitted_by`, updating `submitted_by` on every `SUBMITTED` transition), frozen submitted leaf allocations persisted in `bulletin_allocations`, and atomic `Invoice` record creation (`PENDING_RECEIPT` -> `RECEIVED`) inside the approval Unit of Work. Expose `GET /api/v1/bulletins`, `GET /api/v1/bulletins/{id}` (all roles), `POST /api/v1/bulletins`, `PATCH /api/v1/bulletins/{id}` (`DRAFT` only), `POST .../submit`, `POST .../reopen`, `POST .../cancel` (`OPERATOR`), and `POST .../approve`, `POST .../reject`, `POST .../complete` (`APPROVER`), relying on `FOR UPDATE` status preconditions (`409 Conflict`) and `UNIQUE (bulletin_id)` on `invoices`.

#### 9. `backend/src/analytics/` (`application/queries.py`, `infrastructure/sql_views.py`, `presentation/router.py`) (Create)

* **Type / Scope**: Bounded Context — Read-Only Contract-Health Queries
* **Proposed Changes**: Define read-only query ports and PostgreSQL views/CTEs aggregating contract totals (`total_value`, `consumed_balance`, `reserved_balance`, `available_balance`, `consumed_percentage` rounded to 2 decimal places as string) and historical Materialized Path cost-center subtree rollups from `allocation_snapshots`. Expose `GET /api/v1/analytics/contracts` and `GET /api/v1/analytics/cost-centers` to all authenticated roles.

#### 10. `backend/alembic.ini`, `backend/src/infrastructure/database/` (`session.py`, `models/`, `migrations/`) & `backend/src/main.py` (Create)

* **Type / Scope**: Persistence, Migrations & Composition Root
* **Proposed Changes**: Configure async SQLAlchemy engine/sessionmaker and `backend/alembic.ini`. Define ORM tables (`users`, `suppliers`, `cost_centers`, `contracts`, `measurement_bulletins`, `bulletin_allocations`, `allocation_snapshots`, `invoices`, `audit_logs`) with `NUMERIC(19, 2)`, FKs, `UNIQUE` constraints (`suppliers.tax_id`, `contracts.contract_number`, `invoices.bulletin_id`), `CHECK (reserved_balance >= 0 AND consumed_balance >= 0 AND reserved_balance + consumed_balance <= total_value)`, and `cost_centers.path` `text_pattern_ops` index (ORM models imported only by `infrastructure/repositories.py` and `migrations/env.py`). Add initial Alembic migrations (including analytics SQL views), FastAPI app factory, correlation/tracing middleware, sanitized exception handlers, and `/health/live` + `/health/ready` probes.

#### 11. `frontend/` (`package.json`, `src/lib/api/`, `src/app/api/`, `src/app/`) (Create)

* **Type / Scope**: Next.js Frontend & BFF
* **Proposed Changes**: Initialize Next.js App Router project (`package.json` including `"typecheck": "tsc --noEmit"` and `openapi-typescript` generation from FastAPI `/openapi.json`). Implement BFF Route Handlers (`/api/auth/login`, `/api/auth/refresh`, `/api/auth/logout`, `/api/proxy/[...path]`) managing `HttpOnly` session cookies, verifying `Origin`/`Host` headers on mutating routes, and forwarding `X-Request-ID`/`traceparent` + Bearer JWT to FastAPI. Build App Router pages (`/login`, `/contracts`, `/bulletins`, `/approvals`, `/admin`) with interactive debounced hierarchical allocation previews, approval queue, and contract-health tabular views.

#### 12. `backend/tests/` (`conftest.py`, `fixtures/`, `unit/`, `integration/`, `api/`), `frontend/tests/e2e/`, & `README.md` (Create / Modify)

* **Type / Scope**: Automated Test Suite & Documentation
* **Proposed Changes**:
  * **Test Infrastructure**: Create `conftest.py`, `integration/conftest.py` (Testcontainers PostgreSQL + Alembic setup), and shared `fixtures/` inside relocated `backend/tests/` (strictly typed to pass `pyrefly check`).
  * **Unit**: Framework-independent tests in `backend/tests/unit/` for `Money`, Hamilton remainder tie-breaking, hierarchy flattening, `Contract` balance invariants, and `MeasurementBulletin` state machine + SoD (happy and unhappy paths).
  * **Integration**: Async SQLAlchemy + PostgreSQL tests in `backend/tests/integration/` verifying `SELECT ... FOR UPDATE` lock ordering, concurrent submission/approval races, `CHECK` constraints, Materialized Path subtree queries, and Alembic migrations.
  * **API**: FastAPI `TestClient`/httpx tests in `backend/tests/api/` verifying RBAC `403`, SoD `403`, `409 Conflict` balance/transition errors, CUJ 6 hierarchy rules, and sanitized error envelopes.
  * **E2E**: Playwright tests in `frontend/tests/e2e/` covering CUJs 1–6 through Next.js BFF to PostgreSQL.
  * **Docs**: Update `README.md` with local setup, `uv`/Docker commands, migrations, and verification instructions per `AGENTS.md` §46.

### Verification Plan

* **Backend Unit & API Tests**: `uv run pytest tests/unit tests/api` (inside `backend/`)
* **Backend Integration Tests**: `uv run pytest tests/integration` (inside `backend/`, against PostgreSQL container)
* **Formatting & Linting**: `uv run ruff format --check .` and `uv run ruff check .` (inside `backend/`)
* **Static Type Checking**: `uv run pyrefly check` and `uv run pyright` (inside `backend/`)
* **Frontend Type Check & Build**: `npm run typecheck && npm run build` (inside `frontend/`)
* **E2E Verification**: `npx playwright test` (inside `frontend/`, against Docker Compose stack `compose.yml`)

--------------------------------------------------------------------------------

*Drafted with EGM*
