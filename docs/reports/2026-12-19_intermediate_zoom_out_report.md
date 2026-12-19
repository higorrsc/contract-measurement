# Stage 8 — Intermediate Zoom Out Report

* **Target:** `docs/designs/frontend_phase2_ui.md`
* **Date:** 2026-12-19

---

### 🔴 Blocker
1. **Unfeasible & Contradictory In-Memory SQLite E2E Strategy:** `backend/pyproject.toml` has no `aiosqlite` dependency (uses `asyncpg` and `testcontainers`), SQLite `:memory:` cannot be shared across separate seed and Uvicorn processes without `StaticPool`, PostgreSQL views (`analytics/infrastructure/sql_views.py`) and column types (`JSONB`, `UUID`) are incompatible with SQLite, and introducing a custom SQLite backend runtime violates `Non-Goals` (*no backend changes*).
   * *Required Mitigation:* Drop `sqlite+aiosqlite:///:memory:` and `seed_e2e.py` in-memory wiring. Reuse the existing PostgreSQL stack (`compose.yml` / `DATABASE_URL`) with an idempotent seed/reset step before E2E specs.

### 🟡 Major
2. **YAGNI Violations & Speculative Abstractions:** `lineItemsSlot?`, decoupled view-model translation layers, and `lineItemsSlot` unit tests are speculative for Phase 3 (`Non-Goals` defers service lines). Additionally, `tabs` is unused and `contract-metrics.ts` is over-fragmented.
3. **Dual Responsive Rendering Complexity & Hydration/ID Hazards:** Rendering dual `Table` and `Card` DOM trees across all views doubles markup and risks duplicate `Label`/`htmlFor` IDs, Playwright strict-locator ambiguity, and SSR hydration mismatches. Lift `Dialog`s/forms outside responsive branches and limit dual rendering to dense action queues.
4. **Heavy Two-Layer Test Overhead & Unaligned Tooling:** Remove `MSW` mention (standardize on `apiClient` mocks), focus unit tests on pure logic and high-risk interactive flows (`BulletinForm`, `ApprovalQueue`), and let Playwright cover end-to-end CRUD/navigation.
5. **Essential Mitigations from Comprehension & Critic Before Implementation:**
   - Add `ADMIN` role guard in `src/app/admin/layout.tsx` and centralize `401`/`403` handling via callbacks in `apiClient`.
   - Normalize `CostCenterResponse` (`id`) vs. `CostCenterRollupResponse` (`cost_center_id`) in `buildCostCenterTree`, add orphan/cycle guards, and filter self + descendants in `reparent` `Dialog`.
   - Guard `total_value <= 0` and clamp `consumed% + reserved%` to `100%` in `ContractHealthCard`, specifying BRL currency formatting.
   - Clarify `previewAllocations` API usage in `BulletinForm` and briefly define `consumed_balance` vs. `reserved_balance` vs. `available_balance`.
   - Add a React 19 / Next 16 / Tailwind v4 smoke check right after `npx shadcn@latest init` + `vitest` setup.

### 🟢 Nit
6. **Document Consistency & Altitude Cleanup:** Align architecture diagram names with target files, resolve `/admin` redirect hedge in `Technical Plan §4`, note existing `lint`/`typecheck` scripts in `package.json`, and collapse the 14-line CLI-generated `shadcn/ui` file list.
