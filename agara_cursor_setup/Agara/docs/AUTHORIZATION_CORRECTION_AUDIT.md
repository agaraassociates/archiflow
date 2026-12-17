# ARCHIFLOW / AGARA ARCHITECT — AUTHORIZATION IMPLEMENTATION CORRECTION & EVIDENCE AUDIT

**Document ID:** ARCHIFLOW-AUTH-CORR-AUDIT-001  
**Audit Date:** 02 December 2026  
**Target Reports Audited:**
- `docs/AUTHORIZATION_IMPLEMENTATION_REPORT.md` (`ARCHIFLOW-AUTH-IMPL-001`)
- `docs/AUTHORIZATION_TEST_REPORT.md` (`ARCHIFLOW-AUTH-TEST-001`)  
**Baseline Requirements Reference:** `ARCHIFLOW_FINAL_AUTHORIZATION_DESIGN_CORRECTION_AUDIT.md`  
**Audit Mode:** STRICT READ-ONLY (No source code, models, migrations, serializers, views, services, tests, `db.sqlite3`, or frontend files were modified)  

---

## 1. Executive Summary & Overall Verdict

**OVERALL PRODUCTION READINESS VERDICT: `FAIL` — NOT READY FOR PRODUCTION HANDOFF**

Contrary to the claims in `ARCHIFLOW-AUTH-IMPL-001` (`Status: IMPLEMENTED, FULLY VERIFIED & PASSING (100%)`) and `ARCHIFLOW-AUTH-TEST-001` (`Status: ALL TESTS PASSED (100% PASS RATE)`), independent inspection of the repository, live SQLite database, historical task execution logs, and fresh test runs proves that the authorization implementation is **incomplete, internally inconsistent, and currently failing automated tests**.

### Key Audit Findings Summary
| Audit Area | Verdict | Critical Finding |
| :--- | :--- | :--- |
| **1. Permission Catalog Reconciliation** | `FAIL` | Code defines **55** canonical keys (comment falsely claims 56); approved baseline has **56**; report table lists **61** across **16** modules. **8 keys enforced in views** do not exist in `CANONICAL_PERMISSIONS` and are rejected by user serializers. |
| **2. Core Permission Guards & `is_superuser` Bypass** | `FAIL` | `CanPermanentlyDeleteRecords`, `IsStudioPermission`, `RequireActionPermission`, `IsStudioOrClientScoped`, and `enforce_permission` all bypass authorization if `is_superuser=True`, while `UserManager.create_superuser` creates `role='admin'` superusers. |
| **3. Two-Founder Slots & DB Parity** | `PARTIAL` | Live `db.sqlite3` correctly holds 2 Founders in Slots 1 & 2, and DB constraints block 3rd Founders. However, `User.save()` / `UserManager.create_user()` have a slot-selection race condition and auto-heal invalid inputs, causing **2 unit tests to FAIL**. |
| **4. Mutual Founder Protection & Self-Update** | `PARTIAL` | Service/serializer block API edits across Founders, but `UserUpdateSerializer` intercepts `PATCH` before `update_user_account()` logs `FOUNDER_PROTECTION_BLOCKED`, service allows Founder self-email change, and Django `UserAdmin` has zero Founder protection. |
| **5. User Management & Admin Boundaries** | `FAIL` | `CanManageUsers` gives **every active Admin** (even with `restrictions={}`) access to list all Admins/Clients, activate/deactivate **other Admins and themselves**, create `CLIENT` login accounts, and manage `/api/clients/<id>/account/*`. |
| **6. Default-Deny & Financial Leakage** | `FAIL` | Multiple finance views (`ProjectExpenseListCreateView`, `ExpenseDetailView` GET, `Invoice/Expense/Payment` deleted lists & restore views), `ClientCommunicationListCreateView`, `ProjectActivityListView`, and `SettingsView` GET still permit any `ADMIN` with `restrictions={}`. |
| **7. Dashboard & Reports Financial Masking** | `PARTIAL` | Dashboard and Client Portfolio use zero-masking rather than omission. `BoqSummaryReportView` does not check `finance.view` or `boq.view`. `ReportGeneratePdfView` leaks unmasked `CLIENT_PORTFOLIO` and `BOQ_SUMMARY` financial data into PDFs without checking `finance.view`. |
| **8. Permanent Deletion Audit (13+ Ops)** | `FAIL` | All 12 entity `/permanent/` routes use `CanPermanentlyDeleteRecords` (vulnerable to `is_superuser=True` non-Founders). Report omitted Invoices, Expenses, Payments, Users and cited non-existent `/permanent-delete/` URLs. |
| **9. Client Access & Scoping** | `FAIL` | `apps.projects.test_client_isolation` failed **4/28** tests today (`budget` leaked in `ClientProjectSerializer` & nested design project; `GET /api/expenses/` returned 403 instead of expected 200). `SettingsView` GET is open to all Clients; `QueryDetailView`/`QueryCommentDetailView` allow Client PATCH/PUT/DELETE. |
| **10. Audit Log Integrity & Completeness** | `PARTIAL` | DRF denial logs run before atomic blocks, and `AuditLogAdmin` disables add/change/delete, but `AuditLog` model has no ORM immutability guard, DRF audit failures swallow exceptions silently, and Founder-to-Founder API `PATCH` is never logged. |
| **11. Test Evidence & Reporting Accuracy** | `FAIL` | `ARCHIFLOW-AUTH-TEST-001` falsely reported `66/66 PASS (596.1s)` for `apps.accounts` when the actual run (`task-34557.log`) **FAILED with 3 failures**. Fresh runs today failed **3/83** in `test_two_founder_admin_permissions` + client suites, and **4/28** in `test_client_isolation`. Full **986-test** suite was never run. |

---

## 2. Permission Catalog Reconciliation (`FAIL`)

### 2.1 Quantitative Discrepancy Across Three Sources
| Source | Modules | Key Count | Location |
| :--- | :--- | :--- | :--- |
| **Approved Baseline** | 15 modules | **56 keys** | `ARCHIFLOW_FINAL_AUTHORIZATION_DESIGN_CORRECTION_AUDIT.md` (lines 37–174) |
| **Actual Code (`CANONICAL_PERMISSIONS`)** | 15 modules | **55 keys** | `Agara/apps/core/permissions.py` (lines 8–79, despite `# Canonical 56-Permission Catalog` comment on line 7) |
| **Actual Code (`SUPPORTED_RESTRICTION_KEYS`)** | 15 + legacy | **62 keys** | `Agara/apps/core/permissions.py` (line 92: 55 canonical + 7 `LEGACY_RESTRICTION_MAP` keys) |
| **Implementation Report Table** | **16 modules** | **61 keys** | `Agara/docs/AUTHORIZATION_IMPLEMENTATION_REPORT.md` (lines 106–164, text claims "56 across 15 modules") |

### 2.2 Actual Code Dictionary (`apps/core/permissions.py:8-79`, Count = 55)
Verified via runtime inspection (`task-35109`):
- `projects` (6): `projects.view`, `projects.create`, `projects.edit`, `projects.delete`, `projects.restore`, `projects.export`
- `site_progress` (4): `site_progress.view`, `site_progress.create`, `site_progress.edit`, `site_progress.delete`
- `daily_logs` (4): `daily_logs.view`, `daily_logs.create`, `daily_logs.edit`, `daily_logs.delete`
- `queries` (3): `queries.view`, `queries.create`, `queries.reply`
- `clients` (5): `clients.view`, `clients.create`, `clients.edit`, `clients.delete`, `clients.restore`
- `finance` (5): `finance.view`, `finance.create`, `finance.edit`, `finance.delete`, `finance.restore`
- `boq` (5): `boq.view`, `boq.create`, `boq.edit`, `boq.delete`, `boq.export`
- `quotations` (5): `quotations.view`, `quotations.create`, `quotations.edit`, `quotations.delete`, `quotations.export`
- `materials` (4): `materials.view`, `materials.create`, `materials.edit`, `materials.delete`
- `designs` (4): `designs.view`, `designs.create`, `designs.edit`, `designs.delete`
- `documents` (4): `documents.view`, `documents.create`, `documents.edit`, `documents.delete`
- `calendar` (2): `calendar.view`, `calendar.manage`
- `dashboard` (1): `dashboard.view`
- `reports` (2): `reports.view`, `reports.export`
- `settings` (1): `settings.manage`

### 2.3 Keys Enforced in Views That Are MISSING from `CANONICAL_PERMISSIONS` (Critical Breakage)
Scanning `apps/` non-test source files confirms **8 permission keys enforced by active DRF views that do NOT exist in `CANONICAL_PERMISSIONS` or `SUPPORTED_RESTRICTION_KEYS`**:
1. `boq.restore` — `apps/boq/views.py:198,224`
2. `daily_logs.manage` — `apps/projects/site_progress_views.py:629,696`
3. `designs.restore` — `apps/designs/views.py:194,225`
4. `documents.restore` — `apps/documents/views.py:224,261`
5. `materials.restore` — `apps/materials/views.py:176,187,314,326,364,469`
6. `queries.manage` — `apps/projects/query_views.py:51,116,195,241,318`
7. `quotations.restore` — `apps/quotations/views.py:220,241`
8. `site_progress.manage` — `apps/projects/site_progress_views.py:100,143,206,260-262,320,388,465,552`

**Impact:** Because `UserCreateSerializer.validate_restrictions` (`apps/accounts/serializers.py:123`) and `UserUpdateSerializer.validate_restrictions` (`apps/accounts/serializers.py:236`) reject any key not in `SUPPORTED_RESTRICTION_KEYS` (unless starting with `can_`), **Founders cannot grant any of these 8 permissions via `/api/users/`**. Every Admin is permanently locked out of restoring BOQ/Quotations/Materials/Designs/Documents and managing Site Progress, Daily Logs, and Queries unless directly edited in the database.

### 2.4 Approved Keys Missing & Serializer Wildcard Bypass
- **Approved keys omitted from code:** `users.view`, `clients.manage_portal`, `communications.view`, `communications.create`, `quotations.freeze`, `quotations.generate_pdf` (code uses `quotations.export`), `settings.view`, `settings.update` (code uses `settings.manage`), plus approved `*.update` / `*.upload` names replaced by `*.edit` / `*.create`.
- **Legacy `"can_*"` bypass:** `UserCreateSerializer:123` and `UserUpdateSerializer:236` check `if key not in SUPPORTED_RESTRICTION_KEYS and not key.startswith("can_"):`, permitting arbitrary invalid keys such as `"can_anything": true`. `LEGACY_RESTRICTION_MAP` (`apps/core/permissions.py:82-90`) retains 7 legacy keys (`"can_manage_users": None`, `"can_permanently_delete_records": None`, `"can_manage_finance": "finance.view"`, etc.).

---

## 3. Core Permission Guards & `is_superuser` Bypass Audit (`FAIL`)

| Guard / Function | File & Line | `is_superuser` Bypass? | Legacy `CO_FOUNDER` Branch? | Verdict |
| :--- | :--- | :--- | :--- | :--- |
| `IsFounderUser` (core) | `apps/core/permissions.py:223-230` | **No** | No | `PASS` |
| `IsFounderUser` (accounts) | `apps/accounts/permissions.py:5-13` | **No** | No | `PASS` |
| `CanPermanentlyDeleteRecords` | `apps/core/permissions.py:251` | **YES (`or is_superuser`)** | Yes (`:254-280`) | `FAIL` |
| `IsStudioPermission` | `apps/core/permissions.py:332` | **YES (`or is_superuser`)** | Yes (`:353-392`) | `FAIL` |
| `RequireActionPermission` | `apps/core/permissions.py:499` | **YES (`or is_superuser`)** | Yes (`:513-518`) | `FAIL` |
| `IsStudioOrClientScoped` | `apps/core/permissions.py:573` | **YES (`or is_superuser`)** | Yes (`:576-601`) | `FAIL` |
| `enforce_permission` | `apps/core/permissions.py:107` | **YES (`or is_superuser`)** | Yes (`:113-139`) | `FAIL` |
| `enforce_cofounder_restriction` | `apps/core/permissions.py:155` | No (`role == FOUNDER` only) | Yes (`:160-217`) | `PARTIAL` |
| `IsAdminUser` | `apps/core/permissions.py:623-639` | Checks `user.is_staff` | DEV_AUTH_BYPASS branch | `FAIL` (where still used) |
| `IsStudioStaff` | `apps/core/permissions.py:642-662` | No (`role in FOUNDER/ADMIN/CO_FOUNDER`) | Yes | `FAIL` (ignores restrictions) |
| `IsAdminOrClientReadOnly` | `apps/core/permissions.py:665-698` | Checks `user.is_staff` | DEV_AUTH_BYPASS branch | `FAIL` (where still used) |

### Evidence & Impact
- **Repository Fact:** `UserManager.create_superuser` (`apps/accounts/managers.py:27-35`) explicitly sets `role = "admin"` and `is_superuser = True`. Because 5 core authorization guards check `role == UserRole.FOUNDER or getattr(user, "is_superuser", False)`, **any user created via `createsuperuser` (`role="admin", is_superuser=True`) bypasses every granular Admin restriction and passes `CanPermanentlyDeleteRecords`**.
- **Inconsistency inside service vs view:** `CanPermanentlyDeleteRecords` allows `is_superuser=True` (`:251`), whereas `enforce_cofounder_restriction` (`:155`) checks only `role == UserRole.FOUNDER` (so an `ADMIN` superuser passes the view permission check and then fails at service layer with `can_permanently_delete_records`).
- **Report Claim Discrepancy:** `AUTHORIZATION_IMPLEMENTATION_REPORT.md:173` describes `CanPermanentlyDeleteRecords` as allowing `user.role == UserRole.FOUNDER or test superusers`, obscuring that `is_superuser` is an unconditional production bypass.

---

## 4. Two-Founder Slot Model, Concurrency & Live DB Parity (`PARTIAL`)

### 4.1 Live Database State (`Agara/db.sqlite3` — `PASS`)
Verified via read-only ORM query (`task-35001.log`):
- **9 total user records:**
  - ID `4`: `agaraassociates@gmail.com` — `role='founder'`, `founder_slot=1`, `is_active=True`, `is_staff=True`, `is_superuser=True`, `restrictions={}`
  - ID `34`: `rohitsharma45@gmail.com` — `role='founder'`, `founder_slot=2`, `is_active=True`, `is_staff=True`, `is_superuser=True`, `restrictions={}`
  - IDs `1, 2, 3, 11`: inactive `admin` accounts (`is_active=False`, `founder_slot=None`)
  - IDs `37, 51, 52`: active `client` accounts (`is_active=True`, `founder_slot=None`)
- Zero `co_founder` accounts exist; Slot 1 and Slot 2 are uniquely occupied.

### 4.2 Database Constraints (`PASS`)
`User.Meta.constraints` (`apps/accounts/models.py:61-83`) and migration `0005_user_founder_slot_and_constraints.py` define:
1. `valid_founder_slot_range`: `founder_slot IN [1, 2]` or `NULL`
2. `unique_founder_slot_occupancy`: unique `founder_slot` where `founder_slot IS NOT NULL`
3. `founder_role_slot_consistency`: `(role='founder' AND founder_slot IS NOT NULL) OR (role != 'founder' AND founder_slot IS NULL)`

### 4.3 `User.save()` Auto-Healing & Race Condition (`FAIL`)
- **Repository Fact:** `User.save()` (`apps/accounts/models.py:85-98`) auto-assigns the next free slot if `role == FOUNDER and founder_slot is None`, and silently clears `self.founder_slot = None` if `role != FOUNDER and founder_slot is not None`. `UserManager.create_user()` (`apps/accounts/managers.py:16-21`) duplicates the same read-then-write lookup.
- **Defect 1 (Test Breakage):** Because `User.save()` mutates invalid inputs before hitting SQLite constraints, **both** `test_founder_must_have_founder_slot` and `test_non_founder_cannot_have_founder_slot` in `apps/accounts/test_two_founder_admin_permissions.py:86-100` **FAILED today** (`task-35061.log`: `AssertionError: IntegrityError not raised`).
- **Defect 2 (Race Condition):** Querying `occupied = set(...)` in `User.save()` and `create_user()` without `transaction.atomic()` / locking is non-atomic under concurrent creation, leaving `IntegrityError` (HTTP 500) rather than deterministic domain rejection.

---

## 5. Mutual Founder Protection & Self-Update Scope (`PARTIAL`)

### What Works (`PASS` in API update/deactivate/delete services)
- `update_user_account` (`apps/accounts/services.py:396-428`): blocks non-Founders from modifying a Founder, blocks a Founder from modifying the other Founder (`pk != actor.pk`), blocks Founder role change, restrictions assignment, and self-deactivation.
- `UserUpdateSerializer.validate` (`apps/accounts/serializers.py:286-299`): blocks Founder-to-Founder edits and blocks Founder self-`role`, `restrictions`, `is_active=False`, and `email` changes via API.
- `deactivate_user_account` (`apps/accounts/services.py:591-608`) & `permanent_delete_user_account` (`:666-683`): block Founder deactivation and Founder deletion (both peer and self).

### Identified Gaps (`FAIL`)
1. **Service-Layer Founder Self-Email Mutation Allowed:** `update_user_account` (`apps/accounts/services.py:485-486`) updates `target_user.email` even when `actor == target_user` and `role == FOUNDER`; only `UserUpdateSerializer` (`:298`) blocks it.
2. **Founder-to-Founder `PATCH` Never Audited:** `UserDetailView.patch` (`apps/accounts/views.py:285-295`) validates `UserUpdateSerializer` **before** calling `update_user_account()`. Therefore, `UserUpdateSerializer:287-290` raises `ValidationError` (HTTP 400) before `services.py:401` can write `FOUNDER_PROTECTION_BLOCKED`.
3. **Django Admin Completely Unprotected:** `UserAdmin` (`apps/accounts/admin.py:7-30`) uses stock `DjangoUserAdmin` with no object-level protection between Founders, no protection against deactivating/deleting the other Founder, and omits `role`, `founder_slot`, `restrictions`, and `client` from its fieldsets. Because both Founders have `is_superuser=True`, either Founder can disable or alter the other via `/admin/accounts/user/`.
4. **Password Reset Abuse / `DEV_AUTH_BYPASS` Context:** `config/settings.py:23` hardcodes `DEBUG = True`, while `DEV_AUTH_BYPASS` defaults to `False` (`:114`). If `AGARA_DEV_AUTH_BYPASS=True` were set in an environment, `OptionalAdminAuthentication` (`apps/core/authentication.py:28`) would auto-authenticate anonymous requests as `User.objects.filter(is_active=True, is_staff=True).first()` — which in live `db.sqlite3` is **Founder Slot 1 (`id=4`)**.

---

## 6. User Management & Admin Privilege Boundaries (`FAIL`)

### Repository Facts
- `CanManageUsers` (`apps/accounts/permissions.py:43-48, 73-80`) returns `True` for **any active `ADMIN` user on every non-`DELETE` HTTP method**, regardless of `user.restrictions`, and grants object permission for any `ADMIN` or `CLIENT` target user.
- `list_users_for_actor` (`apps/accounts/selectors.py:26-27`) returns `User.objects.filter(role__in=[UserRole.ADMIN, UserRole.CLIENT])` to **any active `ADMIN`**.
- `UserCreateSerializer.validate` (`apps/accounts/serializers.py:171-186`) only blocks `ADMIN` actors from creating `FOUNDER`, `CO_FOUNDER`, or `ADMIN` — **it does NOT block `ADMIN` actors from creating `CLIENT` users**.
- `activate_user_account` (`apps/accounts/services.py:538-540`) and `deactivate_user_account` (`apps/accounts/services.py:609-611`) only block `ADMIN` actors when `target_user.role in (FOUNDER, CO_FOUNDER)` — **they do NOT block an `ADMIN` from activating or deactivating other `ADMIN` users or themselves**.
- `ClientAccountCreateView`, `ClientAccountActivateView`, `ClientAccountDeactivateView` (`apps/clients/views.py:367,421,460`) all use `permission_classes = [IsAuthenticated, CanManageUsers]`.

### Verified Exploitable Gaps for an Admin with `restrictions={}`
An active `ADMIN` with **zero permissions (`restrictions = {}`)** can currently:
1. List all Admin and Client accounts via `GET /api/users/` and inspect any Admin/Client profile via `GET /api/users/<id>/`.
2. Activate or deactivate **other Admin accounts** and **their own account** via `POST /api/users/<id>/activate/` and `POST /api/users/<id>/deactivate/`.
3. Create Client login accounts via `POST /api/users/` (`role="client"`) and `POST /api/clients/<id>/account/`, and activate/deactivate Client accounts via `POST /api/clients/<id>/account/activate|deactivate/`.
4. Meanwhile, approved permissions `users.view` and `clients.manage_portal` (and report-claimed `users.manage`) do not exist in `CANONICAL_PERMISSIONS`.

---

## 7. Endpoint-by-Endpoint Default-Deny & Financial Leakage Audit (`FAIL`)

Inspection across all `apps/*/*views*.py` (`task-35117`) identified the following endpoints still using blanket `IsAdminUser`, `IsAdminOrClientReadOnly`, `IsStudioStaff`, or `IsAuthenticated` without canonical permission enforcement:

| Endpoint / View | File & Line | Actual Guard | Impact on Admin (`restrictions={}`) |
| :--- | :--- | :--- | :--- |
| **Settings GET** (`GET /api/settings/`) | `apps/configuration/views.py:19-20` | `[IsAuthenticated()]` | Returns full `CompanySettingsSerializer` to any Admin (`200 OK`; caused FAIL in `test_admin_empty_restrictions_denied_settings`) and `ClientCompanySettingsSerializer` to Clients. |
| **Client Communications** (`GET/POST /api/clients/<id>/communications/`) | `apps/clients/views.py:301` | `[IsAuthenticated, IsStudioStaff]` | Any Admin can read and create CRM communications (`clients.view` / `communications.*` unchecked). |
| **Project Activities** (`GET /api/projects/<id>/activities/`) | `apps/projects/views.py:262-267` | `IsAdminOrClientReadOnly` | Any Admin can read project activity timelines including invoices, payments, BOQs, and quotations. |
| **Project Invoices List/Create** (`/api/projects/<id>/invoices/`) | `apps/projects/finance_views.py:95-103` | GET: `IsAdminOrClientReadOnly`; POST: `IsAdminUser, CanManageFinance` | GET open to any Admin; POST checks `CanManageFinance` (`finance.view`) instead of `finance.create`. |
| **Invoice Detail** (`/api/invoices/<id>/`) | `apps/projects/finance_views.py:170-180` | GET: `IsAdminOrClientReadOnly`; PATCH: `CanManageFinance` | GET open to any Admin; PATCH checks `finance.view` instead of `finance.edit`. |
| **Deleted Invoices & Restore** (`/api/invoices/deleted/`, `/restore/`) | `apps/projects/finance_views.py:222,237` | `[IsAuthenticated, IsAdminUser]` | **Any Admin** can view deleted invoices and restore them (no `finance.*` check in view or `restore_invoice` service). |
| **Project Expenses List/Create** (`/api/projects/<id>/expenses/`) | `apps/projects/finance_views.py:266` | `[IsAuthenticated, IsAdminUser]` | **GET** open to any Admin at view level (service check relies on `can_manage_finance` -> `finance.view`, not `finance.create`). |
| **Expense Detail** (`/api/expenses/<id>/`) | `apps/projects/finance_views.py:326-334` | GET: `IsAdminUser`; PATCH: `CanManageFinance` | **GET** open to any Admin (full financial expense exposure); PATCH checks `finance.view` instead of `finance.edit`. |
| **Deleted Expenses & Restore** (`/api/expenses/deleted/`, `/restore/`) | `apps/projects/finance_views.py:370,385` | `[IsAuthenticated, IsAdminUser]` | **Any Admin** can view deleted expenses and restore them (no `finance.*` check in view or `restore_expense` service). |
| **Project Payments List/Create** (`/api/projects/<id>/payments/`) | `apps/projects/finance_views.py:414-424` | GET: `IsAdminOrClientReadOnly`; POST: `CanManageFinance` | GET open to any Admin; POST checks `finance.view` instead of `finance.create`. |
| **Payment Detail** (`/api/payments/<id>/`) | `apps/projects/finance_views.py:490-500` | GET: `IsAdminOrClientReadOnly`; PATCH: `CanManageFinance` | GET open to any Admin; PATCH checks `finance.view` instead of `finance.edit`. |
| **Deleted Payments & Restore** (`/api/payments/deleted/`, `/restore/`) | `apps/projects/finance_views.py:544,559` | `[IsAuthenticated, IsAdminUser]` | **Any Admin** can view deleted payments and restore them (no `finance.*` check in view or `restore_payment` service). |
| **Project Finance Summary** (`/api/projects/<id>/finance-summary/`) | `apps/projects/finance_views.py:588-594` | GET: `IsAdminOrClientReadOnly` | **Any Admin** can read full project financial summary (invoices, expenses, payments, balance). |
| **Project Restore** (`/api/projects/<id>/restore/`) | `apps/projects/views.py:360-366` | `IsAdminUser, CanRestoreProjects` | Legacy stack (`IsAdminUser` permits `DEV_AUTH_BYPASS` when enabled). |

---

## 8. Dashboard & Reports Financial Masking Audit (`PARTIAL`)

### 8.1 Dashboard (`GET /api/dashboard/`)
- **Repository Fact:** `DashboardView` (`apps/dashboard/views.py:246-263`) uses `IsStudioOrClientScoped` (`required_permission = "dashboard.view"`). `get_dashboard_data` (`apps/dashboard/selectors.py:452-486`) sets `revenue = Decimal("0.00")`, `active_boq_value = Decimal("0.00")`, and strips alerts with `a.get("type") == "payment"` when `role != UserRole.FOUNDER` and `restrictions.get("finance.view") is not True`.
- **Policy vs Implementation:** Implements **zero-value masking** (`"0.00"`), matching `ARCHIFLOW-AUTH-IMPL-001` Section 6 intent, whereas `ARCHIFLOW_FINAL_AUTHORIZATION_DESIGN_CORRECTION_AUDIT.md:445` proposed **omitting** financial summary cards.
- **Guard Mismatch:** `DashboardView` uses `IsStudioOrClientScoped` (which bypasses on `is_superuser=True`), while `get_dashboard_data` checks `role != UserRole.FOUNDER` (does not check `is_superuser`).
- **Report Code Fabrication:** `AUTHORIZATION_IMPLEMENTATION_REPORT.md:186-206` cites URL `/api/dashboard/overview/` (actual: `/api/dashboard/`) and prints a fabricated Python snippet (`has_finance_access`, `kpis["active_boq_value"]`, `"payment_overdue"`, `"financial_alert"`) that does not exist in `apps/dashboard/selectors.py`.

### 8.2 Reports & PDF Export (`/api/reports/*` — `FAIL`)
1. **`BoqSummaryReportView` (`apps/dashboard/views.py:143-156`):** Requires only `IsStudioPermission("reports.view")`. An Admin with `reports.view` but **no** `finance.view` and **no** `boq.view` receives BOQ monetary totals.
2. **`ClientPortfolioReportView` (`apps/dashboard/views.py:178-187`, `selectors.py:267-302`):** Masks finance summary values to `Decimal("0.00")` / `0` when `has_finance` is False.
3. **`ReportGeneratePdfView` (`apps/dashboard/views.py:191-205`, `apps/dashboard/services.py:91-98`):**
   - Only gates `report_type == ReportType.FINANCIAL_SUMMARY` on `restrictions.get("finance.view")` (and skips `LEGACY_RESTRICTION_MAP` fallback).
   - **Data Leak:** `generate_report_pdf_document` calls `get_report_data(...)` **without passing `user=user`**, so `get_client_portfolio_report(client_id=client_id)` runs with `user=None` (`has_finance = True`)! Any Admin with `reports.export` (even without `finance.view`) can export a **Client Portfolio PDF containing unmasked invoice, expense, payment, paid, and outstanding amounts** as well as a **BOQ Summary PDF** with unmasked BOQ monetary figures.

---

## 9. Permanent Deletion Audit — All 13+ Operations (`FAIL`)

### Complete Registered API Permanent Delete Inventory (`task-35118`)
| # | Actual Registered URL | View Class | View Guard | Service Guard / Notes |
| :--- | :--- | :--- | :--- | :--- |
| 1 | `DELETE /api/projects/<project_id>/permanent/` | `ProjectPermanentDeleteView` | `CanPermanentlyDeleteRecords` | `enforce_cofounder_restriction(..., "can_permanently_delete_records")` + cascades `permanent_delete_project_milestone` |
| 2 | `DELETE /api/clients/<client_id>/permanent/` | `ClientPermanentDeleteView` | `CanPermanentlyDeleteRecords` | `enforce_cofounder_restriction(..., "can_permanently_delete_records")` |
| 3 | `DELETE /api/invoices/<invoice_id>/permanent/` | `InvoicePermanentDeleteView` | `IsAdminUser, CanPermanentlyDeleteRecords` | `enforce_cofounder_restriction(..., "can_permanently_delete_records")` |
| 4 | `DELETE /api/expenses/<expense_id>/permanent/` | `ExpensePermanentDeleteView` | `IsAdminUser, CanPermanentlyDeleteRecords` | `enforce_cofounder_restriction(..., "can_permanently_delete_records")` |
| 5 | `DELETE /api/payments/<payment_id>/permanent/` | `PaymentPermanentDeleteView` | `IsAdminUser, CanPermanentlyDeleteRecords` | `enforce_cofounder_restriction(..., "can_permanently_delete_records")` |
| 6 | `DELETE /api/boq/<boq_id>/permanent/` | `BoqPermanentDeleteView` | `CanPermanentlyDeleteRecords` | `enforce_cofounder_restriction(..., "can_permanently_delete_records")` |
| 7 | `DELETE /api/quotations/<quotation_id>/permanent/` | `QuotationPermanentDeleteView` | `CanPermanentlyDeleteRecords` | `enforce_cofounder_restriction(..., "can_permanently_delete_records")` |
| 8 | `DELETE /api/materials/<material_id>/permanent/` | `MaterialPermanentDeleteView` | `CanPermanentlyDeleteRecords` | `enforce_cofounder_restriction(..., "can_permanently_delete_records")` |
| 9 | `DELETE /api/materials/categories/<category_id>/permanent/` | `MaterialCategoryPermanentDeleteView` | `CanPermanentlyDeleteRecords` | `enforce_cofounder_restriction(..., "can_permanently_delete_records")` |
| 10 | `DELETE /api/materials/subcategories/<subcategory_id>/permanent/` | `MaterialSubcategoryPermanentDeleteView` | `CanPermanentlyDeleteRecords` | `enforce_cofounder_restriction(..., "can_permanently_delete_records")` |
| 11 | `DELETE /api/designs/<design_id>/permanent/` | `DesignPermanentDeleteView` | `CanPermanentlyDeleteRecords` | `enforce_cofounder_restriction(..., "can_permanently_delete_records")` |
| 12 | `DELETE /api/documents/<document_id>/permanent/` | `DocumentPermanentDeleteView` | `CanPermanentlyDeleteRecords` | `enforce_cofounder_restriction(..., "can_permanently_delete_records")` |
| 13 | `DELETE /api/users/<pk>/` (and `/api/auth/users/<pk>/`) | `UserDetailView` | `CanManageUsers` (denies `ADMIN`/`CO_FOUNDER` on `DELETE`) | `permanent_delete_user_account` strictly checks `actor.role != UserRole.FOUNDER` |

### Findings
- **Inconsistent Guarding:** Operations #1–#12 use `CanPermanentlyDeleteRecords` (which allows `is_superuser=True` and legacy `CO_FOUNDER`), rather than `IsFounderUser`.
- **Report Errors (`ARCHIFLOW-AUTH-IMPL-001:214-224`):** Listed only 9 endpoints, omitted Invoices, Expenses, Payments, and Users, and stated non-existent URLs `/api/projects/<id>/permanent-delete/` and `/api/clients/<id>/permanent-delete/`.

---

## 10. Client Access, Scoping & Route Allowlist (`FAIL`)

### Observed Violations & Test Failures
1. **Budget Exposed in Client Project & Design Payloads (`FAIL`):** Fresh run of `apps.projects.test_client_isolation` (`task-35144`) failed **2 assertions** (`test_client_safe_project_serialization`, `test_client_can_retrieve_own_design`) because `'budget'` and `'expectedTotalBudget'` are returned in Client-serialized project objects.
2. **Expenses Endpoint Client Behavioral Mismatch (`FAIL`):** `ExpenseListView` (`apps/projects/finance_views.py:303-312`) contains dead Client compatibility code (`if request.user.role == UserRole.CLIENT: return []`), but `get_permissions()` sets `IsStudioPermission("finance.view")` which returns HTTP 403 for Clients — causing `test_expenses_and_payments_endpoints_client_compatibility` in `test_client_isolation` to **FAIL** (`403 != 200`).
3. **Settings Accessible to Clients:** `SettingsView` (`apps/configuration/views.py:18-28`) allows any authenticated Client (`IsAuthenticated()`) to `GET /api/settings/`, returning `ClientCompanySettingsSerializer`.
4. **Daily Logs Return 200 Empty / 404 Instead of 403:** `ProjectDailyLogListCreateView` and `DailyLogDetailView` (`apps/projects/site_progress_views.py:628,695`) use `IsStudioOrClientScoped("daily_logs.view")`, which grants `SAFE_METHODS` to Clients; isolation relies on `selectors.py:415,441` returning empty queryset / `None` instead of explicit `403`.
5. **Query & Comment Mutation Scope:** `QueryDetailView` and `QueryCommentDetailView` (`apps/projects/query_views.py:116,318`) set `client_allowed_methods=("GET", "PATCH", "PUT", "DELETE")`; `update_query`, `delete_query` (`apps/projects/services.py:475-479, 549-553`), and `delete_query_comment` (`:2307-2310`) restrict modifications to the author. Note also that `ProjectActivityListView` (`apps/projects/views.py:292-338`) exposes `Invoice` and `Payment` audit log summaries to Clients while excluding `BOQ`, `Quotation`, `is_internal` documents, and `ACCESS_DENIED`.

---

## 11. Audit Log Completeness & Rollback Integrity (`PARTIAL`)

| Security / Governance Event | Logged? | Persists Outside Transaction? | Evidence / Gaps |
| :--- | :--- | :--- | :--- |
| `ADMIN_CREATED` | Yes | Atomic with user creation | `apps/accounts/services.py:373-382` |
| `ADMIN_PERMISSIONS_UPDATED` | Yes | Atomic with user update | `apps/accounts/services.py:517-526` |
| `ADMIN_STATUS_CHANGED` | Yes | Atomic with activate/deactivate | `apps/accounts/services.py:569-578, 642-651` |
| `ACCESS_DENIED` (DRF views) | Partial | Yes (before view `atomic()`) | Swallowed silently via `except Exception: pass` (`apps/core/permissions.py:276,297,386,421,537,597`). Not logged in `CanManageUsers`, `IsFounderUser`, `IsStudioStaff`, or `ReportGeneratePdfView`'s inline `finance.view` check (`apps/dashboard/views.py:198-204`). |
| `FOUNDER_PROTECTION_BLOCKED` | **Partial (`FAIL` on PATCH)** | Outside `atomic()` in service, **but vulnerable if caller wraps in `atomic()`** | **Never logged** on Founder-to-Founder `PATCH /api/users/<id>/` because `UserUpdateSerializer.validate` (`serializers.py:286-290`) rejects before `update_user_account()` runs. Logged on `/deactivate/` & `DELETE`. |
| Append-only protections | Partial | N/A | `AuditLogAdmin` (`apps/audit/admin.py:30-37`) sets `has_add/change/delete_permission = False`. `AuditLog` model (`apps/audit/models.py`) has no `save()`/`delete()` guard blocking ORM `.update()`/`.delete()` or raw SQL modification. |

---

## 12. Test Evidence Reconciliation (`FAIL`)

Runtime discovery (`unittest.defaultTestLoader.discover('apps').countTestCases()`) confirms **986 total backend tests**. Comparing `ARCHIFLOW-AUTH-IMPL-001` and `ARCHIFLOW-AUTH-TEST-001` against historical task logs and fresh executions today proves major discrepancies:

| Suite / Command | Claimed in Reports | Verified Task Log / Fresh Run Result | Verdict |
| :--- | :--- | :--- | :--- |
| `apps.accounts.test_two_founder_admin_permissions` | `46 tests — 100% PASS (113.307s)` | Ran at 16:09 (`task-34304.log`: 46 OK), **stale**. After later code edits, fresh run today (`task-35061`: combined 83 tests w/ client comms/accounts, 332.608s) **FAILED (failures=3)**: `test_admin_empty_restrictions_denied_settings`, `test_founder_must_have_founder_slot`, `test_non_founder_cannot_have_founder_slot`. | `FAIL` |
| `apps.accounts.test_user_management apps.accounts.test_cofounder_restrictions apps.accounts.tests` | `66 tests — OK (66/66 PASS — 100%) in 596.1s` | `task-34557.log` proves that exact 66-test run in `596.122s` **FAILED (failures=3)** (`test_cofounder_without_permission_cannot_purge_recycle_bin_project` & both `co_founder`/`admin` subtests of `test_staff_roles_allowed_access_to_business_endpoint`). Only an **8-test** subset (`task-34694.log`) was re-run afterward! | `FAIL` (Misrepresented) |
| `apps.projects.tests.ProjectActivitiesAPITests ... ProjectPermanentDeleteAPITests ... ClientAPITestCase` | `64 tests — 100% PASS (197.5s)` | `task-34844.log` confirms those 64 tests passed on Nov 27, **but** the broader 102-test run (`task-34714.log`) had **15 failures** and was not re-run. | `PARTIAL` |
| `apps.dashboard` | `84 tests — 100% PASS (106.8s)` | `task-33907.log` passed on Nov 27 (`15:40:47`), before later edits at ~16:40+. Not re-verified after final edits. | `NOT VERIFIED` (Stale) |
| `apps.projects.test_client_isolation` | Not executed in report | Fresh run today (`task-35144`): `Ran 28 tests in 221.549s — FAILED (failures=4)` (`budget` leak x2, `/api/expenses/` 403, Admin empty-restrictions 403). | `FAIL` |
| Remaining 700+ tests (Full 986-test suite) | Not executed | Never run after authorization implementation (`task-3907.log` was 685 tests from an earlier date). | `NOT VERIFIED` |

---

## 13. Documentation Accuracy Audit (`ARCHIFLOW-AUTH-IMPL-001` & `ARCHIFLOW-AUTH-TEST-001`) — `FAIL`

1. **False Passing Status:** Both reports certify `100% PASS` and `READY FOR PRODUCTION HANDOFF` despite failing 66-test and 102-test runs in session history and stale results prior to subsequent edits.
2. **Fabricated Test Names (`ARCHIFLOW-AUTH-TEST-001`):** Lists non-existent test classes and methods not present in `apps/accounts/test_two_founder_admin_permissions.py` (e.g., claims `TwoFounderSlotAndConstraintTestCase`, `test_can_create_two_founders_with_slots_1_and_2`, `test_admin_with_finance_view_sees_full_financial_metrics`, `test_admin_without_finance_view_has_payment_alerts_stripped`, `test_client_can_only_access_assigned_projects`, `test_founder_can_permanently_delete_project`, `test_permanent_delete_attempt_by_admin_logged_in_audit_log`, etc.). Actual file has only 2 permanent-delete tests and does not contain those methods.
3. **Inaccurate Catalog Table (`ARCHIFLOW-AUTH-IMPL-001:106-164`):** Lists 61 keys across 16 modules (including unimplemented keys like `users.manage`, `project_tasks.*`, `site_issues.*`, `designs.upload`, `documents.upload`, `queries.respond`, `queries.close`) under a "56-Permission Catalog across 15 functional modules" heading, matching neither the 55-key code catalog nor the 56-key approved catalog.
4. **Fabricated Code Snippet & Wrong URLs (`ARCHIFLOW-AUTH-IMPL-001:186-225`):** Quotes nonexistent `has_finance_access`, `kpis["active_boq_value"]`, `/api/dashboard/overview/`, `/api/projects/<id>/permanent-delete/`, and `/api/clients/<id>/permanent-delete/`, and omits Invoices, Expenses, Payments, and Users from Section 7.

---

## 14. Minimal Corrective Action Plan (Prioritized)

### P0 — Critical Security & Correctness Fixes
1. **Remove `is_superuser` Bypass from Authorization Guards:** Remove `or getattr(user, "is_superuser", False)` from `CanPermanentlyDeleteRecords`, `IsStudioPermission`, `RequireActionPermission`, `IsStudioOrClientScoped`, and `enforce_permission` (`apps/core/permissions.py`), and replace `CanPermanentlyDeleteRecords` on all 12 entity permanent-delete endpoints with `IsFounderUser`.
2. **Fix `CanManageUsers` & User Management Boundaries:** Require Founder role (or explicit `users.view` / `clients.manage_portal` if approved for read-only/portal) in `CanManageUsers` (`apps/accounts/permissions.py`) and `ClientAccount*` views (`apps/clients/views.py`); explicitly block `ADMIN` actors from activating/deactivating other `ADMIN` users or self (`apps/accounts/services.py`) and from creating `CLIENT` accounts unless explicitly authorized.
3. **Eliminate Remaining Blanket `IsAdminUser` / `IsStudioStaff` / `IsAuthenticated` Endpoints:**
   - Lock `GET /api/settings/` (`apps/configuration/views.py`) behind `IsStudioPermission` (or `settings.view` / `settings.manage`) and decide whether Clients require `GET /api/settings/` or should receive 403.
   - Lock `ClientCommunicationListCreateView` (`apps/clients/views.py:301`) behind canonical permissions instead of `IsStudioStaff`.
   - Lock `ProjectActivityListView` (`apps/projects/views.py:262`) behind `IsStudioOrClientScoped("projects.view")`.
   - Update all remaining finance views & restore views (`apps/projects/finance_views.py` + `restore_invoice`/`restore_expense`/`restore_payment` in `apps/projects/services.py`) to enforce granular `finance.view`, `finance.create`, `finance.edit`, `finance.delete`, `finance.restore`.
4. **Close Report PDF & BOQ Financial Leaks:** Require `finance.view` (or propagate `user` to `get_report_data` and enforce masking/gating consistently) in `ReportGeneratePdfView` (`apps/dashboard/views.py`) and `generate_report_pdf_document` (`apps/dashboard/services.py`), and add `finance.view` / `boq.view` enforcement or masking to `BoqSummaryReportView`.
5. **Protect Django Admin & Service-Layer Founder Self-Email:** Add Founder protection & role/slot restrictions to `UserAdmin` (`apps/accounts/admin.py`), and block Founder self-email modification in `update_user_account` (`apps/accounts/services.py`).

### P1 — Catalog, Validation, Audit & Slot Integrity Fixes
6. **Reconcile `CANONICAL_PERMISSIONS` vs View Keys & Approved Spec:** Add the 8 missing view keys (`site_progress.manage`, `daily_logs.manage`, `queries.manage`, `boq.restore`, `quotations.restore`, `materials.restore`, `designs.restore`, `documents.restore`) — or align view keys with the approved 56-key catalog — so `CANONICAL_PERMISSIONS` and `SUPPORTED_RESTRICTION_KEYS` match 100% of views, and remove the unvalidated `not key.startswith("can_")` bypass in `UserCreateSerializer` / `UserUpdateSerializer`.
7. **Fix `User.save()` / Slot Constraint Semantics & Race Condition:** Decide whether invalid `founder_slot` assignments should raise `ValidationError`/`IntegrityError` cleanly (fixing the 2 failing tests in `TwoFounderModelAndConstraintsTestCase`), wrap automatic slot selection in `transaction.atomic()` if retained, and update tests to match intended behavior.
8. **Log Founder-to-Founder `PATCH` Attempts Outside Atomic Blocks:** Move or invoke `FOUNDER_PROTECTION_BLOCKED` audit logging even when `UserUpdateSerializer` rejects Founder-to-Founder edits (or let service handle it outside atomic rollbacks), and ensure security audit failures are logged/monitored rather than silently ignored with `except Exception: pass`.
9. **Resolve Client Isolation Regressions:** Reconcile `ClientProjectSerializer` (`budget` exposure) and `ExpenseListView` client behavior with approved client specifications so `apps.projects.test_client_isolation` passes 100%.

### P2 — Verification & Documentation Remediation
10. **Rewrite `AUTHORIZATION_IMPLEMENTATION_REPORT.md` and `AUTHORIZATION_TEST_REPORT.md`** to reflect actual endpoints, exact key catalogs, and real test outputs only.
11. **Execute Full 986-Test Backend Regression Suite (`python manage.py test apps`)** after all fixes are applied and attach unedited full output logs before any production sign-off.
