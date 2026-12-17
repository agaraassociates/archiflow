# RISK-07 M1 – Shadowed Duplicate Function Cleanup Report

**Document ID:** `ARCHIFLOW-RISK-07-M1-001`  
**Completion Date:** `2026-12-08`  
**Milestone Scope:** `RISK-07 M1 – Shadowed Duplicate Definition Cleanup ONLY`  
**M2 / M3 Status:** **NOT STARTED / NOT AUTHORIZED**  
**Target File:** [apps/projects/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/services.py) (`3,306` -> `2,257` lines; `-1,049` lines)

---

## 1. Pre-Edit Inventory of All Target Definitions ([apps/projects/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/services.py))

Complete AST inspection of [apps/projects/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/services.py) prior to edits matched the accepted [RISK_07_INITIAL_DUPLICATE_FUNCTION_AUDIT.md](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/docs/RISK_07_INITIAL_DUPLICATE_FUNCTION_AUDIT.md) with zero discrepancies:

| Symbol | Kind | Defs | Pre-Edit Shadowed Line Ranges | Pre-Edit Effective Range | Signature / Bases | Decorators |
| :--- | :--- | :---: | :--- | :--- | :--- | :---: |
| `QueryNotFoundError` | Exception | 5 | `L290-295`, `L1272-1277`, `L1513-1518`, `L1753-1758` | `L1959-1964` | `(Exception)` | None |
| `InactiveProjectQueryError` | Exception | 5 | `L298-303`, `L1280-1285`, `L1521-1526`, `L1761-1766` | `L1967-1972` | `(Exception)` | None |
| `InvalidQueryStatusTransitionError` | Exception | 5 | `L306-311`, `L1288-1293`, `L1529-1534`, `L1769-1774` | `L1975-1980` | `(Exception)` | None |
| `InternalCommentForbiddenError` | Exception | 5 | `L314-319`, `L1296-1301`, `L1537-1542`, `L1777-1782` | `L1983-1988` | `(Exception)` | None |
| `create_query` | Function | 5 | `L362-404`, `L1304-1346`, `L1545-1587`, `L1785-1827` | `L1991-2045` | `(*, user, project_id, subject, description, request=None)` | None |
| `update_query_status` | Function | 5 | `L407-467`, `L1349-1409`, `L1590-1650`, `L1830-1890` | `L2048-2108` | `(*, user, query_id, new_status, request=None)` | None |
| `create_query_comment` | Function | 5 | `L609-671`, `L1412-1474`, `L1653-1715`, `L1893-1955` | `L2111-2189` | `(*, user, query_id, content, visibility=None, request=None)` | None |
| `create_daily_log` | Function | 2 | `L2868-2951` | `L3081-3166` | `(*, user, project_id, validated_data, request=None)` | None |
| `update_daily_log` | Function | 2 | `L2954-3041` | `L3169-3259` | `(*, user, daily_log, validated_data, request=None)` | None |
| `soft_delete_daily_log` | Function | 2 | `L3044-3078` | `L3262-3299` | `(*, user, daily_log, request=None)` | None |

---

## 2. Exact Definitions Removed

Only the obsolete shadowed copies were surgically removed from [apps/projects/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/services.py) (`7` targeted edits, `-1,049` lines):

1. **Query Block #1 shadowed definitions (preserving interleaved unique symbols):**
   - Removed shadowed `QueryNotFoundError`, `InactiveProjectQueryError`, `InvalidQueryStatusTransitionError`, `InternalCommentForbiddenError` (pre-edit `L290-319`).
   - Removed shadowed `create_query` #1 and `update_query_status` #1 (pre-edit `L362-467`).
   - Removed shadowed `create_query_comment` #1 (pre-edit `L609-671`).
2. **Query Block #2 shadowed definitions (after `permanent_delete_invoice`):**
   - Removed shadowed `QueryNotFoundError`, `InactiveProjectQueryError`, `InvalidQueryStatusTransitionError`, `InternalCommentForbiddenError`, `create_query` #2, `update_query_status` #2, and `create_query_comment` #2 (pre-edit `L1272-1474`).
3. **Query Block #3 shadowed definitions (after `permanent_delete_expense`):**
   - Removed shadowed `QueryNotFoundError`, `InactiveProjectQueryError`, `InvalidQueryStatusTransitionError`, `InternalCommentForbiddenError`, `create_query` #3, `update_query_status` #3, and `create_query_comment` #3 (pre-edit `L1513-1715`).
4. **Query Block #4 shadowed definitions (after `permanent_delete_payment`):**
   - Removed shadowed `QueryNotFoundError`, `InactiveProjectQueryError`, `InvalidQueryStatusTransitionError`, `InternalCommentForbiddenError`, `create_query` #4, `update_query_status` #4, and `create_query_comment` #4 (pre-edit `L1753-1955`).
5. **Daily Log Block #1 shadowed definitions (after `daily_log_to_audit_dict`):**
   - Removed shadowed `create_daily_log` #1, `update_daily_log` #1, and `soft_delete_daily_log` #1 (pre-edit `L2868-3078`).

---

## 3. Exact Effective Definitions Retained

Post-edit AST verification of [apps/projects/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/services.py) confirmed `77` unique top-level symbols across `2,257` lines and **`DUPLICATE_SYMBOLS: {}`**:

| Retained Effective Symbol | Post-Edit Line Range | Signature / Inheritance |
| :--- | :--- | :--- |
| `QueryNotFoundError` | `L1123-L1128` | `class QueryNotFoundError(Exception)` |
| `InactiveProjectQueryError` | `L1131-L1136` | `class InactiveProjectQueryError(Exception)` |
| `InvalidQueryStatusTransitionError` | `L1139-L1144` | `class InvalidQueryStatusTransitionError(Exception)` |
| `InternalCommentForbiddenError` | `L1147-L1152` | `class InternalCommentForbiddenError(Exception)` |
| `create_query` | `L1155-L1209` | `(*, user, project_id, subject, description, request=None)` |
| `update_query_status` | `L1212-L1272` | `(*, user, query_id, new_status, request=None)` |
| `create_query_comment` | `L1275-L1353` | `(*, user, query_id, content, visibility=None, request=None)` |
| `create_daily_log` | `L2032-L2117` | `(*, user, project_id, validated_data, request=None)` |
| `update_daily_log` | `L2120-L2210` | `(*, user, daily_log, validated_data, request=None)` |
| `soft_delete_daily_log` | `L2213-L2250` | `(*, user, daily_log, request=None)` |

All function names, keyword-only signatures, default arguments, business rules, transaction boundaries, validation logic, audit logging payloads, and return contracts of the effective implementations were preserved identically.

---

## 4. Confirmation of Unique Interleaved Functions & Classes Intact

Verified via AST in post-edit [apps/projects/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/services.py):

- `CommentNotFoundError`: `L290-L300` (intact)
- `CommentPermissionDeniedError`: `L306-L316` (intact)
- `QueryPermissionDeniedError`: `L319-L324` (intact)
- `update_query`: `L327-L406` (intact; unmodified)
- `delete_query`: `L409-L462` (intact; unmodified)
- Also intact: `update_query_comment` (`L1357-L1512`), `delete_query_comment` (`L1518-L1621`), `DailyLogNotFoundError` (`L2003-L2006`), `InvalidDailyLogError` (`L2009-L2012`), `daily_log_to_audit_dict` (`L2015-L2029`), and all permanent-delete/finance helpers (`_require_active_project_for_finance`, `permanent_delete_invoice`, `permanent_delete_expense`, `permanent_delete_payment`).

---

## 5. Import & Caller Compatibility Results

All existing production and test callers bind cleanly to the retained effective definitions with zero import errors and zero caller modifications:

- [apps/projects/query_views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/query_views.py): imports and invokes `create_query`, `update_query_status`, `create_query_comment`, `update_query`, `delete_query`, `update_query_comment`, `delete_query_comment`, `QueryNotFoundError`, `InactiveProjectQueryError`, `InvalidQueryStatusTransitionError`, `InternalCommentForbiddenError`, `CommentNotFoundError`, `CommentPermissionDeniedError`, `QueryPermissionDeniedError`.
- [apps/projects/site_progress_views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/site_progress_views.py): imports and invokes `create_daily_log`, `update_daily_log`, `soft_delete_daily_log`, `DailyLogNotFoundError`, `InvalidDailyLogError`.
- Test callers ([apps/projects/test_queries.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/test_queries.py), [apps/projects/test_daily_logs.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/test_daily_logs.py), [apps/core/test_risk_06_milestone4.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/test_risk_06_milestone4.py), [apps/projects/test_client_isolation.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/test_client_isolation.py)): executed unmodified and passed `100%`.

---

## 6. Security Preservation Review Against RISK-06

All **RISK-06 M4** authorization protections remain fully intact inside the retained effective definitions:

- **Query operations (`create_query`, `update_query_status`, `create_query_comment`):**
  - `is_active_authenticated_user(user)` / `enforce_permission(user, "queries.manage", ...)` fail closed with `PermissionDenied` + `ACCESS_DENIED` audit logging on `None`, `AnonymousUser()`, inactive Founders/Admins, deprecated `CO_FOUNDER`, invalid roles, and unpermitted Admins.
  - `update_query_status` remains strictly studio-only (`queries.manage`; Clients rejected).
  - Active Client callers retain approved `create_query` (own active project only; inactive -> `InactiveProjectQueryError`) and `create_query_comment` (own non-deleted-project query only; `INTERNAL` visibility blocked with `InternalCommentForbiddenError`); cross-client attempts log `log_cross_project_client_denial` (`ACCESS_DENIED`) and raise `PermissionDenied`.
  - Unique `update_query`, `delete_query`, `update_query_comment`, and `delete_query_comment` preserve active auth + ownership + `queries.manage` rules.
- **Daily Log operations (`create_daily_log`, `update_daily_log`, `soft_delete_daily_log`):**
  - Enforce `enforce_permission(user, ("calendar.manage", "site_progress.manage"), ...)` before DB lookup/validation/idempotency short-circuit, failing closed for `None`, `AnonymousUser()`, inactive users, `CLIENT`, `CO_FOUNDER`, invalid roles, and view-only Admins while permitting either `calendar.manage` or `site_progress.manage` (and Founders) without requiring `projects.view`.
  - Preserve soft-delete/project integrity checks, `daily_log_to_audit_dict` payloads, atomic transactions, and `project.progress_percent` invariance.

---

## 7. Exact Files Changed

- **Source code modified (only Python/code change in M1):**
  - [apps/projects/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/services.py) (`2026-12-08 13:35:53`, `+0 / -1049` lines; shadowed duplicates removed)
- **Report created:**
  - [RISK_07_M1_DUPLICATE_CLEANUP_REPORT.md](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/docs/RISK_07_M1_DUPLICATE_CLEANUP_REPORT.md) (this report)
- **Untouched:** All test files (`0` modified), React/frontend files (`FRONTEND_MODS: []`), views, serializers, models, other service modules, settings, migrations, RISK-06 sign-off docs, `HANDOFF.md`, and live `db.sqlite3`.

---

## 8. Focused Test Results (Post-Final Edit)

- **Command:** `agara_cursor_setup\Agara\venv\Scripts\python.exe agara_cursor_setup\Agara\manage.py test apps.projects.test_queries apps.projects.test_daily_logs apps.core.test_risk_06_milestone4 apps.projects.test_client_isolation --verbosity=2`
- **Exit Code:** `0` (`OK`)
- **Result:** **`106` executed, `106` passed, `0` failed, `0` errors, `0` skipped** (`697.315s`)
  - Covered: Query create/update/delete/status/comments, Client isolation & `INTERNAL` comment blocking, Daily Log create/update/soft-delete & permissions, and RISK-06 M4 direct service authorization boundaries.

---

## 9. Full Test-Suite Results (Post-Final Edit)

- **Command:** `agara_cursor_setup\Agara\venv\Scripts\python.exe agara_cursor_setup\Agara\manage.py test apps --verbosity=2`
- **Exit Code:** `0` (`OK`)
- **Result:** **`1,116` executed, `1,116` passed, `0` failed, `0` errors, `0` skipped** (`3989.095s`)
- **Final Output Line:** `System check identified no issues (0 silenced).`

---

## 10. Django System-Check Result

- **Command:** `agara_cursor_setup\Agara\venv\Scripts\python.exe agara_cursor_setup\Agara\manage.py check`
- **Exit Code:** `0`
- **Output:** `System check identified no issues (0 silenced).`

---

## 11. Migration-Check Result

- **Command:** `agara_cursor_setup\Agara\venv\Scripts\python.exe agara_cursor_setup\Agara\manage.py makemigrations --check --dry-run`
- **Exit Code:** `0`
- **Output:** `No changes detected`

---

## 12. Before / After Database Integrity Comparison (`db.sqlite3`)

| Metric | M1 Pre-Edit Baseline (`13:32`) | M1 Post-Verification (`14:54`) | Delta During M1 |
| :--- | :--- | :--- | :---: |
| **Database Path** | `c:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\Agara\db.sqlite3` | `c:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\Agara\db.sqlite3` | Unchanged |
| **File Size** | `1,941,504` bytes | `1,941,504` bytes | `0` |
| **Modification Timestamp** | `2026-12-08 11:51:07` | `2026-12-08 11:51:07` | Unchanged |
| **SHA-256 Hash** | `8020afd91aedacfaf09099833ec5084823d1bb3fdfb02ba8089b1a18a8ac0620` | `8020afd91aedacfaf09099833ec5084823d1bb3fdfb02ba8089b1a18a8ac0620` | **Exact Match** |
| **User Count** | `9` | `9` | `0` |
| **Client Count** | `4` | `4` | `0` |
| **AuditLog Count** | `1,378` | `1,378` | `0` |
| **AuditLog Triggers** | `audit_auditlog_prevent_delete`, `audit_auditlog_prevent_update` | `audit_auditlog_prevent_delete`, `audit_auditlog_prevent_update` | **Identical** |

*(Pre-M1 baseline note: between `11:28` during the read-only RISK-07 audit and `11:51:07` prior to M1 authorization at `13:32`, external activity outside this session added `3` `AuditLog` entries (`1,375 -> 1,378`); throughout M1 itself, `db.sqlite3` remained 100% unchanged.)*

---

## 13. Failures, Limitations & Remaining Items

- **Failures / Errors:** None (`0` failures across both focused `106`-test run and full `1,116`-test suite).
- **Missing Direct Unit Coverage & Static AST Duplicate Guard:** Preserved out of M1 scope for **M2** per prompt rules (`M2` not started).
- **Forward-Ordered Reference Note:** Unique `update_query` (`L327-406`) and `delete_query` (`L409-462`) remain above `QueryNotFoundError` (`L1123`) because M1 removed earlier shadowed copies `#1–#4` and preserved effective copy `#5` without refactoring or moving unrelated functions; Python resolves `QueryNotFoundError` dynamically via module globals at runtime cleanly.
- **No Git Repository:** Workspace has no `.git` directory; file modification scope verified via filesystem timestamps and AST inspection.

---

## 14. M2 Status

**M2 STATUS: NOT STARTED** *(Not authorized; waiting for explicit user review and approval before starting RISK-07 M2 or M3.)*
