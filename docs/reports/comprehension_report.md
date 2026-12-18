## What this proposes

This document proposes the v1 architecture and implementation plan for a decoupled Contract Measurement & Hierarchical Cost Allocation Platform built with a FastAPI backend (Python, async SQLAlchemy, PostgreSQL) and a Next.js frontend/BFF. The system enables three fixed user roles (`Operator`, `Approver`, `Admin`) to manage suppliers, contracts, and hierarchical cost centers, submit periodic measurement bulletins with percentage-based cost allocations, enforce Segregation of Duties during approvals, and track internal invoice receipts. All monetary calculations use fixed-precision `Decimal` arithmetic (`NUMERIC(19, 2)`) and deterministic Largest-Remainder (Hamilton) rounding on the backend, while approved allocations are frozen as immutable snapshots for read-only contract-health reporting.

## How the existing system works, per this document

The document describes a greenfield v1 application rather than an existing running system; however, Detailed Implementation Plan §1 (line 194) references relocating existing root-level artifacts (`pyproject.toml`, `uv.lock`, `.python-version`, `src/`, and `test/`) into `backend/` without explaining what currently exists in `src/` or `test/`. In the proposed design, browser requests hit a Next.js BFF that manages `HttpOnly` session cookies and forwards authenticated requests with Bearer JWTs and trace headers to FastAPI. FastAPI routers delegate to Application Use Cases and framework-independent Domain Services inside an async SQLAlchemy Unit of Work, which acquires per-contract `SELECT ... FOR UPDATE` row locks to reserve, commit, or release contract balances atomically across bulletin state transitions.

---

## Findings

### 1. Undefined "Flatten-Then-Allocate" Weight-Distribution Rule

* **Severity**: Blocker
* **Affected Scope**: Goals (line 32), CUJ 1 (line 57), Technical Plan §2–3 (lines 120, 127–130), Detailed Implementation Plan §7 (line 227)
* **Discrepancy Description & Rationale**: Line 128 states that *"Allocation weights targeting any node in the hierarchy are flattened to effective leaf weights using exact `Decimal` ratios,"* and then rounded via Largest-Remainder (Hamilton). However, the document never defines how a percentage assigned to a non-leaf (parent) `CostCenter` is distributed to its descendants. Does a parent node split its weight equally among its immediate children, equally among all leaf descendants, or via pre-configured weights on child nodes? It is also unspecified how soft-deactivated descendants or overlapping allocations (e.g., targeting both a parent and its child in the same bulletin) are handled. Because this is the core financial algorithm, two engineers would implement incompatible math.

### 2. Undefined Domain Entity Structures (`MeasurementBulletin`, `Contract`, `Invoice`)

* **Severity**: Major
* **Affected Scope**: Overview (lines 15–17), The Problem (line 21), CUJ 1–4 (lines 54–76), Technical Plan §2 (lines 116–119)
* **Discrepancy Description & Rationale**: The document never defines what a "measurement bulletin" or "contract" contains beyond monetary totals and statuses. For example, does a `MeasurementBulletin` have a single lump-sum amount or line items, measurement period dates (`start_date`/`end_date`), or descriptions? What fields define a `Contract` (e.g., supplier reference, contract number, validity dates, status) and an internal `Invoice` (e.g., supplier invoice number, receipt date, amount)? A fresh reader cannot design the database schema or API payloads without these domain definitions.

### 3. Ambiguous Bulletin State Machine, Cancellation Permissions, and Master-Data Lifecycles

* **Severity**: Major
* **Affected Scope**: Overview (lines 13–17), CUJ 3 & 5 (lines 66–70, 78–82), Technical Plan §2 (lines 116–119), Detailed Implementation Plan §8 (line 232)
* **Discrepancy Description & Rationale**: Several state transitions and actor permissions conflict or are left unstated:
  * **Cancellation states & actors**: Line 15 states `Operator` *"cancels draft measurement bulletins"*, whereas CUJ 3 (line 69) describes an `Operator` cancelling a `SUBMITTED` bulletin *"before approval"*, and line 119 refers to *"pre-approval `CANCELLED`"*. It is unclear whether `CANCELLED` is reachable from `DRAFT`, `SUBMITTED`, and `REJECTED`, and whether `Approver` can also cancel.
  * **Rejection flow**: Line 119 shows `SUBMITTED -> REJECTED -> DRAFT`, but does not clarify whether a `REJECTED` bulletin must be explicitly transitioned back to `DRAFT` before editing, or whether rejection reasons are required.
  * **Contract & Supplier lifecycles**: CUJ 1 (line 56) requires an *"active `Contract`"*, and line 116 mentions `Supplier` *"active/inactive status"*, but no `Contract` states (e.g., active, inactive, expired) or deactivation rules are defined.
  * **Analytics access**: CUJ 5 (line 81) says *"An authenticated user"* can open the contract-health view, without specifying if all three roles (`Operator`, `Approver`, `Admin`) have read access.

### 4. Unexplained Existing Root Files & Unlinked `AGENTS.md` Reference

* **Severity**: Major
* **Affected Scope**: Overview (line 11), Technical Plan §2 (line 112), Alternatives A–B (lines 152–158), Detailed Implementation Plan §1 (line 194)
* **Discrepancy Description & Rationale**: Detailed Implementation Plan §1 instructs to relocate `pyproject.toml`, `uv.lock`, `.python-version`, `src/`, and `test/` into `backend/`, implying existing code/config at the root, yet the document never explains what currently exists in `src/` or `test/` or how it relates to the new modules marked `(Create)` in items 3–10. Additionally, the document repeatedly cites `AGENTS.md` (including *"AGENTS.md Section 10.1"*) without linking to it or summarizing the referenced rules inline.

### 5. Ambiguous Next.js BFF <-> FastAPI Session & JWT Lifecycle

* **Severity**: Major
* **Affected Scope**: Technical Plan §1 (lines 90–98), Detailed Implementation Plan §4 (line 212), Detailed Implementation Plan §11 (line 247)
* **Discrepancy Description & Rationale**: Line 90 states Next.js stores user sessions in `HttpOnly`, `SameSite=Lax` cookies and forwards requests to FastAPI with a *"signed Bearer JWT"*, while line 212 states FastAPI exposes `POST /api/v1/auth/token`, `GET /api/v1/auth/me`, and handles JWT issuance/verification. It is unclear whether Next.js stores the FastAPI-issued JWT directly inside the `HttpOnly` cookie or maintains a separate session and mints its own JWT, and how token expiration, refresh, and logout work.

### 6. Incomplete Idempotency & Concurrency Specification

* **Severity**: Major
* **Affected Scope**: Technical Plan §2 & §4 (lines 117, 135–136), Non-Functional Requirements (line 184), Detailed Implementation Plan §8 (line 232)
* **Discrepancy Description & Rationale**: Line 136 states state transitions accept an `Idempotency-Key` header (or deterministic transition guard), without specifying where idempotency keys are persisted, their TTL/uniqueness scope (e.g., per actor + endpoint), or conflict behavior if a key is reused with a different payload. Furthermore, line 117 mentions *"optimistic/pessimistic concurrency"*, whereas line 135 and line 222 only specify pessimistic `SELECT ... FOR UPDATE` locking.

### 7. Undefined `audit_logs` Scope and Schema

* **Severity**: Nit
* **Affected Scope**: Technical Plan §4 (line 137), Detailed Implementation Plan §10 (line 242)
* **Discrepancy Description & Rationale**: Approval atomically appends an entry to `audit_logs`, and item 10 creates an append-only `audit_logs` table, but the document does not specify which other actions (e.g., submissions, rejections, cancellations, contract/cost-center mutations) must be logged or what fields an audit entry records.

### 8. Minor Technical & Terminology Inconsistencies

* **Severity**: Nit
* **Affected Scope**: Goals (line 36), Technical Plan §2–3 (lines 118, 125–126), Detailed Implementation Plan §5 & §7 (lines 217, 227)
* **Discrepancy Description & Rationale**:
  * **Money JSON serialization**: Line 36 allows *"string-encoded decimals or integer minor units in OpenAPI/JSON"*, while lines 125 and 227 commit strictly to string-encoded decimals (e.g., `"2500.00"`). Line 36 should be aligned.
  * **Materialized Path index type**: Lines 118 and 126 leave the choice open between PostgreSQL `ltree` and B-tree `text_pattern_ops` without settling one (note `ltree` restricts label characters, which affects UUID-based paths).
  * **Cost-center deactivation vs. deletion**: Line 118 (*"soft-deactivation (blocking deletion if referenced by any bulletin)"*) and line 217 (*"soft-deactivation guards when referenced by bulletins"*) are slightly ambiguous on whether soft-deactivation itself is blocked when referenced by active bulletins, or only hard deletion is blocked.
