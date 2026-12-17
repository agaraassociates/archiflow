# Admin Permission Matrix — Section 4 Security Findings Verification Report

**Document ID:** `ARCHIFLOW-ADMIN-MATRIX-SEC4-VERIFICATION-001`  
**Verification Date:** `2026-12-09`  
**Mode:** **STRICT READ-ONLY IMPLEMENTATION REVIEW** *(Zero Python source files, test files, frontend files, settings, migrations, or `db.sqlite3` records were modified; zero tests or DB-writing commands were executed.)*  
**Source Audited:** Section 4 of [ADMIN_PERMISSION_MATRIX_FINAL_CLOSURE_AUDIT.md](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/docs/ADMIN_PERMISSION_MATRIX_FINAL_CLOSURE_AUDIT.md)

---

## Executive Summary Table

| # | Finding | Classification | Risk | Unauthorized Read/Write Possible? | Approval Needed? |
|---|---|---|---|---|---|
| **1** | `CanManageUsers` method handling, user-ID enumeration & `404`-before-`403` ordering | **`CONFIRMED SECURITY DEFECT`** | **MEDIUM** | **No record payload or mutation leak**; **Yes** to Admin PK-existence oracle (`404` vs `403`) + unmapped `HEAD`/`OPTIONS` `200` on `/api/users/` + `HEAD` `403` on own profile | **Yes (Priority 1)** |
| **2** | Finance `HEAD` / `OPTIONS` permission fallback | **`CONFIRMED AUTHORIZATION INCONSISTENCY`** | **LOW** | **No finance data or mutation leak**; erroneously returns `403` on `HEAD`/`OPTIONS` for Clients and `finance.view`-only Admins | **Yes (Priority 3)** |
| **3** | Calendar vs. Site-Progress view / service / selector permission mismatches | **`CONFIRMED AUTHORIZATION INCONSISTENCY`** *(Daily Logs) / `NEEDS PRODUCT DECISION` (Milestones cross-namespace)* | **MEDIUM** | **No escalation** (HTTP views are stricter than services); `calendar.manage`-only Daily Log mutations work in Python services but `403` everywhere in views/selectors | **Yes — Product Decision + Fix (Priority 2/4)** |
| **4** | Missing `_enforce_report_document_write_permission` in `soft_delete_document()` | **`CONFIRMED AUTHORIZATION INCONSISTENCY`** | **MEDIUM** | **No over HTTP** (`get_active_document` masks as `404`); **Yes via direct Python service call** with `documents.delete=True, finance.view=False` | **Yes (Priority 2)** |
| **5** | Detail handlers declaring `PUT` permissions without implementing `put()` | **`API CONTRACT / METHOD CONSISTENCY ISSUE`** | **LOW** | **No** (`405 Method Not Allowed` for permitted callers, `403` for unauthorized callers) | **Optional Hygiene (Priority 5)** |

---

## Finding 1 — `CanManageUsers` Method Handling, User-ID Enumeration, and `404`-Before-`403` Ordering

- **Status:** **`CONFIRMED SECURITY DEFECT`**
- **Risk Rating:** **`MEDIUM`**

### Exact Files & Line References
- Permission class: [apps/accounts/permissions.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/permissions.py#L6-L230) (`_is_toggle_view` `L6-8`, `CanManageUsers.has_permission` `L61-135`, `CanManageUsers.has_object_permission` `L137-230`)
- Selector: [apps/accounts/selectors.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/selectors.py#L6-L65) (`get_user_by_id` `L6-11`, `list_users_for_actor` `L14-64`)
- Views: [apps/accounts/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/views.py#L178-L486) (`UserListCreateView` `L178-256`, `UserDetailView` `L259-388`, `UserActivateView` `L391-437`, `UserDeactivateView` `L440-486`)
- Routing: [config/api_urls.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/config/api_urls.py#L64-L65), [apps/accounts/urls.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/urls.py#L25), [apps/accounts/user_urls.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/user_urls.py#L10-L15)

### Effective Permission Matrix (Observed Current Runtime)

| Route & Method | Founder (active) | Admin (`users.view=True`) | Admin (`users.view=False`) | Client / `CO_FOUNDER` / Anon |
|---|---|---|---|---|
| `GET /api/users/` & `/api/auth/users/` | `200` (all users) | `200` (`ADMIN` + `CLIENT` only) | `403` + `ACCESS_DENIED` | `403` / `401` |
| `HEAD` / `OPTIONS /api/users/` & `/api/auth/users/` | `200` | `200` | **`200` (`has_permission` returns `True` `L125`!)** (`HEAD` calls `list_users_for_actor` -> empty `[]`) | `403` / `401` |
| `POST /api/users/` | `201` (non-Founder) | `403` (`L114-123`) | `403` (`L114-123`) | `403` / `401` |
| `DELETE /api/users/<pk>/` | `200` / `400` / `404` | `403` **before lookup** (`L85-94`, even if `<pk>` absent) | `403` **before lookup** (`L85-94`) | `403` / `401` |
| `GET /api/users/<pk>/` | `200` / `404` | `200` (own or `ADMIN`/`CLIENT`); `403` (`FOUNDER`/`CO_FOUNDER`); **`404` if PK missing** | `200` (own); **`403` (if `<pk>` exists)** vs **`404` (if `<pk>` missing)** | `403` / `401` |
| `HEAD /api/users/<pk>/` | `200` / `404` | **`403`** (`has_object_permission` checks `method == "GET"` only `L194` -> returns `False` `L220`) or `404` | **`403` (even own profile!)** or `404` | `403` / `401` |
| `OPTIONS /api/users/<pk>/` | `200` | **`200` (DRF skips `check_object_permissions`)** | **`200` (DRF skips `check_object_permissions`)** | `403` / `401` |
| `PATCH` / `PUT /api/users/<pk>/` | `200` (non-other-Founder) | `200` (own name/pw); **`403` (any existing other PK)** vs **`404` (missing PK)** | `200` (own name/pw); **`403` (any existing other PK)** vs **`404` (missing PK)** | `403` / `401` |
| `POST /api/users/<pk>/activate\|deactivate/` | `200` / `400` / `404` | **`403` (any existing PK)** vs **`404` (missing PK)** | **`403` (any existing PK)** vs **`404` (missing PK)** | `403` / `401` |

### Request-Path Analysis
1. **Collection `HEAD`/`OPTIONS` (`not has_pk`):** In `CanManageUsers.has_permission()` (`L96-125`), an active `ADMIN` hitting `/api/users/` or `/api/auth/users/` (`"pk" not in view.kwargs`) is checked only for `request.method == "GET"` (`users.view`) and `request.method == "POST"` (always `False`). `HEAD`, `OPTIONS`, `PUT`, and `PATCH` fall through to `return True` (`L125`). DRF dispatches `HEAD` to `UserListCreateView.get()`, where `list_users_for_actor()` (`selectors.py:34-37`) fails closed to `User.objects.none()`, so **no user records are exposed** (`0` rows), yet the status is `200 OK` without an `ACCESS_DENIED` audit log instead of `403`. `OPTIONS` returns `200 OK` metadata.
2. **Detail/Toggle `404`-before-`403` Enumeration (`has_pk`):** When `"pk"` is in `view.kwargs` and `method != "DELETE"`, `CanManageUsers.has_permission()` unconditionally returns `True` (`L125`) for every active `ADMIN`. `UserDetailView.get/patch/put` (`L263-289`), `UserActivateView.post` (`L395-401`), and `UserDeactivateView.post` (`L444-450`) call `user = get_user_by_id(pk)` (`selectors.py:6-11`, which performs an unguarded `User.objects.get(pk=pk)`) and return `HTTP 404` when `None`, **before** calling `self.check_object_permissions(request, user)` (`HTTP 403`).
3. **Founder-Only Operations Remain Founder-Only:** `POST /api/users/` (creation), `DELETE /api/users/<pk>/` (permanent delete), `POST /activate/`, `POST /deactivate/`, modifying any other user, and accessing/modifying `FOUNDER` or `CO_FOUNDER` records are still blocked at `has_permission`/`has_object_permission`, serializer (`UserUpdateSerializer` `L317-334`), and services (`enforce_founder_only` / `PrivilegeEscalationError`).

### Existing Test Evidence
- `apps/accounts/test_accounts_authorization_remediation.py` (`L146-215`): tests `GET /api/users/` and `GET /api/users/<existing_client_pk>/` for `users.view=False` (`403`) vs `True` (`200`).
- `apps/accounts/test_phase1_p0_remediation.py` (`L411-503`): tests existing PKs on `user-detail` and `user-deactivate` (`403`).
- `apps/accounts/test_two_founder_admin_permissions.py` (`L272-330`): tests existing PKs on `create`, `modify_other_admin`, `modify_founder`, `deactivate_founder`.
- **No test probes** `pk=999999` (`404`-before-`403`), collection `HEAD`/`OPTIONS` without `users.view`, or detail `HEAD`/`OPTIONS`.

### Practical Impact
- **Exact information disclosed:** An authenticated Admin (even with `restrictions={}`) can probe `GET`/`PATCH`/`PUT /api/users/<pk>/` or `POST /api/users/<pk>/activate|deactivate/` to **determine whether any integer user ID exists in `accounts_user`** (`403` = user exists, `404` = no user with that ID), and a `users.view=True` Admin can distinguish existing Founder/Co-Founder IDs (`403`) from non-existent IDs (`404`). No profile fields, emails, roles beyond Founder/Co-Founder presence, or mutations are leaked.
- Secondary UX defect: an Admin viewing `HEAD` on their own profile (`/api/users/<own_pk>/`) receives `403` despite `GET` returning `200`.

### Smallest Safe Correction (For Future Approval)
In `CanManageUsers.has_permission()` (`apps/accounts/permissions.py:96-125`):
1. If `not has_pk`: require `_check_restriction_value(restrictions, "users.view")` for `("GET", "HEAD", "OPTIONS")`; deny `"POST"` as today; return `False` for any other method (instead of falling through to `True`).
2. If `has_pk` and `role == UserRole.ADMIN`:
   - If `_is_toggle_view(request, view)`: log `ACCESS_DENIED` and return `False` immediately in `has_permission()` (blocks `404`-vs-`403` on `/activate/` & `/deactivate/`).
   - Inspect `target_pk = str(view.kwargs.get("pk"))`, `self_pk = str(user.pk)`:
     - On `"PATCH"`, `"PUT"`: if `target_pk != self_pk`, log `ACCESS_DENIED` and return `False` immediately in `has_permission()`.
     - On `"GET"`, `"HEAD"`, `"OPTIONS"`: if `target_pk != self_pk` and not `_check_restriction_value(restrictions, "users.view")`, log `ACCESS_DENIED` and return `False` immediately in `has_permission()`.
     - Otherwise allow only `("GET", "HEAD", "OPTIONS", "PATCH", "PUT")` (deny unmapped methods).
3. In `CanManageUsers.has_object_permission()` (`L194`): change `if request.method == "GET":` to `if request.method in ("GET", "HEAD", "OPTIONS"):`.
*(Note: for a `users.view=True` Admin targeting a Founder/Co-Founder PK, `UserDetailView` could additionally verify target exclusion before distinguishing `404` vs `403`, or keep `403` per Founder protection audit logs if desired.)*

### Proposed Focused Tests (Future Phase)
- `GET`/`PATCH`/`PUT /api/users/999999/` and `POST /api/users/999999/activate|deactivate/` as Admin `{}` -> assert `403` (not `404`).
- `HEAD` and `OPTIONS /api/users/` and `/api/auth/users/` as Admin `{}` -> assert `403`; as Admin `users.view=True` -> assert `200`.
- `HEAD /api/users/<own_pk>/` as Admin `{}` -> assert `200`; `OPTIONS /api/users/<other_pk>/` as Admin `{}` -> assert `403`.

---

## Finding 2 — Finance `HEAD` / `OPTIONS` Permission Fallback

- **Status:** **`CONFIRMED AUTHORIZATION INCONSISTENCY`**
- **Risk Rating:** **`LOW`**

### Exact Files & Line References
- [apps/projects/finance_views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/finance_views.py):
  - `ProjectInvoiceListCreateView.get_permissions` (`L95-98`)
  - `InvoiceListView.get_permissions` (`L139-142`)
  - `InvoiceDetailView.get_permissions` (`L165-172`)
  - `ProjectExpenseListCreateView.get_permissions` (`L260-263`)
  - `ExpenseListView.get_permissions` (`L300-303`)
  - `ProjectPaymentListCreateView.get_permissions` (`L413-416`)
  - `PaymentListView.get_permissions` (`L460-463`)
  - `PaymentDetailView.get_permissions` (`L484-491`)
  - Compare correct sibling: `ExpenseDetailView.get_permissions` (`L326-331`, defaults `else` to `"finance.view"` — Studio-only), `ProjectFinanceSummaryView.get_permissions` (`L581-582`).

### Effective Permission Matrix (Observed `HEAD` / `OPTIONS` Behavior)

| Views | Founder | Admin (`finance.view=True, finance.create=False`) | Admin (`finance.create=True, finance.view=False`) | Client (active) |
|---|---|---|---|---|
| `ProjectInvoiceListCreateView`, `ProjectPaymentListCreateView` | `200` | **`403`** (`finance.create` check) | `HEAD`: **`403`** (denied by `get_active_project`/`list_*`), `OPTIONS`: `200` | **`403`** (`IsStudioPermission("finance.create")` despite `client_allowed_methods=("GET", "HEAD", "OPTIONS")`) |
| `InvoiceListView`, `PaymentListView` | `200` | **`403`** (`finance.create` check) | `HEAD`: **`403`** (denied by `list_*` `"finance.view"`), `OPTIONS`: `200` | **`403`** (`IsStudioPermission("finance.create")` despite `client_allowed_methods`) |
| `ProjectExpenseListCreateView`, `ExpenseListView` | `200` | **`403`** (`finance.create` check) | `HEAD`: **`403`** (denied by `list_expenses`), `OPTIONS`: `200` | `403` |
| `InvoiceDetailView`, `PaymentDetailView` | `200` | `200` | `403` | **`403`** (falls to `IsStudioPermission("finance.view")` on `L172`/`L491`) |

### Request-Path Analysis & Existing Test Evidence
- Every one of the 8 affected `get_permissions()` methods branches on `if self.request.method == "GET":` instead of `if self.request.method in ("GET", "HEAD", "OPTIONS"):` (or `SAFE_METHODS`), causing DRF's `HEAD` and `OPTIONS` preflight/metadata checks to hit the `POST` branch (`finance.create`) on list/create views or the non-Client fallback (`IsStudioPermission("finance.view")`) on detail views.
- Existing tests: `apps/projects/test_finance.py`, `apps/projects/test_client_isolation.py`, and `apps/projects/test_client_portal_integration.py` only invoke `.get()`, `.post()`, `.patch()`, `.delete()` (zero `.head()` or `.options()` calls exist in the test suite).

### Practical Impact
- **No unauthorized financial data disclosure or mutation is possible:** On `HEAD`, `list_invoices`/`list_expenses`/`list_payments` still enforce `"finance.view"` via `authorize_*_queryset()`, blocking `finance.create`-only Admins (`403`). On `OPTIONS`, only DRF metadata (`name`, `renders`, `parses`) is returned.
- **Confirmed inconsistency:** Authorized Clients (on invoice/payment routes where `client_allowed_methods=("GET", "HEAD", "OPTIONS")` is explicitly declared) and `finance.view`-only Admins unexpectedly get `403 Forbidden` on `HEAD` and `OPTIONS`.

### Smallest Safe Correction & Proposed Tests
- Update `if self.request.method == "GET":` to `if self.request.method in ("GET", "HEAD", "OPTIONS"):` across the 8 views in `apps/projects/finance_views.py` (and on `InvoiceListView` / `ExpenseListView` / `PaymentListView`, return `403` or `IsStudioPermission("finance.view")` cleanly rather than `finance.create` since those views do not implement `post()`).
- **Proposed tests:** Assert `HEAD` and `OPTIONS` return `200` for Clients on own invoice/payment list & detail routes and for `finance.view`-only Admins on all 8 routes, while returning `403` for `finance.create`-only Admins (`OPTIONS`/`HEAD` on lists) and Clients on expense routes.

---

## Finding 3 — Calendar vs. Site-Progress View / Service / Selector Permission Mismatches

- **Status:** **`CONFIRMED AUTHORIZATION INCONSISTENCY`** *(Daily Logs)* & **`NEEDS PRODUCT DECISION`** *(Milestones cross-namespace HTTP vs. shared service OR-rules)*
- **Risk Rating:** **`MEDIUM`**

### Exact Files & Line References
- Calendar Views: [apps/calendar/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/calendar/views.py#L169-L269) (`ProjectMilestoneListCreateView`, `ProjectMilestoneDetailView`)
- Calendar Selectors & Services: [apps/calendar/selectors.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/calendar/selectors.py#L50-L90) (`list_project_milestones`, `get_active_project_milestone`); [apps/calendar/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/calendar/services.py#L9,L212-L303) (`_MILESTONE_MANAGE_PERMISSIONS = ("calendar.manage", "site_progress.manage")`)
- Site-Progress Views: [apps/projects/site_progress_views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/site_progress_views.py#L152-L329) (`ProjectSiteMilestoneListCreateView`, `SiteMilestoneListCreateView`, `SiteMilestoneDetailView`), [L640-781](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/site_progress_views.py#L640-L781) (`ProjectDailyLogListCreateView`, `DailyLogDetailView`)
- Projects Selectors & Services: [apps/projects/selectors.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/selectors.py#L20-L43,L583-L626) (`_PROJECT_CONTEXT_PERMISSIONS`, `list_project_daily_logs`, `get_daily_log`); [apps/projects/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/services.py#L2051,L2139,L2232) (`create_daily_log`, `update_daily_log`, `soft_delete_daily_log`)

### Effective Permission Matrix (View vs. Selector vs. Service)

| Resource / Route | DRF View Permission | Selector Permission | Service Permission | `calendar.*`-only Admin HTTP | `site_progress.*`-only Admin HTTP | Client HTTP |
|---|---|---|---|---|---|---|
| `/api/calendar/milestones/*` (`GET` / `POST,PATCH,DELETE`) | `calendar.view` / `calendar.manage` (Client `403`) | `calendar.view \| site_progress.view` (+ Client) | `calendar.manage \| site_progress.manage` | **Allowed** (`200`/`201`) | **Blocked `403`** at view | **Blocked `403`** at view |
| `/api/milestones/*` (`GET` / `POST,PATCH,DELETE`) | `site_progress.view` / `site_progress.manage` (Client `403`) | Same shared selector | Same shared service | **Blocked `403`** at view | **Allowed** (`200`/`201`) | **Blocked `403`** at view |
| `/api/projects/<id>/milestones/` (`GET` / `POST`) | `GET`: `IsStudioOrClientScoped("site_progress.view")`; `POST`: `site_progress.manage` | `get_active_project` (22-perm OR) + shared selector | Same shared service | **Blocked `403`** at view | **Allowed** (`200`/`201`) | `GET` `200` own / `404` other; `POST` `403` |
| `/api/projects/<id>/daily-logs/`, `/daily-logs/<id>/` (`GET` / `POST,PATCH,DELETE`) | `site_progress.view` / `site_progress.manage` | **`site_progress.view`** / `("site_progress.view", "site_progress.manage")` | **`("calendar.manage", "site_progress.manage")`** | **Blocked `403`** at view (even though services allow `calendar.manage`!) | **Allowed** (`200`/`201`) | `403` |

### Existing Test Evidence & Practical Impact
- `apps/core/test_risk_06_milestone4.py` (`L744-780`): directly tests `create_daily_log`, `update_daily_log`, `soft_delete_daily_log`, and `create/update/soft_delete_project_milestone` succeeding for BOTH `admin_sp_manage` and `admin_cal_manage`.
- `apps/core/test_risk_06_milestone3.py` (`L964, L993, L1024, L1047, L1074-1086`) & `apps/projects/test_daily_logs.py` (`L767-856`): verify `list_project_daily_logs`/`get_daily_log` deny Clients (`PermissionDenied`), and `list_project_milestones` scopes Clients, without testing cross-permission Admins at HTTP level.
- **Practical Impact:**
  - **No privilege escalation:** HTTP views fail closed more strictly than services/selectors (`403` rather than allowing unauthorized access).
  - **Daily Logs contradiction (`CONFIRMED AUTHORIZATION INCONSISTENCY`):** Daily Logs have **no** `/api/calendar/daily-logs/` endpoint; `create_daily_log`, `update_daily_log`, and `soft_delete_daily_log` permit `calendar.manage`, yet `ProjectDailyLogListCreateView`, `DailyLogDetailView`, `list_project_daily_logs`, and `get_daily_log` reject `calendar.manage`-only Admins (`403` / `PermissionDenied`). Note: `DailyLogDetailView` calls `get_daily_log()` before `update_daily_log()`/`soft_delete_daily_log()`, so even if views allowed `calendar.manage`, `get_daily_log()` (`selectors.py:613-619`) would still deny it.
  - **Milestones (`NEEDS PRODUCT DECISION`):** Calendar milestones (`/api/calendar/milestones/*`) intentionally require `calendar.*` and Site-Progress milestones (`/api/milestones/*`, `/api/projects/<id>/milestones/`) require `site_progress.*`, while sharing services/selectors (`calendar.* OR site_progress.*`). Product should confirm whether namespace-scoped HTTP enforcement (`calendar.*` vs `site_progress.*`) is intended or whether milestone/daily-log views should also accept the OR-tuple.

### Smallest Safe Correction & Proposed Tests
- **Product decision needed first:**
  - *Option A (if `calendar.manage` should manage Daily Logs & cross-namespace Milestones over HTTP):* align `ProjectDailyLogListCreateView`/`DailyLogDetailView` and `get_daily_log` (for mutations) — and optionally Milestone views — to `("calendar.manage", "site_progress.manage")` / `("calendar.view", "site_progress.view")`.
  - *Option B (if namespace isolation on views is intended, especially for Daily Logs):* remove `calendar.manage` from Daily Log services only if business rules say Daily Logs belong strictly to Site Progress, OR document Milestone views as intentionally namespace-scoped.
- **Proposed tests:** Cross-module HTTP matrix tests on `/api/calendar/milestones/*`, `/api/milestones/*`, `/api/projects/<id>/milestones/`, and `/api/projects/<id>/daily-logs/*` + `/api/daily-logs/*` verifying the chosen contract for `calendar.view`, `calendar.manage`, `site_progress.view`, and `site_progress.manage`.

---

## Finding 4 — Missing `_enforce_report_document_write_permission` in `soft_delete_document()`

- **Status:** **`CONFIRMED AUTHORIZATION INCONSISTENCY`**
- **Risk Rating:** **`MEDIUM`**

### Exact Files & Line References
- Service guard & write functions: [apps/documents/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/services.py#L119-L315) (`_enforce_report_document_write_permission` `L119-131`; `create_document` `L134-142`; `update_document` `L187-200`; `soft_delete_document` `L267-288`; `restore_document` `L291-312`)
- Selector & HTTP View: [apps/documents/selectors.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/selectors.py#L66-L112) (`get_active_document`); [apps/documents/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/views.py#L180-L242) (`DocumentDetailView.get_permissions`, `delete`)

### Request-Path & Caller Analysis
- **All callers found in `apps/`:**
  - **Only 1 production caller:** `DocumentDetailView.delete()` (`apps/documents/views.py:236-242`).
  - **Test-only callers:** `apps/core/test_risk_01_02_remediation.py`, `apps/core/test_risk_06_milestone4.py`, `apps/documents/tests.py`, `apps/documents/test_cloudinary_delivery_security.py`, `apps/projects/tests.py`.
- **HTTP `DELETE /api/documents/<document_id>/` path:**
  1. `DocumentDetailView.get_permissions()` (`L188-189`) checks `IsStudioPermission("documents.delete")`.
  2. `delete()` (`L237`) calls `document = get_active_document(document_id, user=request.user)`.
  3. `get_active_document` (`selectors.py:87-112`) checks `_can_access_report_documents(user)` (`finance.view`). For an Admin with `documents.delete=True, finance.view=False` targeting a `Document(document_type=DocumentType.REPORT)`, the selector excludes `REPORT`, logs `ACCESS_DENIED`, and returns `None` -> HTTP returns **`404 Not Found`** without ever reaching `soft_delete_document()`.
- **Direct Python service call path (`soft_delete_document(user=..., document=...)`):**
  - `soft_delete_document()` (`services.py:267-270`) runs ONLY `enforce_permission(user, "documents.delete", ...)` and **omits** `_enforce_report_document_write_permission(user=user, document_type=document.document_type, request=request, entity_id=document.pk)`, unlike `create_document`, `update_document`, and `restore_document`!

### Existing Test Evidence & Practical Impact
- `apps/core/test_risk_01_02_remediation.py` (`L386-520`): verifies `restore_document`, `create_document`, and `update_document` deny non-`finance.view` Admins (`PermissionDenied`) on `DocumentType.REPORT`, and verifies `get_active_document` masks `REPORT` (`None` + `ACCESS_DENIED`), **but never calls `soft_delete_document` with a `REPORT` document**.
- `apps/core/test_risk_06_milestone4.py` (`L1067`): only tests `soft_delete_document` on `DocumentType.CONTRACT`.
- **Practical Impact:** Over HTTP, `REPORT` documents cannot be soft-deleted without `finance.view` (fails closed as `404` via `get_active_document`, preserving existence confidentiality). However, **at the RISK-06 M4 service boundary**, a direct Python caller holding `documents.delete=True` and `finance.view=False` CAN soft-delete a `DocumentType.REPORT` record!

### Smallest Safe Correction & Proposed Tests
- Inside `soft_delete_document()` (`apps/documents/services.py:270`), immediately after `enforce_permission(user, "documents.delete", ...)`, add:
  `_enforce_report_document_write_permission(user=user, document_type=getattr(document, "document_type", None), request=request, entity_id=getattr(document, "pk", None))`
- **Proposed tests:** Direct service test in `apps/core/test_risk_01_02_remediation.py` / `apps/core/test_risk_06_milestone4.py` verifying `soft_delete_document(user=admin_doc_delete_no_fin, document=report_doc)` raises `PermissionDenied`, leaves `report_doc.is_deleted=False`, writes no business `DELETE` audit; and `soft_delete_document(user=admin_doc_delete_with_fin, document=report_doc)` succeeds; plus HTTP `DELETE /api/documents/<report_id>/` by `documents.delete=True, finance.view=False` returns `404` without deletion.

---

## Finding 5 — Detail Handlers Declaring `PUT` Permissions Without Implementing `PUT`

- **Status:** **`API CONTRACT / METHOD CONSISTENCY ISSUE`**
- **Risk Rating:** **`LOW`**

### Exact Files & Line References
- **Views that DO implement `put()` (4 views):**
  - `UserDetailView.put` (`apps/accounts/views.py:279-280`)
  - `ProjectDetailView.put` (`apps/projects/views.py:300-301`) — only view with an existing `.put()` test (`apps/projects/test_project_improvements.py:162`)
  - `QuotationLineItemDetailView.put` (`apps/quotations/views.py:448-449`)
  - `QueryDetailView.put` (`apps/projects/query_views.py:170-171`)
- **Views declaring `"PUT"` in `action_permissions` / `get_permissions()` WITHOUT `def put()` (18 views):**
  1. `BoqFloorAreaDetailView` (`apps/boq/views.py:296`)
  2. `BoqCategoryDetailView` (`apps/boq/views.py:375`)
  3. `BoqItemDetailView` (`apps/boq/views.py:456`)
  4. `CalendarEventDetailView` (`apps/calendar/views.py:130`)
  5. `ProjectMilestoneDetailView` (`apps/calendar/views.py:227`)
  6. `ClientDetailView` (`apps/clients/views.py:149`)
  7. `DesignDetailView` (`apps/designs/views.py:136`)
  8. `DocumentDetailView` (`apps/documents/views.py:183`)
  9. `MaterialCategoryDetailView` (`apps/materials/views.py:125`)
  10. `MaterialSubcategoryDetailView` (`apps/materials/views.py:266`)
  11. `MaterialDetailView` (`apps/materials/views.py:428`)
  12. `QuotationDetailView` (`apps/quotations/views.py:170`)
  13. `QuotationVersionDetailView` (`apps/quotations/views.py:318`)
  14. `InvoiceDetailView` (`apps/projects/finance_views.py:168`)
  15. `ExpenseDetailView` (`apps/projects/finance_views.py:327`)
  16. `PaymentDetailView` (`apps/projects/finance_views.py:487`)
  17. `SiteMilestoneDetailView` (`apps/projects/site_progress_views.py:276`)
  18. `QueryCommentDetailView` (`apps/projects/query_views.py:318` — declares `client_allowed_methods=("GET", "PATCH", "PUT", "DELETE")` for `"queries.manage"`, while implementing only `patch` and `delete`)
  *(Additionally, `SettingsView`, `ProjectProgressView`, `TaskDetailView`, `IssueDetailView`, and `DailyLogDetailView` implicitly route `PUT` to `settings.update` / `site_progress.manage` via `else:` branches in `get_permissions()` without `def put()`.)*

### Request-Path & Impact Analysis
- DRF's `APIView.dispatch()` runs `self.initial(request)` (`check_permissions`) **before** resolving `getattr(self, request.method.lower(), self.http_method_not_allowed)`.
- Consequently:
  - An **unauthorized** user (e.g., `*.view`-only Admin or `{}` Admin) receives **`403 Forbidden`** + `ACCESS_DENIED` audit log.
  - An **authorized** user (Founder or `*.update`/`*.manage` Admin) receives **`405 Method Not Allowed`**.
- **Is `PUT` intentionally unsupported?** Across these 18 views, serializers and services are partial-update (`PATCH`, `partial=True`) contracts; only `ProjectDetailView`, `UserDetailView`, `QuotationLineItemDetailView`, and `QueryDetailView` alias `put()` to `patch()`. Declaring `"PUT"` in `action_permissions` / `get_permissions()` creates a misleading permission/API contract (and Client `QueryCommentDetailView` `GET`/`PUT` mismatch) without creating any security exposure or data mutation risk.

### Smallest Safe Correction & Proposed Tests
- Standardize intentionally: either remove unused `"PUT"` keys/branches from `action_permissions` / `get_permissions()` on PATCH-only detail views (returning `405` cleanly or denying unauthenticated/unauthorized `PUT` consistently via fallback if required) **OR** delegate `put()` -> `patch()` only where full/alias `PUT` semantics are actually desired by clients.
- **Proposed tests:** Smoke assertions verifying `PUT` behavior on `QuotationLineItemDetailView`, `UserDetailView`, `QueryDetailView` (`200` when permitted / `403` when denied) and consistent `405` vs `403` contract on PATCH-only detail routes.

---

## Consolidated Priority Order & Implementation Approval Recommendation

1. **Priority 1 — Approve Fix for Finding 1 (`CanManageUsers` `HEAD`/`OPTIONS` + `404`-before-`403`):** Real security defect (`CONFIRMED SECURITY DEFECT`, **MEDIUM** risk) allowing user-ID existence enumeration and unmapped `HEAD`/`OPTIONS` `200` responses on `/api/users/` + broken `HEAD` on self-profile.
2. **Priority 2 — Approve Fix for Finding 4 (`soft_delete_document` `REPORT` guard):** Direct service-layer gap (`CONFIRMED AUTHORIZATION INCONSISTENCY`, **MEDIUM** risk) inconsistent with RISK-02 and RISK-06 M4 (`create_document`/`update_document`/`restore_document`).
3. **Priority 3 — Approve Fix for Finding 2 (Finance `HEAD`/`OPTIONS` fallback):** Low-risk bug fix (`CONFIRMED AUTHORIZATION INCONSISTENCY`, **LOW** risk) restoring declared `HEAD`/`OPTIONS` compatibility for Clients and `finance.view` Admins.
4. **Priority 4 — Product Decision Required on Finding 3 (Daily Logs & Milestones OR-rules):** Confirm whether `calendar.manage`-only Admins should manage Daily Logs and cross-namespace Milestones over HTTP, or restrict Daily Log services to `site_progress.manage` only.
5. **Priority 5 — Optional API Cleanup for Finding 5 (Undeclared `PUT` handlers):** Low-risk contract cleanup (`API CONTRACT / METHOD CONSISTENCY ISSUE`, **LOW** risk); only needed if OpenAPI/client method uniformity is desired.

**Recommendation:** Request separate implementation approval for **Findings 1, 4, and 2** (plus a **product decision on Finding 3**), and bundle their verification tests together with the targeted **Category B Admin Permission Matrix HTTP tests** identified in [ADMIN_PERMISSION_MATRIX_FINAL_CLOSURE_AUDIT.md](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/docs/ADMIN_PERMISSION_MATRIX_FINAL_CLOSURE_AUDIT.md).
