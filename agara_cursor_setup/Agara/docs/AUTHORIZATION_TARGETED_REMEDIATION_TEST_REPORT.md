# AGARA ARCHITECT — TARGETED AUTHORIZATION REMEDIATION TEST REPORT

**Document ID:** `ARCHIFLOW-AUTH-TARG-TEST-001`  
**Project:** Agara Architect / ArchiFlow (Django Backend)  
**Date:** 03 December 2026  
**Final Verification Run:** `task-36653` (Executed cleanly after the final source and test edit)  
**Status:** **`PASS`** — **1,039 / 1,039 Tests Passing (`0` Failures, `0` Errors, `0` Skipped)**

---

## 1. Authoritative Final Verification Run (`task-36653`)

| Check / Command | Exact Observed Output | Status |
| :--- | :--- | :---: |
| **`.\venv\Scripts\python.exe manage.py check`** | `System check identified no issues (0 silenced).` | **`PASS`** |
| **`.\venv\Scripts\python.exe manage.py makemigrations --check --dry-run`** | `No changes detected` | **`PASS`** |
| **`DiscoverRunner().build_suite(['apps']).countTestCases()`** | `Found 1039 test(s).` / `DISCOVERED_TOTAL: 1039` | **`PASS`** |
| **`.\venv\Scripts\python.exe manage.py test apps --verbosity=2`** | `Found 1039 test(s).` ... **`Ran 1039 tests in 3038.619s — OK`** | **`PASS`** |
| **`manage.py showmigrations --list \| Select-String "\[ \]"`** | *(Empty — zero unapplied migrations)* | **`PASS`** |
| **Total Tests Discovered & Reconciled** | **1,039** (`34` modules) | **`PASS`** |
| **Total Tests Executed** | **1,039** | **`PASS`** |
| **Passed (`... ok`)** | **1,039** | **`PASS`** |
| **Failed** | **0** | **`PASS`** |
| **Errors** | **0** | **`PASS`** |
| **Skipped** | **0** | **`PASS`** |
| **Execution Duration** | **`3038.619s`** (~50.6 minutes) | — |

---

## 2. New Regression Suite Added (`apps/accounts/test_targeted_remediation.py`)

Added [apps/accounts/test_targeted_remediation.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/test_targeted_remediation.py) (`11` test methods covering all `15` required targeted regression scenarios + SQLite lock retry):

| Test Method | Coverage Mapping | Result |
| :--- | :--- | :---: |
| `test_01_canonical_permission_overrides_legacy_restriction_conflicts` | Conflicting `legacy=True` vs `canonical=False`/absent on API & helpers | **`PASS`** |
| `test_02_and_03_explicit_false_and_missing_permissions_deny_access` | Explicit `False` & missing `{}` deny access (`403` + `PermissionDenied`) | **`PASS`** |
| `test_04_and_05_unauthenticated_inactive_and_invalid_role_fail_closed` | `None`, `AnonymousUser`, `is_active=False`, invalid role across service guards & user services | **`PASS`** |
| `test_06_cofounder_role_creation_and_is_studio_permission_bypass_eliminated` | Blocks `CO_FOUNDER` creation/update across API, service, Django `UserAdmin`, & `{}` fallthrough | **`PASS`** |
| `test_07_and_10_founders_remain_equal_and_non_founder_cannot_manage_founders` | Equal Slot 1 & Slot 2 parity, mutual protection, Admin denied on Founder | **`PASS`** |
| `test_08_unauthorized_project_creation_with_nested_client_account_returns_403` | `POST /api/projects/` with `projects.create` & `account` returns HTTP `403` (not 500) + rollback | **`PASS`** |
| `test_09_client_account_management_is_strictly_founder_only` | Admin (with `clients.manage_portal` + `clients.create` + `users.view`) gets `403` on create/activate/deactivate/`PATCH` | **`PASS`** |
| `test_11_and_12_audit_log_bulk_update_and_bulk_delete_blocked` | `save()`, instance `delete()`, `QuerySet.update()`, `QuerySet.delete()`, `bulk_update()`, `bulk_create(update_conflicts=True)` all raise `PermissionError`; `bulk_create()` append works | **`PASS`** |
| `test_14_and_15_project_activity_isolation_and_soft_delete_internal_exclusion` | Excludes soft-deleted Document/Design/Invoice/Payment/Milestone/Query, internal Docs, BOQ, deleted projects (`404`), cross-project (`404` + `ACCESS_DENIED`) | **`PASS`** |
| `test_13_concurrent_founder_creation_assigns_distinct_slots_and_blocks_third` | 4-thread `ThreadPoolExecutor` (`TransactionTestCase`): exactly Slots 1 & 2 succeed; 2 raise `IntegrityError` | **`PASS`** |
| `test_13b_sqlite_locked_error_retries_and_allocates_safely` | Simulated transient SQLite `OperationalError("database is locked")` retries cleanly without corrupting slots | **`PASS`** |

*(Additional regression test added in [test_project_create_client_account.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/test_project_create_client_account.py): `test_admin_can_create_project_without_account_but_denied_nested_account`.)*

---

## 3. Obsolete Pre-Remediation Fixture Alignments

Zero security assertions or negative checks were weakened. Only pre-remediation tests that explicitly asserted deprecated behaviors (`CO_FOUNDER` creation, legacy `can_*` keys overriding missing canonical keys, or Admin Client account creation) were aligned to the approved architecture:
1. [apps/accounts/test_phase1_p0_remediation.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/test_phase1_p0_remediation.py): `test_users_view_and_manage_portal_permissions` asserts Admin with `clients.manage_portal=True` receives `403`, while Founder creates the Client login (`201`).
2. [apps/clients/test_client_accounts.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/test_client_accounts.py): `test_12_admin_can_manage_client_accounts` asserts Admin receives `403` on create/activate/deactivate while Founder succeeds; `test_15_prevent_invalid_role_to_client_associations` checks `UserRole.ADMIN` client linkage rejection and deprecated `UserRole.CO_FOUNDER` rejection.
3. [apps/accounts/test_user_management.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/test_user_management.py): Updated `test_cofounder_with_permission_sees_operational_users`, `test_founder_can_create_cofounder_with_restrictions` (`400` deprecated), `test_admin_can_create_admin_and_client` (`403` for Admin client creation), and `test_last_active_founder_cannot_be_deleted` (inactive actor raises `PrivilegeEscalationError`; active mutual deletion raises `FounderProtectionError`).
4. [apps/projects/test_project_create_client_account.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/test_project_create_client_account.py): Authenticated project+account integration flows as Founder (`self.founder_user`) and added Admin nested-account denial test (`403` + rollback).
5. [apps/accounts/test_cofounder_restrictions.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/test_cofounder_restrictions.py): Updated `self.cofounder_allowed` fixture to explicit canonical keys, updated user-creation tests to `403` (Founder-only), updated `settings.view` denial verification, updated `test_cofounder_cannot_elevate_own_restrictions` (`400`/`403` + unchanged `{}`), and updated canonical error string / audit log expectations.
6. [apps/projects/test_client_portal_integration.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/test_client_portal_integration.py): `test_cofounder_settings_restriction_enforced` now asserts legacy `can_edit_settings=True` without `settings.update=True` is denied (`403`), while canonical `settings.update=True` succeeds (`200`).

---

## 4. Reconciled Full 34-Module Test Breakdown (`task-36653`, Total = `1,039`)

| # | Test Module | Discovered & Executed | `ok` | Fail / Error / Skip |
| :-: | :--- | :---: | :---: | :---: |
| 1 | `apps.accounts.test_cofounder_restrictions` | 59 | 59 | 0 |
| 2 | `apps.accounts.test_phase1_p0_remediation` | 12 | 12 | 0 |
| 3 | `apps.accounts.test_phase2_p1_hardening` | 9 | 9 | 0 |
| 4 | `apps.accounts.test_phase_b1` | 15 | 15 | 0 |
| 5 | `apps.accounts.test_targeted_remediation` | 11 | 11 | 0 |
| 6 | `apps.accounts.test_two_founder_admin_permissions` | 46 | 46 | 0 |
| 7 | `apps.accounts.test_user_management` | 50 | 50 | 0 |
| 8 | `apps.accounts.tests` | 54 | 54 | 0 |
| 9 | `apps.boq.tests` | 42 | 42 | 0 |
| 10 | `apps.calendar.tests` | 22 | 22 | 0 |
| 11 | `apps.clients.test_client_accounts` | 17 | 17 | 0 |
| 12 | `apps.clients.test_communications` | 20 | 20 | 0 |
| 13 | `apps.clients.tests` | 28 | 28 | 0 |
| 14 | `apps.configuration.tests` | 16 | 16 | 0 |
| 15 | `apps.core.tests` | 5 | 5 | 0 |
| 16 | `apps.dashboard.test_business_alerts` | 45 | 45 | 0 |
| 17 | `apps.dashboard.test_dashboard` | 20 | 20 | 0 |
| 18 | `apps.dashboard.test_reports` | 19 | 19 | 0 |
| 19 | `apps.designs.tests` | 45 | 45 | 0 |
| 20 | `apps.documents.test_cloudinary_delivery_security` | 11 | 11 | 0 |
| 21 | `apps.documents.tests` | 66 | 66 | 0 |
| 22 | `apps.materials.tests` | 25 | 25 | 0 |
| 23 | `apps.projects.test_client_isolation` | 28 | 28 | 0 |
| 24 | `apps.projects.test_client_portal_integration` | 21 | 21 | 0 |
| 25 | `apps.projects.test_daily_logs` | 37 | 37 | 0 |
| 26 | `apps.projects.test_finance` | 42 | 42 | 0 |
| 27 | `apps.projects.test_project_create_client_account` | 11 | 11 | 0 |
| 28 | `apps.projects.test_project_improvements` | 9 | 9 | 0 |
| 29 | `apps.projects.test_queries` | 35 | 35 | 0 |
| 30 | `apps.projects.test_site_issues` | 32 | 32 | 0 |
| 31 | `apps.projects.test_site_progress` | 21 | 21 | 0 |
| 32 | `apps.projects.test_tasks` | 33 | 33 | 0 |
| 33 | `apps.projects.tests` | 74 | 74 | 0 |
| 34 | `apps.quotations.tests` | 59 | 59 | 0 |
| | **Total (`34` Modules)** | **1,039** | **1,039** | **0** |
