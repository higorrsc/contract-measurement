# Stage 5 — Initial Zoom Out & Inventive Catalyst Report

* **Target:** `docs/designs/frontend_phase2_ui.md`
* **Date:** 2026-12-19

---

## Zoom-Out Review (`egm-zoom-out`)

### 🔴 Blocker
1. **Inviable / Contradictory Backend E2E Seed Strategy (`sqlite+aiosqlite:///:memory:`):** `backend/pyproject.toml` does not declare `aiosqlite` (uses `asyncpg` and `testcontainers`), and `backend/src/main.py` (`create_app`) wires `create_engine` directly without SQLite `StaticPool`. Introducing a custom SQLite-in-memory entrypoint in `backend/` contradicts the Non-Goal (*no backend changes*) and risks SQL dialect/pooling failures in `analytics/infrastructure/sql_views.py`.
   * *Simpler Alternative:* Reuse the existing PostgreSQL + `compose.yml` / `testcontainers` stack or seed against the standard `DATABASE_URL`.

### 🟡 Major
2. **YAGNI Violation (`lineItemsSlot` & Decoupled View-Models):** `Non-Goals` defers service line items to Phase 3, yet the design introduces `lineItemsSlot?: React.ReactNode`, view-model translation layers, and unit tests for `lineItemsSlot`. Adding a prop when Phase 3 requirements are known is trivial; building speculative slots today adds boilerplate.
3. **Duplicated UI & Contradictory Layout Model for Responsive Views:** Mandating dual JSX rendering (`Table` on `md+` and stacked `Card`s on `<768px`) across all financial views plus two tree UIs in `CostCenterTree` doubles markup and test surface. Additionally, `/contracts` is specified as both `ContractHealthCard` and dual `Table` + `Card`.
4. **Heavy Two-Layer Test Infrastructure for a 5-Page CRUD UI:** Running 6 mocked component test files alongside 3 Playwright E2E specs and a custom seed runner creates duplicate coverage overhead.

### 🟢 Nit
5. **Unused `tabs` Primitive & Over-Fragmented `contract-metrics.ts`:** `tabs` is installed via `shadcn` without any page specifying tabs; `contract-metrics.ts` is trivial enough to live in `utils.ts` or the component.
6. **Altitude Drops in `Detailed Implementation Plan §3`:** Enumerating all 14 CLI-generated `shadcn/ui` files one by one adds noise when `npx shadcn@latest add ...` already lists them.

---

## Inventive Catalyst Review (`egm-inventive-catalyst`)

### 🟡 Major
1. **Shared In-Memory DB State vs. E2E Test Isolation (`Technical Plan §7.2` & `seed_e2e.py`):** Three mutating Playwright specs against one long-lived in-memory DB create order-dependent flakiness. *Pattern (Cheap Dispensables + Segmentation):* Isolate state via `E2E_MODE`-gated reset/re-seed or per-worker ephemeral databases.
2. **Passive `apiClient` vs. Centralized `401`/`403` Handling (`AppShell` & `client.ts`):** Without centralized response interception, every domain component must duplicate `401`/`403` handling. *Pattern (Extraction + Inversion):* Subscribe `onUnauthorized` / `onForbidden` callbacks from `SessionContext` into `apiClient`.

### 🟢 Nit
3. **Dual Responsive Rendering vs. Single Dialog/State Controller:** Duplicating `Table` and `Card` markup risks double-mounted dialogs and ambiguous DOM queries. *Pattern (Extraction + Segmentation):* Lift `Dialog`s and mutation state above the responsive layout branches.
