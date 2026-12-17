# AGARA ARCHITECT — TARGETED ACCOUNTS AUTHORIZATION REMEDIATION REPORT

**Document ID:** `ARCHIFLOW-AUTH-ACCOUNTS-REM-001`  
**Project:** Agara Architect / ArchiFlow (Django Backend)  
**Date:** 04 December 2026  
**Baseline Audit:** [AUTHORIZATION_ACCOUNTS_FINAL_READ_ONLY_AUDIT.md](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/docs/AUTHORIZATION_ACCOUNTS_FINAL_READ_ONLY_AUDIT.md) (`ARCHIFLOW-AUTH-ACCOUNTS-READONLY-001`)  
**Overall Verdict:** **`PASS`** *(Targeted accounts authorization remediation complete: deprecated `CO_FOUNDER` parity removed across `CanManageUsers`, `list_users_for_actor`, and `update_user_account`; defensive dict/bool validation enforced at permissions, selectors, and services; `1,053 / 1,053` backend tests pass)*

---

## 1. Objective & Scope

Implemented the minimal accounts-layer authorization fixes identified in `ARCHIFLOW-AUTH-ACCOUNTS-READONLY-001` within the strict permitted scope (`apps/accounts/permissions.py`, `apps/accounts/selectors.py`, `apps/accounts/services.py`, and directly relevant accounts authorization tests). No migrations, database records, frontend files, `AuditLog` immutability code, or Founder-slot concurrency locking code were modified.

---

## 2. Files Modified & Exact Changes

| File | Action | Exact Changes & Line References |
| :--- | :---: | :--- |
| [apps/accounts/permissions.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/permissions.py) | Modified | 1. Reused `_check_restriction_value` from `apps.core.permissions` (`L3`, `L102`, `L195`) so every `"users.view"` lookup verifies `isinstance(restrictions, dict)` and explicit `type(val) is bool and val is True` without `AttributeError`.<br>2. Tightened `IsFounderUser.has_permission` (`L35–40`), `CanManageUsers.has_permission` (`L63–68`), and `CanManageUsers.has_object_permission` (`L139–144`) to strict boolean `is True` identity checks on `is_authenticated` and `is_active`.<br>3. Removed `UserRole.CO_FOUNDER` from Admin actor branches in `CanManageUsers.has_permission` (`L96`: `if role == UserRole.ADMIN:`) and `CanManageUsers.has_object_permission` (`L150`: `if role == UserRole.ADMIN:`).<br>4. Preserved non-Founder `DELETE` blocking (`L85–94`) and target protection against `obj.role in (UserRole.FOUNDER, UserRole.CO_FOUNDER)` (`L162–179`); deprecated `CO_FOUNDER` and invalid/missing roles now fall through to `ACCESS_DENIED` + `403` (`L127–135`, `L222–230`). |
| [apps/accounts/selectors.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/selectors.py) | Modified | 1. Reused `_check_restriction_value` from `apps.core.permissions` (`L3`, `L33–35`) inside `list_users_for_actor()`.<br>2. Enforced strict boolean `is True` on `is_authenticated` and `is_active` (`L22–27`).<br>3. Removed `UserRole.CO_FOUNDER` from `list_users_for_actor` (`L32`: `elif actor_role == UserRole.ADMIN:`), so deprecated `CO_FOUNDER` returns `User.objects.none()` (`L38–39`). |
| [apps/accounts/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/services.py) | Modified | 1. Replaced unused `SUPPORTED_RESTRICTION_KEYS` import with `CANONICAL_PERMISSIONS` (`L14`).<br>2. Tightened `_enforce_active_authenticated_actor` (`L322–327`) to `is not True` boolean checks.<br>3. Added `_validate_restrictions_payload(restrictions)` (`L330–343`) validating `isinstance(restrictions, dict)`, canonical keys in `CANONICAL_PERMISSIONS`, and strict `type(val) is bool`.<br>4. Enforced `_validate_restrictions_payload` independently of DRF serializers in `create_user_account()` (`L380–384`) and `update_user_account()` (`L524–529`, `L560–561`) prior to DB persistence.<br>5. Removed `UserRole.CO_FOUNDER` self-update parity in `update_user_account()` (`L498`: `if actor.role == UserRole.ADMIN:`), causing `CO_FOUNDER` actors to fail closed with `PrivilegeEscalationError` (`L517–519`). Preserved `UserRole.CO_FOUNDER` choice on `UserRole` (`models.py`) to avoid schema migrations. |
| [apps/accounts/test_accounts_authorization_remediation.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/test_accounts_authorization_remediation.py) | Added | New `AccountsAuthorizationRemediationTestCase` (`5` tests, `L31–263`) covering all required scenarios. |
| [apps/accounts/test_cofounder_restrictions.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/test_cofounder_restrictions.py#L996-L1030) | Modified | Updated `test_unknown_boolean_key_does_not_grant_permissions` to assert both canonical `ADMIN` denial (with `"founder"` error message) and deprecated `CO_FOUNDER` denial (`403`) on `POST /api/users/`. |
| [docs/AUTHORIZATION_ACCOUNTS_REMEDIATION_REPORT.md](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/docs/AUTHORIZATION_ACCOUNTS_REMEDIATION_REPORT.md) | Added | This remediation report. |

---

## 3. Tests Added & Verification Results (Post-Final-Edit)

### 3.1 Regression Coverage ([apps/accounts/test_accounts_authorization_remediation.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/test_accounts_authorization_remediation.py))
1. `test_legacy_cofounder_denied_user_listing_and_self_update` — Verifies `CO_FOUNDER` with `users.view=True` + `is_superuser=True` is denied across `list_users_for_actor()`, `GET /api/users/`, `GET /api/users/<pk>/`, `PATCH /api/users/<self>/`, `update_user_account()`, and `CanManageUsers`.
2. `test_admin_users_view_grant_and_deny` — Verifies `ADMIN` without `users.view` is denied listing/detail (`403` / `.none()`), and `ADMIN` with `users.view=True` sees Admin & Client users while excluding Founder and `CO_FOUNDER`.
3. `test_malformed_and_non_bool_restrictions_fail_closed_in_permissions_and_selectors` — Verifies persisted DB rows and `SimpleNamespace` stubs with `None`, `[]`, `["users.view"]`, `"users.view"`, `123`, `True`, `False`, `{"users.view": 1}`, `{"users.view": "true"}`, `{"users.view": None}`, and `{"can_manage_users": True}` fail closed (`403` / `.none()`) without `AttributeError` or `HTTP 500`.
4. `test_service_layer_rejects_malformed_non_bool_and_unknown_or_legacy_restrictions` — Verifies direct Python calls to `create_user_account()` and `update_user_account()` raise `UserManagementError` and write zero DB changes when given non-dicts, non-bools, unknown keys, or legacy keys (`can_manage_users`, `can_manage_finance`).
5. `test_founder_protection_and_client_isolation_intact` — Verifies Founder mutual update/deactivate/delete protection and Client denials on `/api/users/`, `/api/clients/<id>/account/deactivate/`, and `list_users_for_actor()`.

### 3.2 Executed Verification Commands
- **Focused Accounts Authorization Suite (133 tests, pre-last-test-tweak):**
  - `.\venv\Scripts\python.exe manage.py test apps.accounts.test_accounts_authorization_remediation apps.accounts.test_user_management apps.accounts.test_targeted_remediation apps.accounts.test_two_founder_admin_permissions apps.accounts.test_phase1_p0_remediation apps.accounts.test_phase2_p1_hardening --verbosity=2` -> **`Ran 133 tests in 646.441s — OK`**
- **Updated Regression Case Check:**
  - `.\venv\Scripts\python.exe manage.py test apps.accounts.test_cofounder_restrictions.SecurityAndInvariantsTestCase.test_unknown_boolean_key_does_not_grant_permissions --verbosity=2` -> **`Ran 1 test in 20.525s — OK`**
- **Full Backend Test Suite (Executed Post-Final-Edit):**
  - `.\venv\Scripts\python.exe manage.py test apps --verbosity=2` -> **`Found 1053 test(s).`** / **`Ran 1053 tests in 3816.025s — OK`** (`1,053` passed, `0` failed, `0` errors, `0` skipped)
- **Django System Check (Executed Post-Final-Edit):**
  - `.\venv\Scripts\python.exe manage.py check` -> **`System check identified no issues (0 silenced).`**
- **Django Migrations Check (Executed Post-Final-Edit):**
  - `.\venv\Scripts\python.exe manage.py makemigrations --check` -> **`No changes detected`**

---

## 4. Database, Frontend & Out-of-Scope File Preservation

Verified directly read-only after final edits and test execution:

- **Database Records (`db.sqlite3` untouched, `LastWriteTime` `12/3/2026 12:52:26 PM`, `1,941,504` bytes):**
  - `User.objects.count()` = `9`: `2` active `founder` accounts (`ID 4` slot `1`, `ID 34` slot `2`), `4` inactive `admin` accounts (`IDs 1, 2, 3, 11`), `3` active `client` accounts (`IDs 37, 51, 52`), `restrictions={}` across all rows.
  - `AuditLog.objects.count()` = `1358`; `Client.objects.count()` = `4`.
- **Frontend (`frontend_code/`):** Zero files created, modified, or deleted (`0` files modified after `2026-12-03T18:00:00`).
- **Unmodified Sensitive Modules:** [apps/audit/models.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/audit/models.py) (`12/3/2026 3:14:55 PM`) and [apps/accounts/managers.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/managers.py) (`12/3/2026 3:34:15 PM`) were not modified.

---

## 5. Remaining Infrastructure Limitations (Out of Scope)

1. **`AuditLog` Raw-SQL Immutability:** ORM/Admin append-only protections remain intact; SQLite DB-level `BEFORE UPDATE` / `BEFORE DELETE` triggers remain absent due to the no-migration constraint.
2. **SQLite Multi-Process Founder-Slot Contention:** `_FOUNDER_SLOT_LOCK` serializes threads in-process; cross-process SQLite concurrency continues to rely on the `unique_founder_slot_occupancy` DB constraint plus `OperationalError` retry handling.
3. **Unused Duplicate Class & Historical Test Fixtures:** `apps/accounts/permissions.py` still contains unused `IsFounderUser` (`apps/clients/views.py` uses `core.permissions.IsFounderUser`), `apps/accounts/services.py` keeps `ROLE_FLAGS[UserRole.CO_FOUNDER]` alongside the DB-preserved `UserRole.CO_FOUNDER` enum choice, and `User.objects.filter(role=...)` queries without `update_user_account`/`create_user_account` validation would still require direct ORM access (out of scope for migrations/ORM hooks).
