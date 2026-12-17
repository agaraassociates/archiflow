# Admin Security – Phase 1: High-Priority Finding Verification Report

**Document ID:** `ARCHIFLOW-ADMIN-SEC-P1-001`  
**Verification Date:** `2026-12-08`  
**Verification Mode:** **STRICT READ-ONLY VERIFICATION ONLY** *(Zero production Python files, test files, frontend files, settings, models, serializers, views, selectors, services, URLs, migrations, or persistent `db.sqlite3` records were modified.)*  
**Source Audit:** [ADMIN_PERMISSION_MATRIX_AUDIT.md](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/docs/ADMIN_PERMISSION_MATRIX_AUDIT.md)

---

## 1. Executive Summary

All five HIGH-priority potential defects flagged in [ADMIN_PERMISSION_MATRIX_AUDIT.md](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/docs/ADMIN_PERMISSION_MATRIX_AUDIT.md) were independently verified via static source inspection, existing test review, and safe ephemeral in-memory runtime reproduction (`file:memorydb_default?mode=memory&cache=shared`, leaving live [db.sqlite3](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/db.sqlite3) untouched).

**All five findings are classified `A – Confirmed Defect`**, with nuanced severity/impact (not all are authorization bypasses or uniform `HIGH` severity):

| # | Finding | Classification | Severity | Security / Correctness Summary |
|---|---|---|---|---|
| **1** | `ProjectProgressView.patch()` Split-Brain | **A – Confirmed Defect** | **High** | Admin with `site_progress.manage=True, site_progress.view=False` **commits** `progress_percent` + `AuditLog(UPDATE)` to DB, then receives HTTP **`403 PermissionDenied`** (+ `AuditLog(ACCESS_DENIED)`) from post-write `get_project_site_progress()`. |
| **2** | Implicit CRM `Client` Creation Bypass (`ProjectCreateSerializer.to_internal_value()`) | **A – Confirmed Defect** | **High** | While `clientName` quick-create is an intentional Founder workflow (`tests.py:149-205`), executing `Client.objects.create()` inside `to_internal_value()` allows `projects.create`-only Admins to bypass `clients.create`, skips `AuditLog`, and persists orphan `Client` rows even on `400`-rejected payloads. |
| **3** | `ProjectActivityListView` Cross-Module Data Exposure | **A – Confirmed Defect** | **High** | Checking only `projects.view`, the endpoint exposes `Invoice` numbers/amounts, `Payment` amounts/references, `Document(REPORT)` & `is_internal` names, `Quotation` titles/statuses, `BOQ` events, and `ACCESS_DENIED` events to Admins lacking `finance.view`/`documents.view`/`quotations.view`/`boq.view`. |
| **4** | Client Dashboard `businessAlerts` Quotation Leakage | **A – Confirmed Defect** | **Medium-High** | `get_client_dashboard_data()` delegates to `get_business_alerts()`, emitting studio-only `QuotationStatus.SENT` metadata (`sourceType="quotation"`, `title`, `sourceId`, `/quotations/<id>`) into Client `GET /api/dashboard/` responses (no line-item pricing exposed). |
| **5** | Broken Nested `project-task-detail` Route | **A – Confirmed Defect** | **Medium** *(Correctness, NOT Auth Bypass)* | `GET`/`PATCH`/`DELETE /api/projects/<project_id>/tasks/<task_id>/` crash with unhandled `TypeError` for authorized Founders/Admins because `TaskDetailView` handlers omit `project_id`; unpermitted callers are still blocked (`403`) before dispatch. |

---

## 2. Verification Methodology

Each finding was verified across four distinct evidentiary layers:
1. **Static Code Observation:** Line-by-line inspection of URL configs, DRF `get_permissions()`/`permission_classes`, serializers, views, selectors, services, and `transaction.atomic()` boundaries.
2. **Existing Test Evidence:** Inspection of test coverage, actor roles, and business-contract tests across `apps/projects/` and `apps/dashboard/`.
3. **Actual Runtime Reproduction (Ephemeral In-Memory DB Only):** Executed an isolated one-off Python script via `django.test.runner.DiscoverRunner.setup_databases()` against `file:memorydb_default?mode=memory&cache=shared` (creating and destroying all tables/records exclusively in RAM, with `PRE_DB_SHA256 == POST_DB_SHA256` verified on `db.sqlite3`).
4. **Strict Inference Separation:** Static conclusions, existing test contracts, and observed runtime outputs are separated explicitly below.

---

## 3. Detailed Verification of Findings 1–5

### Finding 1 – Project Progress PATCH Split-Brain

- **Source Paths & Line References:**
  - View: [site_progress_views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/site_progress_views.py#L96-L136) (`ProjectProgressView.get_permissions`, `ProjectProgressView.patch`)
  - Service: [projects/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/services.py#L867-L902) (`update_project_progress`)
  - Selector: [projects/selectors.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/selectors.py#L349-L370) (`get_project_site_progress`), [projects/selectors.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/selectors.py#L20-L111) (`_PROJECT_CONTEXT_PERMISSIONS`, `get_active_project`)
- **Permission-Check & Mutation Sequence (Static Observation):**
  1. `ProjectProgressView.get_permissions()` (`L97-100`) enforces `IsStudioPermission("site_progress.manage")` on `PATCH` -> **PASSES** for Admin holding `{"site_progress.manage": True, "site_progress.view": False}`.
  2. `ProjectProgressView.patch()` (`L114`) calls `get_active_project(project_id, user=request.user)` with `required_permission=None`, falling back to `_PROJECT_CONTEXT_PERMISSIONS` (which includes `"site_progress.manage"`) -> **PASSES**.
  3. `L125` calls `update_project_progress(user=request.user, ...)` (`services.py:873`), which enforces `"site_progress.manage"` -> **PASSES** — then opens `with transaction.atomic():` (`services.py:887-900`) and **commits** `project.progress_percent` and `AuditLog(action="UPDATE")` to SQLite (`ATOMIC_REQUESTS` is unset/`False` in `config/settings.py`).
  4. `L132` calls `get_project_site_progress(project_id, user=request.user)` to build the response:
     - `selectors.py:351-356` checks `("site_progress.view", "site_progress.manage")` -> **PASSES**.
     - `selectors.py:359` overrides that check with `get_active_project(project_id, user=user, required_permission="site_progress.view")`, which calls `enforce_permission(user, "site_progress.view")` -> logs `ACCESS_DENIED` and raises DRF `PermissionDenied` (`403`).
     - No outer transaction wraps `patch()`, so the committed `progress_percent` update is **not rolled back**.
- **Existing Test Coverage:**
  - `SiteProgressAPITestCase.test_progress_update` & `test_project_progress_patch_response_contract_is_clean` ([test_site_progress.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/test_site_progress.py#L107-L135)): Run exclusively as `UserRole.FOUNDER`.
  - `Risk06Milestone3` & `Risk06Milestone4`: Unit-tested `get_project_site_progress` (`site_progress.view`) and `update_project_progress` (`site_progress.manage`) independently, masking their sequential conflict in `ProjectProgressView.patch()`.
- **Safe Runtime Reproduction (Ephemeral Memory DB):**
  - Authenticated as `UserRole.ADMIN` with `restrictions={"site_progress.manage": True}` (`site_progress.view` absent); `Project.progress_percent = 10`.
  - Sent `PATCH /api/projects/1/progress/` with `{"progress_percent": 75}`.
  - **Observed Result:**
    - HTTP Status: **`403`** (`{'detail': ErrorDetail(string="Admin accounts require the 'site_progress.view' permission.", code='permission_denied')}`)
    - Ephemeral DB state after request: `project.progress_percent == 75`, `AuditLog(UPDATE)` count = `1`, `AuditLog(ACCESS_DENIED, entity_type='Project', entity_id='1')` count = `1`.
- **Final Classification & Severity:** **`A – Confirmed Defect`** | **Severity: High** (non-atomic state mutation commits despite HTTP `403` + `ACCESS_DENIED` audit contradiction).
- **Recommended Minimal Remediation Scope:** Either grant `("site_progress.view", "site_progress.manage")` on the response reload inside `get_project_site_progress` (updating `get_active_project` call cleanly) OR avoid calling the `site_progress.view`-gated selector post-write and serialize directly inside `patch()` (assuming `site_progress.manage` is allowed to read back the resource it just updated; confirm preferred policy if `site_progress.manage` alone should see `milestoneSummary`).

---

### Finding 2 – Implicit CRM Client Creation Permission Bypass

- **Source Paths & Line References:**
  - View: [projects/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/views.py#L67-L128) (`ProjectListCreateView.get_permissions`, `ProjectListCreateView.post`)
  - Serializer: [projects/serializers.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/serializers.py#L363-L441) (`ProjectCreateSerializer.to_internal_value`)
  - Service: [projects/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/services.py#L77-L111) (`create_project`) vs [clients/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/services.py#L98-L137) (`create_client`)
- **Permission-Check & Mutation Sequence (Static Observation):**
  1. `ProjectListCreateView.get_permissions()` (`L72`) enforces ONLY `IsStudioPermission(required_permission="projects.create")` on `POST`. `clients.create` is never checked.
  2. `ProjectListCreateView.post()` (`L116-117`) calls `ProjectCreateSerializer(data=request.data); serializer.is_valid()` **before** `create_project()` (`L124`).
  3. Inside `ProjectCreateSerializer.to_internal_value()` (`serializers.py:374-380`), if `"client_id"` is absent and `clientName` / `client_name` does not match an existing `Client`:
     `client = Client.objects.create(name=str(client_name).strip(), city=city)` executes **immediately**, outside `create_project()`'s `transaction.atomic()`, without checking `clients.create`, and without calling `log_create` (`AuditLog`).
  4. If subsequent validation in `is_valid()` fails (e.g., missing `name`, invalid `status`, `progress_percent > 100`) returning HTTP `400`, or if `create_project()` raises `PrivilegeEscalationError` (`403` when nested `account` is sent by an Admin), the newly created `Client` row remains committed in SQLite.
- **Business Contract & Existing Test Evidence:**
  - `ProjectAPITestCase.test_project_creation_with_existing_client_name_links_without_duplicate` & `test_project_creation_with_new_client_name_auto_creates_client` ([projects/tests.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/tests.py#L149-L206)): Explicitly prove `clientName` quick-create is an **intentional documented/tested contract for `FOUNDER`** (`self.auth_header`).
  - No existing test runs this path as an Admin lacking `clients.create`, nor with an invalid payload returning `400`, nor checks `AuditLog(entity_type="Client")`.
- **Safe Runtime Reproduction (Ephemeral Memory DB):**
  - Authenticated as `UserRole.ADMIN` with `restrictions={"projects.create": True}` (`clients.create` absent). Initial `Client.objects.count() == 1`.
  - Request A (valid project): `POST /api/projects/` with `{"name": "Ghost Client Proj", "clientName": "Stealth Co", "city": "DEL"}`.
    - **Observed:** HTTP **`201`**, `Client.objects.count()` increased `1 -> 2`, **`AuditLog(entity_type="Client", action="CREATE")` count = `0`**.
  - Request B (invalid project — missing required `name`): `POST /api/projects/` with `{"clientName": "Invalid Proj Orphan Co"}`.
    - **Observed:** HTTP **`400`**, `Client.objects.count()` increased `2 -> 3`, **`Client.objects.filter(name="Invalid Proj Orphan Co").exists() == True`**.
- **Final Classification & Severity:** **`A – Confirmed Defect`** | **Severity: High** *(Permission bypass on `clients.create`, un-audited `Client` creation, and persistent orphan DB mutation on `400` errors — while preserving the fact that `clientName` lookup/quick-create itself was an intentional `FOUNDER` UX feature).*
- **Recommended Minimal Remediation Scope:** Move implicit new-client resolution/creation out of `ProjectCreateSerializer.to_internal_value()` into `create_project()` (`apps/projects/services.py`) inside `with transaction.atomic():`, delegating creation to `apps.clients.services.create_client()` (which enforces `clients.create` and writes `AuditLog`). Confirm with product stakeholders whether Admins with `projects.create` only should be denied implicit new-client creation (`403`) or require both `projects.create` + `clients.create`.

---

### Finding 3 – ProjectActivityListView Cross-Module Exposure

- **Source Paths & Line References:**
  - View: [projects/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/views.py#L317-L420) (`ProjectActivityListView.get_permissions`, `ProjectActivityListView.get`)
  - Selector: [projects/selectors.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/selectors.py#L91-L111) (`get_active_project`)
  - Serializer: [projects/serializers.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/serializers.py#L1065-L1448) (`ProjectActivitySerializer`)
- **Permission-Check & Data Exposure Analysis (Static Observation):**
  1. `ProjectActivityListView.get_permissions()` (`views.py:327-330`) checks ONLY `IsStudioOrClientScoped("projects.view", client_allowed_methods=("GET", "HEAD", "OPTIONS"))`.
  2. `get()` (`L333`) calls `get_active_project(project_id, user=request.user)`.
  3. For any non-Client (`is_client = False`, i.e., `FOUNDER` OR any `ADMIN` holding `projects.view=True`), lines `363-391` unconditionally aggregate `all_objects` IDs from **`Document`**, **`Design`**, **`Invoice`**, **`Payment`**, **`ProjectMilestone`**, **`ClientQuery`**, **`BOQ`**, and **`Quotation`**, and line `400-402` does **not** filter out `AuditAction.ACCESS_DENIED` or `FOUNDER_PROTECTION_BLOCKED` (that filter only runs `if is_client:`).
  4. **Exact fields serialized (`ProjectActivitySerializer`, `serializers.py:1083-1093`):** Serializes `["id", "projectId", "user", "userName", "action", "title", "timestamp", "details", "description"]`. Raw `old_value`/`new_value` JSON dicts and IP addresses are **not** exposed directly, **but** sensitive fields are formatted into `details`/`description` and `user`/`userName`:
     - **`Invoice` (`L1348-1364`):** Exposes `invoice_number`, exact monetary `amount` (`₹{amount}`), status changes, soft-delete/restore state.
     - **`Payment` (`L1366-1380`):** Exposes monetary `amount` (`₹{amount}`) and payment `reference` (`(Ref: {ref})` — hidden from Clients at `L1369`, exposed to `projects.view`-only Admins!).
     - **`Document` (`L1301-1323`):** Uses `Document.all_objects`, exposing `document_type` (including `DocumentType.REPORT`) and `name` / `original_filename` even for `is_internal=True` or financial `REPORT` documents, bypassing both `documents.view` and `finance.view`.
     - **`Quotation` (`L1412-1427`):** Exposes `quotation.title`, status transitions, and delete/restore state, bypassing `quotations.view`.
     - **`BOQ` (`L1399-1410`):** Exposes BOQ creation/update/delete/restore lifecycle activity, bypassing `boq.view` (no BOQ totals/line items exposed).
     - **`ACCESS_DENIED` (`L1266, 1299, ...`):** Exposes `<EntityType> access_denied` in `action`/`title` plus actor identity (`user` / `userName` full name/email) and timestamp (`details: None`).
- **Existing Test Coverage:**
  - `ProjectActivitiesAPITests` ([projects/tests.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/tests.py#L1685-L1784)): Intentionally verifies that `Client` excludes `ACCESS_DENIED` & `Quotation` while `self.admin` (`role=UserRole.FOUNDER`) sees them. Only `test_zero_perm_admin_denied_finance_settings_comms_activities` (`test_phase1_p0_remediation.py`) tested an Admin (`{}`), never an Admin with `{"projects.view": True}` and `finance.view=False` / `quotations.view=False` / `documents.view=False` / `boq.view=False`.
- **Safe Runtime Reproduction (Ephemeral Memory DB):**
  - Authenticated as `UserRole.ADMIN` with `restrictions={"projects.view": True}` only (all other 55 permissions absent).
  - Project contained `Invoice`, `Payment`, `Document(type="report", is_internal=True)`, `BOQ`, `Quotation`, and `AuditLog(ACCESS_DENIED)` records.
  - Sent `GET /api/projects/1/activities/`.
  - **Observed Result (HTTP `200`):**
    - Returned items: `[('Project access_denied', None), ('Quotation created', "Quotation 'Confidential Quote' created"), ('BOQ created', 'Bill of Quantities (BOQ) created'), ('Document uploaded', "Report 'Secret Fin Report' uploaded"), ('Payment recorded', 'Payment of ₹10000.00 recorded (Ref: UTR-12345)'), ('Invoice issued', 'Invoice #INV-999 issued for ₹50000.00'), ('Project access_denied', None), ('Progress updated', 'Progress updated from 10% to 75%')]`.
- **Final Classification & Severity:** **`A – Confirmed Defect`** | **Severity: High** *(Unauthorized cross-module financial, `REPORT`-document, and `Quotation` metadata disclosure to `projects.view`-only Admins; `ACCESS_DENIED` visibility for non-Founder Admins is a secondary policy concern).*
- **Recommended Minimal Remediation Scope:** In `ProjectActivityListView.get()`, filter included entity types for `ADMIN` callers via `has_studio_permission(user, ...)` (`finance.view` for `Invoice`/`Payment`; `documents.view` for `Document`, further excluding `DocumentType.REPORT` unless `has_finance_access`; `designs.view` for `Design`; `boq.view` for `BOQ`; `quotations.view` for `Quotation`; `queries.view` for `ClientQuery`; `calendar.view` or `site_progress.view` for `ProjectMilestone`) and exclude `ACCESS_DENIED`/`FOUNDER_PROTECTION_BLOCKED` for non-Founders if restricted to Founders.

---

### Finding 4 – Client Dashboard Quotation Metadata Leakage

- **Source Paths & Line References:**
  - View: [dashboard/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/views.py#L255-L274) (`DashboardView`)
  - Selector: [dashboard/selectors.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/selectors.py#L656-L755) (`get_client_dashboard_data`)
  - Alerts Helper: [dashboard/business_alerts.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/business_alerts.py#L139-L190, L313-L370) (`_approval_alerts`, `get_business_alerts`)
  - Serializer: [dashboard/serializers.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/serializers.py#L197-L224) (`ClientDashboardSerializer`)
- **Permission-Check & Data Flow (Static Observation):**
  1. `DashboardView.get()` (`L261-267`) allows active Clients via `IsStudioOrClientScoped("reports.view", client_allowed_methods=("GET", "HEAD", "OPTIONS"))` and calls `get_client_dashboard_data(user=request.user)`.
  2. `get_client_dashboard_data()` constructs `approval_queue` (`selectors.py:696-718`) strictly from `Design(status=UNDER_REVIEW)` — **omitting Quotations** (consistent with studio-only Quotation isolation in `apps/quotations/views.py` and `apps/projects/views.py:383`).
  3. However, `selectors.py:737` calls `get_business_alerts(days=upcoming_days, user=user)`.
  4. `get_business_alerts()` (`business_alerts.py:328-366`) scopes `client_id = user.client_id` for `UserRole.CLIENT` and unconditionally calls `_approval_alerts(client_id=client_id)` (`L366`), which queries `Quotation.objects.filter(status=QuotationStatus.SENT, project__client_id=client_id, ...)` (`L166-173`) and emits `_make_alert(alert_type="approval", source_type="quotation", source_id=quotation.pk, title=f"{quotation.title} awaiting response — {quotation.project.name}", description="Quotation sent and awaiting client response.", ..., href=f"/quotations/{quotation.pk}")` (`L175-188`).
  5. `ClientDashboardSerializer.businessAlerts` (`serializers.py:216`) serializes all returned items directly to the HTTP `200` response.
- **Existing Test Coverage:**
  - `BusinessAlertsTestCase.test_approval_quotation_alert` ([test_business_alerts.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/test_business_alerts.py#L110)): Runs only as `UserRole.FOUNDER` on studio dashboard.
  - `ClientPortalIntegrationGapTests` ([test_client_portal_integration.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/test_client_portal_integration.py)) & `Risk06Milestone3SelectorAuthorizationTests` ([test_risk_06_milestone3.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/test_risk_06_milestone3.py#L804-L843)): Never populated a `SENT` `Quotation` for the Client's active project during Client dashboard tests.
- **Safe Runtime Reproduction (Ephemeral Memory DB):**
  - Authenticated as `UserRole.CLIENT` linked to active project having `Quotation(title="Confidential Quote", status=QuotationStatus.SENT)`.
  - Sent `GET /api/dashboard/`.
  - **Observed Result:** HTTP **`200`**, `data.businessAlerts` contained:
    `{'id': 'quotation:1', 'type': 'approval', 'title': 'Confidential Quote awaiting response — Alpha Proj', 'description': 'Quotation sent and awaiting client response.', 'project': {'id': 1, 'name': 'Alpha Proj', 'clientId': 1, 'clientName': 'Acme Client'}, 'severity': 'warning', 'dueAt': '...', 'sourceType': 'quotation', 'sourceId': '1', 'href': '/quotations/1'}`.
- **Final Classification & Severity:** **`A – Confirmed Defect`** | **Severity: Medium-High** *(Confirmed Client data leakage of studio-only `Quotation` existence, title, ID, `"SENT"` status, and `/quotations/<id>` URL; no quotation line items or prices are included in the alert object).*
- **Recommended Minimal Remediation Scope:** Pass `include_quotations=(role != UserRole.CLIENT)` (or also check `has_studio_permission(user, "quotations.view")` for Admin callers if cross-module dashboard alert filtering is desired) into `_approval_alerts()` in [business_alerts.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/business_alerts.py#L139-L190).

---

### Finding 5 – Broken Nested Project Task Detail Route

- **Source Paths & Line References:**
  - URL registration: [projects/urls.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/urls.py#L55-L59) (`path("<int:project_id>/tasks/<int:task_id>/", TaskDetailView.as_view(), name="project-task-detail")`)
  - View handlers: [site_progress_views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/site_progress_views.py#L386-L460) (`TaskDetailView.get`, `patch`, `delete`; no `put` method)
  - Selector: [projects/selectors.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/selectors.py#L507-L521) (`def get_project_task(task_id, *, user=None):`)
- **Permission & Dispatch Analysis (Static Observation):**
  1. DRF runs `initial()` -> `check_permissions()` (`get_permissions()`: `GET -> site_progress.view`, `PATCH`/`DELETE` -> `site_progress.manage`) **before** resolving/invoking the HTTP method handler. Therefore, unauthenticated (`401`), Client (`403`), and unpermitted Admin (`403`) requests are rejected cleanly with zero bypass.
  2. For any **authorized** caller (`FOUNDER` or permitted `ADMIN`), DRF dispatches `get(request, project_id=..., task_id=...)`, `patch(...)`, or `delete(...)`. Because all three handlers accept only `(self, request, task_id)` — and `get_project_task` does not accept `project_id` — Python raises `TypeError` (`500`). Sibling `IssueDetailView` (`site_progress_views.py:555-624`) and `DailyLogDetailView` (`site_progress_views.py:699-769`) accept `project_id=None`.
  3. Notice `/api/tasks/<int:task_id>/` (`task-detail` in `config/api_urls.py:96`) shares `TaskDetailView` and works without `project_id`.
- **Existing Test Coverage:**
  - [apps/projects/test_tasks.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/test_tasks.py) tests only `task-detail` (`/api/tasks/<task_id>/`); `project-task-detail` has **zero test coverage** anywhere in `apps/`.
- **Safe Runtime Reproduction (Ephemeral Memory DB):**
  - Authenticated as `UserRole.FOUNDER` on `/api/projects/1/tasks/1/`:
    - `GET`: raised **`TypeError: TaskDetailView.get() got an unexpected keyword argument 'project_id'`**
    - `PATCH`: raised **`TypeError: TaskDetailView.patch() got an unexpected keyword argument 'project_id'`**
    - `DELETE`: raised **`TypeError: TaskDetailView.delete() got an unexpected keyword argument 'project_id'`**
  - Authenticated as unpermitted `UserRole.ADMIN` (`projects.view=True`, `site_progress.*=False`) on `GET`: returned HTTP **`403`** (confirming no auth bypass).
- **Final Classification & Severity:** **`A – Confirmed Defect`** | **Severity: Medium** *(Confirmed broken nested endpoint for all authorized callers; **endpoint correctness defect only — zero authorization bypass**; top-level `/api/tasks/<task_id>/` remains functional).*
- **Recommended Minimal Remediation Scope:** Add `project_id=None` to `TaskDetailView.get/patch/delete` ([site_progress_views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/site_progress_views.py#L392-L445)) and `get_project_task(task_id, *, project_id=None, user=None)` ([projects/selectors.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/selectors.py#L507-L521)), scoping `queryset.filter(project_id=project_id, ...)` when `project_id` is passed (matching `IssueDetailView`/`get_site_issue` and `DailyLogDetailView`/`get_daily_log`).

---

## 4. Unresolved Questions & Policy Decisions for User Review

1. **Finding 1 (`site_progress.manage` without `site_progress.view`):** Should an Admin with `site_progress.manage=True` and `site_progress.view=False` receive the updated progress object (`200`) after `PATCH /api/projects/<id>/progress/`, or should `PATCH` omit/mask `milestoneSummary`?
2. **Finding 2 (`clientName` project quick-create):** For Admins with `projects.create=True` and `clients.create=False`, should sending a *new* `clientName` be rejected (`403 PermissionDenied` requiring `clients.create`) while matching an *existing* `clientName` remains permitted?
3. **Finding 3 & Finding 4 (Studio Cross-Module Filtering):** In `ProjectActivityListView` (and optionally studio `get_business_alerts` / `Dashboard`), should `ADMIN` visibility be strictly gated per-module (`finance.view`, `documents.view`, `quotations.view`, `boq.view`, `designs.view`, `queries.view`, `calendar.view`) and should `ACCESS_DENIED` logs be visible only to `FOUNDER`?

---

## 5. Exact Commands Executed and Results

| Command | Mode / Environment | Exit Code | Observed Result |
|---|---|---|---|
| `agara_cursor_setup\Agara\venv\Scripts\python.exe -c "..."` (reference scan across `apps/`) | Read-only static text scan | `0` | Mapped all references to `ProjectActivitySerializer`, `clientName`, `project-task-detail`, `test_progress_update`, `business_alerts`, `ClientDashboardSerializer` |
| `agara_cursor_setup\Agara\venv\Scripts\python.exe C:\Users\Admin\.gemini\antigravity\brain\fa746b5c-8b6a-4353-a0df-4ff4b5f7cd60\scratch\verify_phase1_findings.py` (`task-39924`) | Ephemeral SQLite memory DB (`file:memorydb_default?mode=memory&cache=shared`), torn down cleanly | `0` | Reproduced Findings `F1` (`403` + `progress_percent=75` + both audit logs), `F2` (`201` w/o `clients.create` + `0` Client audits + orphan `Client` on `400`), `F3` (`200` exposing Invoice/Payment/Document/Quotation/BOQ/`ACCESS_DENIED`), `F4` (`200` Client `businessAlerts` quotation leak), `F5` (`TypeError` on `GET`/`PATCH`/`DELETE`; `403` unpermitted); `PRE_DB_SHA256 == POST_DB_SHA256` |

---

## 6. Exact Files Inspected

- [config/settings.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/config/settings.py)
- [apps/projects/urls.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/urls.py)
- [apps/projects/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/views.py) (`ProjectListCreateView`, `ProjectActivityListView`)
- [apps/projects/site_progress_views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/site_progress_views.py) (`ProjectProgressView`, `TaskDetailView`)
- [apps/projects/selectors.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/selectors.py) (`_PROJECT_CONTEXT_PERMISSIONS`, `get_active_project`, `get_project_site_progress`, `get_project_task`)
- [apps/projects/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/services.py) (`create_project`, `update_project_progress`)
- [apps/projects/serializers.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/serializers.py) (`ProjectCreateSerializer`, `ProjectActivitySerializer`)
- [apps/dashboard/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/views.py) (`DashboardView`)
- [apps/dashboard/selectors.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/selectors.py) (`get_client_dashboard_data`)
- [apps/dashboard/business_alerts.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/business_alerts.py) (`_approval_alerts`, `get_business_alerts`)
- [apps/dashboard/serializers.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/serializers.py) (`BusinessAlertSerializer`, `ClientDashboardSerializer`)
- [apps/documents/models.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/models.py) & [apps/boq/models.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/boq/models.py)
- Test files inspected: [apps/projects/tests.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/tests.py), [apps/projects/test_site_progress.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/test_site_progress.py), [apps/projects/test_tasks.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/test_tasks.py), [apps/projects/test_client_portal_integration.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/test_client_portal_integration.py), [apps/dashboard/test_business_alerts.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/test_business_alerts.py)

---

## 7. Database & External-Service Status and Immutability Confirmation

- **Live Database ([db.sqlite3](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/db.sqlite3)):** Zero reads/writes occurred on `db.sqlite3` during runtime checks (`TEST_DB_NAME = file:memorydb_default?mode=memory&cache=shared`). Hash verified before and after:
  - **`SHA-256: 8020afd91aedacfaf09099833ec5084823d1bb3fdfb02ba8089b1a18a8ac0620`** (`EXACT MATCH`, `1,941,504` bytes, `mtime: 2026-12-08 11:51:07`).
- **External Services (Cloudinary / SMTP):** Zero network or Cloudinary calls occurred (`CLOUDINARY_ENABLED = False`).
- **Explicit Confirmations:**
  - **No production Python files were modified.**
  - **No existing test files were modified and no test files were added to the repository.**
  - **No frontend files, settings, models, serializers, views, selectors, services, or URLs were modified.**
  - **No migrations were created or applied.**
  - **No persistent SQLite database records or schema were modified.**

**PHASE 1 VERIFICATION STATUS: COMPLETE — STOPPED FOR USER REVIEW BEFORE ANY REMEDIATION OR TEST CHANGES.**
