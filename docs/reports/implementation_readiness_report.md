# Stage 9: Implementation Readiness Test Report

* **Target Document:** `docs/designs/contract_measurement_platform.md` (DetailedRange: Lines 196–275)
* **Reviewers:** `egm-implementation-readiness`, `egm-codebase-details`, `egm-style`
* **Date:** 2026-12-18

**Verdict:** **NOT READY FOR IMPLEMENTATION** — Multiple blockers and missing implementation contracts must be resolved before coding.

---

## Part 1: Implementation Readiness Findings (`egm-implementation-readiness`)

### Blockers

1. **Contradictory `CostCenter` Soft-Deactivation Rule** (Item 5, Line 223 vs. Lines 88 & 124): Line 223 says `"soft-deactivation guards when referenced by bulletins"`, contradicting Lines 88 & 124 where `is_active = false` is allowed on referenced nodes while hard deletion (`DELETE`) returns `409 Conflict`.
2. **Missing `MeasurementBulletin` Edit/Lifecycle Endpoints & `SUBMITTED` Edit Semantics** (Item 8, Line 238 vs. Lines 15 & 125): HTTP methods, sub-routes, schemas, and whether `SUBMITTED` bulletins allow amount/allocation edits (or require `REJECTED -> DRAFT` / `CANCELLED` first) are unspecified.
3. **Unspecified `Idempotency-Key` Persistence & Conflict Behavior** (Item 8, Line 238 & Item 10, Line 248): Item 8 mentions `Idempotency-Key` without defining storage, TTL, or conflict rules (and contradicts Technical Plan §4 Line 142).
4. **Missing `Contract` API Endpoints & `ADMIN` Edit Invariants** (Item 6, Lines 225–228 vs. Lines 86–88 & 141): Zero `/api/v1/contracts` routes or `ADMIN` update invariants (`new_total_value >= reserved_balance + consumed_balance`) are defined.
5. **Missing Auth Refresh, Logout, and User Management Endpoints/Schemas** (Item 4, Lines 215–218 vs. Line 96): `POST /api/v1/auth/refresh`, `POST /api/v1/auth/logout`, `User` fields, and JWT claims (`sub`, `role`, `token_version`, `type`, `exp`) are missing.
6. **Broken `pytest` Configuration in `pyproject.toml` (`--reuse-db`)** (Item 1, Line 203 & Verification Plan, Lines 266–267 vs. `pyproject.toml` Line 122): `--reuse-db` is a `pytest-django` flag and will fail immediately without removing it.

### Majors

1. **Missing Relational Database Schema in Item 10** (Lines 245–248): Table names, columns, types, FKs, `UNIQUE`/`CHECK` constraints, indexes, and concrete `SqlAlchemyUnitOfWork` file path are unspecified.
2. **Unspecified `AuditLogPort` and `_shared/domain/events.py` Contracts** (Item 3, Lines 210–213): `events.py` is listed without purpose and `AuditLogPort` is missing from Item 3.
3. **Missing `Supplier` & `CostCenter` Endpoints, RBAC Read Rules, and Schemas** (Item 5, Lines 220–223): Restricting `GET` to `ADMIN` would block `OPERATOR`s from listing active suppliers/cost centers; reparent route and DTOs are omitted.
4. **Incomplete `POST /api/v1/allocations/preview` Contract & Duplicate-Leaf Rule** (Item 7, Lines 230–233): Request/response schemas, allowed roles, duplicate-leaf aggregation (parent + descendant in same bulletin), and UUID string tie-breaker ordering are omitted.
5. **Incomplete Analytics Endpoint & Subtree Rollup Contract** (Item 9, Lines 240–243): Missing cost-center rollup endpoint/nested schema and `consumed_percentage` rounding/serialization.
6. **Unspecified Environment Variables, `Settings` Location, and Next.js BFF/UI Structure** (Item 2, Line 208 & Item 11, Lines 250–253): `.env.example` keys, `pydantic-settings` path, Next.js BFF routes, App Router pages, and `openapi-typescript` / `typecheck` scripts are omitted.

### Nits

1. **CUJ 6 Omitted from E2E Test Scope** (Item 12, Line 262).
2. **Unused `[tool.mypy]` Block in `pyproject.toml` & Missing `typecheck` Script Reference** (Verification Plan, Lines 269–270).

---

## Part 2: Codebase Details Findings (`egm-codebase-details`)

1. **[Blocker] `pyproject.toml` `[tool.pytest.ini_options]` contains `--reuse-db` without `pytest-django`** (Item 1 & Verification Plan vs. `pyproject.toml` Line 122): Must remove `--reuse-db` and set `asyncio_mode = "auto"` if needed.
2. **[Major] Python `3.14.7` fallback conflicts with `pyproject.toml`, `.tool-versions`, `.python-version`, and `uv.lock`** (Item 1, Line 203): Triggering fallback requires updating `requires-python` and all tool versions (`pyrefly`, `mypy`, `ruff`, `pyright`), `.python-version`, `.tool-versions`, and `uv.lock`.
3. **[Major] Missing `application/` layer in `backend/src/allocation/`** (Item 7, Lines 230–233 vs. `AGENTS.md` §§2, 5, 12): Must add `application/use_cases.py` (`PreviewAllocationUseCase`) so `presentation/router.py` does not call domain services/repositories directly.
4. **[Major] Missing concrete `SqlAlchemyUnitOfWork`, centralized `pydantic-settings`, and `backend/alembic.ini`** (Items 3 & 10 vs. `AGENTS.md` §§7, 10.2).
5. **[Major] Missing `conftest.py` / test infrastructure in Item 12** (Item 12 vs. `AGENTS.md` §§23, 24, 27 & `pyproject.toml` Line 28): Include `tests/conftest.py`, `tests/integration/conftest.py`, and note strict Pyrefly typing on tests.
6. **[Nit] `backend/tests/` action tag overlap & missing `README.md` update** (`AGENTS.md` §46).

---

## Part 3: Style Findings (`egm-style`)

1. **[Blocker] Contradiction on `CostCenter` soft-deactivation vs. hard-deletion** (Item 5, Line 223).
2. **[Blocker] `pytest` configuration failure on relocation (`--reuse-db`)** (Item 1, Line 203).
3. **[Major] Endpoint RBAC over-restriction blocks `OPERATOR` and `APPROVER` workflows** (Item 5, Line 223).
4. **[Major] Missing `AuditLogPort` and unexplained `events.py` in `_shared`** (Item 3, Lines 210 & 213).
5. **[Major] Omitted refresh token flow and `is_active`/`token_version` checks in `access`** (Item 4, Line 218).
6. **[Major] Ungrounded `Idempotency-Key` requirement in `measurement`** (Item 8, Line 238 & Item 12, Line 261).
7. **[Major] Field name mismatch: `consumed_pct` vs. `consumed_percentage`** (Item 9, Line 243).
8. **[Major] Ambiguous model classification (`AllocationSnapshot value/entity model`) and missing zero-active-leaf rule** (Item 7, Line 233).
9. **[Major] Omitted BFF CSRF (`Origin`/`Host`) check in `frontend/`** (Item 11, Line 253).
10. **[Major] CUJ 6 gap in E2E / API test scope** (Item 12, Lines 261–262).
11. **[Nit] Missing working directory for Playwright command** (Verification Plan, Line 271).
12. **[Nit] Casing inconsistency (`ASDF` vs. `asdf`)** (Item 1, Line 203).
