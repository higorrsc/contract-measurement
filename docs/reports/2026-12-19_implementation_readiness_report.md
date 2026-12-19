# Stage 9 — Implementation Readiness Test Report (`DetailedRange` Lines 166–299)

* **Target:** `docs/designs/frontend_phase2_ui.md` (Lines 166–299)
* **Date:** 2026-12-19

---

## Implementation Readiness (`egm-implementation-readiness`)

### 🔴 Blocker
1. **In-Memory SQLite E2E Lifecycle, Seed Data & Playwright `webServer` Config Unspecified (`seed_e2e.py` & `playwright.config.ts`):** Missing ASGI entrypoint/lifespan hook (`StaticPool`), deterministic seed entities/credentials (`ADMIN`, `OPERATOR`, `APPROVER`), cross-test reset/isolation, and exact `webServer` commands/ports/env vars.

### 🟡 Major
2. **`buildCostCenterTree` Contract & Edge Cases (`cost-center-tree.ts`):** Missing `CostCenterTreeNode` interface, `id`/`cost_center_id` join contract, comparator, and orphan-node rule.
3. **`contract-metrics.ts` & `progress.tsx` Specifications:** Missing function signatures, `total_value <= 0` / clamping rules, `BulletinStatus`/`ContractStatus`-to-`Badge` variant mapping, and `ContractProgressBar` file location.
4. **Formatters in `utils.ts`:** Missing locale/currency (`pt-BR` / `BRL`), date format, and null/invalid-input fallbacks.
5. **Domain Component Props, View-Models & Validation Rules (`AppShell`, `ContractHealthCard`, `CostCenterTree`, `BulletinForm`, `BulletinList`, `ApprovalQueue`, `*Manager`):** Missing TypeScript prop interfaces, `SessionContext` shape, debounce ms, inline validation rules, confirmation dialog requirements, data-fetching ownership, and `403` handling on `/admin/*`.
6. **App Router Pages Fetching, Error & Empty States (`frontend/src/app/*`):** Unspecified client vs. server fetching, `401`/`403`/network error handling, and empty states.

### 🟢 Nit
7. Ensure `typecheck` script presence is verified in `package.json`.
8. Specify `shadcn/ui` base theme palette (`neutral`/`slate`/`zinc`, light-only vs. dark).
9. Specify `redirect("/admin/suppliers")` vs. `router.replace` in `admin/page.tsx`.
10. Specify exact Playwright desktop/mobile viewport dimensions.

---

## Codebase Details (`egm-codebase-details`)

### 🔴 Blocker
1. **SQLite In-Memory Backend (`sqlite+aiosqlite:///:memory:`) Is Incompatible with Actual Backend Codebase:**
   - `backend/pyproject.toml` does not declare `aiosqlite` (uses `asyncpg`).
   - `backend/src/infrastructure/database/models/master_data.py` (L59) uses `postgresql.JSONB` (plus `postgresql.UUID` and `postgresql_ops`), which fails SQLite DDL compilation.
   - `backend/src/analytics/infrastructure/sql_views.py` (L14–53) uses `CREATE OR REPLACE VIEW ...`, invalid SQL in SQLite, required by `/api/v1/analytics/*`.
   - `backend/src/infrastructure/database/session.py` (L11–18) uses `create_async_engine` without `StaticPool`.

### 🟡 Major
2. **Verification Plan Relies on `npm run lint` (`eslint .`), but ESLint Is Not Installed or Configured:** `frontend/package.json` has `"lint": "eslint ."`, but `eslint`, `eslint-config-next`, and `eslint.config.*` do not exist in `frontend/` and are not listed in `package.json` modifications.

### 🟢 Nit
3. **`ContractHealthResponse.status` is `string` in `schema.d.ts` and `BulletinStatus`/`ContractStatus` are not re-exported from `client.ts`.**

---

## Technical Copy Editor (`egm-style`, `DetailedRange`)

### 🟡 Major
1. **Verification Plan (L293):** Claims component tests cover *"todos os componentes de domínio"*, but omits `BulletinList` and `AdminSubNav`.

### 🟢 Nit
2. **Verification Plan (L294):** Calibrate *"executando os fluxos completos"* to *"executando os fluxos definidos nos CUJs 1, 2 e 3"*.
3. **Section 3 (L206):** Remove redundant *"(sem implementação manual do zero)"*.
4. **Sections 4 & 5:** Prefer Portuguese phrasing (*"pré-visualização com debounce"*, *"dialogs"*, *"cards"*, *"skeletons"*).
