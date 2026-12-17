# AGARA ARCHITECT — CORE PERMISSION CONSISTENCY REMEDIATION REPORT

**Document ID:** `ARCHIFLOW-AUTH-CORE-CONSIST-001`  
**Project:** Agara Architect / ArchiFlow (Django Backend)  
**Date:** 04 December 2026  
**Baseline Report:** [AUTHORIZATION_READ_ONLY_FINAL_VERIFICATION_REPORT.md](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/docs/AUTHORIZATION_READ_ONLY_FINAL_VERIFICATION_REPORT.md) (`ARCHIFLOW-AUTH-READONLY-FINAL-VERIF-001`)  
**Overall Verdict:** **`PASS`** *(for targeted `apps/core/permissions.py` consistency remediation: all generic permission helpers and DRF permission classes now exclude `UserRole.CO_FOUNDER` and fail closed on malformed `restrictions`; `1,048 / 1,048` backend tests pass)*

---

## 1. Root Cause

The read-only final verification (`ARCHIFLOW-AUTH-READONLY-FINAL-VERIF-001`) identified two authorization consistency gaps inside [apps/core/permissions.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/permissions.py):

1. **Deprecated `UserRole.CO_FOUNDER` Retention in Generic Permission Helpers:** `has_studio_permission()`, `enforce_permission()`, `IsStudioPermission`, `RequireActionPermission`, `IsStudioOrClientScoped`, `IsStudioStaff`, `IsAdminOrClientReadOnly`, and `scope_queryset_for_user()` still accepted `UserRole.CO_FOUNDER` alongside canonical `UserRole.ADMIN`, allowing legacy `CO_FOUNDER` records to inherit Admin-level studio permissions or staff visibility.
2. **Unsafe Malformed `restrictions` Assumption & Truthy Account Checks:** Helpers extracted `restrictions = getattr(user, "restrictions", None) or {}` without validating `isinstance(restrictions, dict)`, causing non-dict values (`[]`, strings, ints, booleans) to raise `AttributeError` when `.get(...)` was called in `_check_restriction_value()`, while `is_authenticated` and `is_active` used truthiness instead of strict `is True` identity checks.

---

## 2. Exact Files Modified & Added

| File | Action | Purpose |
| :--- | :---: | :--- |
| [apps/core/permissions.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/permissions.py) | Modified | Removed deprecated `UserRole.CO_FOUNDER` from every generic authorization condition; added `isinstance(restrictions, dict)` validation and strict boolean `is True` checks for `is_authenticated`/`is_active`; added `ACCESS_DENIED` audit logging on unsupported/deprecated roles across DRF classes. |
| [apps/core/test_permission_consistency.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/test_permission_consistency.py) | Added | New `CorePermissionConsistencyTestCase` (`6` tests) verifying all `9` required consistency scenarios against real DB models, `SimpleNamespace` stubs, DRF classes, and API endpoints. |
| [apps/accounts/tests.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/tests.py#L842-L858) | Modified | Updated `test_staff_roles_allowed_access_to_business_endpoint` so canonical `FOUNDER` and permitted `ADMIN` succeed (`200`), while deprecated `CO_FOUNDER` is denied (`403`). |
| [apps/accounts/test_cofounder_restrictions.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/test_cofounder_restrictions.py#L70-L115) | Modified | Migrated legacy restricted-Admin fixtures (`self.cofounder_restricted`, `self.cofounder_explicit_false`, `self.cofounder_allowed`) from `UserRole.CO_FOUNDER` to canonical `UserRole.ADMIN` so all 40+ granular module-permission assertions continue verifying canonical Admin enforcement accurately. |
| [apps/clients/test_communications.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/test_communications.py#L116-L130) | Modified | Updated `test_cofounder_can_create_and_list_communications` to verify deprecated `CO_FOUNDER` receives `403`, and `test_cofounder_restrictions_do_not_block_routine_communications` to verify canonical `ADMIN` with `communications.view`/`communications.create` succeeds (`201`) despite `False` legacy flags. |
| [apps/projects/test_client_portal_integration.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/test_client_portal_integration.py#L442-L466) | Modified | Updated `test_cofounder_settings_restriction_enforced` to verify deprecated `CO_FOUNDER` is denied (`403`) even when `settings.update=True` is set, while canonical `ADMIN` fails with legacy `can_edit_settings=True` (`403`) and succeeds with canonical `settings.update=True` (`200`). |
| [docs/AUTHORIZATION_CORE_PERMISSION_CONSISTENCY_REPORT.md](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/docs/AUTHORIZATION_CORE_PERMISSION_CONSISTENCY_REPORT.md) | Added | This final remediation report. |

---

## 3. Generic Permission Helpers & Classes Inspected (`apps/core/permissions.py`)

Every generic helper and permission class in [apps/core/permissions.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/permissions.py) was inspected and verified:

| Helper / Class | Lines | `CO_FOUNDER` Before -> After | Malformed `restrictions` & Account Checks After |
| :--- | :---: | :--- | :--- |
| `_check_restriction_value` | `134–146` | N/A | Returns `False` immediately if `not isinstance(restrictions, dict)` (`L136–137`) or invalid `permission_key` (`L143–144`), preventing `AttributeError`; requires `type(val) is bool and val is True`. |
| `has_studio_permission` | `149–178` | `(ADMIN, CO_FOUNDER)` -> **`ADMIN` only** (`L168`) | `is_authenticated is not True` / `is_active is not True` -> `False` (`L158–163`); non-dict `restrictions` -> `False` (`L169–171`); `CO_FOUNDER` -> `False` (`L178`). |
| `enforce_founder_only` | `181–204` | `role != FOUNDER` denied (preserved) | Updated to strict `is_authenticated is not True` / `is_active is not True` (`L186–191`). |
| `enforce_permission` | `207–275` | `(ADMIN, CO_FOUNDER)` -> **`ADMIN` only** (`L250`) | Strict `is_authenticated is not True` / `is_active is not True` (`L216, L226`); non-dict `restrictions` fails closed via `_check_restriction_value` -> `ACCESS_DENIED` + `PermissionDenied` (`L250–266`); `CO_FOUNDER` hits invalid-role denial (`L268–275`). |
| `enforce_cofounder_restriction` | `278–317` | Wrapper delegating to `enforce_permission` | Strict `is_authenticated is not True` / `is_active is not True` (`L290–295`). |
| `IsFounderUser` | `320–346` | `role == FOUNDER` (preserved) | Strict `is_authenticated is True` / `is_active is True` (`L326–331`). |
| `CanPermanentlyDeleteRecords` | `349–384` | `role == FOUNDER` (preserved) | Strict `is_authenticated is not True` / `is_active is not True` (`L361–367`). |
| `IsStudioPermission` *(+ `CanDeleteProjects`, `CanRestoreProjects`, `CanManageFinance`, `CanDeleteFinance`, `CanEditSettings`, `BaseCoFounderRestrictionPermission`)* | `387–514` | `(ADMIN, CO_FOUNDER)` -> **`ADMIN` only** (`L453`) | Strict boolean active/auth check (`L410–415`); non-dict `restrictions` fails closed without `AttributeError` (`L454–456`); `CO_FOUNDER` & invalid roles record `ACCESS_DENIED` and return `False` (`L471–483`). |
| `RequireActionPermission` | `516–597` | `(ADMIN, CO_FOUNDER)` -> **`ADMIN` only** (`L572`) | Strict boolean active/auth check (`L545–550`); non-dict `restrictions` fails closed via `_check_restriction_value` (`L573–575`); `CO_FOUNDER` records `ACCESS_DENIED` and returns `False` (`L587–597`). |
| `IsStudioOrClientScoped` | `600–680` | `(ADMIN, CO_FOUNDER)` -> **`ADMIN` only** (`L631`) | Strict boolean active/auth check (`L622–627`); non-dict `restrictions` fails closed (`L637–639`); `CLIENT` active-profile & `client_allowed_methods` isolation preserved (`L651–670`); `CO_FOUNDER` records `ACCESS_DENIED` and returns `False` (`L672–680`). |
| `IsStudioStaff` | `702–727` | `(FOUNDER, ADMIN, CO_FOUNDER)` -> **`(FOUNDER, ADMIN)` only** (`L724`) | Strict boolean active/auth check (`L711–717`); `CO_FOUNDER` denied (`L727`). |
| `IsAdminOrClientReadOnly` | `730–768` | `(FOUNDER, ADMIN, CO_FOUNDER)` -> **`(FOUNDER, ADMIN)` only** (`L749`) | Strict boolean active/auth check (`L740–747`); `CLIENT` safe-method scoping preserved (`L752–766`); `CO_FOUNDER` denied (`L768`). |
| `scope_queryset_for_user` | `771–801` | `(FOUNDER, ADMIN, CO_FOUNDER)` -> **`(FOUNDER, ADMIN)` only** (`L790`) | Strict boolean active/auth check (`L781–787`); `CLIENT` isolation preserved (`L793–799`); `CO_FOUNDER` returns `queryset.none()` (`L801`). |

*(Note: `IsAdminUser` at `L683–699` checks `bool(user.is_staff)` for generic staff gating while granular permission classes enforce `role` and canonical permissions; left untouched to preserve documented unit contract.)*

---

## 4. Before/After `CO_FOUNDER` & Malformed `restrictions` Behavior

- **`CO_FOUNDER` Behavior:**
  - **Before:** Any `UserRole.CO_FOUNDER` row holding canonical keys in `restrictions` (or accessing `IsStudioStaff`, `IsAdminOrClientReadOnly`, `scope_queryset_for_user`) inherited active `ADMIN` permissions or staff queryset access in `apps/core/permissions.py`.
  - **After:** Every generic helper (`has_studio_permission`, `enforce_permission`, `enforce_founder_only`, `enforce_cofounder_restriction`, `scope_queryset_for_user`) and every role-aware DRF permission class (`IsStudioPermission`, `RequireActionPermission`, `IsStudioOrClientScoped`, `IsStudioStaff`, `IsAdminOrClientReadOnly`, `IsFounderUser`, `CanPermanentlyDeleteRecords`) strictly denies `UserRole.CO_FOUNDER`, even if all `56` canonical permissions and `is_superuser=True` are set.
- **Malformed `restrictions` Behavior:**
  - **Before:** Calling `.get(...)` after `getattr(user, "restrictions", None) or {}` raised `AttributeError` whenever `restrictions` held non-dict JSON types (`[]`, `"str"`, `123`, `True`).
  - **After:** `_check_restriction_value()` and `has_studio_permission()` validate `isinstance(restrictions, dict)` before calling `.get()`, returning `False` cleanly (and triggering standard `ACCESS_DENIED` / `PermissionDenied` handling in guards/views without unhandled exceptions).

---

## 5. Tests Added & Verification Results (Post-Final-Edit)

- **New Regression Suite ([apps/core/test_permission_consistency.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/test_permission_consistency.py)) — `6 / 6` Passing:**
  1. `test_01_and_02_cofounder_denied_by_all_generic_helpers_and_drf_classes` — `CO_FOUNDER` with all 56 permissions + `is_superuser=True` denied across all generic helpers, DRF permission classes, `/api/projects/`, `/api/settings/`, and `/api/clients/`.
  2. `test_03_and_04_and_08_admin_permissions_and_superuser_non_bypass` — Active permitted `ADMIN` allowed; `ADMIN` with `is_superuser=True`, `False` canonical key, or legacy key only (`can_manage_finance`, `can_edit_settings`) denied.
  3. `test_05_malformed_restrictions_fail_closed_without_attribute_error` — Both persisted DB `User` rows and `SimpleNamespace(is_superuser=True)` stubs with `None`, `[]`, `["projects.view"]`, `"projects.view"`, `123`, `True`, `False`, `{"projects.view": 1}`, `{"projects.view": "true"}`, and `{"projects.view": None}` fail closed without `AttributeError`.
  4. `test_06_anonymous_inactive_and_truthy_non_bool_users_denied` — `None`, `AnonymousUser()`, deactivated `FOUNDER` (DB row), inactive `ADMIN`, non-bool truthy `is_authenticated=1` / `is_active="yes"`, and invalid roles denied everywhere.
  5. `test_07_client_scoped_isolation_preserved` — `CLIENT` denied studio actions even with `is_superuser=True`, retains `SAFE_METHODS` portal reads (`GET /api/projects/`), and `scope_queryset_for_user` filters strictly to linked `client_id`.
  6. `test_09_founder_permissions_and_founder_protection_intact` — Active `FOUNDER` passes all helpers, DRF classes, and `scope_queryset_for_user`, while `PATCH`/`DELETE /api/users/<founder_2>/` cannot demote or delete the second Founder.
- **Verification Commands Executed After Final Edit:**
  - `.\venv\Scripts\python.exe manage.py check` -> **`System check identified no issues (0 silenced).`**
  - `.\venv\Scripts\python.exe manage.py makemigrations --check --dry-run` -> **`No changes detected`**
  - `.\venv\Scripts\python.exe manage.py test apps.core --verbosity=2` -> **`Ran 11 tests in 96.087s — OK`** (`11` passed, `0` failed, `0` skipped)
  - `.\venv\Scripts\python.exe manage.py test apps --verbosity=2` -> **`Found 1048 test(s).`** / **`Ran 1048 tests in 3956.227s — OK`** (`1,048` passed, `0` failed, `0` errors, `0` skipped across all modules including `apps.dashboard`, `apps.accounts`, `apps.clients`, `apps.projects`, and `apps.core`)

---

## 6. Preservation & Unmodified Subsystems Verification

Verified directly read-only after test completion:

- **Migrations & Schema:** Zero migrations created, modified, or executed (`makemigrations --check --dry-run`: `No changes detected`).
- **`db.sqlite3` File & Live Records Untouched:** `LastWriteTime` `12/3/2026 12:52:26 PM` (`1,941,504` bytes); `User.objects.count()` = `9` (`2` active `FOUNDER`s IDs `4` & `34`, `4` inactive `ADMIN`s IDs `1/2/3/11`, `3` active `CLIENT`s IDs `37/51/52`); `AuditLog.objects.count()` = `1358`; `Client.objects.count()` = `4`.
- **Frontend (`frontend_code/`):** Zero files created, modified, or deleted.
- **`AuditLog` Implementation ([apps/audit/models.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/audit/models.py)):** Unmodified (`LastWriteTime` `12/3/2026 3:14:55 PM`).
- **Founder-Slot Concurrency ([apps/accounts/managers.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/managers.py)):** Unmodified (`LastWriteTime` `12/3/2026 3:34:15 PM`).
- **Finance Hardening Selectors ([apps/dashboard/selectors.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/selectors.py)):** Unmodified in this task.

---

## 7. Remaining System Risks (Out of Scope for This Targeted Remediation)

1. **`AuditLog` Raw-SQL DB Triggers Absent (`PARTIAL` on DB engine layer):** ORM and Django Admin mutations remain blocked; raw SQL queries against SQLite are not blocked by triggers due to the no-migration constraint.
2. **SQLite Multi-Process Founder-Slot Contention (`PARTIAL`):** `_FOUNDER_SLOT_LOCK` serializes in-process threads only; multi-process creation on SQLite relies on `unique_founder_slot_occupancy` + up to 5 `OperationalError` retries.
3. **`apps/accounts` Module Helpers Outside `apps/core/permissions.py`:** Consistent with the strict scope limit (`apps/core/permissions.py`), [apps/accounts/permissions.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/permissions.py) (`CanManageUsers`), [apps/accounts/selectors.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/selectors.py) (`list_users_for_actor`), and [apps/accounts/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/services.py#L483-L484) were not modified and still retain legacy `UserRole.CO_FOUNDER` / `or {}` branches (mitigated in practice by zero `CO_FOUNDER` rows in DB, creation blocking, and serializer dict validation).
4. **Lower-Level Dashboard Sub-Helpers:** `get_active_boq_value()`, `get_portfolio_revenue()`, and `get_business_alerts()` remain internal caller-gated helpers without a `user` argument.
