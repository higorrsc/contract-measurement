# Stage 8: Intermediate Zoom Out Review Report

* **Target Document:** `docs/designs/contract_measurement_platform.md` (Lines 1–275)
* **Reviewer:** `egm-zoom-out`
* **Date:** 2026-12-18

---

## Summary of Post-Stage 5/6/7 Changes

Several Stage 5 issues were cleanly resolved in the updated document: `ltree` ambiguity was removed in favor of `TEXT` Materialized Path with `text_pattern_ops`, the `SUBMITTED -> APPROVED` reparenting TOCTOU window was closed by freezing leaf allocations on `SUBMITTED`, `CostCenter` soft-deactivation vs. hard-delete rules were clarified, `token_version`/`is_active` and `Origin`/`Host` CSRF checks were added, and `pyproject.toml` fallback instructions for Python `3.15.3` -> `3.14.7` were documented.

However, two Stage 5 items were only partially propagated—leaving direct contradictions in the **Detailed Implementation Plan**—and several core Stage 5 YAGNI items remain unresolved.

---

## Findings

### 1. [Major] Unpropagated `Idempotency-Key` Contradiction Between Technical Plan §4 and Implementation Plan §§8, 10, 12

* **Section / Line:** Technical Plan §4 (Line 142) vs. Detailed Implementation Plan §8 (Line 238), §10 (Line 248), §12 (Line 261)
* **Description:** Technical Plan §4 dropped `Idempotency-Key` in favor of `FOR UPDATE` status preconditions (`409 Conflict`) and `UNIQUE (bulletin_id)` on `invoices`, but Implementation Plan §8 still lists `Idempotency-Key support` and §12 still plans `idempotency` API tests.
* **Recommendation:** Remove `Idempotency-Key support` from Implementation Plan §8 and `idempotency` from §12 to match Technical Plan §4.

### 2. [Major] Unpropagated Speculative `events.py` in Implementation Plan §3

* **Section / Line:** Technical Plan §2 (`_shared`, Line 120), Alternative D (Lines 173–177) vs. Detailed Implementation Plan §3 (Line 210)
* **Description:** `backend/src/_shared/domain/events.py` remains in Implementation Plan §3 even though Technical Plan §2 no longer lists domain events and Alternative D rejects an event bus/outbox in v1.
* **Recommendation:** Remove `events.py` from Implementation Plan §3.

### 3. [Major] Unresolved Stage 5 YAGNI: Premature OpenTelemetry SDK & `traceparent` Without a Collector

* **Section / Line:** Technical Plan §1 & §5 (Lines 96, 104, 147), NFRs (Line 191), Implementation Plan §1 & §11 (Lines 203, 253)
* **Description:** `opentelemetry-api`, `opentelemetry-sdk`, and W3C `traceparent` propagation remain in the design and `backend/pyproject.toml` dependency plan, even though `compose.yml` includes no OTLP collector or tracing backend.
* **Recommendation:** Drop `opentelemetry-api`, `opentelemetry-sdk`, and `traceparent` in v1; keep lightweight `X-Request-ID` correlation middleware with structured JSON logging.

### 4. [Major] Unresolved Stage 5 YAGNI: 8 Bounded Contexts & Dual-Layer Auth Complexity (Plus Missing Refresh Endpoint in Plan §4)

* **Section / Line:** Technical Plan §§1–2 (Lines 96, 116–127), Implementation Plan §§3–9, §11 (Lines 210–243, 253)
* **Description:** The design retains 8 separate bounded contexts for a ~6–7 entity v1 app. Additionally, Technical Plan §1 specifies FastAPI refresh tokens alongside 15-minute access JWTs, but Implementation Plan §4 only lists `POST /api/v1/auth/token` and `GET /api/v1/auth/me`—omitting any refresh endpoint.
* **Recommendation:** Consolidate into 3–4 cohesive modules (`_shared`, `access`, `contracts`, `measurements`), and either simplify auth to a single cookie/session boundary or explicitly add `POST /api/v1/auth/refresh` to Implementation Plan §4.

### 5. [Major] Unresolved Stage 5 YAGNI: Raw PostgreSQL Views in Alembic for v1 Analytics

* **Section / Line:** Goals (Line 37), CUJ 5 (Line 82), Technical Plan §2 (Line 127), Implementation Plan §§9–10 (Lines 240–248)
* **Description:** Implementation Plan §§9–10 still mandate raw PostgreSQL views inside Alembic migrations (`infrastructure/sql_views.py`) instead of standard async SQLAlchemy `select()` / CTE queries.
* **Recommendation:** Replace Alembic-managed SQL views with standard async SQLAlchemy `select()` / CTE queries in `analytics`.

### 6. [Nit] Write-Only `audit_logs` in v1 & Unspecified Persistence for Frozen `SUBMITTED` Allocations

* **Section / Line:** Technical Plan §§2–4 (Lines 120, 137, 143), Implementation Plan §§7–8, §10 (Lines 230–238, 248)
* **Description:** `audit_logs` still has no Goal, CUJ, or read endpoint in v1. Separately, Implementation Plan §§7–8 do not mention persisting the pre-approval frozen leaf allocation lines on `SUBMITTED` prior to `allocation_snapshots`.
* **Recommendation:** Defer `audit_logs` / `AuditLogPort` until an audit-viewer requirement exists, and note in Implementation Plan §8 that `SUBMITTED` persists the frozen leaf allocation lines on the bulletin.

### 7. [Nit] Redundant Static Type Checkers (`pyrefly` + `pyright`) in Verification Plan

* **Section / Line:** Verification Plan (Line 269), `pyproject.toml` (Lines 15–16, 26–61, 147–152)
* **Description:** `AGENTS.md` (§§30, 33) specifies `Ruff`, `Pyrefly`, and `Pytest`, while Verification Plan runs both `uv run pyrefly check` and `uv run pyright`.
* **Recommendation:** Standardize on `pyrefly` per `AGENTS.md` and remove unused `[tool.mypy]` configuration from `pyproject.toml`.
