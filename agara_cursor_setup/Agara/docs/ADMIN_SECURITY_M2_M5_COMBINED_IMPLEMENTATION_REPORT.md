# Admin Security Remediation – Combined Phase (M2–M5) Implementation Report

**Document ID:** `ARCHIFLOW-ADMIN-SEC-M2-M5-001`  
**Completion Date:** `2026-12-09`  
**Scope:** Admin Security Remediation Milestones **M2, M3, M4, and M5** (M1 preserved untouched)  
**Status:** **COMPLETE & VERIFIED (COMBINED FOCUSED & REGRESSION SUITES PASS)**

---

## 1. Executive Summary

All four verified Admin Security Phase 1 findings covered by this combined remediation phase (**M2–M5**) have been implemented in the Django/DRF backend without modifying M1 (`ProjectProgressView` / `get_project_site_progress` / `ProjectProgressPermissionMatrixTests`), frontend React files, Django settings, database migrations, or the live SQLite database:

| Milestone | Target Vulnerability | Remediation Summary | Status |
|---|---|---|---|
| **M1** | Project Progress PATCH split-brain | Prior accepted milestone — preserved untouched | Accepted / Untouched |
| **M2** | Implicit Client creation permission bypass | Removed `Client.objects.create()` from `ProjectCreateSerializer.to_internal_value()`; moved transactional quick-create into `create_project()` delegating to `apps.clients.services.create_client()` (enforcing `clients.create` + recording `Client` `CREATE` AuditLog inside `transaction.atomic()`). | **Implemented & Verified** |
| **M3** | `ProjectActivityListView` cross-module exposure | Enforced per-module Admin permission checks (`finance.view`, `documents.view`, `documents.view` + `finance.view` for `DocumentType.REPORT`, `designs.view`, `boq.view`, `quotations.view`, `queries.view`, `calendar.view` OR `site_progress.view`), restricted `ACCESS_DENIED` / `FOUNDER_PROTECTION_BLOCKED` & non-CRUD audit actions to `FOUNDER` only, failed closed on unmapped types/actions, and preserved Client scoping. | **Implemented & Verified** |
| **M4** | Client Dashboard quotation metadata leakage | Updated `_approval_alerts()` and `get_business_alerts()` so `role == UserRole.CLIENT` skips `Quotation` alerts (`include_quotations=False`), removing sent quotation titles/IDs/URLs from Client `GET /api/dashboard/` while leaving Founder/Admin dashboards unchanged. | **Implemented & Verified** |
| **M5** | Broken nested project-task detail route | Updated `get_project_task(task_id, *, project_id=None, user=None)` and `TaskDetailView.get()` / `patch()` / `delete()` to accept optional `project_id=None`, filter by `project_id` (`404` on mismatch or missing project/task), and preserve top-level `/api/tasks/<task_id>/`. | **Implemented & Verified** |

---

## 2. Milestone Details

### M2 — Implicit Client Creation Authorization

- **Files modified:**
  - [apps/projects/serializers.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/serializers.py#L340-L555)
  - [apps/projects/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/services.py#L77-L130)
  - [apps/projects/tests.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/tests.py) (`ImplicitClientCreationAuthorizationTests`, 6 tests)
- **Changes implemented:**
  - `ProjectCreateSerializer.to_internal_value()` strips any client-supplied `new_client_name` / `new_client_city` keys and performs only a read-only `Client.objects.filter(name__iexact=trimmed_name).first()` lookup when `clientName` / `client_name` is supplied without `client_id`. If unmatched, it populates write-only `new_client_name` / `new_client_city` rather than inserting a `Client` row during deserialization.
  - `ProjectCreateSerializer.validate()` converts unmatched quick-create metadata into `attrs["_new_client_data"]` and supports `has_account_request` account validation without a pre-existing `Client` row.
  - `create_project()` executes inside `with transaction.atomic():`: if `client` is not resolved to an existing active `Client`, it performs a case-insensitive lookup and otherwise delegates to `apps.clients.services.create_client(user=user, validated_data=new_client_data, request=request)`, which independently enforces `clients.create` and records the `Client` `CREATE` `AuditLog`. Validation or service failures roll back cleanly without leaving orphan `Client` records.
- **Tests added (`ImplicitClientCreationAuthorizationTests`):**
  - `test_admin_with_projects_create_and_clients_create_can_create_new_client_with_audit`
  - `test_admin_without_clients_create_cannot_implicitly_create_new_client`
  - `test_admin_with_projects_create_only_can_link_existing_matching_client`
  - `test_failed_project_validation_does_not_persist_new_client`
  - `test_founder_quick_create_records_client_audit_and_links_project`
  - `test_soft_deleted_client_id_still_rejected_on_project_create`

### M3 — Project Activity Module-Level Authorization

- **Files modified:**
  - [apps/projects/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/views.py#L333-L480) (`ProjectActivityListView.get`)
  - [apps/projects/tests.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/tests.py) (`ProjectActivityModuleAuthorizationTests`, 5 tests)
- **Changes implemented:**
  - `ProjectActivityListView.get()` calls `get_active_project(project_id, user=request.user, required_permission="projects.view")`.
  - Admin module filtering enforces exact permissions per entity type:
    - `Invoice` / `Payment`: `finance.view`
    - `Document` (non-`REPORT`): `documents.view`
    - `Document` (`DocumentType.REPORT`): `documents.view` AND `finance.view`
    - `Design`: `designs.view`
    - `BOQ`: `boq.view`
    - `Quotation`: `quotations.view`
    - `ClientQuery`: `queries.view`
    - `ProjectMilestone`: `calendar.view` OR `site_progress.view`
  - Security & non-CRUD audit records: non-Founder callers (`ADMIN` and `CLIENT`) are restricted to `action__in=[AuditAction.CREATE, AuditAction.UPDATE, AuditAction.DELETE]` and explicitly exclude `AuditAction.ACCESS_DENIED` and `"FOUNDER_PROTECTION_BLOCKED"`, failing closed for unmapped actions and entity types.
  - Client users retain scoped access to own-project `Project`, non-internal non-`REPORT` `Document`, `Design`, `Invoice`, `Payment`, `ProjectMilestone`, and `ClientQuery` activities while excluding `BOQ`, `Quotation`, `DocumentType.REPORT`, and cross-client records.
- **Tests added (`ProjectActivityModuleAuthorizationTests`):**
  - `test_projects_view_only_sees_only_project_lifecycle_and_hides_all_other_modules_and_security_audits`
  - `test_each_module_permission_exposes_only_its_own_category`
  - `test_milestone_activity_or_permission_rule`
  - `test_founder_only_audit_and_full_admin_restriction`
  - `test_client_isolation_and_exclusion_preserved`

### M4 — Client Dashboard Quotation Metadata Leakage

- **Files modified:**
  - [apps/dashboard/business_alerts.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/business_alerts.py#L139-L190) (`_approval_alerts`), [`get_business_alerts`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/business_alerts.py#L327-L368)
  - [apps/dashboard/test_business_alerts.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/test_business_alerts.py) (`test_client_alerts_exclude_sent_quotation_while_staff_keeps_it`)
  - [apps/projects/test_client_portal_integration.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/test_client_portal_integration.py#L422-L497) (`test_client_dashboard_excludes_quotation_metadata_and_preserves_studio_dashboards`)
- **Changes implemented:**
  - Added `include_quotations=True` to `_approval_alerts(*, client_id=None, include_quotations=True)` and passed `include_quotations=(role != UserRole.CLIENT)` from `get_business_alerts()`.
  - Verified `get_client_dashboard_data()` in [apps/dashboard/selectors.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/selectors.py#L656-L755) builds `approval_queue` solely from `Design` (`UNDER_REVIEW`) and delegates alerts to `get_business_alerts()`. Clients no longer receive `quotation` source type, quotation title, quotation ID, or `/quotations/<id>` href metadata anywhere in `/api/dashboard/`, while Client `Design` alerts, own-project metrics, cross-client isolation, Founder dashboard, and Admin dashboard behavior remain unchanged.

### M5 — Nested Project Task Detail Route

- **Files modified:**
  - [apps/projects/selectors.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/selectors.py#L519-L536) (`get_project_task`)
  - [apps/projects/site_progress_views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/site_progress_views.py#L399-L460) (`TaskDetailView.get`, `patch`, `delete`)
  - [apps/projects/test_tasks.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/test_tasks.py#L753-L900) (`test_21_nested_project_task_detail_route_get_patch_delete_and_scoping`, `test_22_nested_project_task_detail_route_enforces_permissions`)
- **Changes implemented:**
  - `get_project_task(task_id, *, project_id=None, user=None)` mirrors `get_site_issue()`: enforces `authorize_studio_object(user, ("site_progress.view", "site_progress.manage"), ...)`, filters active projects (`project__is_deleted=False`), and applies `.filter(project_id=project_id)` when `project_id is not None`.
  - `TaskDetailView.get(self, request, task_id, project_id=None)`, `patch(...)`, and `delete(...)` pass `project_id=project_id` to `get_project_task()`, resolving the `project-task-detail` URL route (`/api/projects/<int:project_id>/tasks/<int:task_id>/`) cleanly with `404` for cross-project mismatches or missing project/task IDs, while keeping `/api/tasks/<int:task_id>/` (`project_id=None`) and existing `401`/`403` permission checks intact.

---

## 3. Verification Results (Executed After All Code & Test Edits)

| Check / Suite | Command | Exit Code | Result |
|---|---|---|---|
| **M2 Focused Suite** | `agara_cursor_setup\Agara\venv\Scripts\python.exe agara_cursor_setup\Agara\manage.py test apps.projects.tests.ProjectAPITestCase apps.projects.tests.ImplicitClientCreationAuthorizationTests apps.projects.test_project_create_client_account --verbosity=2` | `0` (`OK`) | **`55` tests passed, `0` failed (`192.568s`)** |
| **M3 Focused Suite** | `agara_cursor_setup\Agara\venv\Scripts\python.exe agara_cursor_setup\Agara\manage.py test apps.projects.tests.ProjectActivityModuleAuthorizationTests apps.projects.tests.ProjectActivitiesAPITests --verbosity=2` | `0` (`OK`) | **`36` tests passed, `0` failed (`147.971s`)** |
| **M5 Focused Suite** | `agara_cursor_setup\Agara\venv\Scripts\python.exe agara_cursor_setup\Agara\manage.py test apps.projects.test_tasks --verbosity=2` | `0` (`OK`) | **`35` tests passed, `0` failed (`91.687s`)** |
| **Combined M1–M5 Security & Client Isolation Regression Suite** | `agara_cursor_setup\Agara\venv\Scripts\python.exe agara_cursor_setup\Agara\manage.py test apps.projects.tests apps.projects.test_tasks apps.projects.test_site_progress apps.projects.test_project_create_client_account apps.projects.test_client_isolation apps.projects.test_client_portal_integration apps.dashboard.test_business_alerts apps.dashboard.test_dashboard apps.core.test_risk_06_milestone2 apps.core.test_risk_06_milestone3 apps.core.test_risk_06_milestone4 --verbosity=2` | `0` (`OK`) | **`294` tests passed, `0` failed, `0` errors, `0` skipped (`1310.112s`)** |
| **Django System Check** | `agara_cursor_setup\Agara\venv\Scripts\python.exe agara_cursor_setup\Agara\manage.py check` | `0` | `System check identified no issues (0 silenced).` |
| **Migration Consistency Check** | `agara_cursor_setup\Agara\venv\Scripts\python.exe agara_cursor_setup\Agara\manage.py makemigrations --check --dry-run` | `0` | `No changes detected` |

> **Scope Note on Full-App Suite:** The complete `manage.py test apps` suite (1,138+ tests across all unrelated apps, ~73 minutes on this host) was not re-run in full during this phase; all directly affected modules, Client Portal integration tests, Dashboard tests, Site Progress M1 tests, and RISK-06 Milestone 2–4 suites passed (`294/294 OK`) after the final code and test edit.

---

## 4. Modified Files Inventory (M2–M5)

- **Production code (`6` files):**
  - `apps/projects/serializers.py` (M2)
  - `apps/projects/services.py` (M2)
  - `apps/projects/views.py` (M3)
  - `apps/dashboard/business_alerts.py` (M4)
  - `apps/projects/selectors.py` (`get_project_task` only — M1 `get_project_site_progress` untouched) (M5)
  - `apps/projects/site_progress_views.py` (`TaskDetailView` only — M1 `ProjectProgressView` untouched) (M5)
- **Test files (`4` files):**
  - `apps/projects/tests.py` (M2 & M3)
  - `apps/dashboard/test_business_alerts.py` (M4)
  - `apps/projects/test_client_portal_integration.py` (M4)
  - `apps/projects/test_tasks.py` (M5)
- **Documentation (`1` file):**
  - `docs/ADMIN_SECURITY_M2_M5_COMBINED_IMPLEMENTATION_REPORT.md`

---

## 5. Live Database Integrity Verification (`db.sqlite3`)

- **Path:** `agara_cursor_setup/Agara/db.sqlite3`
- **Size:** `1,941,504` bytes
- **SHA-256:** `8020afd91aedacfaf09099833ec5084823d1bb3fdfb02ba8089b1a18a8ac0620` (exact match to pre-phase baseline)
- **Row counts:** `9` Users, `4` Clients, `1,378` AuditLogs (unchanged)
- **AuditLog triggers:** `audit_auditlog_prevent_delete`, `audit_auditlog_prevent_update` (2 triggers intact)

---

## 6. Compliance Confirmation

- Backend-only scope honored; zero frontend/React files modified.
- Zero migrations created or applied; zero Django settings or auth architecture changes.
- M1 implementation (`get_project_site_progress`, `ProjectProgressView`, `ProjectProgressPermissionMatrixTests`) preserved untouched.
- Remediation complete; awaiting user review.
