# AGARA ARCHITECT — TARGETED AUTHORIZATION BYPASS REMEDIATION REPORT (RISK-01 & RISK-02)

**Document ID:** `ARCHIFLOW-AUTH-RISK-01-02-REM-001`  
**Date:** 05 December 2026  
**Baseline Audit:** [AUTHORIZATION_FINAL_SIGN_OFF_AUDIT.md](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/docs/AUTHORIZATION_FINAL_SIGN_OFF_AUDIT.md) (`ARCHIFLOW-AUTH-FINAL-SIGN-OFF-001`)  
**Target Repository:** `c:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\Agara`  

---

## 1. Remediated Vulnerability Verdicts

| ID | Vulnerability | Verdict | Scope Status |
| :-: | :--- | :---: | :--- |
| **RISK-01** | Soft-deleted list permission bypass via `?deleted=true` / `?is_deleted=true` (`clients`, `projects`, `documents`) | **`PASS`** | Fixed and verified (`8/8` targeted regression tests, `85/85` focused domain+regression suite, `1,061/1,061` full backend suite) |
| **RISK-02** | Saved financial report PDF exposure & unauthorized `DocumentType.REPORT` write-path bypass via `/api/documents/` (read, detail, serializer `fileUrl`, restore, `POST` create, `PATCH`/`PUT` retype, and service entry points) | **`PASS`** | Both read/restore and write/retype paths fixed and verified (`8/8` targeted regression tests, `85/85` focused domain+regression suite, `1,061/1,061` full backend suite) |
| **Overall** | Full-system authorization posture (including out-of-scope infrastructure & doc findings `RISK-03`–`RISK-07`) | **`PARTIAL` (Not Claiming Overall PASS)** | `RISK-01` & `RISK-02` are resolved; `RISK-03`–`RISK-07` remain intentionally outside this remediation's strict scope |

---

## 2. Root Causes & Implemented Fixes

### 2.1 RISK-01 — Soft-Deleted List Permission Bypass (`?deleted=true` / `?is_deleted=true`)
- **Root Cause:** `ClientListCreateView`, `ProjectListCreateView`, and `DocumentListCreateView` permitted `GET` requests under `clients.view`, `projects.view`, and `documents.view` respectively, while returning soft-deleted Recycle Bin records (`list_deleted_clients`, `list_deleted_projects`, `list_deleted_documents`) whenever `?deleted=true` or `?is_deleted=true` (or truthy `1`/`yes`) was supplied. Dedicated `/deleted/` endpoints enforce `("*.restore", "*.delete")`, so `.view`-only Admins could bypass Recycle Bin authorization via query parameters. Additionally, evaluating `request.query_params.get("deleted") or request.query_params.get("is_deleted")` allowed `?deleted=false&is_deleted=true` parameter shadowing.
- **Permission Checks Introduced:**
  - Added shared `is_deleted_query_requested(request)` helper in [apps/core/permissions.py:804-813](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/permissions.py#L804-L813), checking both `deleted` and `is_deleted` independently for `("true", "1", "yes")` (case-insensitive, trimmed).
  - Updated `ClientListCreateView.get_permissions` ([apps/clients/views.py:68-84](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/views.py#L68-L84)), `ProjectListCreateView.get_permissions` ([apps/projects/views.py:64-89](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/views.py#L64-L89)), and `DocumentListCreateView.get_permissions` ([apps/documents/views.py:77-86](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/views.py#L77-L86)) to require `IsStudioPermission(("clients.restore", "clients.delete"))`, `IsStudioPermission(("projects.restore", "projects.delete"))`, and `IsStudioPermission(("documents.restore", "documents.delete"))` respectively whenever `is_deleted_query_requested(request)` is `True`.
  - Unauthorized `.view`-only Admins and `CLIENT` accounts receive **HTTP `403 Forbidden`** and an `AuditAction.ACCESS_DENIED` audit log entry across all truthy `deleted` and `is_deleted` parameter variants, while Founders, Admins with `*.restore` or `*.delete`, and active-record `GET` paths continue functioning identically.

### 2.2 RISK-02 — Financial Report Document Read, Restore & Write-Path Protection
- **Root Cause:**
  1. **Read / Restore Exposure:** `generate_report_pdf_document()` persists exported report PDFs (including financial summaries) as `Document(document_type=DocumentType.REPORT, is_internal=True)`. While Clients were excluded by `is_internal=False` filtering, document selectors, `restore_document`, and `DocumentSerializer` checked only `documents.*` permissions without verifying `finance.view` (`has_finance_access(user)`), allowing an Admin with `documents.view=True` and `finance.view=False` to list, retrieve metadata for, and fetch signed `fileUrl` download links for financial report documents.
  2. **Write-Path Bypass (`POST` & `PATCH`/`PUT`):** Even after read-side filtering was applied, an Admin with `documents.upload=True` or `documents.update=True` and `finance.view=False` could still create a new document with `document_type="report"` via `POST /api/documents/` (and upload a file to Cloudinary), or change an existing normal document's `document_type` (or `"type"` alias) to `"report"` via `PATCH /api/documents/<id>/`, bypassing `finance.view` on document write paths and in direct `create_document` / `update_document` service calls.
- **Permission & Fail-Closed Protections Introduced:**
  - **Safe Default on `DocumentType.REPORT`:** Because the existing `Document` schema does not include a dedicated `report_type` or `is_financial` column (and `name`/`original_filename` are mutable or user-supplied on upload/PATCH), all `DocumentType.REPORT` records and `DocumentType.REPORT` write operations require `finance.view` (`has_finance_access(user)`) without introducing a database migration.
  - **`apps/documents/selectors.py` ([L1-127](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/selectors.py#L1-L127)):**
    - Added lazy `_can_access_report_documents(user)` delegating to `apps.dashboard.selectors.has_finance_access(user)` (failing closed to `False` for `None`, `AnonymousUser`, inactive users, invalid roles, malformed `restrictions`, `CLIENT`, `CO_FOUNDER`, and `finance.view=False` Admins).
    - Updated `list_documents`, `get_active_document` (plus `AuditAction.ACCESS_DENIED` log), `list_deleted_documents`, and `get_deleted_document` to exclude `DocumentType.REPORT` whenever `_can_access_report_documents(user)` is `False`.
  - **`apps/documents/views.py` ([L8-16](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/views.py#L8-L16), [L66-86](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/views.py#L66-L86), [L179-190](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/views.py#L179-L190), [L216-313](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/views.py#L216-L313)):**
    - Passed `user=request.user` into studio `list_documents`, `list_deleted_documents`, and `DocumentDetailView.patch`/`delete` calls to `get_active_document`, and passed `context={"request": request}` to every `DocumentSerializer` invocation.
    - Added `_is_report_type_payload(request)` checking both `document_type` and `type` payload fields case-insensitively (`DocumentType.REPORT`).
    - Updated `DocumentListCreateView.get_permissions` (non-`GET`) and `DocumentDetailView.get_permissions` (`PATCH`/`PUT`) to append `IsStudioPermission("finance.view")` whenever `_is_report_type_payload(self.request)` is `True`, denying `403 Forbidden` at the API boundary before serialization or file upload runs.
  - **`apps/documents/serializers.py` ([L85-119](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/serializers.py#L85-L119), [L174-203](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/serializers.py#L174-L203)):**
    - Added `_can_expose_report_file(obj)` to `DocumentSerializer` so `get_fileUrl` returns `None` and `get_fileAvailable` returns `False` for `DocumentType.REPORT` unless `has_finance_access(user)` is `True`; also hardened `ClientDocumentSerializer.get_fileUrl` / `get_fileAvailable` to return `None` / `False` if `document_type == DocumentType.REPORT`.
  - **`apps/documents/services.py` ([L4-5](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/services.py#L4-L5), [L119-139](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/services.py#L119-L139), [L184-194](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/services.py#L184-L194), [L295-300](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/services.py#L295-L300)):**
    - Added `_enforce_report_document_write_permission(*, user, document_type, request=None, entity_id=None)` calling `enforce_permission(user, "finance.view", request=request, entity_type="Document", entity_id=entity_id)` when `document_type == DocumentType.REPORT`.
    - Enforced `_enforce_report_document_write_permission` at the entry of `create_document` (before `upload_document_file` runs, ensuring rejected report uploads never reach Cloudinary), at the entry of `update_document` (checking both existing `document.document_type` and incoming `validated_data.get("document_type")`), and in `restore_document`, ensuring fail-closed enforcement even on direct Python service calls.

---

## 3. Exact Files Modified & Created

| File | Exact Line Ranges Modified / Added | Purpose |
| :--- | :--- | :--- |
| [apps/core/permissions.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/permissions.py) | `L804-813` | Shared `is_deleted_query_requested(request)` helper |
| [apps/clients/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/views.py) | `L44-52`, `L68-84` | Require `("clients.restore", "clients.delete")` for `?deleted=true` / `?is_deleted=true` |
| [apps/projects/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/views.py) | `L11-20`, `L64-89` | Require `("projects.restore", "projects.delete")` for `?deleted=true` / `?is_deleted=true` |
| [apps/documents/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/views.py) | `L8-16`, `L66-86`, `L179-190`, `L216-313` | Gate `?deleted=true`/`?is_deleted=true` behind `("documents.restore", "documents.delete")`; gate `POST`/`PATCH`/`PUT` report payloads behind `finance.view` via `_is_report_type_payload`; pass `user=request.user` and `context={"request": request}` consistently |
| [apps/documents/selectors.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/selectors.py) | `L1-127` | Fail-closed `has_finance_access(user)` filtering for `DocumentType.REPORT` across `list_documents`, `get_active_document`, `list_deleted_documents`, `get_deleted_document`, and `ACCESS_DENIED` logging |
| [apps/documents/serializers.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/serializers.py) | `L85-119`, `L174-203` | Withhold `fileUrl` and `fileAvailable` on `DocumentType.REPORT` in `DocumentSerializer` (unless `has_finance_access`) and `ClientDocumentSerializer` |
| [apps/documents/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/services.py) | `L4-5`, `L119-139`, `L184-194`, `L295-300` | Enforce `finance.view` via `_enforce_report_document_write_permission` in `create_document`, `update_document`, and `restore_document` for `DocumentType.REPORT` |
| [apps/core/test_risk_01_02_remediation.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/test_risk_01_02_remediation.py) | `L1-572` *(new file; `L1-390` read/deleted suite, `L392-572` write-path suite)* | `8` regression test methods covering Recycle Bin (`RISK-01`) and Financial Report Document read, restore, API write (`POST`/`PATCH`/`PUT`), and direct service fail-closed paths (`RISK-02`) |

---

## 4. Regression Tests Added (`apps/core/test_risk_01_02_remediation.py`)

- `test_risk01_view_only_admins_denied_deleted_lists_across_clients_projects_documents`: Verifies active lists and `?deleted=false` remain `200 OK` while `?deleted=true`, `?is_deleted=true`, `?deleted=1`, `?is_deleted=yes`, and `?deleted=false&is_deleted=true` return `403 Forbidden` with `ACCESS_DENIED` logs across Clients, Projects, and Documents for `*.view`-only Admins.
- `test_risk01_restore_or_delete_permission_allows_deleted_list_on_both_param_aliases`: Verifies Admins with either `*.restore` or `*.delete` access deleted lists via both `?deleted=true` and `?is_deleted=true` across Clients, Projects, and Documents.
- `test_risk01_client_denied_deleted_queries_and_founder_retains_access`: Verifies `CLIENT` receives `403 Forbidden` on `?deleted=true` / `?is_deleted=true` while preserving active scoped access, and `FOUNDER` retains deleted-list access.
- `test_risk02_admin_without_finance_view_cannot_list_retrieve_or_download_financial_report_doc`: Verifies an Admin with `documents.view`, `documents.update`, `documents.delete`, `documents.restore`, and `finance.view=False` cannot see active/deleted `FINANCIAL_SUMMARY` report docs in `/api/documents/`, `?document_type=report`, `/api/documents/deleted/`, `?deleted=true`, or `?is_deleted=true`, receives `404` + `ACCESS_DENIED` on detail GET/PATCH/DELETE, receives `403` on restore, gets `fileUrl=None` / `fileAvailable=False` on `DocumentSerializer`, while keeping full access to normal `CONTRACT` documents.
- `test_risk02_admin_with_finance_view_and_founder_retain_access_and_signed_download_url`: Verifies both an Admin with `documents.view=True` + `finance.view=True` and a `FOUNDER` list, retrieve, and receive signed download `fileUrl` for financial report documents.
- `test_risk02_client_and_missing_anonymous_inactive_malformed_users_fail_closed`: Verifies `CLIENT` (even if `is_internal=False`), `user=None`, `AnonymousUser()`, inactive Admin, and Admins with malformed `restrictions` (`list`, string `"true"`, `None`) all fail closed across selectors, serializers, and direct `restore_document()` calls.
- `test_risk02_write_paths_deny_report_create_and_retype_without_finance_view`: Verifies an Admin with `documents.upload=True`, `documents.update=True`, `documents.view=True`, and `finance.view=False` is denied `403 Forbidden` on `POST /api/documents/` with `document_type="report"` or `type="report"` (with zero `upload_document_file` calls and zero DB rows created), is denied `403 Forbidden` on `PATCH`/`PUT /api/documents/<id>/` retyping an existing `CONTRACT` document to `document_type="report"` or `type="report"`, retains normal `CONTRACT` upload and update workflows, verifies `CLIENT` receives `403`, and verifies direct `create_document` / `update_document` service calls fail closed for `None`, `AnonymousUser`, inactive Admin, `CLIENT`, malformed `restrictions`, and non-finance `ADMIN`.
- `test_risk02_write_paths_allow_authorized_admin_with_finance_view_and_founder`: Verifies both an Admin with `documents.upload`, `documents.update`, and `finance.view` and a `FOUNDER` retain legitimate `POST` create and `PATCH` retype workflows for `DocumentType.REPORT` documents without breaking normal workflows.

---

## 5. Verification Commands & Observed Results (Post Final Edit)

| Step | Exact Command Executed | Observed Result | Counts / Timing |
| :-: | :--- | :---: | :--- |
| 1 | `.\venv\Scripts\python.exe manage.py test apps.core.test_risk_01_02_remediation apps.documents --verbosity=2` (`task-37493`) | **`PASS`** (`exit 0`) | Total `85`, Passed `85`, Failed `0`, Errors `0`, Skipped `0` (`202.338s`) |
| 2 | `.\venv\Scripts\python.exe manage.py test apps --verbosity=2` (`task-37498`) | **`PASS`** (`exit 0`) | Total `1,061`, Passed `1,061`, Failed `0`, Errors `0`, Skipped `0` across **38** modules (`2962.970s`) |
| 3 | `.\venv\Scripts\python.exe manage.py check` (`task-37520`) | **`PASS`** (`exit 0`) | `System check identified no issues (0 silenced).` |
| 4 | `.\venv\Scripts\python.exe manage.py makemigrations --check --dry-run` (`task-37520`) | **`PASS`** (`exit 0`) | `No changes detected` |

---

## 6. Database & Frontend Preservation Confirmation

- **Live `db.sqlite3` Preserved Unchanged (`task-37520` read-only `sqlite3` check):**
  - `accounts_user`: `9` rows (`Founder Slot 1`, `Founder Slot 2`, `4` inactive `admin` accounts, `3` active `client` accounts preserved untouched).
  - `audit_auditlog`: `1358` rows; `clients_client`: `4` rows; `documents_document`: `7` rows.
  - `0` migrations created or modified (`No changes detected`).
- **Frontend Preserved Untouched (`task-37524`):** Zero files in `agara_cursor_setup/frontend_code/` were modified (latest timestamp unchanged from November).

---

## 7. Remaining Limitations & Trade-Offs (Not Claiming Overall PASS)

1. **`DocumentType.REPORT` Trade-Off (`RISK-02`):** Because `Document` lacks a dedicated `report_type` or `is_financial` boolean column (and no migration was created), gating all `DocumentType.REPORT` documents behind `has_finance_access(user)` means Admins lacking `finance.view` cannot list, read, restore, upload, or retype any `DocumentType.REPORT` record in `/api/documents/`, even if a saved report were non-financial. Direct response payloads from `POST /api/reports/project-summary/generate-pdf/` or `POST /api/reports/boq-summary/generate-pdf/` (`reports.export`) remain unaffected, and adding a future schema flag would allow finer differentiation if required by product workflow.
2. **Unchanged Out-of-Scope Findings As Of 05 Dec 2026 (`RISK-03`–`RISK-07`):** Per the strict scope of this Dec 5 remediation, `RISK-03`–`RISK-07` were not altered at that time. *(Closure Update `2026-12-08`: Subsequent remediations closed `RISK-03`, `RISK-04`, `RISK-05`, and `RISK-06` (`M1–M5: Accepted`, **`RISK-06 – COMPLETE / CLOSED`**); see [AUTHORIZATION_FINAL_SIGN_OFF_AUDIT.md](./AUTHORIZATION_FINAL_SIGN_OFF_AUDIT.md) and [RISK_06_M5_FINAL_VERIFICATION_REPORT.md](./RISK_06_M5_FINAL_VERIFICATION_REPORT.md). `RISK-07` remains **Pending** separate audit and approval.)*
