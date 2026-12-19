# Stage 7: Critic Review Report

* **Target Document:** `docs/designs/contract_measurement_platform.md` (FeatureRange: Lines 1–189)
* **Reviewers:** `egm-design`, `egm-structural`, `egm-style`
* **Date:** 2026-12-18

---

## Part 1: Design Critic Findings (`egm-design`)

### 1. [Blocker] Undefined Hierarchical Flattening Rules & In-Flight Bulletin Mutation Hazard

* **Section / Line:** Technical Plan §2–3 (Lines 118, 127–131); CUJ 1–2 (Lines 56–64)
* **Risk Description:** Line 128 states allocations targeting any node are *"flattened to effective leaf weights using exact `Decimal` ratios"*, without defining how parent weights distribute to children (equal split vs. stored child weights), whether soft-deactivated leaves are excluded, or what happens if a node has zero active leaves. Additionally, `AllocationSnapshot` is only persisted on `APPROVED` (Line 131), so an `Admin` reparenting or deactivating a leaf *between* `SUBMITTED` and `APPROVED` will silently alter the distribution.
* **Mitigation Requirement:** Specify the exact flattening rule (e.g., equal split across active descendant leaves, or leaf-only allocation) and reject nodes with zero active leaves. Freeze the resolved allocation breakdown at `SUBMITTED` (or block structural mutations on cost centers referenced by `SUBMITTED` bulletins).

### 2. [Blocker] Missing Lock Ordering & Bulletin-Level Concurrency Control

* **Section / Line:** Technical Plan §4 (Lines 135–137); Bounded Contexts (Lines 117, 119)
* **Risk Description:** Line 135 only locks `contracts` for `submit`, `approve`, `reject`, and `cancel`, omitting `complete` and `Admin` contract edits (`total_value`/`status`), and without specifying lock ordering between `contracts` and `measurement_bulletins`.
* **Mitigation Requirement:** Mandate strict lock ordering inside the Unit of Work: lock `Contract` (`FOR UPDATE`) first, then `MeasurementBulletin` (`FOR UPDATE` + status guard) for all state transitions including `complete` and `Admin` contract mutations. Map PostgreSQL `CheckViolation`/`UniqueViolation` to `409 Conflict`.

### 3. [Major] Next.js BFF Session Lifecycle, JWT Revocation & Route Handler CSRF

* **Section / Line:** Technical Plan §1 (Lines 90–108); NFRs (Line 183)
* **Risk Description:** Token lifetime, refresh rotation, and revocation are unspecified if an `Approver` or `Admin` is deactivated. Custom Next.js Route Handlers also lack automatic CSRF Origin checks beyond `SameSite=Lax`.
* **Mitigation Requirement:** Specify short-lived access JWTs (e.g., 5–15 min) with refresh rotation or active-user/role checks, and require `Origin`/`Host` header verification on mutating BFF Route Handlers.

### 4. [Major] Incomplete `Idempotency-Key` Persistence & Replay Contract

* **Section / Line:** Technical Plan §4 (Lines 136–137); NFRs (Line 184)
* **Risk Description:** Pairing `Idempotency-Key` with *"(or deterministic transition guard)"* leaves retry replay vs. `409 Conflict` and payload-mismatch detection undefined.
* **Mitigation Requirement:** Either specify a transactional `idempotency_keys` table (`(actor_id, operation, idempotency_key)`, `request_hash`, `response_status`, `response_body`, `expires_at`) or commit to state guards alone.

### 5. [Major] Cost-Center Reparenting Cycle Race & `ltree` Label Format Ambiguity

* **Section / Line:** Technical Plan §2–3 (Lines 118, 126)
* **Risk Description:** Concurrent reparenting (`A -> under B` and `B -> under A`) can create cycles under read-committed isolation, and `ltree` vs. `text_pattern_ops` remains undecided (`ltree` rejects UUID hyphens).
* **Mitigation Requirement:** Commit to one path encoding (`text_pattern_ops` or sanitized `ltree`) and require deterministic-order `FOR UPDATE` locking (or tree-level advisory lock) during reparenting.

### 6. [Major] Subtree Analytics Semantics After Reparenting

* **Section / Line:** CUJ 5 (Lines 78–82); Technical Plan §2–3 (Lines 121, 131); NFRs (Line 185)
* **Risk Description:** Ambiguous whether Contract-Health subtree rollups aggregate by frozen `allocation_snapshots.cost_center_path` (point-in-time historical view) or live `cost_centers.path` (current org view).
* **Mitigation Requirement:** Explicitly define the subtree aggregation view semantics and matching indexes.

### 7. [Major] `pyproject.toml` `requires-python = ">=3.15.3"` Blocks Documented `3.14.7` Fallback

* **Section / Line:** Overview (Line 11); Open Questions (Line 50); NFRs (Line 186); `pyproject.toml` (Lines 9, 27, 46, 69, 150)
* **Risk Description:** `pyproject.toml` hardcodes `>=3.15.3` and `py315`, blocking `uv` from resolving the documented `3.14.7` fallback.
* **Mitigation Requirement:** Update `requires-python` to `>=3.14.7` or verify `3.15.3` wheels before locking `>=3.15.3`.

### 8. [Nit] Intermediate Flattening Precision vs. `Percentage` Value Object

* **Section / Line:** Technical Plan §2–3 (Lines 114, 128–129)
* **Risk Description:** Quantizing intermediate repeating decimals (`33.3333...%`) to `0.01` before computing cent amounts would break `sum(entries) == bulletin_amount`.
* **Mitigation Requirement:** Clarify that flattening computes unquantized `Decimal` ratios internally and only quantizes final cent allocations via Largest-Remainder.

### 9. [Nit] Bulletin Ownership & Resubmission SoD Clarity

* **Section / Line:** Overview (Lines 15–16); Goals (Line 35); Technical Plan §2 (Line 119)
* **Risk Description:** Unspecified whether an `Operator` can edit/cancel another `Operator`'s `DRAFT`/`SUBMITTED` bulletin, and whether `submitted_by` updates on resubmission (`REJECTED -> DRAFT -> SUBMITTED`).
* **Mitigation Requirement:** Document bulletin ownership rules and confirm `submitted_by` is updated on every `SUBMITTED` transition.

---

## Part 2: Structural & Maintainability Findings (`egm-structural`)

### 1. [Major] Unassigned Bounded Context for `audit_logs` & Cross-Context Unit of Work Coupling

* **Section / Line:** Technical Plan §2 (L110–121) & §4 (L135–137)
* **Description:** `audit_logs` is written during approval (L137) but unassigned in §2, and a single shared `UnitOfWork` in `_shared` risks becoming a "god UoW" coupling all contexts.
* **Recommendation:** Assign `audit_logs` explicitly (or defer per Zoom Out) and scope repository ports per use case.

### 2. [Major] Undecided `ltree` vs `text_pattern_ops` & Concurrent Reparenting Risk

* **Section / Line:** Technical Plan §2 (L118) & §3 (L126)
* **Description:** Leaving `ltree` vs. `text_pattern_ops` undecided leaves schema/migration ambiguity, and reparenting lacks locking rules.
* **Recommendation:** Commit to one path representation and specify parent/subtree locking during reparenting.

### 3. [Major] Missing `Admin` Critical User Journey (CUJ) for Master Data & Hierarchy Operations

* **Section / Line:** Overview (L17) & CUJs (L52–82)
* **Description:** CUJs 1–5 omit `Admin` workflows despite complex invariants (cycle prevention, reparenting, soft-deactivation).
* **Recommendation:** Add `CUJ 6: Administer Cost-Center Hierarchy & Master Data`.

### 4. [Major] Ambiguous Idempotency Mechanism in State Transitions

* **Section / Line:** Technical Plan §4 (L136) & NFRs (L184)
* **Description:** `Idempotency-Key` vs. deterministic state guard have very different footprints.
* **Recommendation:** Commit to one mechanism and specify storage if `Idempotency-Key` is kept.

### 5. [Major] Internal Contradiction on Money Serialization Format

* **Section / Line:** Goals (L36), Technical Plan §3 (L125), Alternative E (L173–177)
* **Description:** Line 36 allows *"string-encoded decimals or integer minor units"*, contradicting Line 125 and Alternative E.
* **Recommendation:** Remove *"or integer minor units"* from Line 36.

### 6. [Nit] Python `3.15.3` / `3.14.7` Fallback vs `pyproject.toml` Pinning

* **Section / Line:** Overview (L11), Open Questions (L50), NFRs (L186), `pyproject.toml`
* **Description:** Triggering the `3.14.7` fallback requires updating `requires-python` and tool target versions in `pyproject.toml`.
* **Recommendation:** Note this explicitly in `Open Questions`.

### 7. [Nit] Ambiguous Soft-Deactivation vs Deletion Blocking Phrasing

* **Section / Line:** Technical Plan §2 (L118)
* **Description:** Clarify that soft-deactivation (`is_active = false`) is allowed on referenced nodes while hard deletion is blocked.

### 8. [Nit] Role Casing & Horizontal Rule Formatting Inconsistency

* **Section / Line:** Overview, CUJs, Tech Plan §2, NFRs; Horizontal rules at L7, L145, L179, L188
* **Description:** Roles alternate between Title Case (`Operator`) and `UPPER_SNAKE_CASE` (`OPERATOR`), and horizontal rules appear inconsistently between H2 sections.

---

## Part 3: Technical Style Findings (`egm-style`)

### 1. [Major] Contradictory Money Serialization Spec

* **Section / Line:** Goals, Line 36 (vs. Line 125 & Alternative E)
* **Issue:** Line 36 mentions `"or integer minor units"`, contradicting Line 125 and Alternative E.
* **Suggested Rewrite:** Standardize on string-encoded decimals (`"2500.00"`).

### 2. [Major] Inaccurate `AGENTS.md` Citation & Subjective Framing in Alternatives

* **Section / Line:** Alternatives A, B, E (Lines 153, 158–159, 177)
* **Issue:** `AGENTS.md` §10.1 explicitly applies *"For projects that do not use Django"* (§11 permits Django), so DRF does not violate §10.1. Also remove subjective `"Rejected by author to demonstrate..."` portfolio phrasing in favor of objective engineering rationale.

### 3. [Major] Ambiguous Hierarchy Flattening Rule

* **Section / Line:** Technical Plan §3 (Line 128)
* **Issue:** Does not define how parent-node percentages distribute to descendants.

### 4. [Major] Contradictory Concurrency Strategy

* **Section / Line:** Technical Plan §2 (Line 117) vs. §4 (Line 135)
* **Issue:** Line 117 says `"optimistic/pessimistic concurrency"` while Line 135 specifies only pessimistic `SELECT ... FOR UPDATE`.

### 5. [Major] Ambiguous Auth Token Issuance & Idempotency Mechanism

* **Section / Line:** Technical Plan §1 (Line 90) & §4 (Line 136)
* **Issue:** Clarify whether FastAPI issues the JWT stored in the BFF cookie, and settle `Idempotency-Key` vs. state guard.

### 6. [Major] Inconsistent Domain Terminology & Role Casing

* **Section / Line:** Overview, Goals (Line 37), CUJ 5 (Line 82), Technical Plan §2 (Lines 115, 117), NFRs (Line 183)
* **Issue:** Standardize financial summary names (`total_value`, `reserved_balance`, `consumed_balance`, `available_balance`, `consumed_percentage`) and role casing.

### 7. [Nit] Promotional / Imprecise Adjectives ("Lean", "Native", "Decoupled")

* **Section / Line:** Overview (Line 11), Goals (Line 37), CUJ 5 (Line 78)
* **Suggested Rewrite:** Use `"client-server web application"` and `"In-App Contract-Health Views"`.

### 8. [Nit] Imprecise Phrasing ("locked Unit of Work", "YAGNI", "stronger XSS protection")

* **Section / Line:** CUJ 1 (L58), Open Questions (L50), Alt D (L171), Alt E (L177), Tech Plan §5 (L142)
* **Suggested Rewrite:** Clarify row lock on target contract, primary async driver (`asyncpg`), plain-English rejection reasons, and `"prevents browser scripts from reading session tokens"`.
