# Consolidated Review Report — `docs/designs/frontend_phase2_ui.md`

* **Target Document:** [frontend_phase2_ui.md](file:///home/higorrsc/dev-disk/portfolio/contract-measurement/docs/designs/frontend_phase2_ui.md)
* **Date:** 2026-12-19
* **Stages Executed:** Stage 5 (Zoom Out + Inventive Catalyst), Stage 6 (Comprehension), Stage 7 (Critic: Design, Structural, Style), Stage 8 (Intermediate Zoom Out), Stage 9 (Implementation Readiness + Codebase Details + Style)

---

## Consolidated Action Items by Priority

### 🔴 Blockers (Must Fix Before Implementation)

1. **[B-1] Replace Infeasible In-Memory SQLite E2E Strategy with PostgreSQL + Deterministic Reset**
   * **Problem:** `backend/pyproject.toml` does not include `aiosqlite` (uses `asyncpg`), `backend/src/infrastructure/database/models/master_data.py` uses `postgresql.JSONB` / `postgresql.UUID`, `backend/src/analytics/infrastructure/sql_views.py` uses `CREATE OR REPLACE VIEW` (invalid in SQLite), and `backend/src/infrastructure/database/session.py` has no `StaticPool`. Furthermore, a separate seed process cannot populate an `:memory:` DB used by Uvicorn, and 3 mutating Playwright specs without state reset will flake.
   * **Action:** Remove `sqlite+aiosqlite:///:memory:` and the in-memory `seed_e2e.py` runner. Use the existing PostgreSQL stack (`compose.yml` / `DATABASE_URL`) with an idempotent seed/reset mechanism, exact test credentials (`ADMIN`, `OPERATOR`, `APPROVER`), and explicit `playwright.config.ts` `webServer` commands/ports/env vars.

---

### 🟡 Majors (Design Gaps, Scope Alignment & Contradictions)

2. **[M-1] Fix Missing ESLint Tooling in `Verification Plan` vs. `frontend/package.json`**
   * **Problem:** `frontend/package.json` defines `"lint": "eslint ."`, but `eslint`, `eslint-config-next`, and `eslint.config.*` are not installed in `frontend/` and are omitted from `package.json` modifications. `npm run lint` will fail.
   * **Action:** Add `eslint` + `eslint-config-next` + `eslint.config.mjs` to Target Files, or update `Verification Plan` to match the repository's actual lint setup.

3. **[M-2] Remove YAGNI Phase 3 Speculative Abstractions (`lineItemsSlot?`, View-Models, `tabs`, `contract-metrics.ts`)**
   * **Problem:** `Non-Goals` defers service line items to Phase 3, yet the design specifies `lineItemsSlot?: React.ReactNode`, unenumerated view-model adapters, and `lineItemsSlot` unit tests. `tabs` is installed unused, and `contract-metrics.ts` is trivial.
   * **Action:** Consume `schema.d.ts` / `client.ts` types directly, remove `lineItemsSlot?` and speculative view-models from Phase 2, drop `tabs` from `npx shadcn@latest add`, and fold progress/badge helpers into `src/lib/utils.ts` or `ContractHealthCard.tsx`.

4. **[M-3] Harden Dual Responsive Rendering (`Table` + `Card`) Against Duplicate IDs & Hydration Mismatches**
   * **Problem:** Mounting both `Table` and `Card` markup for interactive views duplicates `Label`/`htmlFor` IDs, breaks Playwright strict locators, and doubles JSX maintenance. `/contracts` also contradicts itself by specifying both `ContractHealthCard` and dual `Table` + `Card`.
   * **Action:** Lift all stateful `Dialog`s (`RejectDialog`, `CompleteDialog`, edit/reparent) and forms above responsive layout branches, use `ContractHealthCard` across all viewports on `/contracts`, and apply dual `Table`/`Card` rendering only where dense inline actions require it.

5. **[M-4] Specify RBAC Route Guarding & Centralize `401` / `403` Handling**
   * **Problem:** `src/app/admin/layout.tsx` does not guard against non-`ADMIN` direct navigation before mounting managers, `AppShell` navigation rules per role (`OPERATOR`, `APPROVER`, `ADMIN`) are undocumented, and `401`/`403` handling is not centralized in `apiClient`.
   * **Action:** Document the role-to-route access matrix, add a `RoleGuard` in `src/app/admin/layout.tsx` waiting on `SessionContext`, and centralize `401`/`403` callbacks (`onUnauthorized`, `onForbidden`) in `src/lib/api/client.ts`.

6. **[M-5] Define `CostCenterTree` Data Contract, Cycle/Orphan Guards & `reparent` Constraints**
   * **Problem:** `buildCostCenterTree` lacks TypeScript input/output interfaces (`CostCenter.id` vs. `CostCenterRollup.cost_center_id`), comparator (`path` vs. `code`), orphan-node fallback, and cycle protection. The `reparent` `Dialog` does not filter out self + descendants, and mobile `path` chips lack truncation rules.
   * **Action:** Define `CostCenterNodeInput` / `CostCenterTreeNode`, orphan-to-root fallback, visited-set cycle guard, descendant exclusion in `reparent`, and `truncate` for mobile `path` chips.

7. **[M-6] Define `ContractHealthCard` Edge-Case Math, Currency Format & Domain Terms**
   * **Problem:** Missing `total_value <= 0` guard, stacked bar clamping (`consumed% + reserved% <= 100%`), BRL currency formatter spec (`utils.ts`), and brief definitions of `consumed_balance` vs. `reserved_balance` vs. `available_balance`.
   * **Action:** Specify `formatCurrencyBRL`, `formatDateBR`, zero-division/clamping rules, `Badge` variant mapping (`BulletinStatus`, `ContractStatus` with `string` fallback), and 1–2 sentence domain definitions.

8. **[M-7] Specify Domain Component Interfaces, Fetching Ownership, Validation & Empty/Error States**
   * **Problem:** Component props, `SessionContext` shape, `BulletinForm` debounce ms (calling `apiClient.previewAllocations`) and validation rules, confirmation dialogs vs. immediate actions, post-mutation `refetch()` pattern, and page-level empty/error states are left to the implementer.
   * **Action:** Add concise prop/context interfaces, state-sync pattern, validation rules, and empty/error state behaviors.

9. **[M-8] Align Component Test Scope, Drop `MSW` Drift & Add React 19 Smoke Check**
   * **Problem:** `Technical Plan §7.1` mentions `MSW` (omitted from `package.json`), `Verification Plan` claims component tests cover *"todos os componentes de domínio"* while omitting `BulletinList` and `AdminSubNav`, and React 19 / Next 16 / Tailwind v4 compatibility lacks an early smoke-check gate.
   * **Action:** Standardize on `apiClient` mocks (drop `MSW`), align the test list with `Verification Plan`, and add an early `shadcn@latest init` + `vitest` smoke check.

10. **[M-9] Resolve Internal Document Contradictions & Precision Mismatches**
    * **Problem:** Architecture diagram lists `ContractProgressBar`, `AllocationEditor`, `RejectDialog`, and `CompleteDialog` which are absent from Target Files; `Technical Plan §4` hedges on `/admin` redirect vs. hub while `Detailed Implementation Plan` commits to redirect; `Overview` claims *"responsividade completa"* without citing breakpoints.
    * **Action:** Align diagram names with Target Files, remove the `/admin` hub hedge and *"ou similar"* on `seed_e2e.py`, and calibrate breakpoint claims (`<768px`, `md+`, `<1024px`, `lg+`).

---

### 🟢 Nits (Polish & Formatting)

11. **[N-1]** Standardize horizontal dividers (`---`), `Rejected by author:` prefix on `Alternative C`, and colon placement inside/outside bold markers (`egm-structural`).
12. **[N-2]** Replace informal phrasing (*"HTML puro"*, *"Dinamismo"*, *"não quebrar links"*, *"plugar"*, *"preview debounced"*) and collapse the 14-line CLI-generated `shadcn/ui` file list (`egm-style`, `egm-zoom-out`).
13. **[N-3]** Expand acronyms (`BFF`, `CUJ`, `DTO`, `RBAC`) on first use, specify `shadcn/ui` base theme palette, `redirect()` vs. `router.replace()` in `admin/page.tsx`, and exact Playwright desktop/mobile viewport sizes (`egm-comprehension`, `egm-implementation-readiness`).

---

## Traceability Matrix

| Consolidated Item | Source Stage & Reviewer Findings |
| :--- | :--- |
| **[B-1] E2E PostgreSQL & Reset** | Stage 5 (`egm-zoom-out` #1, `egm-inventive-catalyst` #1), Stage 6 (#5), Stage 7 (`egm-design` #1, `egm-style` #4), Stage 8 (#1), Stage 9 (`egm-implementation-readiness` #1, `egm-codebase-details` #1) |
| **[M-1] ESLint Setup** | Stage 6 (#9), Stage 9 (`egm-codebase-details` #2, `egm-implementation-readiness` #7) |
| **[M-2] YAGNI Cleanup** | Stage 5 (`egm-zoom-out` #2, #5), Stage 6 (#6), Stage 8 (#2) |
| **[M-3] Dual Responsive Rendering** | Stage 5 (`egm-zoom-out` #3, `egm-inventive-catalyst` #3), Stage 7 (`egm-design` #2), Stage 8 (#3) |
| **[M-4] RBAC & `401`/`403` Auth** | Stage 5 (`egm-inventive-catalyst` #2), Stage 6 (#2, #8), Stage 7 (`egm-design` #4, #7), Stage 8 (#5.1) |
| **[M-5] `CostCenterTree` & `reparent`** | Stage 6 (#3), Stage 7 (`egm-design` #3), Stage 8 (#5.2), Stage 9 (`egm-implementation-readiness` #2) |
| **[M-6] `ContractHealthCard` & Formatters** | Stage 6 (#1), Stage 7 (`egm-design` #5), Stage 8 (#5.2, #5.3), Stage 9 (`egm-implementation-readiness` #3, #4, `egm-codebase-details` #3) |
| **[M-7] Component Props & States** | Stage 6 (#4), Stage 7 (`egm-design` #8), Stage 8 (#5.3), Stage 9 (`egm-implementation-readiness` #5, #6) |
| **[M-8] Test Scope & React 19 Check** | Stage 5 (`egm-zoom-out` #4), Stage 6 (#7), Stage 7 (`egm-design` #6), Stage 8 (#4, #5.4), Stage 9 (`egm-style` #1) |
| **[M-9] Doc Contradictions & Calibration** | Stage 7 (`egm-style` #1, #2, #3, #4), Stage 8 (#6) |
| **[N-1] Structural Symmetry** | Stage 7 (`egm-structural` #1, #2, #3) |
| **[N-2] Style & Altitude Polish** | Stage 5 (`egm-zoom-out` #6), Stage 7 (`egm-style` #5–#8), Stage 8 (#6), Stage 9 (`egm-style` #2–#4) |
| **[N-3] Acronyms & Minor Configs** | Stage 6 (#7), Stage 9 (`egm-implementation-readiness` #8, #9, #10) |
