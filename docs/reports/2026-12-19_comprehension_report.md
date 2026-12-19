# Stage 6 — Comprehension Test Report

* **Target:** `docs/designs/frontend_phase2_ui.md`
* **Date:** 2026-12-19

---

## What this proposes

This document proposes modernizing the Phase 2 frontend (`frontend/`, Next.js 16 / React 19) of a contract measurement platform by replacing its raw HTML and global CSS (`globals.css`) with reusable React components styled with Tailwind CSS v4 and `shadcn/ui` (Radix UI primitives), while keeping the existing FastAPI backend and Next.js BFF contracts unchanged. Across both the high-level architecture (lines 1–165) and the detailed implementation plan (lines 166–299), the proposal introduces `AppShell` with a `SessionContext` and mobile `Sheet` drawer, dual-rendered responsive tables (`Table` on desktop, stacked `Card`s on mobile), `Skeleton` loaders, `sonner` toasts, segmented contract consumption cards (`ContractHealthCard`), a client-side hierarchical cost center tree (`CostCenterTree` via `buildCostCenterTree`), and optional `lineItemsSlot?` composition points for future Phase 3 work. It also splits `/admin` into dedicated routes (`/admin/suppliers`, `/admin/cost-centers`, `/admin/contracts`) wired to existing `PATCH` and `reparent` endpoints in `src/lib/api/schema.d.ts`, and establishes a two-layer test suite using Vitest + React Testing Library (mocked component tests) and Playwright (E2E tests against a real FastAPI backend seeded on in-memory SQLite via `backend/src/infrastructure/seed_e2e.py`).

## How the existing system works, per this document

Per this document, the Phase 1 frontend is a Next.js 16 / React 19 application using raw HTML and a basic `globals.css` stylesheet, communicating with a FastAPI backend through a Next.js BFF (`src/app/api/*`, `src/lib/bff/*`, and `src/lib/api/client.ts` typed by `src/lib/api/schema.d.ts`). Currently, pages like `bulletins/page.tsx` (328 lines) and `admin/page.tsx` (238 lines) mix state, API calls, and inline HTML markup without shared UI primitives, and `/admin` groups suppliers, cost centers, and contracts on a single screen without post-creation `PATCH` or `reparent` UI. Financial and hierarchical data are displayed as flat tables without visual contract-consumption summaries or cost-center tree views, lack mobile/tablet responsiveness, skeletons, and toasts, and `frontend/package.json` has no automated component or E2E test infrastructure. Authentication exposes `UserMe` (`email`, `role`, `id`) via `/api/proxy/auth/me` with roles `OPERATOR`, `APPROVER`, and `ADMIN`, and monetary/percentage values travel as decimal strings without `localStorage` token storage.

---

## Findings: Undefined Terms, Acronyms, and Comprehension Gaps

1. **Major — Domain concepts (`consumed_balance`, `reserved_balance`, `available_balance`, `boletim`, `rateio`, `linhas de serviço`):** Core business terms and which bulletin lifecycle states reserve vs. consume contract funds are not defined.
2. **Major — `RBAC` and role-to-route access rules:** `RBAC` is unexpanded and no permission matrix specifies which roles (`OPERATOR`, `APPROVER`, `ADMIN`) can access which routes/nav links.
3. **Major — `buildCostCenterTree` & `CostCenterResponse` / `CostCenterRollupResponse`:** Unclear why two ID fields (`id`/`cost_center_id`) exist, what format `path` uses, and how `CostCenterTree` adapts between `/contracts` (read-only rollup) and `/admin/cost-centers` (CRUD/reparent).
4. **Major — `preview debounced` in `BulletinForm`:** Does not explain whether allocation preview is client-side or an API call (`previewAllocations`), nor what it displays.
5. **Major — E2E execution & state isolation with `seed_e2e.py` on in-memory SQLite:** Does not explain how FastAPI accepts in-memory SQLite or how state is isolated/reset between mutating E2E specs.
6. **Major — Phase 3 extensibility (`lineItemsSlot?` and local view-models):** View-model files/types are omitted from the Detailed Implementation Plan and `lineItemsSlot` placement/props are undefined.
7. **Nit — Unexpanded acronyms (`BFF`, `CUJ`, `DTO`, `CRUD`, `MSW`):** `MSW` is mentioned in Technical Plan but omitted from `package.json` and component test descriptions.
8. **Nit — `401` / `403` error handling location:** Unspecified whether handling lives in `client.ts` or per-component.
9. **Nit — `npm run typecheck` and `npm run lint` scripts:** Verification Plan relies on them, while `package.json` edits only list adding `test`, `test:watch`, and `test:e2e`.
