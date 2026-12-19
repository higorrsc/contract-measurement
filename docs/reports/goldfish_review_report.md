# Goldfish Review & Resolution Report (Stage 7)

* **Target Document:** `docs/designs/contract_measurement_platform.md`
* **Source Report:** `docs/reports/critic_report.md`
* **Date:** 2026-12-18

---

## Classification & Resolution Summary

| # | Finding | Severity | Classification | Resolution Applied |
| :--- | :--- | :--- | :--- | :--- |
| 1 | Undefined hierarchical flattening rules & in-flight mutation hazard | Blocker | `PROPOSE FIX` | Defined equal split across active descendant leaves (rejecting zero-active-leaf nodes) using unquantized `Decimal` ratios, and froze resolved leaf allocations at `SUBMITTED`. |
| 2 | Missing lock ordering & bulletin-level concurrency control | Blocker | `PROPOSE FIX` | Mandated canonical lock order (`Contract` `FOR UPDATE` -> `MeasurementBulletin` `FOR UPDATE` + status guard) for all transitions including `COMPLETED` and `Admin` contract edits; mapped DB constraint violations to `409 Conflict`. |
| 3 | Next.js BFF session lifecycle, JWT revocation & CSRF | Major | `PROPOSE FIX` | Clarified FastAPI issues short-lived JWTs (15 min) + refresh tokens stored in BFF `HttpOnly`, `SameSite=Lax` cookies; added `is_active`/`token_version` checks and `Origin`/`Host` verification on mutating BFF Route Handlers. |
| 4 | Incomplete `Idempotency-Key` vs. state guard | Major | `PROPOSE FIX` | Standardized on deterministic state-transition guards under `FOR UPDATE` (`409 Conflict` on duplicate/invalid transitions) + `UNIQUE (bulletin_id)` on `invoices`, removing ambiguous `Idempotency-Key` references. |
| 5 | `ltree` vs. `text_pattern_ops` & reparenting cycle race | Major | `PROPOSE FIX` | Committed to `TEXT` Materialized Path (`/` delimiter) with B-tree `text_pattern_ops` index and deterministic-order `FOR UPDATE` locking during reparenting. |
| 6 | Subtree analytics semantics after reparenting | Major | `PROPOSE FIX` | Clarified Contract-Health subtree rollups aggregate by frozen `allocation_snapshots.cost_center_path` (point-in-time historical view). |
| 7 | `pyproject.toml` `>=3.15.3` blocks `3.14.7` fallback | Major | `PROPOSE FIX` | Documented in Open Questions & Implementation Plan #1 that triggering the `3.14.7` fallback updates `requires-python` and tool targets in `pyproject.toml`. |
| 8 | Unassigned `audit_logs` & missing `Admin` CUJ | Major | `PROPOSE FIX` | Assigned `audit_logs` append-only port to `_shared` and added `CUJ 6: Administer Cost-Center Hierarchy & Master Data`. |
| 9 | Internal contradictions & style cleanups (money serialization, `AGENTS.md` §10.1 citation, terminology, role casing, adjectives) | Major / Nit | `PROPOSE FIX` | Aligned `Goals` to string-encoded decimals only; corrected `AGENTS.md` §10.1/§11 citation and removed subjective portfolio framing; standardized role casing (`OPERATOR`, `APPROVER`, `ADMIN`) and financial field names; replaced imprecise adjectives (`lean`, `native`, `decoupled`). |
