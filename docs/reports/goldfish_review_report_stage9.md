# Goldfish Review & Resolution Report (Stage 9)

* **Target Document:** `docs/designs/contract_measurement_platform.md`
* **Source Report:** `docs/reports/implementation_readiness_report.md`
* **Date:** 2026-12-18

---

## Classification & Resolution Summary

| # | Finding | Severity | Classification | Resolution Applied |
| :--- | :--- | :--- | :--- | :--- |
| 1 | `pyproject.toml` `--reuse-db` flag breaks `pytest` | Blocker | `PROPOSE FIX` | Explicitly required removing `--reuse-db`, setting `asyncio_mode = "auto"`, and removing unused `[tool.mypy]` in Item 1. |
| 2 | Contradictory `CostCenter` soft-deactivation vs. hard-delete | Blocker | `PROPOSE FIX` | Aligned Item 5: `is_active = false` permitted on referenced nodes; `DELETE` returns `409 Conflict` if referenced; deterministic `FOR UPDATE` reparenting. |
| 3 | Missing `MeasurementBulletin` endpoints & `SUBMITTED` edit semantics | Blocker | `PROPOSE FIX` | Enumerated all `/api/v1/bulletins` routes, roles, and schemas; clarified `DRAFT`-only edits (must reject/reopen or cancel `SUBMITTED` to edit) and `bulletin_allocations` persistence. |
| 4 | Unaligned `Idempotency-Key` in Items 8 & 12 | Blocker | `PROPOSE FIX` | Removed residual `Idempotency-Key` references in Items 8 & 12 to match Technical Plan §4 (`FOR UPDATE` preconditions + `UNIQUE (bulletin_id)`). |
| 5 | Missing `/api/v1/contracts` endpoints & `ADMIN` edit invariant | Blocker | `PROPOSE FIX` | Enumerated `/api/v1/contracts` routes, fields, and `new_total_value >= reserved_balance + consumed_balance` invariant. |
| 6 | Missing `/api/v1/auth/refresh`, `/logout`, `User` fields & JWT claims | Blocker | `PROPOSE FIX` | Added refresh/logout routes, `User` fields (`is_active`, `token_version`), and JWT claim structure to Item 4. |
| 7 | `GET /api/v1/suppliers` & `/cost-centers` over-restricted to `ADMIN` | Major | `PROPOSE FIX` | Opened `GET` endpoints to all authenticated roles; kept `POST`/`PATCH`/`DELETE`/`reparent` restricted to `ADMIN`. |
| 8 | Missing `AuditLogPort` / `events.py` mismatch & missing `SqlAlchemyUnitOfWork` / `Settings` / `alembic.ini` | Major | `PROPOSE FIX` | Removed unused `events.py`; added `AuditLogPort`, `Settings`, `SqlAlchemyUnitOfWork`, `alembic.ini`, and explicit relational schema in Item 10. |
| 9 | Missing `application/` layer in `allocation/` & duplicate-leaf rule | Major | `PROPOSE FIX` | Added `PreviewAllocationUseCase`, classified `AllocationSnapshot` as an entity, and specified duplicate-leaf summation + zero-active-leaf rejection. |
| 10 | `consumed_pct` mismatch, analytics endpoints, `frontend/` BFF/pages/scripts, `conftest.py`, `3.14.7` fallback targets | Major / Nit | `PROPOSE FIX` | Standardized `consumed_percentage`, added `/api/v1/analytics/cost-centers`, enumerated `.env.example`, `frontend/` BFF/pages/`typecheck` script, `conftest.py`, `README.md`, CUJ 6 tests, and Playwright working directory. |
