# Stage 7 — Critic Review Report (`FeatureRange` Lines 1–165)

* **Target:** `docs/designs/frontend_phase2_ui.md` (Lines 1–165)
* **Date:** 2026-12-19

---

## Design Critic (`egm-design`)

### 🔴 Blocker
1. **Unfeasible E2E Architecture with In-Memory SQLite Across Processes & Test Isolation:** In SQLite, `:memory:` is scoped to a single connection; a separate CLI seed process cannot populate an in-memory DB used by a separate Uvicorn process, connection pooling without `StaticPool` creates isolated empty DBs, SQLAlchemy PostgreSQL types/SQL views may be incompatible with SQLite, and there is no state-reset mechanism between mutating E2E tests.

### 🟡 Major
2. **Dual Responsive Rendering (`Table` + `Card`) Risks Duplicate IDs, State Divergence, and Hydration Mismatches:** Mounting both via CSS breaks `Label` + `htmlFor` uniqueness and Playwright strict locators; switching via JS causes SSR hydration mismatches unless deferred or isolated to shared `Dialog`s.
3. **Missing Cycle, Orphan, and Self/Descendant Guards in `CostCenterTree` and `reparent`:** `buildCostCenterTree` lacks orphan and circular `parent_id` guards, `id`/`cost_center_id` adapter is undefined, `reparent` dialog does not filter self + descendants, and `<360px` `path` chips lack truncation rules.
4. **Missing RBAC Route Guarding & Flash-of-Unauthorized-UI Prevention for `/admin/*`:** `src/app/admin/layout.tsx` lacks a role guard waiting for `SessionContext` before mounting admin managers for non-`ADMIN` users.
5. **Stacked Progress Bar Overflow & Division-by-Zero in `ContractHealthCard`:** Missing `total_value <= 0` guard, stacked `consumed% + reserved%` clamping to `100%`, and string-safe BRL currency formatting specification.
6. **Unverified Next.js 16 / React 19 / Tailwind v4 Compatibility with `shadcn/ui` & Testing Stack:** No verified version constraints or smoke-check criteria for `shadcn/ui` (Tailwind v4), `sonner`, `vitest`, and `@testing-library/react` on React 19.

### 🟢 Nit
7. **Centralized `401` / `403` Error Handling Location Unspecified.**
8. **Post-Mutation Cache/List Synchronization Strategy Unspecified (`refetch()` pattern).**

---

## Structural (`egm-structural`)

### 🟢 Nit
1. **Inconsistent horizontal dividers (`---`)** across H2 sections.
2. **Asymmetry in `Reason for Rejection`** (`Alternative C` omits `Rejected by author:` prefix).
3. **Inconsistent colon placement** inside vs. outside bold markers (`**Author:**` vs. `**Given**:`).

---

## Technical Copy Editor (`egm-style`, `FeatureRange`)

### 🟡 Major
1. **Overview (L13):** Uncalibrated *"responsividade completa"* — specify concrete breakpoints (`<768px`, `md+`, `<1024px`, `lg+`).
2. **Technical Plan §1 Diagram (L73–75):** Lists `ContractProgressBar`, `AllocationEditor`, `RejectDialog`, and `CompleteDialog`, which are absent from `Detailed Implementation Plan` target files.
3. **Technical Plan §4 (L104) vs. Detailed Plan (L260):** Hedging *"redirecionando para `/admin/suppliers` (ou exibindo hub de atalhos)"* conflicts with L260 committing solely to redirect.
4. **Technical Plan §7 (L133):** Imprecise *"(`backend/src/infrastructure/seed_e2e.py` ou similar)"* — drop *"ou similar"*.

### 🟢 Nit
5. Replace *"HTML puro"* with *"marcação JSX com elementos HTML nativos"* and trim filler *"para evolução contínua"*.
6. Replace vague *"Dinamismo"* in Goals and calibrate *"sem reescrever layouts"*.
7. Remove redundant *"sem implementar os primitivos manualmente do zero"* (L85) and subjective *"leve"* (L92).
8. Replace colloquialisms (*"não quebrar links"*, *"sem quebrar a tela"*, *"plugar"*) and calibrate *"contraste adequado"*.
