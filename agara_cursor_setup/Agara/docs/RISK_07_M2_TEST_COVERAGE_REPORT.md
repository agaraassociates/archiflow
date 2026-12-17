# RISK-07 M2 – Missing Direct Service Tests and AST Duplicate Guard Report

**Document ID:** `ARCHIFLOW-RISK-07-M2-001`  
**Completion Date:** `2026-12-08`  
**Milestone Scope:** `RISK-07 M2 – Missing Direct Service Tests and AST Duplicate Guard ONLY`  
**M3 Status:** **NOT STARTED / NOT AUTHORIZED**  
**Production Code / Frontend / Migrations / DB Impact:** **NONE (0 production/frontend/migration/DB modifications)**

---

## 1. Objective & Scope Compliance

RISK-07 M2 closed the direct service-level test gaps identified in the RISK-07 initial audit and added a static Python `ast` regression guard preventing shadowed duplicate top-level definitions in [apps/projects/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/services.py).

Strict scope boundaries preserved throughout M2:
- Modified/created **test files and this M2 report only**.
- Left [apps/projects/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/services.py) (`mtime: 2026-12-08 13:35:53`, `SHA-256: d3c35c51b59f88f6ccd37695e42ced21cc53df4d0a631f19f2c8d0e1bed2fc25`), views, serializers, models, permissions, settings, migrations, React/frontend files, RISK-06 sign-off docs, and live `db.sqlite3` completely untouched.

---

## 2. Direct Query Service Tests Added ([apps/projects/test_queries.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/test_queries.py))

Added `DirectQueryServiceTests(TestCase)` (`7` direct functional tests + `3` audit-rollback tests = `10` new tests) calling `create_query`, `update_query_status`, and `create_query_comment` directly:

1. **`test_client_create_query_inactive_project_raises_error`**
   - Direct `create_query(...)` calls by a `CLIENT` user against `ProjectStatus.COMPLETED` and `ProjectStatus.ON_HOLD` projects raise `InactiveProjectQueryError` and persist no `ClientQuery`.
2. **`test_staff_create_query_inactive_project_succeeds`**
   - Verifies authorized studio staff (`queries.manage`) can raise queries directly on inactive non-deleted projects per effective runtime behavior.
3. **`test_update_query_status_missing_or_deleted_raises_query_not_found`**
   - Verifies `update_query_status(...)` raises `QueryNotFoundError` for non-existent query IDs, soft-deleted `ClientQuery` records (`is_deleted=True`), and queries belonging to soft-deleted projects (`project.is_deleted=True`).
4. **`test_create_query_comment_missing_or_deleted_raises_query_not_found`**
   - Verifies `create_query_comment(...)` raises `QueryNotFoundError` on missing, soft-deleted, or deleted-project queries (for both staff and client paths).
5. **`test_update_query_status_invalid_status_and_transition_raise_error`**
   - Verifies `InvalidQueryStatusTransitionError` on unrecognized status strings (`"archived_invalid"`) and disallowed transitions (`closed -> resolved`), confirming DB status remains unchanged.
6. **`test_reopening_query_clears_resolved_metadata`**
   - Verifies transitioning `open -> resolved` populates `resolved_at` and `resolved_by`, and reopening (`resolved -> open` and `closed -> in_progress`) clears `resolved_at = None` and `resolved_by = None`.
7. **`test_create_query_comment_unknown_visibility_falls_back_to_client_visible`**
   - Verifies unknown visibility strings passed by authorized staff to `create_query_comment(...)` fall back to `CommentVisibility.CLIENT_VISIBLE` (`"client_visible"`), while `CLIENT` accounts passing `"internal"` raise `InternalCommentForbiddenError`.

---

## 3. Audit-Failure Transaction Rollback Tests Added

Because all six target services import `log_create`, `log_update`, or `log_delete` locally inside function bodies from `apps.audit.services` and wrap DB persistence + audit writes inside `with transaction.atomic():`, rollback tests patch `apps.audit.services.log_create` / `log_update` / `log_delete` with `side_effect=RuntimeError(...)`:

### Query Functions ([apps/projects/test_queries.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/test_queries.py) — `DirectQueryServiceTests`)
- **`test_create_query_audit_failure_rolls_back_transaction`**: Confirms `ClientQuery.objects.count()` and `AuditLog.objects.count()` remain unchanged on `apps.audit.services.log_create` failure.
- **`test_update_query_status_audit_failure_rolls_back_transaction`**: Confirms `status` stays `QueryStatus.OPEN`, `resolved_at`/`resolved_by` stay `None`, and `AuditLog.objects.count()` remains unchanged on `apps.audit.services.log_update` failure.
- **`test_create_query_comment_audit_failure_rolls_back_transaction`**: Confirms `ClientQueryComment.objects.count()` and `AuditLog.objects.count()` remain unchanged on `apps.audit.services.log_create` failure.

### Daily Log Functions ([apps/projects/test_daily_logs.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/test_daily_logs.py) — `DailyLogServiceTests`)
- **`test_create_daily_log_audit_failure_rolls_back_transaction`**: Confirms `DailyLog.objects.count()` and `AuditLog.objects.count()` remain unchanged on `apps.audit.services.log_create` failure.
- **`test_update_daily_log_audit_failure_rolls_back_transaction`**: Confirms `workers` and `summary` revert to their prior persisted values and `AuditLog.objects.count()` remains unchanged on `apps.audit.services.log_update` failure.
- **`test_soft_delete_daily_log_audit_failure_rolls_back_transaction`**: Confirms `is_deleted` remains `False`, `deleted_at`/`deleted_by` remain `None`, and `AuditLog.objects.count()` remains unchanged on `apps.audit.services.log_delete` failure.

---

## 4. AST Duplicate-Definition Regression Guard ([apps/projects/test_service_ast_guards.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/test_service_ast_guards.py))

Created `ProjectServicesAstGuardTests(SimpleTestCase)` (`4` new tests) built on top-level `ast.parse` inspection (`collect_top_level_symbol_lines` and `assert_no_duplicate_top_level_definitions` inspecting `tree.body` for `ast.FunctionDef`, `ast.AsyncFunctionDef`, and `ast.ClassDef`):

- **Audited Symbols Verified Unique (Count `== 1`):**
  - Exceptions: `QueryNotFoundError`, `InactiveProjectQueryError`, `InvalidQueryStatusTransitionError`, `InternalCommentForbiddenError`, `QueryPermissionDeniedError`, `CommentNotFoundError`, `CommentPermissionDeniedError`
  - Functions: `create_query`, `update_query_status`, `create_query_comment`, `update_query`, `delete_query`, `create_daily_log`, `update_daily_log`, `soft_delete_daily_log`
  - Plus whole-module uniqueness check confirming zero duplicate top-level symbols across all of [apps/projects/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/services.py).
- **Controlled Negative & Edge Checks (In-Memory Only, Without Modifying Production Code):**
  - `test_ast_guard_detects_duplicate_top_level_definition_in_memory`: Confirms duplicate top-level definitions fail with an `AssertionError` reporting symbol name and exact line numbers (`[6, 9]`).
  - `test_ast_guard_detects_missing_required_symbol_in_memory`: Confirms missing required definitions (`count == 0`) fail with an `AssertionError`.
  - `test_ast_guard_ignores_nested_functions_and_class_methods`: Confirms identically named nested helpers (`_helper`) or class methods (`__init__`) do not trigger false positives.

---

## 5. Exact Files Changed

| File | Action | Notes |
| :--- | :--- | :--- |
| [apps/projects/test_queries.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/test_queries.py) | Modified (`+339 / -0`) | Added `DirectQueryServiceTests` (`10` tests: direct query edge/error/reopen/visibility cases + `3` rollback tests) |
| [apps/projects/test_daily_logs.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/test_daily_logs.py) | Modified (`+59 / -0`) | Added `3` audit-failure atomic rollback tests to `DailyLogServiceTests` |
| [apps/projects/test_service_ast_guards.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/test_service_ast_guards.py) | Created | Static AST duplicate-definition guard + `3` synthetic guard verification tests (`4` tests) |
| [RISK_07_M2_TEST_COVERAGE_REPORT.md](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/docs/RISK_07_M2_TEST_COVERAGE_REPORT.md) | Created | This M2 completion report |

Total workspace scan across `agara_cursor_setup` confirmed zero modifications to production files, frontend files, settings, migrations, RISK-06 documentation, or `db.sqlite3`.

---

## 6. Verification Results (Executed Post-Final Test Edit)

### Focused Test Suites
- **Command:** `agara_cursor_setup\Agara\venv\Scripts\python.exe agara_cursor_setup\Agara\manage.py test apps.projects.test_queries apps.projects.test_daily_logs apps.projects.test_service_ast_guards apps.core.test_risk_06_milestone4 apps.projects.test_client_isolation --verbosity=2`
- **Exit Code:** `0` (`OK`)
- **Result:** **`123` executed (`106` prior + `17` new M2 tests), `123` passed, `0` failed, `0` errors, `0` skipped** (`629.109s`)

### Full Backend Test Suite
- **Command:** `agara_cursor_setup\Agara\venv\Scripts\python.exe agara_cursor_setup\Agara\manage.py test apps --verbosity=2`
- **Exit Code:** `0` (`OK`)
- **Result:** **`1,133` executed (`1,116` prior + `17` new M2 tests), `1,133` passed, `0` failed, `0` errors, `0` skipped** (`4510.859s`)

### Django System & Migration Checks
- **Command:** `agara_cursor_setup\Agara\venv\Scripts\python.exe agara_cursor_setup\Agara\manage.py check`
  - **Exit Code:** `0` — `System check identified no issues (0 silenced).`
- **Command:** `agara_cursor_setup\Agara\venv\Scripts\python.exe agara_cursor_setup\Agara\manage.py makemigrations --check --dry-run`
  - **Exit Code:** `0` — `No changes detected`

---

## 7. Live Database Integrity Verification (`db.sqlite3`)

| Metric | Pre-M2 Baseline (`M1 End`) | Post-M2 Verification | Delta |
| :--- | :--- | :--- | :---: |
| **Database Path** | [db.sqlite3](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/db.sqlite3) | [db.sqlite3](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/db.sqlite3) | Unchanged |
| **File Size** | `1,941,504` bytes | `1,941,504` bytes | `0` |
| **Modification Timestamp** | `2026-12-08 11:51:07` | `2026-12-08 11:51:07` | Unchanged |
| **SHA-256 Hash** | `8020afd91aedacfaf09099833ec5084823d1bb3fdfb02ba8089b1a18a8ac0620` | `8020afd91aedacfaf09099833ec5084823d1bb3fdfb02ba8089b1a18a8ac0620` | **Exact Match** |
| **User Count** | `9` | `9` | `0` |
| **Client Count** | `4` | `4` | `0` |
| **AuditLog Count** | `1,378` | `1,378` | `0` |
| **AuditLog Triggers** | `audit_auditlog_prevent_delete`, `audit_auditlog_prevent_update` | `audit_auditlog_prevent_delete`, `audit_auditlog_prevent_update` | **Identical** |

---

## 8. Milestone Closure & M3 Status

**RISK-07 M2 STATUS: COMPLETE & VERIFIED**  
**RISK-07 M3 STATUS: NOT STARTED / NOT AUTHORIZED** *(Stopped cleanly after M2 verification and reporting as instructed.)*
