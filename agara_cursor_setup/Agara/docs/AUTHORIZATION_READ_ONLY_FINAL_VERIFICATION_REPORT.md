# AGARA ARCHITECT — READ-ONLY FINAL AUTHORIZATION VERIFICATION REPORT

**Document ID:** `ARCHIFLOW-AUTH-READONLY-FINAL-VERIF-001`  
**Project:** Agara Architect / ArchiFlow (Django Backend)  
**Date:** 04 December 2026  
**Mode:** Strict Read-Only Verification *(No source files, migrations, database records, user accounts, or frontend files were modified)*  

---

## 1. Executive Verdict

### 1. Finance Authorization Hardening Status: **`PASS`**
The targeted fail-open vulnerability in `has_finance_access(None)` has been eliminated. Direct source inspection confirms that `has_finance_access(user)`, all four report/dashboard consumer selectors (`get_boq_summary_report`, `get_financial_summary_report`, `get_client_portfolio_report`, `get_dashboard_data`), `get_report_data`, `generate_report_pdf_document`, and every dashboard/report DRF endpoint enforce strict **fail-closed** authorization against the canonical `User.restrictions["finance.view"]` boolean permission and active canonical `UserRole.FOUNDER` / `UserRole.ADMIN` roles. *(Note: lower-level pure calculation/alert helpers `get_active_boq_value()`, `get_portfolio_revenue()`, and `get_business_alerts()` remain internal unguarded Python helpers intended only for use behind caller-side `has_finance_access()` gating.)*

### 2. Overall Authorization System Status: **`PARTIAL`**
Application-layer authorization is consistent and all verified dashboard/report (`87 / 87`) and full-suite checks are green; however, three verified structural/defense-in-depth limitations keep the overall system-wide posture at **`PARTIAL`**:
1. **AuditLog Raw-SQL Immutability (`PARTIAL`):** ORM mutations (`.save()` on existing PKs, `.delete()`, `.update()`, `.bulk_update()`, `.bulk_create(..., update_conflicts=True)`) and Django Admin (`AuditLogAdmin`) are blocked, but SQLite `BEFORE UPDATE` / `BEFORE DELETE` database triggers are absent due to the no-migration rule. Direct raw SQL statements are not blocked at the SQLite engine level.
2. **SQLite Multi-Process Founder Slot Concurrency (`PARTIAL`):** `_FOUNDER_SLOT_LOCK` (`threading.RLock()`) only serializes threads within a single Python process. Because SQLite reports `has_select_for_update = False`, concurrent multi-process Founder creations rely on the DB `unique_founder_slot_occupancy` constraint plus up to 5 `OperationalError` retry attempts.
3. **`apps/core/permissions.py` Role & Malformed-Dict Parity Gap (`PARTIAL`):** While `has_finance_access` strictly rejects deprecated `UserRole.CO_FOUNDER` and guards non-dict `restrictions` with `isinstance(restrictions, dict)`, generic helpers in `apps/core/permissions.py` (`has_studio_permission`, `enforce_permission`, `IsStudioPermission`, `RequireActionPermission`, `IsStudioOrClientScoped`) still list `UserRole.CO_FOUNDER` in `role in (UserRole.ADMIN, UserRole.CO_FOUNDER)` and compute `getattr(user, "restrictions", None) or {}` without an `isinstance(..., dict)` check before `.get(...)`. *(Live `db.sqlite3` contains zero `CO_FOUNDER` rows and serializer validation blocks malformed JSON types at API entry, so active API exposure is mitigated.)*

---

## 2. Independent Findings Table

| # | Area Verified | Location (File, Symbol & Lines) | Verdict | Key Verification Outcome & Remaining Risk |
| :---: | :--- | :--- | :---: | :--- |
| **V1** | `has_finance_access(None)` & `AnonymousUser` | [selectors.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/selectors.py#L99-L110) (`has_finance_access`) | **`PASS`** | Returns `False` immediately for `user is None` (L106-107) and checks `is_authenticated is not True` (L108-109). No fail-open path remains. |
| **V2** | Founder, Admin, Client, Inactive, Invalid Role, Malformed `restrictions` Matrix | [selectors.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/selectors.py#L108-L121) | **`PASS`** | Active `FOUNDER` -> `True` (L113-114); inactive `FOUNDER`/`ADMIN` -> `False` (L108-109); active `ADMIN` requires `isinstance(restrictions, dict)` and `type(val) is bool and val is True` on `"finance.view"` (L115-120); `CLIENT`, `CO_FOUNDER`, empty/unknown roles, `is_superuser=True` bypasses, and legacy `can_manage_finance` -> `False` (L121). |
| **V3** | Canonical Permission Source (`restrictions["finance.view"]`) | [core/permissions.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/permissions.py#L12-L95), [accounts/models.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/models.py#L41-L44) | **`PASS`** | `"finance.view"` is defined in `CANONICAL_PERMISSIONS` (L36) stored in `User.restrictions` (`JSONField`, L41-44); `can_manage_finance` is explicitly mapped in `LEGACY_RESTRICTION_MAP` (L92) and ignored by `has_finance_access`. |
| **V4** | `has_finance_access()` Call Sites & Request Context | [selectors.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/selectors.py#L124-L528), [views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/views.py#L143-L273), [services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/services.py#L96-L106) | **`PASS`** | All 4 selector entrypoints (`get_boq_summary_report`, `get_financial_summary_report`, `get_client_portfolio_report`, `get_dashboard_data`) invoke `has_finance_access(user)` cleanly; all DRF views pass `user=request.user`; `generate_report_pdf_document` forwards `user=user` via `get_report_data`. |
| **V5** | Direct Selector Bypass Prevention | [selectors.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/selectors.py#L124-L528), [business_alerts.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/business_alerts.py#L233-L306) | **`PARTIAL`** | Zero-arg/unauthorized calls to `get_dashboard_data`, `get_boq_summary_report`, `get_client_portfolio_report`, `get_financial_summary_report`, and `get_report_data` fail closed (`PermissionDenied` or stripped financial fields). However, lower-level internal helpers `get_active_boq_value()` (`selectors.py:379-381`), `get_portfolio_revenue()` (`selectors.py:420-426`), and `get_business_alerts()` (`business_alerts.py:275-306`, emitting overdue invoice `amount`) take no `user` argument; safe only because callers gate them. |
| **V6** | Inspection of `test_finance_authorization_hardening.py` (3 Tests) | [test_finance_authorization_hardening.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/test_finance_authorization_hardening.py#L39-L378) | **`PASS`** *(with minor coverage gaps)* | All 3 tests (`L170-235`, `L237-300`, `L302-378`) execute real assertions and cover role matrix, 11 bad `restrictions` variants, zero-arg selectors, and API/PDF endpoints. Minor assertion omissions noted in Section 4. |
| **V7** | Dashboard, Financial Reports, BOQ Reports, Client Portfolio & PDF Paths | [views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/views.py#L143-L273), [serializers.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/serializers.py#L38-L224), [services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/services.py#L86-L109), [core/permissions.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/permissions.py#L142-L615) | **`PARTIAL`** | Dashboard & Client isolation (`ClientDashboardSerializer`), `BoqSummaryReportSerializer`, `ClientPortfolioClientSerializer`, `FinancialSummaryReportView`, and `ReportGeneratePdfView` enforce permissions properly. Minor layer discrepancy: `IsStudioPermission("finance.view")` (`views.py:161`), `has_studio_permission` (`views.py:202`), and `enforce_permission` (`services.py:89`) still accept deprecated `CO_FOUNDER` and do not type-check `isinstance(restrictions, dict)`, leaving the final rejection for those edge inputs to `has_finance_access()`. |
| **V8** | Previously Unresolved Risks (`AuditLog` Raw SQL & SQLite Multi-Process) | [audit/models.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/audit/models.py#L5-L75), [audit/admin.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/audit/admin.py#L6-L37), [accounts/managers.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/managers.py#L7-L62) | **`PARTIAL`** *(unchanged as intended)* | ORM + Admin append-only controls and in-process `_FOUNDER_SLOT_LOCK` + retry loop are intact; raw SQL triggers on SQLite and cross-process SQLite row locks remain absent. |

---

## 3. Code Evidence (Directly Inspected)

### 3.1 `has_finance_access(user)` — [apps/dashboard/selectors.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/selectors.py#L99-L121)
```python
def has_finance_access(user):
    if user is None:                                                                      # L106
        return False                                                                      # L107
    if getattr(user, "is_authenticated", False) is not True or getattr(user, "is_active", False) is not True:  # L108
        return False                                                                      # L109
    from apps.accounts.models import UserRole                                             # L110

    role = getattr(user, "role", None)                                                    # L112
    if role == UserRole.FOUNDER:                                                          # L113
        return True                                                                       # L114
    if role == UserRole.ADMIN:                                                            # L115
        restrictions = getattr(user, "restrictions", None)                                # L116
        if not isinstance(restrictions, dict):                                            # L117
            return False                                                                  # L118
        finance_permission = restrictions.get("finance.view")                             # L119
        return type(finance_permission) is bool and finance_permission is True            # L120
    return False                                                                          # L121
```

### 3.2 Canonical Permission Source — [apps/core/permissions.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/permissions.py#L36-L95) & [apps/accounts/models.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/models.py#L7-L44)
- `CANONICAL_PERMISSIONS` (`apps/core/permissions.py:12-84`) defines `"finance.view"` at `L36`.
- `LEGACY_RESTRICTION_MAP` (`apps/core/permissions.py:87-95`) maps `"can_manage_finance": "finance.view"` at `L92`.
- `User.restrictions` (`apps/accounts/models.py:41-44`) stores per-admin permission mappings as `models.JSONField(default=dict, blank=True)`, and `UserRole` (`L7-11`) marks `CO_FOUNDER = "co_founder", "Co-Founder"  # Deprecated legacy role` (`L9`).

### 3.3 Selector & View Enforcement Chain
- **BOQ Summary:** `get_boq_summary_report(*, client_id=None, project_id=None, user=None)` (`selectors.py:124-199`) computes `can_view_finance = has_finance_access(user)` (`L128`), conditionally includes `total_boq_value` (`L130, L193-194`), `boq_total` (`L139, L185-186`), and category `total` (`L138-175`). Called from `BoqSummaryReportView.get` with `user=request.user` (`views.py:151-155`). `BoqSummaryReportSerializer` sets `required=False` on `total` (`serializers.py:42`), `boqTotal` (`L50`), and `totalBoqValue` (`L56`).
- **Financial Summary:** `get_financial_summary_report(*, client_id=None, project_id=None, date_from=None, date_to=None, user=None)` (`selectors.py:278-309`) raises `PermissionDenied` when `not has_finance_access(user)` (`L279-282`). Called from `FinancialSummaryReportView.get` (`views.py:160-176`) guarded by `[IsAuthenticated, IsStudioPermission("reports.view"), IsStudioPermission("finance.view")]` (`L161`) and passing `user=request.user` (`L173`).
- **Client Portfolio:** `get_client_portfolio_report(*, client_id=None, user=None)` (`selectors.py:312-352`) evaluates `has_finance = has_finance_access(user)` (`L317`) and skips `_aggregate_finance_for_projects(...)` when `False` (`L340-342`). Called from `ClientPortfolioReportView.get` with `user=request.user` (`views.py:187`). `ClientPortfolioClientSerializer` sets `required=False` on all 7 financial fields (`serializers.py:103-109`).
- **Dashboard:** `DashboardView` (`views.py:254-273`) enforces `IsAuthenticated, IsStudioOrClientScoped` with `required_permission = "reports.view"` (`L255-256`). For `UserRole.CLIENT`, routes to `get_client_dashboard_data(user=request.user)` (`views.py:260-266`, `selectors.py:531-634`), isolating queries to `client_id` and `ClientDashboardSerializer`. For studio users, routes to `get_dashboard_data(user=request.user)` (`views.py:268-273`, `selectors.py:489-528`), where `has_finance = has_finance_access(user)` (`L494`) strips `"payment"` alerts (`L503-504`), omits `kpis["revenue"]` (`L512-513`), and omits `active_boq_value` (`L525-526`).
- **Report PDF Dispatch:** `ReportGeneratePdfView.post` (`views.py:192-251`) enforces `IsStudioPermission("reports.export")` (`L193`), explicitly rejects `ReportType.FINANCIAL_SUMMARY` if `not has_studio_permission(request.user, "finance.view")` with HTTP `403` and `ACCESS_DENIED` log (`L199-213`), then calls `generate_report_pdf_document(user=request.user, ...)` (`L227-236`). In `services.py`, `generate_report_pdf_document` calls `enforce_permission(user, "finance.view", ...)` for `FINANCIAL_SUMMARY` (`L86-89`) and passes `user=user` into `get_report_data(..., user=user)` (`L96-104`), which forwards `user=user` to `get_boq_summary_report`, `get_financial_summary_report`, and `get_client_portfolio_report` (`selectors.py:355-376`).
- **Unprotected Internal Sub-Helpers (`selectors.py:379-381, 420-426`; `business_alerts.py:233-306`):** `get_active_boq_value()`, `get_portfolio_revenue(*, project_ids)`, and `get_business_alerts()` contain no internal `user` check; in existing HTTP and report flows they are only reached inside gated branches (`selectors.py:502-526`), while `test_dashboard.py:169` invokes `get_active_boq_value()` directly in unit test assertions.

### 3.4 Previously Unresolved Findings (Re-Checked Read-Only)
1. **`AuditLog` Raw SQL Bypass (`PARTIAL`):** `apps/audit/models.py:5-75` blocks `QuerySet.update/delete/bulk_update/bulk_create(update_conflicts=True)` and instance `save()` (`pk is not None`) / `delete()`, and `apps/audit/admin.py:30-37` disables Admin add/change/delete. No database-level SQLite triggers exist.
2. **SQLite Multi-Process Founder Slot Allocation (`PARTIAL`):** `apps/accounts/managers.py:7-62` uses process-local `_FOUNDER_SLOT_LOCK = threading.RLock()` (`L7, L25`), conditionally calls `.select_for_update()` only when `conn.features.has_select_for_update` (`L32-33`), checks occupied slots `(1, 2)`, and retries `OperationalError` (`"locked"`/`"busy"`) up to 5 times (`L19, L54-60`). Cross-process safety on SQLite relies on DB `unique_founder_slot_occupancy` (`apps/accounts/models.py:71-75`) plus this retry loop.

---

## 4. Test Coverage Assessment & Read-Only Execution Proof

- **Independent Verification Run (Executed Read-Only):**
  - `.\venv\Scripts\python.exe manage.py check` -> `System check identified no issues (0 silenced).`
  - `.\venv\Scripts\python.exe manage.py makemigrations --check --dry-run` -> `No changes detected`
  - `.\venv\Scripts\python.exe manage.py test apps.dashboard --verbosity=2` -> **`Ran 87 tests in 126.329s — OK`** (`87` passed, `0` failed, `0` skipped, including all 3 tests in `FinalFinanceAuthorizationHardeningTestCase`).
- **Scenario Inspection of `apps/dashboard/test_finance_authorization_hardening.py`:**
  1. `test_has_finance_access_fail_closed_matrix` (`L170-235`): Verified real assertions for `None`, `AnonymousUser()`, active/inactive `FOUNDER`, active/inactive `ADMIN`, `ADMIN` without `"finance.view"`, `ADMIN` with legacy `can_manage_finance=True`, 11 malformed/false/non-bool `restrictions` variants on `is_superuser=True` Admin stubs (`None`, `{}`, `False`, `1`, `"true"`, `None`, `[]`, `["finance.view"]`, `"finance.view"`, `123`, `True`), real `Client` + `is_superuser=True` spoofed `Client`, and 4 unsupported/deprecated roles (`UserRole.CO_FOUNDER`, `"superadmin"`, `""`, `None`) with `finance.view=True` + `is_superuser=True`.
  2. `test_direct_selectors_fail_closed_for_none_and_unauthorized_users` (`L237-300`): Verified assertions across all 7 unauthorized actor types AND zero-arg defaults (`get_dashboard_data()`, `get_boq_summary_report(...)`, `get_client_portfolio_report(...)`, `get_financial_summary_report()`), plus authorized assertions for Founder and `finance.view=True` Admin.
  3. `test_api_endpoints_enforce_finance_view_and_fail_closed` (`L302-378`): Verified HTTP status and payload field omission/inclusion across `/api/dashboard/`, `/api/reports/boq-summary/`, `/api/reports/client-portfolio/`, `/api/reports/financial-summary/`, and `/api/reports/financial-summary/generate-pdf/` (with `generate_report_pdf` and `upload_pdf_buffer` mocked on positive `201` export assertions).
- **Specific Test Coverage Gaps Observed (Low Severity):**
  - `test_has_finance_access_fail_closed_matrix` does not test non-boolean truthy attributes such as `is_authenticated=1` or `is_active="yes"`, though `selectors.py:108` (`is not True`) already enforces strict boolean identity.
  - `test_direct_selectors_fail_closed_for_none_and_unauthorized_users` does not inspect `get_dashboard_data(user=actor)["business_alerts"]` to assert absence of `"payment"` alerts (guarded in `selectors.py:503-504`), nor zero-arg `get_report_data(ReportType.FINANCIAL_SUMMARY)` / `get_report_data` for `BOQ_SUMMARY` and `CLIENT_PORTFOLIO`.
  - `test_api_endpoints_enforce_finance_view_and_fail_closed` does not assert `GET /api/dashboard/` with `self.auth_client` (covered separately in `test_two_founder_admin_permissions.py`), nor real ReportLab PDF byte suppression on non-finance BOQ/Portfolio exports (covered separately in `apps/accounts/test_phase1_p0_remediation.py:682-707`).

---

## 5. Discrepancies Found Against Previous Report ([AUTHORIZATION_FINAL_FINANCE_HARDENING_REPORT.md](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/docs/AUTHORIZATION_FINAL_FINANCE_HARDENING_REPORT.md))

1. **Inaccurate `get_boq_summary_report` Omitted Fields Description (Section 3, Item #2):**
   - *Prior Report Claim:* States `get_boq_summary_report` *"omits `total_boq_value`, `boq_total`, category `total`, and item `rate`/`amount` when `False`"*.
   - *Actual Source Code (`apps/dashboard/selectors.py:124-199`):* `get_boq_summary_report` aggregates `BOQItem` amounts into categories and project summaries and **never returns individual line items** (nor `rate`/`amount` keys) for any user. Only `total_boq_value`, project `boq_total`, and category `total` exist and are omitted when `can_view_finance` is `False`.
2. **Minor Line-Number Offsets in Call-Site References (Section 3, Items #4-#6):**
   - *Prior Report:* Cites `get_client_portfolio_report` as `L310-L315`, `get_report_data` as `L365-L375`, and `get_dashboard_data` as `L486-L525`.
   - *Actual Lines:* `get_client_portfolio_report` is at `L312-L352` (`has_finance_access` at `L317`), `get_report_data` starts at `L355` (ending `L376`), and `get_dashboard_data` is at `L489-L528`.
3. **Unmentioned Scope Nuances in `selectors.py` & `core/permissions.py`:**
   - The previous hardening report does not explicitly call out that lower-level helpers `get_active_boq_value()`, `get_portfolio_revenue()`, and `get_business_alerts()` omit a `user` parameter guard if imported directly in Python, nor that `apps/core/permissions.py` generic helpers (`has_studio_permission`, `enforce_permission`, `IsStudioPermission`, `RequireActionPermission`, `IsStudioOrClientScoped`) still retain `(UserRole.ADMIN, UserRole.CO_FOUNDER)` and unguarded `or {}` without an `isinstance(restrictions, dict)` type check unlike `has_finance_access()`.
