# RISK-06 – M5: Final Regression & Verification Report

**Project:** Agara Architect / ArchiFlow (Django + Django REST Framework Backend)  
**Milestone:** RISK-06 Milestone 5 (Final Regression, Authorization, Security, and Database-Integrity Verification)  
**Overall M5 Result:** **PASS**

---

## 1. Verification Date & Environment

- **Verification Date:** 2026-12-08 (local time `09:27`–`11:00` UTC+05:30)
- **Operating System:** `Windows-11-10.0.26320-SP0`
- **Python Version:** `3.12.10` (`agara_cursor_setup\Agara\venv\Scripts\python.exe`)
- **Django Version:** `5.2.17`
- **Django Project Root:** `c:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\Agara`
- **Configured Database (`config/settings.py`):** `django.db.backends.sqlite3` at `c:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\Agara\db.sqlite3` (`BASE_DIR / os.environ.get("AGARA_DB_NAME", "db.sqlite3")`)
- **Test Database Engine During Suite Run:** Isolated in-memory SQLite (`file:memorydb_default?mode=memory&cache=shared`)

---

## 2. Working-Tree Baseline

### Git Status
Git is **not initialized** in any workspace parent/root directory (`git -C ... status --short` returned `exit code 128`: `fatal: not a git repository (or any of the parent directories): .git` for `c:\Users\Admin\Downloads\agara_main_setup`, `...\agara_cursor_setup`, and `...\agara_cursor_setup\Agara`).

### Pre-Existing Workspace Changes (Since `2026-12-06`)
Filesystem inspection prior to M5 confirmed zero changes in `agara_cursor_setup\frontend_code` (`FRONTEND_MODS: []`) and recorded the following pre-existing RISK-06 Milestone 1–4 backend files:

- **Milestone 1 (`2026-12-06 01:14–02:13`):**
  - `apps/accounts/managers.py`
  - `apps/accounts/test_risk_06_milestone1.py`
  - Legacy `CO_FOUNDER` test fixture updates across `apps/accounts/test_accounts_authorization_remediation.py`, `apps/accounts/test_cofounder_restrictions.py`, `apps/accounts/test_phase_b1.py`, `apps/accounts/test_targeted_remediation.py`, `apps/accounts/test_user_management.py`, `apps/accounts/tests.py`, `apps/clients/test_client_accounts.py`, `apps/core/test_permission_consistency.py`, `apps/projects/test_client_portal_integration.py`, `apps/projects/test_queries.py`
- **Milestone 2 (`2026-12-07 11:22`, `14:15`):**
  - `apps/boq/views.py`, `apps/calendar/views.py`, `apps/clients/views.py`, `apps/configuration/views.py`, `apps/dashboard/views.py`, `apps/designs/views.py`, `apps/materials/views.py`, `apps/projects/finance_views.py`, `apps/projects/site_progress_views.py`, `apps/projects/views.py`, `apps/quotations/views.py`
  - `apps/core/test_risk_06_milestone2.py`
- **Milestone 3 (`2026-12-07 12:40–15:58`):**
  - `apps/core/permissions.py`, `apps/configuration/selectors.py`, `apps/projects/finance_calculations.py`, `apps/dashboard/business_alerts.py`, `apps/dashboard/selectors.py`, `apps/calendar/selectors.py`, `apps/clients/selectors.py`, `apps/designs/selectors.py`, `apps/documents/selectors.py`, `apps/materials/selectors.py`, `apps/quotations/selectors.py`, `apps/boq/selectors.py`, `apps/boq/serializers.py`, `apps/projects/selectors.py`
  - `apps/core/test_risk_06_milestone3.py` and selector-caller updates in `apps/boq/tests.py`, `apps/calendar/tests.py`, `apps/dashboard/test_business_alerts.py`, `apps/dashboard/test_dashboard.py`, `apps/dashboard/test_finance_authorization_hardening.py`, `apps/dashboard/test_reports.py`, `apps/designs/tests.py`, `apps/documents/tests.py`, `apps/projects/test_daily_logs.py`, `apps/projects/test_finance.py`, `apps/projects/test_site_issues.py`, `apps/projects/test_site_progress.py`, `apps/projects/test_tasks.py`, `apps/projects/tests.py`, `apps/quotations/tests.py`
- **Milestone 4 (`2026-12-07 17:15–19:44`):**
  - `apps/boq/services.py`, `apps/calendar/services.py`, `apps/clients/services.py`, `apps/configuration/services.py`, `apps/dashboard/services.py`, `apps/designs/services.py`, `apps/documents/services.py`, `apps/materials/services.py`, `apps/projects/services.py`, `apps/quotations/services.py`
  - `apps/core/test_risk_06_milestone4.py`, `apps/clients/test_communications.py`, `apps/projects/test_client_isolation.py`

### Changes Produced During M5
- **Source code, tests, migrations, settings, live DB, frontend:** **0 modifications**.
- **Report artifact created:** `c:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\Agara\docs\RISK_06_M5_FINAL_VERIFICATION_REPORT.md` (this report).

---

## 3. Commands Actually Executed

1. **Pre-verification read-only baseline check (SQLite SHA-256, record counts, triggers, env, git, file mtimes):**
   - `agara_cursor_setup\Agara\venv\Scripts\python.exe C:\Users\Admin\.gemini\antigravity\brain\fa746b5c-8b6a-4353-a0df-4ff4b5f7cd60\scratch\m5_baseline.py`
2. **Pre-suite Django system and migration checks:**
   - `agara_cursor_setup\Agara\venv\Scripts\python.exe agara_cursor_setup\Agara\manage.py check`
   - `agara_cursor_setup\Agara\venv\Scripts\python.exe agara_cursor_setup\Agara\manage.py makemigrations --check --dry-run`
3. **Full backend regression suite:**
   - `agara_cursor_setup\Agara\venv\Scripts\python.exe agara_cursor_setup\Agara\manage.py test apps --verbosity=2`
4. **Post-suite log & test-coverage analysis scripts (read-only):**
   - AST test inventory (`m5_inventory_tests.py`), Finance/Settings coverage scan, warning classification, and per-module test count summary on `task-39407` output.
5. **Post-verification read-only database integrity & Django checks:**
   - `agara_cursor_setup\Agara\venv\Scripts\python.exe C:\Users\Admin\.gemini\antigravity\brain\fa746b5c-8b6a-4353-a0df-4ff4b5f7cd60\scratch\m5_baseline.py`
   - `agara_cursor_setup\Agara\venv\Scripts\python.exe agara_cursor_setup\Agara\manage.py check`
   - `agara_cursor_setup\Agara\venv\Scripts\python.exe agara_cursor_setup\Agara\manage.py makemigrations --check --dry-run`

---

## 4. Full Backend Test Results

- **Command:** `agara_cursor_setup\Agara\venv\Scripts\python.exe agara_cursor_setup\Agara\manage.py test apps --verbosity=2`
- **Exit Code:** `0`
- **Total Tests Executed:** `1,116`
- **Passed:** `1,116`
- **Failed:** `0`
- **Errors:** `0`
- **Skipped:** `0`
- **Duration:** `5274.583s` (`OK`)
- **Final Output Line:** `System check identified no issues (0 silenced).`

### Warnings Observed
- **Total warning lines:** `444` (all emitted by `drf_spectacular` during OpenAPI schema generation tests in `apps.core.test_risk_05_remediation`):
  - `369` lines: `Warning [...]: could not resolve authenticator <class 'apps.core.authentication.OptionalAdminAuthentication'>`
  - `75` lines: `Warning: operationId ... has collisions [...]. resolving with numeral suffixes.`
- **Security / Deprecation / Compatibility Warnings:** `0` (`OTHER_WARNS: 0`).
- **Expected negative-test audit log messages:** Negative authorization tests using `SimpleNamespace` fake user objects log `Failed to record ACCESS_DENIED audit log for Permission:... ("AuditLog.user" must be a "User" instance.)` intentionally while asserting fail-closed denial.

### Executed Count Breakdown by Test Module (All 45 Modules, Total = 1,116)
| Module | Count | Module | Count | Module | Count |
| :--- | ---: | :--- | ---: | :--- | ---: |
| `apps.accounts.test_accounts_authorization_remediation` | 5 | `apps.clients.test_communications` | 20 | `apps.documents.test_cloudinary_delivery_security` | 11 |
| `apps.accounts.test_cofounder_restrictions` | 59 | `apps.clients.tests` | 28 | `apps.documents.tests` | 66 |
| `apps.accounts.test_phase1_p0_remediation` | 12 | `apps.configuration.tests` | 16 | `apps.materials.tests` | 25 |
| `apps.accounts.test_phase2_p1_hardening` | 9 | `apps.core.test_permission_consistency` | 6 | `apps.projects.test_client_isolation` | 28 |
| `apps.accounts.test_phase_b1` | 15 | `apps.core.test_risk_01_02_remediation` | 8 | `apps.projects.test_client_portal_integration` | 21 |
| `apps.accounts.test_risk_04_remediation` | 7 | `apps.core.test_risk_05_remediation` | 12 | `apps.projects.test_daily_logs` | 37 |
| `apps.accounts.test_risk_06_milestone1` | 6 | `apps.core.test_risk_06_milestone2` | 7 | `apps.projects.test_finance` | 42 |
| `apps.accounts.test_targeted_remediation` | 11 | `apps.core.test_risk_06_milestone3` | 8 | `apps.projects.test_project_create_client_account` | 11 |
| `apps.accounts.test_two_founder_admin_permissions` | 46 | `apps.core.test_risk_06_milestone4` | 6 | `apps.projects.test_project_improvements` | 9 |
| `apps.accounts.test_user_management` | 50 | `apps.core.tests` | 5 | `apps.projects.test_queries` | 35 |
| `apps.accounts.tests` | 54 | `apps.dashboard.test_business_alerts` | 45 | `apps.projects.test_site_issues` | 32 |
| `apps.audit.tests` | 9 | `apps.dashboard.test_dashboard` | 20 | `apps.projects.test_site_progress` | 21 |
| `apps.boq.tests` | 42 | `apps.dashboard.test_finance_authorization_hardening` | 3 | `apps.projects.test_tasks` | 33 |
| `apps.calendar.tests` | 22 | `apps.dashboard.test_reports` | 19 | `apps.projects.tests` | 74 |
| `apps.clients.test_client_accounts` | 17 | `apps.designs.tests` | 45 | `apps.quotations.tests` | 59 |

---

## 5. Authorization Regression Matrix

All 7 user/state categories (**Active Founder**, **Active Admin with required permission**, **Active Admin without required permission**, **Active Client**, **Anonymous user**, **Inactive user**, **Missing user `None`**, plus legacy saved `CO_FOUNDER` and invalid roles) passed all assertions across selectors, dashboard/reports, finance/settings, and mutation services.

### 5.1 Selector Behavior (`test_risk_06_milestone3`, `test_risk_01_02_remediation`, `test_client_isolation`)
- **List selectors:** `None`, `AnonymousUser()`, inactive Admin, and inactive Founder return empty `.none()` QuerySets (`count() == 0`). Verified across studio lists (`list_clients`, `list_deleted_*`, `list_expenses`, `list_project_tasks`, `list_project_daily_logs`, `list_boqs`, `list_materials`, `list_quotations`, `list_calendar_events`, etc.) and Client-scoped lists (`list_projects`, `list_invoices`, `list_payments`, `list_designs`, `list_project_queries`, `list_query_comments`, `list_project_milestones`).
- **Object selectors:** `None`, `AnonymousUser()`, inactive Admin, and inactive Founder return `None` without raising unhandled exceptions (`get_active_*`, `get_deleted_*`, `get_company_settings`, `get_query`, `get_query_comment`, `get_daily_log`, `get_project_task`, `get_site_issue`).
- **Active unauthorized users:** Active Admin without required permission, deprecated `CO_FOUNDER`, invalid role, and Client calling studio-only selectors receive `PermissionDenied`.
- **Client scoping & safe `None` behavior:** Active Clients receive only their own records; cross-client lookups (`project_b`, `design_b`, `invoice_b`, `payment_b`, cross-client `get_project_finance_summary` / `get_finance_summary_for_project`) and internal lookups (`doc_a_internal`, `query_comment_internal`) return `None` cleanly (and log `ACCESS_DENIED` on cross-client probes without disclosing existence).

### 5.2 Dashboard & Reporting (`test_risk_06_milestone3`, `test_finance_authorization_hardening`, `test_reports`, `test_dashboard`, `test_business_alerts`)
- **Founder:** Retains full studio dashboard, `reports.*`, `finance.*`, and PDF export access.
- **Studio dashboard (`get_dashboard_data`, `GET /api/dashboard/`):** Enforces `reports.view`; omits `revenue`, `active_boq_value`, and `payment` alerts when `finance.view` is absent; rejects missing/anon/inactive/Client/`CO_FOUNDER`/unauthorized Admin with `PermissionDenied`.
- **Client dashboard exception (`get_client_dashboard_data`, `GET /api/dashboard/`):** Active Clients access own-client scoped metrics without needing `reports.view` or `finance.view`; `expense_total` and `revenue` are omitted; approval queue, upcoming events, and alerts remain strictly own-client scoped; deleted/orphan Client profiles return empty-safe metrics.
- **Project finance summary (`get_project_finance_summary`, `get_finance_summary_for_project`):** Active Client accesses own active project summary **without** `expense_total`; cross-client or deleted project returns `None` and logs `ACCESS_DENIED`; missing/anon/inactive/`CO_FOUNDER`/unpermitted Admin receive `PermissionDenied`.
- **Business & payment alerts (`get_business_alerts`, `_payment_alerts`):** Missing/anon/inactive return `[]`; Client receives own-client alerts only; Admin requires `reports.view` (with `payment` alerts omitted unless `finance.view` is also held; direct `_payment_alerts` raises `PermissionDenied` without `finance.view`).
- **Reports & exports (`get_project_summary_report`, `get_boq_summary_report`, `get_client_portfolio_report`, `get_financial_summary_report`, `get_report_data`, `generate_report_pdf_document`):**
  - Report views enforce `reports.view` (Admin with `reports.export` only is denied).
  - Financial report view requires both `reports.view` and `finance.view`.
  - Non-financial report selectors strip financial fields when `finance.view` is absent.
  - Export selector (`get_report_data`) and PDF service (`generate_report_pdf_document`) enforce `reports.export` (`reports.view`-only Admin denied), plus `finance.view` for `FINANCIAL_SUMMARY`, before DB lookups, PDF generation, or Cloudinary upload.
- **BOQ total & dashboard aggregate helpers (`get_category_total`, `get_floor_area_total`, `get_boq_total`, `get_pending_approvals_count`, `get_execution_progress_percent`):** Independently enforce `boq.view`/`boq.restore|delete`/`reports.view` and Client scoping on direct Python calls.

### 5.3 Finance & Settings (`test_risk_06_milestone2`, `test_risk_06_milestone3`, `test_risk_06_milestone4`, `apps/projects/finance_views.py`, `apps/configuration/views.py`)
- **Finance detail permissions:** Verified DRF `get_permissions()` wiring, Milestone 2 caller pass-through spies, and Milestone 3 selector enforcement:
  - `GET` (`/api/invoices|expenses|payments/<id>/`): requires `finance.view` (or Client read-only own `invoice`/`payment`; Clients blocked from `expenses`).
  - `PATCH`/`PUT`: requires `finance.update` (`finance.view`-only Admin rejected with `PermissionDenied` at view & selector layers).
  - `DELETE`: requires `finance.delete` (`finance.view`/`finance.update`-only Admin rejected with `PermissionDenied` at view & selector layers).
- **Company settings permissions:** Verified DRF `get_permissions()` wiring, Milestone 2 pass-through spies, Milestone 3 selector tests, and Milestone 4 service tests:
  - `GET /api/settings/`: `IsStudioPermission("settings.view")` and `get_company_settings(..., required_permission="settings.view")`.
  - `PATCH /api/settings/`: `IsStudioPermission("settings.update")`, `get_company_settings(..., required_permission="settings.update")`, and `update_company_settings(...)` enforcing `settings.update` **before** `_get_company_settings_instance()` (`CompanySettings.objects.count()` remains `0` on denied calls).

### 5.4 Mutation Services (`test_risk_06_milestone4`, `test_clients`, `test_communications`, `test_client_isolation`, `test_finance`, `test_daily_logs`, `test_queries`, `apps/quotations/tests`)
Verified direct Python service enforcement independent of DRF views across all modules:
- **Configuration (`update_company_settings`):** `settings.update` enforced prior to singleton creation/lookup.
- **Dashboard (`generate_report_pdf_document`):** `reports.export` (+ `finance.view` for `FINANCIAL_SUMMARY`) enforced prior to DB lookups, ReportLab PDF rendering, and Cloudinary upload (`assert_not_called()` verified).
- **Clients & Communications:** `clients.create`/`update`/`delete`/`restore`, `communications.create`, Founder-only `create_client_account` (`PrivilegeEscalationError`) and `permanent_delete_client`, and `clients.delete` enforced on `soft_delete_client_communication` (verified `communications.create`-only Admin is denied).
- **BOQ (`create_boq`, `create/update/soft_delete` for floor area/category/item, `soft_delete_boq`, `restore_boq`, Founder-only `permanent_delete_boq`):** `boq.create`/`update`/`delete`/`restore` enforced.
- **Calendar & Milestones:** `calendar.manage` enforced for calendar events; `("calendar.manage", "site_progress.manage")` OR-rule enforced for `create_project_milestone`, `update_project_milestone`, `soft_delete_project_milestone`; Founder-only `permanent_delete_*`.
- **Designs & Documents:** `designs.upload`/`update`/`delete`/`restore` and `documents.upload`/`update`/`delete`/`restore` (+ `finance.view` for `DocumentType.REPORT`) enforced **before** DB/Cloudinary `upload_file`/`check_file_exists`/`delete_file` calls (`assert_not_called()` verified); Founder-only `permanent_delete_*`.
- **Materials, Categories, Subcategories:** `materials.create`/`update`/`delete`/`restore` enforced; Founder-only `permanent_delete_*`.
- **Quotations & Versions:** `quotations.create` enforced on `create_quotation`, `create_quotation_version`, `add_boq_line_item`, `add_manual_line_item`, `add_boq_line_items`, and `create_quotation_with_boq_items` (uses private `_freeze_quotation_version_impl` internally without requiring `quotations.freeze` on creation); `quotations.update` on updates/discount/status; `quotations.delete` on soft-delete/line-item delete; `quotations.restore` on restore; standalone `freeze_quotation_version` strictly enforces `quotations.freeze`; `quotations.generate_pdf` enforced before PDF/Cloudinary calls (`assert_not_called()` verified); Founder-only `permanent_delete_quotation`.
- **Projects, Progress, Tasks, Site Issues, Daily Logs, Queries, Finance:**
  - `projects.create`/`update`/`delete`/`restore` + Founder-only `permanent_delete_project`.
  - `site_progress.manage` on `update_project_progress`, `ProjectTask`, and `SiteIssue` mutations.
  - `("calendar.manage", "site_progress.manage")` OR-rule on `create_daily_log`, `update_daily_log`, `soft_delete_daily_log`.
  - Client queries & comments: active Client own-project `create_query`, `update_query`, `delete_query`, `create_query_comment`, `update_query_comment`, `delete_query_comment` preserved; internal comments blocked for Clients (`InternalCommentForbiddenError`); `update_query_status` strictly studio-only (`queries.manage`); cross-client and unpermitted calls denied cleanly with zero business mutation audit entries.
  - Finance (`create`/`update`/`soft_delete`/`restore` for invoice, expense, payment): action-specific `finance.create`/`update`/`delete`/`restore` + Founder-only `permanent_delete_*`.

---

## 6. API Regression Results

Covered by `apps.accounts.tests`, `apps.accounts.test_user_management`, `apps.core.test_risk_05_remediation`, `apps.projects.test_client_isolation`, `apps.projects.test_client_portal_integration`, and domain API test suites (`1,116/1,116` passing):
- **Auth & Tokens:** Token login/replacement on re-login, logout revoking only requesting token, inactive user 401/rejection, client soft-delete token revocation, and password reset token revocation (`apps.accounts.tests`, `test_client_isolation`).
- **Public Auth vs Protected Endpoints:** `/api/auth/login/`, `/api/auth/password-reset/`, and `/api/auth/password-reset-confirm/` remain intentionally `AllowAny`; `/api/` root and global DRF `DEFAULT_PERMISSION_CLASSES` enforce `IsAuthenticated`; protected domain routes reject anonymous (`401`) and unauthorized roles (`403` / safe `404`).
- **Founder-Only Schema & Docs (`test_risk_05_remediation`):** `/api/schema/`, `/api/docs/`, `/api/redoc/`, `/swagger/`, `/docs/` deny anonymous/inactive (`401`) and Admin/Client (`403`), allow active Founder (`200` / `302` -> `/api/docs/`), and generate no `ACCESS_DENIED` audit side effects.
- **Role Boundaries & Response Envelopes:** Response envelopes (`{"success": True, "data": ...}` / domain keys like `"report"`, `"result"`, `"settings"`), pagination (`{"success": True, "count", "next", "previous", "data"}`), error shapes (`{"success": False, "errors": ...}`), camelCase input aliases, and Client-safe serializers (omitting internal notes, expense totals, budgets, internal docs/comments) verified intact without API contract regressions.

---

## 7. RISK-03 AuditLog Integrity Verification

### Live SQLite Database Trigger Definitions (`audit_auditlog`)
Read-only query of `sqlite_master` on `db.sqlite3` confirmed both RISK-03 Option A triggers remain installed verbatim:

1. **`audit_auditlog_prevent_delete` (BEFORE DELETE ON `audit_auditlog`):**
```sql
CREATE TRIGGER audit_auditlog_prevent_delete
BEFORE DELETE ON audit_auditlog
FOR EACH ROW
BEGIN
    SELECT RAISE(ABORT, 'AuditLog records are append-only and cannot be deleted.');
END
```

2. **`audit_auditlog_prevent_update` (BEFORE UPDATE ON `audit_auditlog`):**
```sql
CREATE TRIGGER audit_auditlog_prevent_update
BEFORE UPDATE ON audit_auditlog
FOR EACH ROW
WHEN NOT (
    OLD.user_id IS NOT NULL
    AND NEW.user_id IS NULL
    AND NEW.id IS OLD.id
    AND NEW.action IS OLD.action
    AND NEW.entity_type IS OLD.entity_type
    AND NEW.entity_id IS OLD.entity_id
    AND NEW.old_value IS OLD.old_value
    AND NEW.new_value IS OLD.new_value
    AND NEW.ip_address IS OLD.ip_address
    AND NEW.created_at IS OLD.created_at
)
BEGIN
    SELECT RAISE(ABORT, 'AuditLog records are append-only and cannot be updated.');
END
```

### Automated Verification Evidence (`apps.audit.tests` – 9/9 passed; `test_targeted_remediation` passed)
- Verified `BEFORE DELETE` and `BEFORE UPDATE` SQLite triggers exist and cleanly block raw SQL `UPDATE` and `DELETE` payloads (`DatabaseError`), including attempted `user_id = NULL` updates paired with other column edits or when `OLD.user_id` is already `NULL`.
- Verified narrow Option A exception permits **only** `OLD.user_id IS NOT NULL -> NEW.user_id IS NULL` when all remaining columns are unchanged, preserving `permanent_delete_user_account()` `SET_NULL` integrity for deleted Admins and Client users while keeping historical logs intact.
- Verified ORM write guards reject instance `save()`/`delete()`, QuerySet `update()`/`delete()`/`bulk_update()`, keyword `bulk_create(update_conflicts=True)`, and **positional** `bulk_create([entry], None, False, True, ...)` (`PermissionError`).
- Verified all canonical `log_audit`/`log_create`/`log_update`/`log_delete`/`AuditLog.objects.create`/`bulk_create` insert paths and read-only `AuditLogAdmin` controls work normally.

---

## 8. Django System Check Results

Command: `agara_cursor_setup\Agara\venv\Scripts\python.exe agara_cursor_setup\Agara\manage.py check` (run pre-suite and re-run post-suite):
```text
System check identified no issues (0 silenced).
```
Exit code: `0`.

---

## 9. Migration Check Results

Command: `agara_cursor_setup\Agara\venv\Scripts\python.exe agara_cursor_setup\Agara\manage.py makemigrations --check --dry-run` (run pre-suite and re-run post-suite):
```text
No changes detected
```
Exit code: `0`. No migrations were created or applied during M5.

---

## 10. Pre/Post Database Hash Comparison

| Metric | M5 Pre-Verification Baseline | M5 Post-Verification Check | Delta |
| :--- | :--- | :--- | :--- |
| **Database Path** | `c:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\Agara\db.sqlite3` | `c:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\Agara\db.sqlite3` | Unchanged |
| **File Size** | `1,941,504` bytes | `1,941,504` bytes | `0` |
| **File Modified Timestamp** | `2026-12-06 17:34:25` | `2026-12-06 17:34:25` | Unchanged |
| **SHA-256 Hash** | `81de80b0beabb630c6afb7138671293933fe3ceac7677692ff44e78b6e80e6e4` | `81de80b0beabb630c6afb7138671293933fe3ceac7677692ff44e78b6e80e6e4` | **Exact Match** |

---

## 11. User, Client, and AuditLog Count Comparison

| Table / Check | M5 Pre-Verification Baseline | M5 Post-Verification Check | Delta |
| :--- | ---: | ---: | ---: |
| `accounts_user` (`USERS`) | `9` | `9` | `0` |
| `clients_client` (`CLIENTS`) | `4` | `4` | `0` |
| `audit_auditlog` (`AUDITLOG`) | `1,375` | `1,375` | `0` |
| `sqlite_master` (`audit_auditlog` triggers) | `2` (`prevent_delete`, `prevent_update`) | `2` (`prevent_delete`, `prevent_update`) | Identical SQL definitions |

---

## 12. Failures, Warnings, Limitations, and Unverified Scenarios

- **Failures / Errors / Skips:** None (`0` failed, `0` errors, `0` skipped out of `1,116` tests).
- **Warnings:** `444` `drf_spectacular` OpenAPI schema generation warnings (`369` unresolved custom `OptionalAdminAuthentication` class warnings, `75` duplicate `operationId` suffix-resolution warnings); `0` Python/Django security or deprecation warnings.
- **Limitations / Scope Boundaries Observed:**
  - **No Git Repository:** Workspace lacks `.git`, so baseline file tracking relies on filesystem timestamps (`mtime`) rather than Git commit/diff history.
  - **Mocked External Services:** Cloudinary uploads/checks/deletions and ReportLab PDF rendering run with unit/integration mocks and unmocked-network safety guards (`test_unmocked_cloudinary_call_aborts_with_safety_violation`); live third-party Cloudinary/SMTP endpoints were not contacted.
  - **Shadowed Definitions Deferred to RISK-07:** Duplicate shadowed definitions in `apps/projects/services.py` (`create_query`, `update_query_status`, `create_query_comment`, `create_daily_log`, `update_daily_log`, `soft_delete_daily_log`) remain untouched above their effective runtime bindings per Milestone 4/5 scope restrictions.
  - **Fine-Grained Single-Permission Negative HTTP Coverage:** While DRF view `get_permissions()` declarations (`apps/projects/finance_views.py`, `apps/configuration/views.py`), caller pass-through spies (`test_risk_06_milestone2`), and selector/service denials (`test_risk_06_milestone3`, `test_risk_06_milestone4`) directly cover partial-Admin single-permission boundaries (e.g., `finance.view`-only on `PATCH`/`DELETE` or `settings.update`-only on `GET`), individual dedicated HTTP tests for every partial-permission Admin permutation on every detail route are verified primarily via view-permission inspection + selector/service tests rather than separate HTTP test methods for each permutation.
  - **SQLite Runtime:** Active configuration targets SQLite; non-SQLite databases rely on migration hook vendor no-op tests (`test_non_sqlite_migration_hooks_are_safe_noops`).

---

## 13. Discovered Defects

- **None.** No authorization, security, API regression, or database-integrity defects were discovered during M5 verification.

---

## 14. Overall M5 Result

**PASS** — All `1,116` backend tests executed cleanly (`0` failures, `0` errors, `0` skips), Django system and migration checks returned no issues or pending changes, RISK-03 `audit_auditlog` triggers and Option A semantics remain verified intact, and the live `db.sqlite3` SHA-256 hash and row counts remained 100% unchanged throughout M5 verification.
