# AGARA ARCHITECT — FINAL ACCOUNTS AUTHORIZATION READ-ONLY AUDIT

**Document ID:** `ARCHIFLOW-AUTH-ACCOUNTS-READONLY-001`  
**Project:** Agara Architect / ArchiFlow (Django Backend)  
**Date:** 04 December 2026  
**Audit Scope:** Strict Read-Only Audit of `apps/accounts/` Authorization Layer & Backend-Wide `CO_FOUNDER` / `restrictions` / Legacy Key References  
**Baseline Report:** [AUTHORIZATION_CORE_PERMISSION_CONSISTENCY_REPORT.md](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/docs/AUTHORIZATION_CORE_PERMISSION_CONSISTENCY_REPORT.md) (`ARCHIFLOW-AUTH-CORE-CONSIST-001`)  

---

## 1. Executive Verdict

### Overall Accounts Layer Authorization Verdict: **`PARTIAL`**

While **all active HTTP API endpoints comply with the approved Two-Founder / Admin / Client architecture on the current database state** (`db.sqlite3` has `0` `CO_FOUNDER` rows, `CO_FOUNDER` creation/assignment is blocked across serializers/services/Django Admin, and DRF serializers reject non-dict `restrictions`), the `apps/accounts/` Python authorization layer itself **does not merit an unconditional `PASS`** due to two verified consistency and fail-closed gaps remaining inside `apps/accounts/permissions.py`, `apps/accounts/selectors.py`, and `apps/accounts/services.py`:

1. **Remaining `UserRole.CO_FOUNDER` Authorization Branches (`PARTIAL` — blocked at creation, reachable via legacy/direct DB row):**
   - `CanManageUsers` ([apps/accounts/permissions.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/permissions.py#L75-L197)), `list_users_for_actor()` ([apps/accounts/selectors.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/selectors.py#L26-L31)), and `update_user_account()` ([apps/accounts/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/services.py#L483-L501)) still permit `UserRole.CO_FOUNDER` in Admin-equivalent branches (`GET /api/users/` with `users.view`, `GET /api/users/<pk>/` on Admin/Client with `users.view`, self `PATCH` of name/password).
   - **Why mitigated in practice:** Serializer (`UserCreateSerializer:156`, `UserUpdateSerializer:312`), service (`create_user_account:353`, `update_user_account:473`), and Django Admin (`UserAdmin.save_model:111-116`) block new `CO_FOUNDER` creation/assignment, and `db.sqlite3` contains zero `CO_FOUNDER` accounts.
2. **Unchecked Non-Dict `restrictions` & Service Validation Gap (`PARTIAL` — `AttributeError` crash risk if malformed DB/service value exists):**
   - `CanManageUsers` (`permissions.py:87, 92, 158, 172`) and `list_users_for_actor()` (`selectors.py:27-28`) use `or {}` then call `.get("users.view")` without checking `isinstance(restrictions, dict)`. Non-dict values (`[]`, `"str"`, `123`, `True`) raise `AttributeError` (`HTTP 500`) instead of failing closed.
   - `create_user_account()` (`services.py:346`) and `update_user_account()` (`services.py:508-544`) do not validate that `restrictions` is a `dict` of canonical keys with boolean values (validation currently happens only in `UserCreateSerializer` / `UserUpdateSerializer` at the HTTP layer), leaving direct Python service callers able to persist malformed `restrictions`.

---

## 2. Approved Architecture Compliance Matrix (Founder / Admin / Client / Legacy `CO_FOUNDER`)

| Rule # | Approved Requirement | Endpoint / Path Status | Direct Python Service / Selector Status | Notes & Evidence |
| :---: | :--- | :---: | :---: | :--- |
| **1** | Exactly two `FOUNDER` accounts, both canonical role | **`PASS`** | **`PASS`** | Live `db.sqlite3` has ID `4` (`slot=1`) & ID `34` (`slot=2`); API/Admin/manager/DB constraints cap Founders at `[1, 2]`. |
| **2** | No separate `CO_FOUNDER` permission tier | **`PARTIAL`** | **`FAIL`** | Blocked from creation (`serializers.py:156, 312`; `services.py:353, 473`; `admin.py:111-116`) and zero DB rows exist, **but** `CanManageUsers`, `list_users_for_actor`, and `update_user_account` still grant `CO_FOUNDER` `users.view` & self-update parity with `ADMIN`. |
| **3** | Founders cannot modify, deactivate, delete, or demote each other | **`PASS`** | **`PASS`** | Enforced in `UserUpdateSerializer:286-305`, `update_user_account:439-466`, `activate_user_account:592-594`, `deactivate_user_account:647-662`, `permanent_delete_user_account:721-735`, and `UserAdmin:67-135`. |
| **4** | Only Founders create and manage Admin accounts | **`PASS`** | **`PASS`** | `POST /api/users/`, `PATCH /api/users/<other_pk>/`, `POST /activate/`, `POST /deactivate/`, and `DELETE` are strictly active-Founder-only in `CanManageUsers`, serializers, and `accounts/services.py`. |
| **5** | Only Founders create, activate, deactivate, and manage Client accounts | **`PASS`** | **`PASS`** | Enforced on `/api/users/` (`CanManageUsers` + `services.py`), `/api/clients/<id>/account/*` (`core.permissions.IsFounderUser` + `services.py`), `/api/clients/` & `/api/projects/` nested account flows (`create_user_account`). |
| **6** | Admin permissions explicit & default-deny; malformed `restrictions` fail closed | **`PARTIAL`** | **`PARTIAL`** | Explicit `is True` check enforced in `CanManageUsers` & `list_users_for_actor`, and HTTP serializers validate dict+bool+canonical keys; **however**, missing `isinstance(..., dict)` check in `CanManageUsers`/`list_users_for_actor` and absent dict validation in `accounts/services.py`. |
| **7** | Admin cannot manage other Admin or Founder accounts | **`PASS`** | **`PASS`** | `CanManageUsers.has_object_permission` (`L139-195`), `UserUpdateSerializer:317-334`, and `update_user_account:483-501` restrict non-Founders to self `first_name`/`last_name`/`password` only. |
| **8** | Client can access only permitted own project info (and 0 user-mgmt access) | **`PASS`** | **`PASS`** | `CanManageUsers:61-70` (`403` + `ACCESS_DENIED`), `list_users_for_actor:32-33` (`.none()`), and service guards (`services.py:357, 478, 596, 664, 717`) deny Clients completely. |
| **9** | Permanent deletion is Founder-only | **`PASS`** | **`PASS`** | `CanManageUsers` (`L76-85, 128-137`), `permanent_delete_user_account` (`L717-719`), `UserAdmin:77-88, 124-135`, and `core.permissions.CanPermanentlyDeleteRecords` / `enforce_founder_only` strictly enforce `UserRole.FOUNDER`. |
| **10** | `is_superuser` / `is_staff` alone cannot bypass application authorization | **`PASS`** | **`PASS`** | All `accounts` permission classes, selectors, services, and `core/permissions.py` evaluate `user.role` & `user.restrictions`, ignoring `is_superuser`/`is_staff` except `UserAdmin` (Django Admin staff gating) and legacy `core.permissions.IsAdminUser`. |

---

## 3. Accounts Permission, Selector, View, Serializer & Service Audit

### 3.1 `CanManageUsers` — [apps/accounts/permissions.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/permissions.py#L38-L199)
- **Listing (`GET /api/users/`, `L91-102`):**
  - Active `FOUNDER`: allowed (`L72-73`).
  - Active `CLIENT`: denied `403` + `ACCESS_DENIED` log (`L61-70`).
  - Active `ADMIN` **and `CO_FOUNDER`** (`L75`): checks `restrictions = getattr(user, "restrictions", None) or {}` (`L87`) and `restrictions.get("users.view") is True` (`L92`).
  - **Findings:**
    - **`FAIL` (`L75`, `L127`):** `UserRole.CO_FOUNDER` is included alongside `UserRole.ADMIN`, allowing a legacy `CO_FOUNDER` with `users.view=True` to list/retrieve non-Founder operational users and self-update profile fields (`L185-186`).
    - **`PARTIAL` (`L87`, `L158`):** Missing `isinstance(restrictions, dict)` validation before `.get("users.view")` (`L92, L172`); non-dict `restrictions` causes `AttributeError` (`HTTP 500`) instead of returning `False` (`403`).
    - **`PASS` (Method Checks):** `POST /api/users/` (`L104-113`), `DELETE /api/users/<pk>/` (`L76-85, 128-137`), `POST /activate/|/deactivate/` (`L160-169`), `PATCH/PUT /api/users/<other_pk>/` (`L139-156, 184-195`) are all denied for non-Founders with `ACCESS_DENIED` or `FOUNDER_PROTECTION_BLOCKED`.
- **Unused Duplicate Class `IsFounderUser` (`apps/accounts/permissions.py:28-35`):**
  - `accounts.permissions.IsFounderUser` uses truthy `bool(user and user.is_authenticated and user.is_active and user.role == UserRole.FOUNDER)` without `ACCESS_DENIED` logging, unlike `apps/core/permissions.py:320` (`IsFounderUser`, used by `apps/clients/views.py`). Not wired to any view; minor cleanup candidate.

### 3.2 `list_users_for_actor` — [apps/accounts/selectors.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/selectors.py#L13-L59)
- **Authorization & Visibility Logic (`L21-34`):**
  - Unauthenticated/inactive -> `User.objects.none()` (`L21-22`).
  - `FOUNDER` -> `User.objects.all()` (`L24-25`).
  - **`ADMIN` or `CO_FOUNDER` (`L26`):** `restrictions = actor.restrictions or {}` (`L27`); if `restrictions.get("users.view") is True` (`L28`), returns `User.objects.filter(role__in=[UserRole.ADMIN, UserRole.CLIENT])` (`L29`), hiding `FOUNDER` and `CO_FOUNDER` rows cleanly; otherwise `.none()`.
  - `CLIENT` / other roles -> `.none()` (`L32-33`).
- **Findings:**
  - **`FAIL` (`L26`):** `CO_FOUNDER` still granted `users.view` directory visibility alongside `ADMIN`. *(Wait: mitigated over HTTP by `CO_FOUNDER` creation ban + zero DB rows.)*
  - **`PARTIAL` (`L27-28`):** Missing `isinstance(restrictions, dict)` guard causes `AttributeError` if non-dict `restrictions` is present on `actor`.
  - **`PASS` (`L29, L37-38`):** `role` query filter runs after `role__in=[ADMIN, CLIENT]`, preventing `?role=founder` enumeration by Admins.

### 3.3 Account Services — [apps/accounts/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/services.py#L320-L780)
- **Actor Validation (`_enforce_active_authenticated_actor`, `L320-328`):**
  - Invoked at entry of `create_user_account` (`L338`), `update_user_account` (`L435`), `activate_user_account` (`L589`), `deactivate_user_account` (`L643`), and `permanent_delete_user_account` (`L714`). Rejects `None`, unauthenticated, and inactive actors with `PrivilegeEscalationError` + `ACCESS_DENIED`.
- **Role / Privilege Enforcement Verification:**
  - `create_user_account` (`L330-427`): rejects `role=FOUNDER` (`L349-351`), rejects `role=CO_FOUNDER` (`L353-355`), rejects `CLIENT` (`L357-359`), rejects non-`FOUNDER` actors (`L361-363`). Enforces Client link invariants (`L372-379`).
  - `update_user_account` (`L430-581`): enforces cross-Founder and Founder self-immutability (`L439-466`), blocks promotion to `FOUNDER`/`CO_FOUNDER` (`L469-475`), denies `CLIENT` (`L478-480`). **At `L483`**: still handles `UserRole.CO_FOUNDER` in `if actor.role in (UserRole.ADMIN, UserRole.CO_FOUNDER):` (allowing self-update of `first_name`/`last_name`/`password` only, while blocking other users/roles/restrictions/email/active/client changes, and rejecting unknown roles at `L502-504`).
  - `activate_user_account` (`L584-634`) & `deactivate_user_account` (`L637-704`) & `permanent_delete_user_account` (`L707-780`): all strictly require `actor.role == UserRole.FOUNDER` (`L599, L667, L717`) and protect Founders from mutual or sole-Founder deactivation/deletion.
- **Malformed Restrictions Gap at Service Boundary (`create_user_account:346`, `update_user_account:508-544`):**
  - `UserCreateSerializer.validate_restrictions` (`serializers.py:111-127`) and `UserUpdateSerializer.validate_restrictions` (`serializers.py:215-230`) validate that `restrictions` is `dict` with `type(val) is bool` and `key in CANONICAL_PERMISSIONS`.
  - **Finding (`PARTIAL`):** `create_user_account` (`L346`) and `update_user_account` (`L508-544`) omit that validation at the service layer (`SUPPORTED_RESTRICTION_KEYS` imported at `L14` is unused), so direct Python callers outside DRF serializers could save non-dict or non-canonical values into `User.restrictions`.

### 3.4 API Views & Serializers — [apps/accounts/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/views.py#L177-L465) & [serializers.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/serializers.py#L70-L349)
- `UserListCreateView` (`L177-250`), `UserDetailView` (`L253-377`), `UserActivateView` (`L380-421`), and `UserDeactivateView` (`L424-465`) all use `[IsAuthenticated, CanManageUsers]` and call `self.check_object_permissions(request, user)` on every detail/toggle path.
- `ClientAccountCreateView`, `ClientAccountActivateView`, `ClientAccountDeactivateView` ([apps/clients/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/views.py#L373-L522)) enforce `[IsAuthenticated, IsFounderUser]` (from `apps/core/permissions.py:320`) and delegate to `create_client_account`, `activate_user_account`, and `deactivate_user_account`.
- *(Minor informational observation: on `UserDetailView.get/patch` & `UserActivateView`/`UserDeactivateView`, `get_user_by_id(pk) is None` returns `404` before `check_object_permissions` runs, whereas `DELETE` checks `CanManageUsers.has_permission` at `L76` and returns `403` first. Not a privilege escalation.)*

---

## 4. Complete Backend Search Inventory (`CO_FOUNDER`, `"co_founder"`, `restrictions`, Legacy Keys)

### 4.1 Confirmed Authorization Consistency Gaps (Non-Trivial — `apps/accounts/`)
1. `apps/accounts/permissions.py:75, 127` (`CanManageUsers`) — `UserRole.CO_FOUNDER` accepted alongside `UserRole.ADMIN`.
2. `apps/accounts/permissions.py:87, 92, 158, 172` (`CanManageUsers`) — `restrictions or {}` without `isinstance(..., dict)` check before `.get("users.view")`.
3. `apps/accounts/permissions.py:139-156` & `apps/accounts/services.py:484-486` — treats `UserRole.CO_FOUNDER` target/actor under Admin/Co-Founder messaging branch.
4. `apps/accounts/selectors.py:26-28` (`list_users_for_actor`) — `UserRole.CO_FOUNDER` accepted alongside `UserRole.ADMIN`, and `actor.restrictions or {}` lacks `isinstance(..., dict)` check before `.get("users.view")`.
5. `apps/accounts/services.py:483` (`update_user_account`) — `UserRole.CO_FOUNDER` permitted self-update instead of falling into invalid/unauthorized role denial (`L502-504`).
6. `apps/accounts/services.py:346, 508-544` (`create_user_account`, `update_user_account`) — no service-level validation rejecting non-dict, non-bool, or non-canonical `restrictions` (also leaves `SUPPORTED_RESTRICTION_KEYS` at `L14` unused).

### 4.2 Safe / Harmless / Defensive / Historical References (Verified Safe)
- **Schema / Role Creation Bans (Intentional Safeguards):**
  - `apps/accounts/models.py:9, 24`: `UserRole.CO_FOUNDER` kept on choice enum strictly to preserve DB schema without running migrations.
  - `apps/accounts/serializers.py:156, 312`, `apps/accounts/services.py:353, 473`, `apps/accounts/admin.py:111-116`: explicitly block creating or assigning `CO_FOUNDER` across DRF API, services, and Django Admin.
  - `apps/accounts/services.py:65`: `ROLE_FLAGS[UserRole.CO_FOUNDER]` unreachable because creation/assignment is blocked.
- **Core / Dashboard / Projects / Clients / Config Authorization (Hardened):**
  - `apps/core/permissions.py:86-95` (`LEGACY_RESTRICTION_MAP` maps legacy keys strictly onto canonical keys when invoked by wrapper names, **never** accepting legacy keys inside `user.restrictions` as grants; verified zero `CO_FOUNDER` branches remain anywhere in `apps/core/permissions.py`, and `_check_restriction_value` checks `isinstance(restrictions, dict)` at `L136`).
  - `apps/dashboard/selectors.py:99-121` (`has_finance_access` rejects `CO_FOUNDER` and checks `isinstance(restrictions, dict)` at `L117`).
  - `apps/projects/services.py:811, 834, 890, 913, 966, 991`: passes `legacy_cofounder_key="can_manage_finance"` to `core.permissions.enforce_permission()`, which ignores that parameter (`core/permissions.py:207-275`) and evaluates only `"finance.create"` / `"finance.update"`.
  - `apps/clients/views.py:304`: docstring comment mentioning `Co-Founder` (view uses `RequireActionPermission`, which denies `CO_FOUNDER`).
  - `config/` & `integrations/`: `Select-String` returned zero matches.
- **Test Files Only:**
  - `apps/accounts/tests.py`, `test_cofounder_restrictions.py`, `test_targeted_remediation.py`, `test_user_management.py`, `test_phase_b1.py`, `apps/clients/test_client_accounts.py`, `test_communications.py`, `apps/core/test_permission_consistency.py`, `apps/dashboard/test_finance_authorization_hardening.py`, `apps/projects/tests.py`, `test_client_portal_integration.py`, `test_queries.py`.
- **Live Database Verification (Read-Only):**
  - `db.sqlite3` contains **9 `User` rows**: ID `4` (`founder`, `slot=1`, active), ID `34` (`founder`, `slot=2`, active), IDs `1, 2, 3, 11` (`admin`, `restrictions={}`, inactive), IDs `37, 51, 52` (`client`, `restrictions={}`, active). **Zero `co_founder` rows and zero malformed `restrictions`.**

---

## 5. Recommended Minimal Remediation (For Next Implementation Phase — Not Applied Here)

If full accounts-layer parity with `apps/core/permissions.py` and `apps/dashboard/selectors.py` is desired:
1. **`apps/accounts/permissions.py` (`CanManageUsers`):**
   - Replace `UserRole.ADMIN, UserRole.CO_FOUNDER` (`L75, L127`) with `user.role == UserRole.ADMIN`, remove `CO_FOUNDER` branch parity at `L139-156`, and guard `restrictions = getattr(user, "restrictions", None)` with `if not isinstance(restrictions, dict):` (`L87, L158`) + strict boolean `is True` on `is_authenticated`/`is_active` (`L58, L121`).
2. **`apps/accounts/selectors.py` (`list_users_for_actor`):**
   - Replace `elif actor.role in (UserRole.ADMIN, UserRole.CO_FOUNDER):` (`L26`) with `elif actor.role == UserRole.ADMIN:`, check `isinstance(actor.restrictions, dict)` before `.get("users.view")` (`L27-28`), and use strict boolean `is True` checks at `L21`.
3. **`apps/accounts/services.py` (`create_user_account`, `update_user_account`):**
   - Replace `if actor.role in (UserRole.ADMIN, UserRole.CO_FOUNDER):` (`L483`) with `if actor.role == UserRole.ADMIN:` (removing `CO_FOUNDER` self-update inheritance so deprecated `CO_FOUNDER` hits `L502-504`).
   - Enforce `isinstance(restrictions, dict)`, boolean value check, and `CANONICAL_PERMISSIONS` membership inside `create_user_account` (`L346`) and `update_user_account` (`L508-544`) so direct service callers cannot persist malformed or legacy `restrictions`.
4. **Tests:** Migrate `apps/accounts/test_user_management.py` legacy `test_cofounder_without_permission_cannot_list_users` / `test_cofounder_cannot_permanently_delete_users` if needed and add accounts-layer `CO_FOUNDER` + malformed `restrictions` fail-closed tests.

---

## 6. Remaining Infrastructure Limitations (Unchanged)

1. **`AuditLog` Raw-SQL Immutability (`PARTIAL` on DB engine layer):** ORM and Django Admin mutations remain blocked in [apps/audit/models.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/audit/models.py) and [apps/audit/admin.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/audit/admin.py); SQLite DB-level triggers remain absent under the no-migration rule.
2. **SQLite Multi-Process Founder-Slot Contention (`PARTIAL`):** [apps/accounts/managers.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/managers.py) `_FOUNDER_SLOT_LOCK` serializes threads in-process; cross-process SQLite concurrency relies on DB `unique_founder_slot_occupancy` + up to 5 `OperationalError` retries.
