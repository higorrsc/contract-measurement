# Contract Measurement & Hierarchical Cost Allocation Platform

* **Author:** Higor Rodrigues dos Santos Cruz
* **Date:** 2026-12-18

## Overview

This greenfield project is a decoupled web application for managing contract measurements, approval workflows, and financial cost allocation across hierarchical organizational structures (cost centers). It uses a **FastAPI** backend (Python 3.15.3, `uv`, Clean Architecture/DDD per `AGENTS.md`, async SQLAlchemy, Alembic, Unit of Work) paired with a **Next.js** frontend for interactive measurement entry, hierarchical cost-center allocation, approvals, and native contract-health views.

Three roles operate the v1 system under fixed-role RBAC:

* **Operator**: Creates and submits measurement bulletins and draft allocations.
* **Approver**: Reviews submitted bulletins and approves or rejects them (cannot approve their own submissions).
* **Admin**: Manages master data (Suppliers, Contracts, Cost Centers).

## Analysis

A multi-lens review across architecture, domain modeling, operability, and scope minimization identified five core contradictions and four scope/operational risks that must be resolved before drafting the formal design.

### Core Contradictions & Recommended Patterns

1. **Approved Bulletin Immutability vs. Post-Approval Error Correction**
   * *Problem*: Once approved, a bulletin is immutable because approval triggers supplier invoice issuance. However, human measurement or allocation errors discovered after approval must still be correctable.
   * *Resolution (Append-Only Ledger)*: Never mutate or delete approved bulletins. Handle post-approval corrections through an explicit compensating **Adjustment / Reversal Bulletin** (credit/debit delta referencing the original approved bulletin ID). Read models aggregate base bulletins plus adjustments to compute net contract consumption.

2. **Arbitrary Hierarchy Depth vs. Deterministic Penny Allocation**
   * *Problem*: Rounding monetary splits at intermediate levels of a cost-center tree causes parent totals to diverge from the sum of their children.
   * *Resolution (Flatten-Then-Allocate)*: Flatten the hierarchical allocation weights down to leaf cost centers using exact rational or high-precision `Decimal` math *before* rounding. Execute a single **Largest-Remainder (Hamilton)** allocation pass at the leaf level with a deterministic tie-breaker (such as ascending `cost_center_id`), then roll up leaf amounts bottom-up.

3. **Concurrent Submissions/Approvals vs. Contract Balance Ceiling (TOCTOU)**
   * *Problem*: Checking remaining contract balance in application memory allows two concurrent requests on the same contract to both pass validation and over-commit the contract.
   * *Resolution (Per-Contract Serialization + Balance Reservation)*: Serialize balance-mutating transitions at the `Contract` aggregate boundary inside the Unit of Work (using `SELECT ... FOR UPDATE` on the contract row or optimistic version locking) paired with a database `CHECK (remaining_balance >= 0)` guard. Reserve balance when a bulletin moves to `SUBMITTED` and release it if `REJECTED` or `CANCELLED`.

4. **Rich Interactive UI vs. Lean Delivery & Zero Arithmetic Drift**
   * *Problem*: JavaScript `number` uses IEEE-754 floating-point math. Re-implementing remainder allocation in TypeScript creates drift risk against Python `Decimal` / integer minor units (`BIGINT` cents).
   * *Resolution (Server-Driven Preview + String/Minor-Unit API)*: Keep all monetary and allocation math strictly in Python Domain Services. Serialize money in OpenAPI/JSON as string-encoded decimals or integer minor units (never JSON floats), generate TypeScript types from OpenAPI, and expose a stateless `/preview-allocation` endpoint (debounced in Next.js) for live UI feedback.

5. **Mutable Master Data vs. Historical Audit Integrity**
   * *Problem*: Reparenting, renaming, or deactivating cost centers in the live tree would silently alter historical allocations if entries only join against live master data.
   * *Resolution (Immutable Snapshots)*: On bulletin approval, persist an immutable `AllocationSnapshot` freezing the cost-center IDs, hierarchy path, and exact allocated amounts. Disallow hard deletion of referenced cost centers (soft-deactivate only).

### Scope, Boundary & Operational Risks

* **Supplier Invoice Issuance vs. Deferred ERP**: Because v1 defers external ERP integrations and public APIs, "triggers supplier invoice issuance" must be scoped to creating an immutable internal `Invoice` record synchronously inside the approval Unit of Work transaction (with an idempotency key). Avoid building speculative event buses or background queues in v1.
* **Native Contract-Health Analytics**: Keep v1 analytics lean by backing contract-health views with read-only SQL views/CTEs behind a query port (showing Contract Value, Approved Total, Pending Reserved, Remaining Balance, % Consumed, and cost-center breakdown) rather than building a custom charting/forecasting engine.
* **Bulletin State Machine & Segregation of Duties**: Explicitly define states (`DRAFT -> SUBMITTED -> APPROVED -> COMPLETED`, with `SUBMITTED -> REJECTED -> DRAFT` and pre-approval `CANCELLED`) and enforce `approved_by != submitted_by` in the domain. Once `APPROVED`, a bulletin's values and allocations are strictly immutable; the only subsequent transition is `APPROVED -> COMPLETED` when the supplier invoice arrives.
* **Observability & Error Contracts**: Propagate `X-Request-ID` / W3C `traceparent` from Next.js through FastAPI and SQLAlchemy, log structured state transitions and `409 Conflict` / `403 Forbidden` events (redacting supplier PII and auth tokens), return sanitized error envelopes (`error_code`, `message`, `correlation_id`), and expose `/health/live` and `/health/ready` probes.
* **Python 3.15.3 Compatibility & Repo Alignment**: `pyproject.toml` currently pins `requires-python = ">=3.15.3"` with `dependencies = []` and sets `testpaths = ["tests"]` while the existing empty directory is `test/`. Validate binary wheel availability for `fastapi`, `sqlalchemy[asyncio]`, `asyncpg`/`psycopg`, `pydantic-core`, and `alembic` on Python 3.15.3 early (keeping 3.13/3.14 LTS as a documented fallback if C/Rust extensions fail to build), and align `test/` vs `tests/`.

## Goals vs. Non-Goals

* **In-Scope Goals (v1):**
  * Master data management for Suppliers, Contracts, and Hierarchical Cost Centers (soft-deactivation, cycle prevention).
  * Measurement Bulletin lifecycle (`DRAFT`, `SUBMITTED`, `APPROVED`, `COMPLETED`, `REJECTED`, `CANCELLED`) with Segregation of Duties and immutable approved snapshots.
  * Exact non-floating-point monetary arithmetic (`Decimal` / integer minor units) and deterministic Largest-Remainder cost allocation.
  * Atomic contract balance reservation/consumption with concurrency control.
  * Internal `Invoice` record creation upon bulletin approval.
  * Fixed-role RBAC (`Operator`, `Approver`, `Admin`).
  * Native contract-health ledger views in Next.js backed by read-only SQL views/CTEs.
* **Out-of-Scope Non-Goals (v1):**
  * External ERP or corporate data-source integrations.
  * Public third-party integration APIs.
  * External BI tools (Power BI, Metabase) and Streamlit dashboards (deferred to future phases).
  * Dynamic RBAC permission-builder UI or multi-currency conversion.
  * External supplier self-service portal.

## Alternatives Weighed

* **Django + Django Templates (Monolith)**: Rejected by author to better demonstrate decoupled fullstack architecture (API + SPA) and rich browser interactivity, and to avoid coupling domain logic to Django ORM/templates against `AGENTS.md` guidelines.
* **Django Rest Framework (DRF) + Next.js**: Rejected by author because using Django solely as a JSON API introduces synchronous ORM and serializer coupling that conflicts with `AGENTS.md` async SQLAlchemy and framework-independent DDD rules without leveraging Django Templates or Admin.
* **Client-side TypeScript Allocation Calculation**: Rejected because IEEE-754 floating-point arithmetic in JS/TS risks penny-rounding divergence from the Python backend.
* **Speculative Event Bus / Outbox Infrastructure in v1**: Rejected under YAGNI because external ERP integrations are deferred in v1; synchronous UoW internal `Invoice` creation suffices until an external target exists.

## Key Decisions & Staging for Next Steps

All key ideation decisions are resolved for `/egm-draft`:

1. **Balance Reservation Timing**: `SUBMITTED` bulletins soft-reserve contract balance (`reserved_balance`) without debiting `consumed_balance` until `APPROVED`. `REJECTED` or pre-approval `CANCELLED` transitions atomically release the reservation.
2. **Hierarchy Allocation Rule**: Cost centers support hierarchy; allocations target cost centers in the hierarchy, flattened to effective leaf weights before deterministic Largest-Remainder allocation and snapshotted (`AllocationSnapshot`) on approval.
3. **Strict Post-Approval Immutability**: All edits and cancellations must happen before `APPROVED`. Once `APPROVED`, values and allocations cannot be modified or cancelled; the only forward state transition is `APPROVED -> COMPLETED` when the supplier invoice arrives.
4. **Python 3.15.3 with 3.14.7 Fallback**: Target Python `3.15.3` as configured in `.tool-versions`; if any core dependency (`fastapi`, `sqlalchemy[asyncio]`, `asyncpg`/`psycopg`, `pydantic-core`, `alembic`) lacks wheels or fails to build on `3.15.3`, fall back to Python `3.14.7`.
