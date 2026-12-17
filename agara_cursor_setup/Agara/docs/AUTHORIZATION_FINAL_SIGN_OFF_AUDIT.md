# AGARA ARCHITECT — FINAL AUTHORIZATION SIGN-OFF AUDIT

**Document ID:** `ARCHIFLOW-AUTH-FINAL-SIGN-OFF-001` (Rev 3.0 — RISK-06 Closure & Final Sign-Off Addendum; Baseline Audit Rev 2.0 dated 05 December 2026)  
**Baseline Audit Date:** 05 December 2026  
**Closure & Sign-Off Date:** 2026-12-08 (`RISK-06 – COMPLETE / CLOSED`; `M1–M5: Accepted` — see [Section 16](#16-risk-06-final-closure--sign-off-2026-12-08) and [docs/RISK_06_M5_FINAL_VERIFICATION_REPORT.md](./RISK_06_M5_FINAL_VERIFICATION_REPORT.md))  
**Target Repository:** `c:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\Agara` (Django / DRF / SQLite / TokenAuthentication)

> **Closure Status Note (2026-12-08):** Sections 1–15 below preserve the original 05 December 2026 Rev 2.0 baseline audit record (`PARTIAL` at baseline). Subsequent remediation milestones resolved **RISK-01** through **RISK-05** and completed **RISK-06 (Milestones M1–M5)**, formally closing **RISK-06** as **`COMPLETE / CLOSED`** based on completed milestone work and [docs/RISK_06_M5_FINAL_VERIFICATION_REPORT.md](./RISK_06_M5_FINAL_VERIFICATION_REPORT.md). **RISK-07** remains **Pending** separate audit and approval.

---

## 1. Executive Summary

An independent, strictly read-only authorization audit of the Agara Architect Django backend verified role boundaries, API routes, compatibility aliases, serializers, services, selectors, models, managers, Django Admin customizations, live `db.sqlite3` state, prior audit/remediation reports, and a fresh end-to-end execution of all **1,053** backend tests (`37` modules).

Overall authorization controls are substantially hardened across the Two-Founder model, 56-key canonical Admin RBAC, Client project/record isolation, and Founder-only permanent deletion. However, full unconditional production sign-off cannot be granted (**`PARTIAL`**) because of four confirmed gaps:
1. **`?deleted=true` / `?is_deleted=true` Bypass on List Endpoints (`High`):** `GET /api/clients/`, `GET /api/projects/`, and `GET /api/documents/` require only `*.view` yet expose soft-deleted records (`list_deleted_*`), bypassing the `("*.restore", "*.delete")` gate on `/deleted/` endpoints.
2. **Saved Financial Report PDFs Readable via `/api/documents/` Without `finance.view` (`Medium`):** `generate_report_pdf_document()` persists exported `FINANCIAL_SUMMARY` (and other report) PDFs as `Document(document_type="report", is_internal=True)`, making their metadata and download URLs (`fileUrl`) accessible via `GET /api/documents/` and `GET /api/documents/<id>/` to any Admin with `documents.view=True` even when `finance.view=False`. *(Clients remain blocked via `is_internal=False` filtering.)*
3. **Database-Layer Infrastructure Limitations (`Medium`):** `AuditLog` enforces ORM and Django Admin immutability but has **zero** SQLite `BEFORE UPDATE` / `BEFORE DELETE` triggers (`raw SQL` / external `sqlite3` writes remain unblocked), and SQLite lacks cross-process `SELECT ... FOR UPDATE` row locking (`_FOUNDER_SLOT_LOCK` is thread/process-local).
4. **Public OpenAPI Docs (`Medium`) & Non-Finance Service Defense-in-Depth (`Low-Medium`):** `/api/`, `/api/schema/`, `/api/docs/`, and `/api/redoc/` respond HTTP `200` to anonymous requests (`AllowAny`), non-finance domain services and low-level calculation helpers rely on API views rather than internal `enforce_permission` / `user` checks, and `UserManager.create_user()` does not itself block `role="co_founder"` in raw Python ORM calls.

---

## 2. Founder Authorization Verdict — **`PASS`**

- **Two Equal Founders Only (Slots 1 & 2):** Enforced at the database layer in [0005_user_founder_slot_and_constraints.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/migrations/0005_user_founder_slot_and_constraints.py#L46-L70) (`valid_founder_slot_range`, `unique_founder_slot_occupancy`, `founder_role_slot_consistency`). Live `db.sqlite3` contains exactly two active Founders: `ID 4` (`agaraassociates@gmail.com`, Slot 1) and `ID 34` (`rohitsharma45@gmail.com`, Slot 2). Both `UserRole.FOUNDER` accounts receive unconditional equal authorization across `apps/core/permissions.py`.
- **Mutual & Self-Protection:** Enforced consistently across [apps/accounts/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/services.py#L495-L595) (`update_user_account`, `activate_user_account`, `deactivate_user_account`, `permanent_delete_user_account`), [apps/accounts/serializers.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/serializers.py) (`UserUpdateSerializer`), [apps/accounts/permissions.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/permissions.py) (`CanManageUsers`), and [apps/accounts/admin.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/admin.py#L91-L135) (`UserAdmin`). Neither Founder can modify, deactivate, delete, demote, or change credentials of the other; neither can deactivate or delete themselves; self-updates allow name and password changes only (rejecting email, role, slot, `is_active`, `is_staff`, `is_superuser`, `restrictions` mutations with `FounderProtectionError` / `PermissionDenied` and logging `FOUNDER_PROTECTION_BLOCKED`).
- **Exclusive Account Provisioning & Permanent Deletion:** Creating Admins, creating/managing Client login accounts (`/api/users/`, `/api/auth/users/`, `/api/clients/<id>/account/*`, nested project/client account payloads), and all permanent deletions require an active `UserRole.FOUNDER` actor.

---

## 3. Admin Authorization Verdict — **`PARTIAL`**

- **Verified Enforced Controls:**
  - `UserManager.create_superuser()` ([apps/accounts/managers.py:83-95](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/managers.py#L83-L95)) and `UserCreateSerializer` default new Admins to `role="admin"`, `restrictions={}`.
  - `CANONICAL_PERMISSIONS` contains **56** keys across **15** modules (`len == 56` verified at runtime); `UserCreateSerializer` and `UserUpdateSerializer` reject non-dict/non-boolean values and unknown keys (zero `can_*` wildcard bypasses).
  - Core guards in [apps/core/permissions.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/permissions.py#L134-L680) (`_check_restriction_value`, `has_studio_permission`, `enforce_permission`, `enforce_cofounder_restriction`, `IsStudioPermission`, `RequireActionPermission`, `IsStudioOrClientScoped`) have **zero** `is_superuser`/`is_staff` bypasses, fail closed on malformed `restrictions` or unauthenticated/inactive/`user=None` callers, and do not allow legacy keys to override missing/`False` canonical keys.
  - `CanManageUsers`, `list_users_for_actor`, `accounts/services.py`, and `ClientAccount*View` block Admins from creating, editing, activating, or deactivating Admins, Clients, or Founders, and prevent permission self-escalation (`MeView` / self-PATCH restricts non-Founders to `first_name`, `last_name`, `password`).
- **Confirmed Gaps Preventing `PASS`:**
  1. **`?deleted=true` / `?is_deleted=true` Recycle-Bin Bypass:** `ClientListCreateView.get` ([apps/clients/views.py:73-78](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/views.py#L73-L78)), `ProjectListCreateView.get` ([apps/projects/views.py:79-87](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/views.py#L79-L87)), and `DocumentListCreateView.get` ([apps/documents/views.py:86-99](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/views.py#L86-L99)) gate only on `*.view` yet return soft-deleted lists (`list_deleted_*`) when `?deleted=true` or `?is_deleted=true` is supplied, bypassing the `("*.restore", "*.delete")` check enforced on `/deleted/`.
  2. **Cross-Module Document Leak (`Report` PDFs):** Admins with `documents.view=True` and `finance.view=False` can list and fetch `fileUrl` for saved `DocumentType.REPORT` financial reports via `GET /api/documents/` and `GET /api/documents/<id>/` ([apps/documents/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/views.py), [apps/dashboard/services.py:122-131](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/services.py#L122-L131)).
  3. **Service-Layer Reliance on Views:** Non-finance mutation services (`boq`, `calendar`, non-account `clients`, `designs`, `documents`, `materials`, non-delete `quotations`, non-finance/non-delete `projects`) rely on view permission classes rather than internal `enforce_permission` calls.

---

## 4. Client Authorization Verdict — **`PASS`**

- **Strict Ownership & Method Scoping:** `IsStudioOrClientScoped` ([apps/core/permissions.py:600-680](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/permissions.py#L600-L680)) defaults `client_allowed_methods = ()`; Clients are allowed only on views explicitly opting into specific HTTP methods (read-only on assigned active Projects, Invoices, Payments, Project Finance Summary, Project Progress, Project Site Milestones, Designs, non-internal Documents, Client Dashboard, and Project Activity). Studio-only modules (BOQ, Quotations, Expenses, Materials, Calendar, Communications, Tasks, Site Issues, Daily Logs, Reports, Settings, User Management, Recycle Bin, Permanent Delete) return `403 Forbidden`.
- **Internal Comments & Internal Documents Excluded:**
  - `Document.is_internal` defaults to `True` ([apps/documents/models.py:35-38](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/models.py#L35-L38)); `list_documents` and `get_active_document` ([apps/documents/selectors.py:4-58](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/selectors.py#L4-L58)) force `is_internal=False` and ignore Client-supplied `client_id` / `is_internal` query parameters; `ClientDocumentSerializer` (`serializers.py:114-170`) strips staff metadata and returns `None` for `fileUrl` if `is_internal` or `is_deleted`.
  - `list_query_comments` and `get_query_comment` ([apps/projects/selectors.py:272-326](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/selectors.py#L272-L326)), `ClientQuerySerializer` (`serializers.py:1597-1617`), `QueryCommentListCreateView.post` ([apps/projects/query_views.py:278-286](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/query_views.py#L278-L286)), `create_query_comment`, and `update_query_comment` block Client reads/writes of `CommentVisibility.INTERNAL` comments.
- **Query/Comment Action Limits & Activity Isolation:**
  - Clients can create queries only on their own active projects (`create_query`), edit/delete only their own created queries (`update_query`, `delete_query`), edit/delete only their own `client_visible` replies (`update_query_comment`, `delete_query_comment`), and receive `403` on status transitions (`QueryStatusUpdateView` requires `IsStudioPermission("queries.manage")`).
  - `ClientProjectSerializer` omits `budget` and `expectedTotalBudget`; `ClientProjectFinanceSummarySerializer` limits exposure to `invoiceTotal`, `paidAmount`, `outstandingAmount`, `pendingInvoiceTotal`; `ProjectActivityListView.get` queries active non-internal entities only, omits BOQ/Quotation/Expenses/`ACCESS_DENIED`/`FOUNDER_PROTECTION_BLOCKED`, and hides staff emails and payment reference strings. Cross-project entity lookups return `404` and record `AuditAction.ACCESS_DENIED`.

---

## 5. Finance Authorization Verdict — **`PARTIAL`**

- **Verified Enforced Controls:**
  - `has_finance_access(user)` ([apps/dashboard/selectors.py:99-111](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/selectors.py#L99-L111)) strictly requires an authenticated active `FOUNDER` or an active `ADMIN` with `"finance.view": True`, failing closed (`False`) on `user=None`, `AnonymousUser`, inactive users, `CLIENT`, `CO_FOUNDER`, invalid roles, and malformed `restrictions`.
  - All HTTP finance endpoints (`apps/projects/finance_views.py`, `apps/dashboard/views.py`) enforce `finance.view`, `finance.create`, `finance.update`, `finance.delete`, `finance.restore`, and `CanPermanentlyDeleteRecords`; Expenses and deleted/restore/permanent finance routes reject Clients (`403`).
  - Dashboard (`get_dashboard_data`), BOQ Summary Report, Client Portfolio Report, and non-financial Report PDFs **omit** financial fields (never zero-masking) when `has_finance_access(user)` is `False`; `FinancialSummaryReportView` enforces both `reports.view` and `finance.view`; `ReportGeneratePdfView` + `generate_report_pdf_document` enforce `reports.export` + `enforce_permission(user, "finance.view")` on `FINANCIAL_SUMMARY`.
  - All finance service CRUD/restore/permanent-delete functions (`apps/projects/services.py:810-1710`) invoke `enforce_permission` or `enforce_founder_only`.
- **Confirmed Gaps Preventing `PASS`:**
  1. **Saved Financial Report PDFs Exposed via `/api/documents/`:** When an authorized user exports `FINANCIAL_SUMMARY` (or `BOQ_SUMMARY`/`CLIENT_PORTFOLIO` with financials), `generate_report_pdf_document` saves it as `Document(document_type="report", is_internal=True)` ([apps/dashboard/services.py:122-131](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/services.py#L122-L131)). `DocumentListCreateView` and `DocumentDetailView` check only `documents.view`, allowing a `documents.view=True, finance.view=False` Admin to view and retrieve the report's `fileUrl` / Cloudinary URL.
  2. **Direct Low-Level Python Helpers Without `user` Checks:** `get_active_boq_value()`, `get_portfolio_revenue()` ([apps/dashboard/selectors.py:379, 420](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/selectors.py#L379)), `get_business_alerts()` ([apps/dashboard/business_alerts.py:275](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/business_alerts.py#L275)), `get_project_finance_summary()` ([apps/projects/finance_calculations.py:28](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/finance_calculations.py#L28)), and `list_expenses()` / `get_active_expense()` ([apps/projects/selectors.py:117, 125](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/selectors.py#L117)) rely on callers for authorization.

---

## 6. Permanent-Delete Authorization Verdict — **`PASS`**

- Every permanent-delete HTTP route (`13` routes total) enforces `CanPermanentlyDeleteRecords` (or `CanManageUsers` -> Founder-only on `DELETE /api/users/<pk>/` & `/api/auth/users/<pk>/`), permitting active `UserRole.FOUNDER` accounts exclusively and recording `ACCESS_DENIED` on refusal.
- Every underlying permanent-delete service function (`15` total: `14` domain services invoking `enforce_founder_only` at entry plus `permanent_delete_user_account` enforcing `_enforce_active_authenticated_actor`, `actor.role != UserRole.FOUNDER`, and mutual Founder protection) rejects non-Founders even if invoked directly in Python.

---

## 7. `CO_FOUNDER` Handling Verdict — **`PASS`**

- **Authorization Blocked:** `UserRole.CO_FOUNDER` receives **zero** permissions across all core guards (`has_studio_permission`, `enforce_permission`, `enforce_cofounder_restriction`, `enforce_founder_only`, `IsFounderUser`, `CanPermanentlyDeleteRecords`, `IsStudioPermission`, `RequireActionPermission`, `IsStudioOrClientScoped`, `has_finance_access`) and accounts layer (`CanManageUsers`, `list_users_for_actor`, `update_user_account`, `activate_user_account`, `deactivate_user_account`, `permanent_delete_user_account`, `UserUpdateSerializer`).
- **Role Assignment Blocked (API, Services, Django Admin):** Creating or assigning `role="co_founder"` is rejected in `UserCreateSerializer` (`L156`), `UserUpdateSerializer` (`L312`), `create_user_account` (`L368`), `update_user_account` (`L488`), and `UserAdmin.save_model` ([apps/accounts/admin.py:111-116](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/admin.py#L111-L116)). Enum choice `UserRole.CO_FOUNDER` ([apps/accounts/models.py:9](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/models.py#L9)) is retained solely for DB compatibility; live `db.sqlite3` has `0` `co_founder` rows.
- **Defense-in-Depth Note (Non-HTTP):** Direct ORM `User.objects.create_user(email=..., role="co_founder")` ([apps/accounts/managers.py:64-81](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/managers.py#L64-L81)) does not itself reject `"co_founder"`, and `ROLE_FLAGS` in [apps/accounts/services.py:65](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/services.py#L65) still carries an unreachable `UserRole.CO_FOUNDER` dictionary entry. Even if constructed via Python shell, the user would receive zero API/service authorization.

---

## 8. `AuditLog` Immutability Verdict — **`PARTIAL`**

- **ORM & Admin Protections Verified (`PASS` at App Layer):**
  - [apps/audit/models.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/audit/models.py): `AuditLog.save()` rejects `self.pk is not None`, `AuditLog.delete()` raises `PermissionError`, `AuditLogQuerySet` overrides `.update()`, `.delete()`, and `bulk_update()` to raise `PermissionError`, and `AuditLogManager` blocks `bulk_update()` and `bulk_create(..., update_conflicts=True)` while preserving `.create()` and plain `.bulk_create()`.
  - [apps/audit/admin.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/audit/admin.py): `AuditLogAdmin` disables add, change, and delete.
  - Sensitive-key redaction in [apps/audit/services.py:5-58](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/audit/services.py#L5-L58) scrubs passwords/tokens/secrets to `"[redacted]"`.
  - Backend non-test static search found zero `.update()`, `.delete()`, or raw `cursor.execute` calls targeting `AuditLog` (`cursor.execute` exists only in [0003_migrate_existing_user_roles.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/migrations/0003_migrate_existing_user_roles.py)).
- **Raw SQL / Database Trigger Gap (`FAIL` at DB Layer):**
  - Live `sqlite_master` inspection returned `TRIGGERS: []`. Because no `BEFORE UPDATE` or `BEFORE DELETE` triggers exist on `audit_auditlog`, raw SQL (`connection.cursor().execute("UPDATE/DELETE FROM audit_auditlog ...")`) or direct modification of `db.sqlite3` by any process with OS write access can alter or delete audit history undetected. **Actual Risk:** Any DB-level compromise, rogue raw-SQL migration/script, or host admin SQLite edit bypasses Django ORM immutability completely.

---

## 9. Founder Concurrency Verdict — **`PARTIAL`**

- **Verified Guarantees:**
  - Database `CheckConstraint`s (`valid_founder_slot_range`, `founder_role_slot_consistency`) and partial `UniqueConstraint` (`unique_founder_slot_occupancy`) in `accounts/0005` prevent >2 Founders or duplicate slot assignments at commit time regardless of thread/process count.
  - `UserManager._allocate_founder_user()` ([apps/accounts/managers.py:18-63](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/managers.py#L18-L63)) serializes in-process callers via `_FOUNDER_SLOT_LOCK` (`threading.RLock()`), checks `conn.features.has_select_for_update` (`False` on SQLite), probes slots `(1, 2)` inside savepoints (`except IntegrityError`), and retries up to 5 times (`0.02 * (attempt + 1)`s) on transient SQLite `OperationalError` (`locked`/`busy`). Concurrent 4-thread tests (`test_13`) and simulated lock-retry tests (`test_13b`) passed in this run.
- **Remaining SQLite Multi-Process Risk:**
  - `_FOUNDER_SLOT_LOCK` is **process-local**. Under multi-worker WSGI/ASGI deployment against SQLite (`django.db.backends.sqlite3` without `transaction_mode="IMMEDIATE"`), `select_for_update()` is skipped (`has_select_for_update == False`), so concurrent processes rely purely on SQLite file-lock errors + 5-attempt backoff (`~0.30s` total) and final DB constraint enforcement; exhausted retries propagate raw `OperationalError` and full-slot exhaustion propagates raw `IntegrityError` rather than a structured domain exception. Safe two-Founder invariant holds via DB uniqueness, but concurrency ergonomics/lock serialization remain `PARTIAL` until backed by PostgreSQL (`SELECT FOR UPDATE`) or `IMMEDIATE` SQLite transactions + domain exception mapping.

---

## 10. API Endpoint and Compatibility-Route Coverage

All routes across `config/api_urls.py` and `apps/*/urls.py` / `*_urls.py` were inspected (`steps/37125/output.txt`, `steps/37126/output.txt`):

| Canonical / Compatibility Endpoint(s) | Permission Class(es) & Method Scoping | Parity & Status |
| :--- | :--- | :---: |
| `/api/auth/login/`, `/password-reset/`, `/password-reset-confirm/` | `AllowAny` (`password_reset` throttled `5/hour` + audited) | **`PASS`** |
| `/api/auth/logout/`, `/api/auth/me/` | `IsAuthenticated` (`MeView` self-safe profile/password only) | **`PASS`** |
| `/api/auth/users/*` & `/api/users/*` (alias) | `[IsAuthenticated, CanManageUsers]` (identical viewset/views) | **`PASS`** |
| `/api/clients/` (`GET`/`POST`), `/<id>/`, `/restore/`, `/deleted/`, `/permanent/` | `RequireActionPermission`, `IsStudioPermission("clients.restore")`, `("clients.restore","clients.delete")`, `CanPermanentlyDeleteRecords` | **`PARTIAL` (`?deleted=true` bypass on `GET /api/clients/`)** |
| `/api/clients/<id>/communications/` | `RequireActionPermission` (`communications.view` / `.create`) | **`PASS`** |
| `/api/clients/<id>/account/*` (`create`, `activate`, `deactivate`) | `[IsAuthenticated, IsFounderUser]` | **`PASS`** |
| `/api/projects/` (`GET`/`POST`), `/<id>/`, `/completed/`, `/deleted/`, `/restore/`, `/permanent/` | `IsStudioOrClientScoped("projects.view")`, `IsStudioPermission("projects.create"/"update"/"delete")`, `CanRestoreProjects`, `("projects.restore","projects.delete")`, `CanPermanentlyDeleteRecords` | **`PARTIAL` (`?deleted=true` bypass on `GET /api/projects/`)** |
| `/api/projects/<id>/activities/` | `IsStudioOrClientScoped("projects.view", client_allowed_methods=("GET","HEAD","OPTIONS"))` | **`PASS`** |
| `/api/projects/<id>/invoices/` & `/api/invoices/*`; `/api/projects/<id>/payments/` & `/api/payments/*`; `/api/projects/<id>/finance-summary/` | `IsStudioOrClientScoped("finance.view", client_allowed_methods=("GET","HEAD","OPTIONS"))` / `IsStudioPermission("finance.*")` / `CanPermanentlyDeleteRecords` | **`PASS`** *(alias parity exact)* |
| `/api/projects/<id>/expenses/` & `/api/expenses/*` | Strictly studio-only `IsStudioPermission("finance.*")` / `CanPermanentlyDeleteRecords` | **`PASS`** *(alias parity exact)* |
| `/api/projects/<id>/queries/` & `/api/queries/<id>/*` | `IsStudioOrClientScoped("queries.view"/"queries.manage")`; `/status/` strictly `IsStudioPermission("queries.manage")` | **`PASS`** |
| `/api/projects/<id>/progress/`, `/api/projects/<id>/milestones/` | `IsStudioOrClientScoped("site_progress.view")` on `GET`; `IsStudioPermission("site_progress.manage")` on writes | **`PASS`** |
| `/api/milestones/*`, `/api/projects/<id>/tasks/*`, `/api/tasks/*`, `/tasks/*`, `/issues/*`, `/daily-logs/*` | Strictly studio-only `RequireActionPermission` / `IsStudioPermission("site_progress.view"/"manage")` | **`PASS`** *(alias parity exact)* |
| `/api/designs/*` | `IsStudioOrClientScoped("designs.view")` on `GET`; studio-only on writes/trash/restore/permanent | **`PASS`** |
| `/api/documents/*` | `IsStudioOrClientScoped("documents.view")` on `GET` (`is_internal=False` for Clients); studio-only on writes/trash/restore/permanent | **`PARTIAL` (`?deleted=true` bypass & `DocumentType.REPORT` finance exposure)** |
| `/api/boq/*`, `/api/projects/<id>/boq/*`, `/api/quotations/*`, `/api/materials/*`, `/api/calendar/*` | Strictly studio-only `RequireActionPermission` / `IsStudioPermission` / `CanPermanentlyDeleteRecords` | **`PASS`** *(alias parity exact)* |
| `/api/settings/` (`GET`/`PATCH`/`PUT`) | `IsStudioPermission("settings.view")` / `IsStudioPermission("settings.update")` | **`PASS`** |
| `/api/dashboard/` & `/api/reports/*` (`project-summary`, `boq-summary`, `financial-summary`, `client-portfolio`, `<report_type>/generate-pdf/`) | `DashboardView`: `IsStudioOrClientScoped("reports.view")`; Reports: `reports.view`; `FinancialSummaryReportView`: `reports.view` + `finance.view`; PDF: `reports.export` (+ `finance.view` in `generate_report_pdf_document`) | **`PASS`** |
| `/api/`, `/api/schema/`, `/api/docs/`, `/api/redoc/`, `/swagger/`, `/docs/` | Inherit `AllowAny` (`DEFAULT_PERMISSION_CLASSES`) | **`FINDING (unauthenticated HTTP 200)`** |

*(Zero API views attach unused legacy classes `IsAdminUser`, `IsStudioStaff`, or `IsAdminOrClientReadOnly`.)*

---

## 11. Direct Service/Helper Bypass Analysis

- **Guarded Directly Inside Service / Selector Layer (`PASS`):**
  - `apps/accounts/services.py`: `_enforce_active_authenticated_actor`, Founder mutual/self-protection, Admin escalation blocks, `CO_FOUNDER` rejection.
  - `apps/configuration/services.py`: `update_company_settings` (`enforce_permission(..., "settings.update")`).
  - `apps/dashboard/services.py`: `generate_report_pdf_document` (`enforce_permission(..., "finance.view")` on `FINANCIAL_SUMMARY` and `user`-aware `get_report_data`).
  - `apps/dashboard/selectors.py`: `has_finance_access(user)` fails closed (`user=None` -> `False`), gating `get_dashboard_data`, `get_boq_summary_report`, `get_client_portfolio_report`, `get_financial_summary_report`.
  - `apps/projects/services.py`: `soft_delete_project`, `restore_project`, all invoice/expense/payment CRUD & restore functions (`enforce_permission`), `update_query_status` (blocks `CLIENT`), `create_query`/`update_query`/`delete_query`/`create_query_comment`/`update_query_comment`/`delete_query_comment` (Client scoping & author ownership), and all **15** permanent-delete services.
  - `apps/projects/selectors.py`, `apps/designs/selectors.py`, `apps/documents/selectors.py`: `scope_queryset_for_user` + internal visibility filtering whenever `user` is supplied.
- **Unprotected Against Direct Python Callers (`Low-Medium` Defense-in-Depth Gaps):**
  - Non-finance mutation services in `boq/services.py`, `calendar/services.py`, `clients/services.py` (except `create_client_account` -> `create_user_account` and `permanent_delete_client`), `designs/services.py`, `documents/services.py`, `materials/services.py`, `quotations/services.py` (except `permanent_delete_quotation`), and non-finance/non-delete functions in `projects/services.py` (`create_project`, `update_project`, `update_project_progress`, tasks, site issues, daily logs) do not invoke `enforce_permission`.
  - Pure calculation/selector helpers `get_active_boq_value()`, `get_portfolio_revenue()` (`apps/dashboard/selectors.py:379, 420`), `get_business_alerts()` (`apps/dashboard/business_alerts.py:275`), `get_project_finance_summary()` (`apps/projects/finance_calculations.py:28`), `list_expenses()`, `get_active_expense()` (`apps/projects/selectors.py:117, 125`), and `list_*` selectors when called with `user=None` bypass user scoping.
  - `UserManager.create_user(role="co_founder")` (`apps/accounts/managers.py:64-81`) allows direct Python ORM creation of `co_founder` rows without raising validation error (though such users receive zero permissions).

---

## 12. Previous Report Claim Verification

| Report Checked | Status vs Current Source & Runtime | Discrepancies / Notes |
| :--- | :---: | :--- |
| **`AUTHORIZATION_REMEDIATION_TEST_VERIFICATION_REPORT.md`** *(Prompt Ref #1 — Dec 3, 2026; 1,027 tests)* | **Name / Baseline Nuance** | Exact filename does **not** exist in `Agara/docs/`; actual file is [AUTHORIZATION_REMEDIATION_TEST_REPORT.md](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/docs/AUTHORIZATION_REMEDIATION_TEST_REPORT.md) (`ARCHIFLOW-AUTH-REM-TEST-001`, Dec 3, 2026, `1,027 / 1,027` across `33` modules). Historically superseded by `1,039` (`TARGETED_REMEDIATION_TEST_REPORT`) and current verified **`1,053`** (`37` modules). |
| [AUTHORIZATION_FINAL_FINANCE_HARDENING_REPORT.md](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/docs/AUTHORIZATION_FINAL_FINANCE_HARDENING_REPORT.md) *(Dec 4)* | **`PASS` (with Cross-Module Scope Gap)** | Confirmed `has_finance_access(None) == False` (`dashboard/selectors.py:99-111`), role/malformed-restriction denials, and `dashboard.test_finance_authorization_hardening` (3 tests). Uncovered cross-module risk: saved `DocumentType.REPORT` PDFs remain readable via `/api/documents/` without `finance.view`. |
| [AUTHORIZATION_CORE_PERMISSION_CONSISTENCY_REPORT.md](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/docs/AUTHORIZATION_CORE_PERMISSION_CONSISTENCY_REPORT.md) *(Dec 4)* | **`PASS`** | Confirmed `CO_FOUNDER` removed from all `apps/core/permissions.py` generic helpers/classes and malformed `restrictions` fail closed; `core.test_permission_consistency` (6 tests) passes. |
| [AUTHORIZATION_ACCOUNTS_FINAL_READ_ONLY_AUDIT.md](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/docs/AUTHORIZATION_ACCOUNTS_FINAL_READ_ONLY_AUDIT.md) *(Dec 4)* | **Superseded (`Accurate Pre-Fix Diagnosis`)** | Its flagged `accounts` `CO_FOUNDER` parity gaps were accurately identified and subsequently remediated. |
| [AUTHORIZATION_ACCOUNTS_REMEDIATION_REPORT.md](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/docs/AUTHORIZATION_ACCOUNTS_REMEDIATION_REPORT.md) *(Dec 4; 1,053 tests)* | **`PASS` (Verified `1,053` Count)** | Confirmed `CO_FOUNDER` parity removed across `accounts/permissions.py`, `selectors.py`, and `services.py`, and independently confirmed **`1,053 / 1,053`** full-suite pass in `task-37273`. Minor leftover: unused `ROLE_FLAGS[UserRole.CO_FOUNDER]` (`services.py:65`). |
| Earlier P0/P1 & Targeted Reports (`CORRECTION_AUDIT`, `PHASE_1`, `PHASE_2`, `POST_REMEDIATION_VERIFICATION_AUDIT`, `TARGETED_REMEDIATION`, `UPDATED_IMPLEMENTATION_REPORT`) | **`PARTIAL` (Superseded / Overstated Claims)** | Premature `PASS` claims in `PHASE_1`/`PHASE_2` and stale `has_finance_access(None)==True` note in `TARGETED_REMEDIATION` were resolved in later Dec 3–4 patches. However, `UPDATED_IMPLEMENTATION_REPORT`'s claim *"Zero authorization bypasses remain"* is contradicted by the `?deleted=true` bypass, `/api/documents/` `REPORT` leak, and unauthenticated `/api/schema/`/`/api/docs/`. |

---

## 13. Current Test and System-Check Results

All commands executed read-only against the current unmodified backend repository during **this audit session**:

- **`manage.py check`** (`task-37274`): `System check identified no issues (0 silenced).` (**`PASS`**)
- **`manage.py makemigrations --check --dry-run`** (`task-37274`): `No changes detected` (**`PASS`**)
- **`manage.py showmigrations --list`** (`task-37213`): All migrations across all apps `[X]` (`0` pending) (**`PASS`**)
- **Live `db.sqlite3` & Settings Inspection:** `DEBUG: True`, `DEV_AUTH_BYPASS: False`, `CANONICAL_LEN: 56` (`15` modules), `USERS_COUNT: 9` (`ID 4` Slot 1, `ID 34` Slot 2, `4` inactive `admin`, `3` active `client`, `0` `co_founder`), `AUDIT_COUNT: 1358`, `CLIENT_ACTIVE: 4`, `CLIENT_ALL: 4`, `TRIGGERS: []`, `AuditLogManager` / `AuditLogQuerySet` active.
- **Anonymous Endpoint Probe (`APIClient`):** `/api/` `200`, `/api/schema/` `200`, `/api/docs/` `200`, `/api/redoc/` `200`.
- **Full Backend Test Suite (`.\venv\Scripts\python.exe manage.py test apps --verbosity=2`, `task-37273`):**
  - **`Found 1053 test(s).` -> `Ran 1053 tests in 4096.827s — OK`** (`1,053` passed, `0` failed, `0` errors, `0` skipped across **37** modules):
    - `apps.accounts`: `test_accounts_authorization_remediation` (5), `test_cofounder_restrictions` (59), `test_phase1_p0_remediation` (12), `test_phase2_p1_hardening` (9), `test_phase_b1` (15), `test_targeted_remediation` (11), `test_two_founder_admin_permissions` (46), `test_user_management` (50), `tests` (54) -> `261`
    - `apps.boq.tests` (42), `apps.calendar.tests` (22), `apps.configuration.tests` (16), `apps.materials.tests` (25), `apps.quotations.tests` (59) -> `164`
    - `apps.clients`: `test_client_accounts` (17), `test_communications` (20), `tests` (28) -> `65`
    - `apps.core`: `test_permission_consistency` (6), `tests` (5) -> `11`
    - `apps.dashboard`: `test_business_alerts` (45), `test_dashboard` (20), `test_finance_authorization_hardening` (3), `test_reports` (19) -> `87`
    - `apps.designs.tests` (45), `apps.documents`: `test_cloudinary_delivery_security` (11), `tests` (66) -> `122`
    - `apps.projects`: `test_client_isolation` (28), `test_client_portal_integration` (21), `test_daily_logs` (37), `test_finance` (42), `test_project_create_client_account` (11), `test_project_improvements` (9), `test_queries` (35), `test_site_issues` (32), `test_site_progress` (21), `test_tasks` (33), `tests` (74) -> `343`

---

## 14. Exact Outstanding Risks with File Paths and Line Numbers *(Baseline Snapshot — 05 December 2026)*

> **Post-Remediation Status (2026-12-08):** `RISK-01`–`RISK-06` below have since been remediated and verified (`RISK-06 – COMPLETE / CLOSED`; see [Section 16](#16-risk-06-final-closure--sign-off-2026-12-08)). **`RISK-07` remains Pending** separate audit and approval.

| ID | Severity | File Path & Line Numbers | Exact Outstanding Risk *(05 Dec 2026 Baseline -> Current 2026-12-08 Status)* |
| :-: | :-: | :--- | :--- |
| **RISK-01** | **High** | [apps/clients/views.py:67-80](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/views.py#L67-L80), [apps/projects/views.py:66-87](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/views.py#L66-L87), [apps/documents/views.py:64-99](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/views.py#L64-L99) | **Soft-Deleted List Bypass via `?deleted=true` / `?is_deleted=true`:** `.view`-only Admins can list soft-deleted Clients, Projects, and Documents without holding `*.restore` or `*.delete`. *(Remediated — see [AUTHORIZATION_RISK_01_02_REMEDIATION_REPORT.md](./AUTHORIZATION_RISK_01_02_REMEDIATION_REPORT.md))* |
| **RISK-02** | **Medium** | [apps/dashboard/services.py:121-131](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/services.py#L121-L131), [apps/documents/selectors.py:4-58](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/selectors.py#L4-L58), [apps/documents/views.py:64-180](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/views.py#L64-L180) | **Saved Financial Report PDFs Exposed via `/api/documents/`:** Exported `FINANCIAL_SUMMARY` (and finance-bearing `REPORT`) PDFs are stored as `Document(document_type="report", is_internal=True)`, allowing Admins with `documents.view=True` and `finance.view=False` to list and access their `fileUrl` / Cloudinary URL. *(Remediated — see [AUTHORIZATION_RISK_01_02_REMEDIATION_REPORT.md](./AUTHORIZATION_RISK_01_02_REMEDIATION_REPORT.md))* |
| **RISK-03** | **Medium** | [apps/audit/models.py:34-77](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/audit/models.py#L34-L77), `db.sqlite3` (`audit_auditlog`) | **Absent Database-Level `AuditLog` Triggers:** `sqlite_master` has `TRIGGERS: []`; ORM/Admin immutability can be bypassed via raw SQL (`cursor.execute`) or direct SQLite access. *(Remediated Option A — see [AUTHORIZATION_RISK_03_REMEDIATION_REPORT.md](./AUTHORIZATION_RISK_03_REMEDIATION_REPORT.md) & Section 16)* |
| **RISK-04** | **Medium** | [apps/accounts/managers.py:18-63](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/managers.py#L18-L63), [config/settings.py:80-86](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/config/settings.py#L80-L86) | **SQLite Multi-Process Founder Concurrency Limitations:** `_FOUNDER_SLOT_LOCK` is process-local and `select_for_update()` is skipped on SQLite without `IMMEDIATE` transactions, leaving multi-process contention dependent on DB uniqueness + 5-attempt `OperationalError` retry and raw `IntegrityError` propagation on slot exhaustion. *(Remediated — see [AUTHORIZATION_RISK_04_REMEDIATION_REPORT.md](./AUTHORIZATION_RISK_04_REMEDIATION_REPORT.md))* |
| **RISK-05** | **Medium** | [config/settings.py:121-123, 152-164](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/config/settings.py#L121-L123), [config/api_urls.py:52-63](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/config/api_urls.py#L52-L63) | **Unauthenticated Schema & Docs Disclosure:** `/api/`, `/api/schema/`, `/api/docs/`, and `/api/redoc/` inherit `AllowAny` (`200 OK` anonymously), exposing full API endpoints and schemas. *(Remediated & verified via `apps/core/test_risk_05_remediation.py`)* |
| **RISK-06** | **Low-Medium** | [apps/dashboard/selectors.py:379, 420](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/selectors.py#L379), [apps/dashboard/business_alerts.py:275](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/business_alerts.py#L275), [apps/projects/finance_calculations.py:28](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/finance_calculations.py#L28), [apps/projects/selectors.py:117, 125](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/selectors.py#L117), non-finance `*services.py`, [apps/accounts/managers.py:64-81](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/managers.py#L64-L81) | **Direct Python Helper / Service Callers:** Non-finance mutation services, low-level finance helpers, and `UserManager.create_user(role="co_founder")` omit internal permission/role checks if invoked directly outside DRF views/account services. *(**`RISK-06 – COMPLETE / CLOSED` (`M1–M5: Accepted`, 2026-12-08)** — see Section 16 & [docs/RISK_06_M5_FINAL_VERIFICATION_REPORT.md](./RISK_06_M5_FINAL_VERIFICATION_REPORT.md))* |
| **RISK-07** | **Low** | [config/settings.py:23](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/config/settings.py#L23), [apps/accounts/services.py:65](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/services.py#L65), [apps/projects/services.py:349-645, 1719-2125, 2732-3190](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/services.py#L349-L360) | **Config & Code Hygiene:** Hardcoded `DEBUG = True` (`DEV_AUTH_BYPASS` defaults `False`), unreachable `ROLE_FLAGS[UserRole.CO_FOUNDER]`, shadowed duplicate functions in `apps/projects/services.py`, and unused `IsAdminUser`/`IsStudioStaff`/`IsAdminOrClientReadOnly` view imports. *(**Pending separate audit and approval — NOT started**)* |

---

## 15. Baseline Audit Verdict (05 December 2026) — `PARTIAL` *(Superseded by Section 16 Closure)*

At the time of the 05 December 2026 Rev 2.0 baseline audit, all **1,053** existing automated tests passed (`manage.py check` and `makemigrations --check --dry-run` clean), and baseline Two-Founder, 56-key Admin default-deny, Client isolation, `CO_FOUNDER` blocking, and Permanent-Delete protections held firmly. That baseline verdict was `PARTIAL` due to `RISK-01` through `RISK-05` (and defense-in-depth `RISK-06`), all of which have since been remediated and verified — see **Section 16** below.

---

## NEXT REQUIRED ACTIONS *(Historical 05 December 2026 Remediation Plan)*

1. **`[High]` Gate `?deleted=true` / `?is_deleted=true` (`RISK-01`):** *Completed — [AUTHORIZATION_RISK_01_02_REMEDIATION_REPORT.md](./AUTHORIZATION_RISK_01_02_REMEDIATION_REPORT.md).*
2. **`[Medium]` Require `finance.view` Before Exposing Saved Report Documents (`RISK-02`):** *Completed — [AUTHORIZATION_RISK_01_02_REMEDIATION_REPORT.md](./AUTHORIZATION_RISK_01_02_REMEDIATION_REPORT.md).*
3. **`[Medium]` Add Database-Level Append-Only Protection for `AuditLog` (`RISK-03`):** *Completed (Option A) — [AUTHORIZATION_RISK_03_REMEDIATION_REPORT.md](./AUTHORIZATION_RISK_03_REMEDIATION_REPORT.md).*
4. **`[Medium]` Harden Multi-Process Concurrency & Account Conflicts (`RISK-04`):** *Completed — [AUTHORIZATION_RISK_04_REMEDIATION_REPORT.md](./AUTHORIZATION_RISK_04_REMEDIATION_REPORT.md).*
5. **`[Medium]` Restrict OpenAPI Schema & Root Documentation Endpoints (`RISK-05`):** *Completed & verified (`apps/core/test_risk_05_remediation.py`).*
6. **`[Low-Medium]` Direct Python Helper / Service Defense-in-Depth (`RISK-06`):** *Completed (`M1–M5: Accepted`; **`RISK-06 – COMPLETE / CLOSED`** — see Section 16).*
7. **`[Low]` Config & Code Hygiene (`RISK-07`):** *Remaining — **Pending separate audit and approval (NOT started)**.*

---

## 16. RISK-06 Final Closure & Sign-Off (2026-12-08)

- **Overall RISK-06 Status:** **`RISK-06 – COMPLETE / CLOSED`**
- **Verification Date:** `2026-12-08`
- **Authoritative M5 Verification Report:** [`docs/RISK_06_M5_FINAL_VERIFICATION_REPORT.md`](./RISK_06_M5_FINAL_VERIFICATION_REPORT.md)
- **Basis of Acceptance:** Formally closed and accepted based on the completed RISK-06 milestone work and reports (`M1–M4`) together with the M5 final verification report ([`docs/RISK_06_M5_FINAL_VERIFICATION_REPORT.md`](./RISK_06_M5_FINAL_VERIFICATION_REPORT.md)).

### Milestone Sign-Off Table

| Milestone | Status |
|---|---|
| M1 – UserManager role restrictions | Accepted |
| M2 – View-level authorization | Accepted |
| M3 – Selector-level authorization | Accepted |
| M4 – Service-level authorization | Accepted |
| M5 – Final regression and verification | PASS / Accepted |

### M5 Verification Evidence Summary (Cross-Referenced from [`docs/RISK_06_M5_FINAL_VERIFICATION_REPORT.md`](./RISK_06_M5_FINAL_VERIFICATION_REPORT.md))

- **Full Backend Regression (`manage.py test apps --verbosity=2`):** `1,116/1,116` tests passed (`0` failed, `0` errors, `0` skipped).
- **Django System Check (`manage.py check`):** Clean (`System check identified no issues (0 silenced).`).
- **Migration Check (`manage.py makemigrations --check --dry-run`):** No migration changes detected (`No changes detected`).
- **Live SQLite Database (`db.sqlite3`) Integrity:**
  - SHA-256 hash unchanged pre- vs post-verification: `81de80b0beabb630c6afb7138671293933fe3ceac7677692ff44e78b6e80e6e4`
  - User count: `9`
  - Client count: `4`
  - AuditLog count: `1,375`
  - Two AuditLog append-only SQLite triggers intact (`audit_auditlog_prevent_delete`, `audit_auditlog_prevent_update`)
- **M5 Change Boundary:** No M5 source-code, test, migration, settings, live database, or frontend modifications were made.

### Outstanding Observations (Retained)

1. **A. OpenAPI Warnings (Documentation/Schema Quality Follow-Up):** M5 reported `444` `drf-spectacular` schema generation warnings (`369` unresolved `OptionalAdminAuthentication` authenticator warnings and `75` duplicate `operationId` collision warnings). Recorded as documentation/schema quality follow-up items, not test failures.
2. **B. HTTP Test Coverage Limitation:** Dedicated HTTP tests do not cover every individual partial-permission Admin permutation on every detail route. Some boundaries were verified through DRF view permission inspection, selector tests, service-level authorization tests, and caller pass-through tests.
3. **C. RISK-07 Pending:** Duplicate shadowed definitions in `apps/projects/services.py` (alongside other `RISK-07` code/config hygiene items) remain outside `RISK-06` scope and are deferred to **`RISK-07` (Pending separate audit and approval — NOT started)**.
4. **D. Git Limitation:** The workspace does not have a Git repository; M5 used filesystem inspection and timestamps instead of Git diff/history.
