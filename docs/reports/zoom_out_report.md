# Stage 5: Initial Zoom Out Review Report

* **Target Document:** `docs/designs/contract_measurement_platform.md`
* **Reviewers:** `egm-zoom-out`, `egm-inventive-catalyst`
* **Date:** 2026-12-18

---

## Part 1: Zoom-Out Architect Findings (`egm-zoom-out`)

Overall, the core domain design (exact `Decimal` + Hamilton Largest-Remainder allocation, `SELECT ... FOR UPDATE` contract balance reservations, `AllocationSnapshot` immutability, and single-source-of-truth preview endpoint) aligns with the problem statement and `AGENTS.md`. However, the surrounding application and infrastructure design introduces several YAGNI and over-engineering risks for v1.

### 1. [Major] Dual-Layer Auth & BFF Complexity

* **Section / Lines:** Technical Plan §1, NFRs, Implementation Plan §§4 & 11 (Lines 86–108, 183, 212, 244–247)
* **Description:** Introducing *both* Next.js BFF `HttpOnly` session cookies and FastAPI JWT issuance/verification duplicates auth state and session handling across two runtimes.
* **Recommendation:** Use a single auth boundary: have FastAPI set the `HttpOnly`, `SameSite=Lax` cookie directly, and use Next.js `rewrites` (or a reverse proxy) to forward `/api/*` requests to FastAPI.

### 2. [Major] Premature Bounded-Context Fragmentation (8 Contexts for v1)

* **Section / Lines:** Technical Plan §2, Implementation Plan §§3–9 (Lines 110–122, 204–237)
* **Description:** Splitting a ~6–7 entity v1 application into 8 separate bounded contexts (`_shared`, `access`, `vendor`, `contract`, `cost_center`, `measurement`, `allocation`, `analytics`) creates heavy boilerplate and awkward cross-context coupling (`AGENTS.md` §1.1 warns against unnecessary abstractions).
* **Recommendation:** Consolidate into 3–4 cohesive modules (e.g., `_shared`, `access`, `contracts` [suppliers, contracts, cost centers], and `measurements` [bulletins, allocation math/snapshots, contract-health queries]) while preserving Clean Architecture layer boundaries.

### 3. [Major] Redundant `Idempotency-Key` Infrastructure

* **Section / Lines:** Technical Plan §4, NFRs, Implementation Plan §§8 & 12 (Lines 136, 184, 232, 255)
* **Description:** Adding `Idempotency-Key` handling to `/api/v1/bulletins` transitions is YAGNI when every transition is already guarded by `SELECT ... FOR UPDATE` state checks and DB `UNIQUE` constraints.
* **Recommendation:** Rely on `SELECT ... FOR UPDATE` state-transition guards (`409 Conflict` on invalid/duplicate transitions) and DB `UNIQUE` constraints; defer `Idempotency-Key` infrastructure until external integrations require it.

### 4. [Major] Premature Observability Stack (OpenTelemetry SDK & `traceparent`)

* **Section / Lines:** Technical Plan §1 & §5, NFRs, Implementation Plan §1 (Lines 90, 98, 141, 185, 197)
* **Description:** Adding `opentelemetry-api`, `opentelemetry-sdk`, and W3C `traceparent` propagation is premature for a v1 single-backend, single-database app with no trace collector in scope.
* **Recommendation:** Use lightweight `X-Request-ID` correlation middleware with structured JSON logging in v1.

### 5. [Major] Raw PostgreSQL Views in Alembic & `ltree` Extension Ambiguity

* **Section / Lines:** Goals, CUJ 5, Technical Plan §§2–3, Implementation Plan §§5, 9, 10 (Lines 37, 82, 118, 121, 126, 234–237, 242)
* **Description:** Raw SQL Views in Alembic add migration friction when `contracts` already stores balances and `allocation_snapshots` can be queried with standard SQLAlchemy `select()`. Mentioning `ltree` alongside `TEXT` `path` adds extension setup and label-character constraints for no v1 gain.
* **Recommendation:** Use standard async SQLAlchemy `select()` statements for `analytics`, and standardize on a plain `TEXT`/`VARCHAR` Materialized Path with a B-tree `text_pattern_ops` index.

### 6. [Nit] Speculative `_shared/domain/events.py`

* **Section / Lines:** Implementation Plan §3 (Line 204)
* **Description:** Plans `events.py` even though Alternative D explicitly rejects an event bus/outbox in v1 and no domain events are wired.
* **Recommendation:** Remove `events.py` from the v1 file plan.

### 7. [Nit] Under-Specified `audit_logs` & Potentially Redundant `Invoice` Table

* **Section / Lines:** Goals, CUJs 2 & 4, Technical Plan §4, Implementation Plan §§8 & 10 (Lines 34, 64, 74, 137, 232, 242)
* **Description:** `audit_logs` has no Goal, CUJ, or read endpoint in v1; `Invoice` (`PENDING_RECEIPT -> RECEIVED`) mirrors `APPROVED -> COMPLETED` 1:1.
* **Recommendation:** Defer `audit_logs` until an audit-viewer requirement exists, and consider storing `invoice_reference` / `invoice_received_at` directly on `MeasurementBulletin` unless 1-to-many invoices are needed.

### 8. [Nit] CostCenter Reparenting & Python `3.15.3` Wheel Risk

* **Section / Lines:** Overview, Open Questions, Technical Plan §3, Implementation Plan §§1 & 5 (Lines 11, 50, 126, 186, 197, 217)
* **Description:** Live `CostCenter` reparenting adds subtree-locking complexity for a rare admin operation, and Python `3.15.3` carries unverified wheel risk.
* **Recommendation:** Defer `CostCenter` reparenting to post-v1 (create, rename, soft-deactivate in v1), and start on `3.14.7` or `3.13`.

---

## Part 2: Inventive Catalyst Findings (`egm-inventive-catalyst`)

### 1. [Major] Lock-Ordering & Cross-Table Contention Between Contract Balance Locks and Cost-Center Reparenting

* **Section / Line:** Technical Plan §3 (line 126), §4 (lines 135–137); Implementation Plan #5 & #6 (lines 217, 222)
* **Contradiction / Risk:** Locking `contracts` alone leaves a TOCTOU window if an `Admin` reparents a `CostCenter` between `SUBMITTED` and `APPROVED`, causing `allocation_snapshots` to freeze a different path than what was submitted/reviewed.
* **Inventive Resolution (Preliminary Action + Segmentation):** Compute and freeze the flattened leaf allocation + `cost_center_path` at `SUBMITTED` time (or record `cost_center.hierarchy_version` on submission), and enforce canonical lock ordering (`contracts` → `measurement_bulletins`).

### 2. [Major] Unspecified `idempotency_keys` Persistence vs. State-Guard Conflict Ambiguity

* **Section / Line:** Technical Plan §4 (line 136); NFRs (line 184); Implementation Plan #8 & #10 (lines 232, 242)
* **Contradiction / Risk:** Line 136 mentions `Idempotency-Key`, but Implementation Plan #10 defines no `idempotency_records` table; relying solely on state guards returns `409 Conflict` on safe network retries instead of replaying the original response.
* **Inventive Resolution:** Either add an explicit `idempotency_records` table in the same `UnitOfWork` transaction (replaying stored responses) or explicitly drop `Idempotency-Key` in favor of state guards + client-visible conflict handling.

### 3. [Major] Tight Imperative Coupling of `audit_logs` & Cross-Context Side Effects in `measurement` Use Cases

* **Section / Line:** Technical Plan §2 (lines 110–121), §4 (line 137); Implementation Plan #3, #8, #10 (lines 204, 232, 242)
* **Contradiction / Risk:** `measurement` use cases risk becoming god-orchestrators directly coupled to `contract`, `allocation`, `invoice`, and `audit_logs` persistence; `events.py` is listed in Implementation Plan #3 but never wired.
* **Inventive Resolution (Inversion + Intermediary):** Either dispatch synchronous in-process `DomainEvent` handlers inside `UnitOfWork.commit()`, or consolidate tightly coupled contexts per `egm-zoom-out` Finding #2.

### 4. [Nit] Interactive Preview Latency & Out-of-Order Race in Debounced `POST /api/v1/allocations/preview`

* **Section / Line:** Technical Plan §3 (line 130); Alternatives Considered — Alternative C (lines 161–165); Implementation Plan #7 & #11 (lines 227, 247)
* **Contradiction / Risk:** Every debounced edit hits PostgreSQL for the `CostCenter` tree, and slow responses can arrive out of order in the browser.
* **Inventive Resolution:** Cache active `CostCenter` hierarchy in-process (invalidated on mutation) and use `AbortController` / monotonic sequence IDs in Next.js.

### 5. [Major] Unverified `Python >=3.15.3` Hard Pin in `pyproject.toml` vs. Documented `3.14.7` Fallback

* **Section / Line:** Overview (line 11); Open Questions (line 50); NFRs (line 186); Implementation Plan #1 (line 197); `pyproject.toml` (lines 9, 27, 46, 69, 150)
* **Contradiction / Risk:** `requires-python = ">=3.15.3"` in `pyproject.toml` actively blocks the documented `3.14.7` fallback if any dependency lacks `3.15.3` wheels.
* **Inventive Resolution:** Verify `uv lock` on `3.15.3` as a Phase 0 gate, and lower the floor in `pyproject.toml` to `>=3.14.7` so fallback works cleanly if needed.

### 6. [Nit] Unspecified Session/JWT Revocation Boundary in Next.js BFF

* **Section / Line:** Technical Plan §1 (lines 90–98); Implementation Plan #4 (line 212)
* **Contradiction / Risk:** No JWT TTL, refresh rotation, or immediate revocation mechanism is defined when an `Approver` or `Admin` is deactivated.
* **Inventive Resolution:** Specify short-lived tokens with `token_version` / `is_active` check on `access`.
