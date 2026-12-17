# AGARA ARCHITECT — RISK-04 READ-ONLY SECURITY AUDIT: FOUNDER CONCURRENCY, ACCOUNT CREATION & MAXIMUM-TWO-FOUNDER INVARIANT

**Document ID:** `ARCHIFLOW-AUTH-RISK-04-AUDIT-001`  
**Date:** 05 December 2026  
**Baseline Reference:** [AUTHORIZATION_FINAL_SIGN_OFF_AUDIT.md](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/docs/AUTHORIZATION_FINAL_SIGN_OFF_AUDIT.md) (`RISK-04`)  
**Target Repository:** `c:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\Agara`  
**Audit Mode:** Strictly **READ-ONLY** (zero source files, migrations, tests, frontend files, or live database records were modified)

---

## 1. Executive Summary & Verdict: **`PARTIAL`**

The **maximum-two-Founder invariant (`<= 2` active/total `founder` rows in distinct slots `1` and `2`) IS strongly enforced at the SQLite database layer** (`valid_founder_slot_range`, `founder_role_slot_consistency`, and `unique_founder_slot_occupancy`) and survives concurrent threads, multiple worker processes, and direct ORM/SQL writes. In addition, all public/authenticated REST APIs (`POST /api/users/`, `PATCH/PUT/DELETE /api/users/<pk>/`, `/activate/`, `/deactivate/`, `/api/clients/`, `/api/projects/`) block Founder creation, promotion to Founder, cross-Founder tampering, and Founder self-demotion/deactivation/deletion.

However, the overall RISK-04 concurrency and error-handling posture is **`PARTIAL`** because:
1. **`UserManager._allocate_founder_user`** relies on a process-local `threading.RLock()` and a no-op `select_for_update()` on SQLite under default `DEFERRED` transactions and `DELETE` journal mode (`config/settings.py`), risking multi-process `SQLITE_BUSY` lock-upgrade failures, unhandled raw `IntegrityError` / `OperationalError`, and bypasses when `founder_slot` is explicitly passed or `User.objects.create()` is used directly.
2. **`UserAdmin.save_model`** performs an unlocked `count() >= 2` TOCTOU check and delegates to raw `super().save_model()` instead of `_allocate_founder_user()`, risking unhandled `IntegrityError` HTTP 500 errors under concurrent Django Admin Founder creation or omitted `founder_slot`.
3. **Account Services (`create_user_account` / `update_user_account`)** perform non-atomic uniqueness checks and unlocked read-modify-write saves without catching `IntegrityError` / `OperationalError`, risking unhandled HTTP 500s on concurrent user/client creation and lost updates / stale audit `old_value` snapshots on concurrent Founder self-updates.
4. **Existing concurrency test coverage (`FounderSlotConcurrencyTests`)** uses in-process threads serialized by `_FOUNDER_SLOT_LOCK`, leaving **multi-process SQLite concurrency**, savepoint fallback paths, retry exhaustion, and Admin/service race error mapping untested.

---

## 2. Exact Files Inspected (Line References)

| File | Exact Lines Inspected | Key Symbols / Purpose |
| :--- | :--- | :--- |
| [apps/accounts/models.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/models.py) | `L1-89` | `UserRole`, `FounderSlot`, `User`, `Meta.constraints` (`0004` + `0005`), `User.save()` |
| [apps/accounts/managers.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/managers.py) | `L1-95` | `_FOUNDER_SLOT_LOCK`, `UserManager._allocate_founder_user()`, `create_user()`, `create_superuser()` |
| [apps/accounts/migrations/0005_user_founder_slot_and_constraints.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/migrations/0005_user_founder_slot_and_constraints.py) | `L1-71` | `populate_founder_slots`, `valid_founder_slot_range`, `unique_founder_slot_occupancy`, `founder_role_slot_consistency` |
| [apps/accounts/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/views.py) | `L177-465` | `UserListCreateView`, `UserDetailView`, `UserActivateView`, `UserDeactivateView` |
| [apps/accounts/permissions.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/permissions.py) | `L28-230` | `IsFounderUser`, `CanManageUsers`, `_log_founder_block` |
| [apps/accounts/serializers.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/serializers.py) | `L24-349` | `UserSerializer`, `UserCreateSerializer`, `UserUpdateSerializer` |
| [apps/accounts/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/services.py) | `L63-85`, `L320-795` | `ROLE_FLAGS`, `create_user_account`, `update_user_account`, `activate_user_account`, `deactivate_user_account`, `permanent_delete_user_account` |
| [apps/accounts/admin.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/admin.py) | `L26-135` | `UserAdmin` (`get_readonly_fields`, `has_change_permission`, `has_delete_permission`, `save_model`, `delete_model`, `delete_queryset`) |
| [apps/accounts/urls.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/urls.py), [apps/accounts/user_urls.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/user_urls.py) | `L1-26`, `L1-16` | Auth and `/api/users/` URL routing |
| [apps/accounts/management/commands/create_admin.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/management/commands/create_admin.py) | `L1-28` | `manage.py create_admin` (calls `create_superuser`, defaults `role="admin"`) |
| [apps/core/seed/loaders.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/seed/loaders.py) | `L69-87` | `get_or_create_admin_user` (`seed_demo_data` helper) |
| [apps/clients/serializers.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/serializers.py), [apps/clients/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/services.py), [apps/clients/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/views.py) | `L225-315`, `L100-157`, `L385-430` | Client & Client-account creation flows |
| [apps/projects/serializers.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/serializers.py), [apps/projects/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/services.py) | `L470-528`, `L70-100` | Project-linked Client account creation flow |
| [config/settings.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/config/settings.py) | `L81-86` | SQLite `DATABASES["default"]` config (no `OPTIONS["transaction_mode"]`) |
| [apps/accounts/test_targeted_remediation.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/test_targeted_remediation.py) | `L683-746` | `FounderSlotConcurrencyTests` |
| [apps/accounts/test_two_founder_admin_permissions.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/test_two_founder_admin_permissions.py) | `L35-330` | `TwoFounderModelAndConstraintsTestCase`, `FounderMutualProtectionTestCase`, `AdminLifecycleAndAuthorityTestCase` |
| [apps/accounts/test_user_management.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/test_user_management.py) | `L295-360`, `L495-560`, `L720-920` | API Founder rejection, self-update, deactivation, and permanent-delete suites |
| `venv/Lib/site-packages/django/db/backends/{base/features.py,sqlite3/base.py,sqlite3/features.py}` | Verified read-only | `has_select_for_update = False`, SQLite `transaction_mode` (`None` -> `BEGIN`) |

---

## 3. Complete Founder Lifecycle Flow (`View -> Permission -> Serializer -> Service -> ORM -> DB`)

1. **API User Creation (`POST /api/users/`):**
   - `UserListCreateView.post` ([views.py:207-250](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/views.py#L207-L250)) -> `CanManageUsers.has_permission` ([permissions.py:114-123](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/permissions.py#L114-L123): only `FOUNDER` passes; `ADMIN`/`CLIENT` receive `403`).
   - `UserCreateSerializer.validate` ([serializers.py:152-157](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/serializers.py#L152-L157)): rejects `role == "founder"` (`400 Bad Request`) and `role == "co_founder"` (`400`). Notice `founder_slot` is not an accepted serializer field.
   - `create_user_account` ([services.py:346-442](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/services.py#L346-L442)): rejects `role == "founder"` (`FounderProtectionError`), `role == "co_founder"` (`PrivilegeEscalationError`), and non-Founder actors; creates `ADMIN`/`CLIENT` via `User(...).save()` with `founder_slot=None`.
2. **API User Update / Role Assignment / Self-Profile (`PATCH/PUT /api/users/<pk>/`):**
   - `UserDetailView.patch`/`put` ([views.py:273-332](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/views.py#L273-L332)) -> `CanManageUsers.has_object_permission` ([permissions.py:137-230](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/permissions.py#L137-L230)): blocks Admins targeting any Founder/Co-Founder (`403`, logged via `_log_founder_block`), blocks cross-user updates by non-Founders (`403`), permits `FOUNDER` through to serializer/service.
   - `UserUpdateSerializer.validate` ([serializers.py:278-348](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/serializers.py#L278-L348)): rejects `founder_slot`/`founderSlot`/`is_staff`/`is_superuser` in `initial_data`; blocks cross-Founder modifications; restricts Founder self-updates (`role`, `restrictions`, `is_active=False`, `email` rejected -> name/password only); blocks non-Founder promotion to `FOUNDER` or `CO_FOUNDER`.
   - `update_user_account` ([services.py:445-598](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/services.py#L445-L598)): duplicates these protections independently at the service layer before saving inside `transaction.atomic()`.
3. **API Activation / Deactivation / Permanent Delete (`POST /activate/`, `POST /deactivate/`, `DELETE /api/users/<pk>/`):**
   - `CanManageUsers` rejects all non-Founders (`403`).
   - `deactivate_user_account` ([services.py:664-679](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/services.py#L664-L679)) and `permanent_delete_user_account` ([services.py:738-752](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/services.py#L738-L752)) reject targeting self or the other Founder (`FounderProtectionError` -> `400`, logged as `FOUNDER_PROTECTION_BLOCKED`).
4. **Founder Slot Allocation Path (Internal / Programmatic Creation):**
   - `User.objects.create_user(email=..., role=UserRole.FOUNDER)` ([managers.py:64-81](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/managers.py#L64-L81)) routes to `_allocate_founder_user()` **only** when `role == "founder"` and `"founder_slot"` is omitted from `extra_fields`.

---

## 4. All Identified Founder Entry Points

| Entry Point | File & Line | Can Create/Assign Founder? | Protections & Bypass Notes |
| :--- | :--- | :---: | :--- |
| `POST /api/users/` (`UserListCreateView`) | [views.py:207-250](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/views.py#L207-L250) | **No** | Blocked by `UserCreateSerializer` (`400`) and `create_user_account` (`FounderProtectionError`); only `FOUNDER` passes `CanManageUsers`. |
| `PATCH/PUT /api/users/<pk>/` (`UserDetailView`) | [views.py:273-332](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/views.py#L273-L332) | **No** | Blocks promotion to `FOUNDER`, edits to `founder_slot`, cross-Founder edits, and Founder self-downgrade; name/password self-update only. |
| `POST /api/clients/<id>/create-account/` & Client/Project account creation | [clients/services.py:128,152](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/services.py#L128) | **No** | Hardcodes `"role": UserRole.CLIENT`; delegates to `create_user_account`. |
| `create_user_account()` / `update_user_account()` | [services.py:346,445](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/services.py#L346) | **No** | Blocks `role=FOUNDER` creation and non-Founder->Founder promotion in Python too. |
| `UserManager.create_user(..., role="founder")` | [managers.py:64-81](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/managers.py#L64-L81) | **Yes (Programmatic)** | Routes to `_allocate_founder_user()` when `founder_slot` is omitted; bypasses `_allocate_founder_user()` if `founder_slot` is supplied explicitly! |
| `UserManager.create_superuser(...)` | [managers.py:83-95](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/managers.py#L83-L95) | Only if `role="founder"` passed | Defaults `role="admin"`, `restrictions={}`. Both `manage.py create_admin` and `seed_demo_data` leave default `role="admin"`. |
| `UserAdmin` (`/admin/accounts/user/`) | [admin.py:91-135](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/admin.py#L91-L135) | **Yes (Add only if `< 2`)** | Blocks promotion (`change=True`) and cross-Founder edits/deletes; allows `change=False` add when `count() < 2` via unlocked TOCTOU check + raw `obj.save()` (**bypasses `_allocate_founder_user()`!**); `has_add_permission` does not explicitly check `UserRole.FOUNDER`. |
| Direct `User.objects.create()` / `User.save()` / `QuerySet.update()` / `bulk_create()` / `bulk_update()` | [models.py:85-86](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/models.py#L85-L86) | Only up to DB constraints | Bypasses Python `_allocate_founder_user()` & `services.py`, **but bounded at DB level** (`<= 2` Founders in slots `1` and `2` only). |
| Fixtures / Other Management Commands / `apps/*/services.py` | Verified none | **No** | `seed_data/*.json` contain no `User` fixtures; `create_admin.py` and `seed_demo_data.py` call `create_superuser()` (`role="admin"`). |

---

## 5. Actual Concurrency Mechanisms, SQLite Behavior & Multi-Process Analysis

### Concurrency Controls in Use ([apps/accounts/managers.py:13-62](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/managers.py#L13-L62))
- `_FOUNDER_SLOT_LOCK = threading.RLock()` (process-local thread lock).
- Outer `with transaction.atomic(using=db_alias):` wrapping email uniqueness check, slot lookup (`qs.values_list("founder_slot", flat=True)`), and candidate loop `[1, 2]`.
- `if conn.features.has_select_for_update: qs = qs.select_for_update()` — **dead/no-op on SQLite** (`django/db/backends/base/features.py:49` sets `has_select_for_update = False`).
- Inner savepoint `with transaction.atomic(using=db_alias): user.save(using=db_alias)` catching `IntegrityError` to try slot `2` if slot `1` collided.
- Retry loop (`max_attempts = 5`) catching `OperationalError` containing `"locked"` or `"busy"`, sleeping `0.05 * (attempt + 1)` seconds (`0.05, 0.10, 0.15, 0.20` — max ~0.50s wait).

### Verified SQLite Runtime Configuration (`config/settings.py:81-86` & `db.sqlite3`)
- `ENGINE`: `django.db.backends.sqlite3` (`OPTIONS` unset).
- `transaction_mode`: **`None`** -> Django executes plain `BEGIN` (**`DEFERRED`** transaction).
- `PRAGMA journal_mode`: **`delete`** (not WAL).
- `PRAGMA busy_timeout`: **`5000`** (5 seconds).

### Scenario Matrix (A through G)

| Scenario | Safe? | Invariant (`<=2`) Survives? | Actual Behavior Under Code & SQLite |
| :--- | :---: | :---: | :--- |
| **A. Two requests in same Django process** | **Mostly Yes** | **Yes** | `_FOUNDER_SLOT_LOCK` serializes `_allocate_founder_user()` threads in memory. API `/api/users/` doesn't allow Founder creation at all. Concurrent `create_user_account()` for same non-Founder email/Client can still raise unhandled `IntegrityError` (HTTP 500). |
| **B. Two requests in separate Django worker processes** | **Partial** | **Yes (DB)** | `_FOUNDER_SLOT_LOCK` does **not** cross processes and `select_for_update()` is skipped. Under `BEGIN DEFERRED` + `journal_mode=delete`, if Process A and Process B both read (`L28`/`L31`) before either inserts (`L47`), SQLite hits an immediate `SQLITE_BUSY` lock-upgrade deadlock (`database is locked`) that triggers `max_attempts=5` retry; if one commits slot `1` first, the other rolls back savepoint at `L49` and tries slot `2`. If both slots become occupied or retries exhaust, raw `IntegrityError` / `OperationalError` escapes! |
| **C. Two separate apps sharing same `db.sqlite3`** | **Partial** | **Yes (DB)** | Same cross-process SQLite risks as **B**, plus `_FOUNDER_SLOT_LOCK` provides zero cross-app coordination. |
| **D. Simultaneous Founder creation & Founder role assignment** | **Yes (API) / Partial (Admin/ORM)** | **Yes (DB)** | API/services reject both (`400`/`403`). `UserAdmin.save_model` (`change=True`) blocks promotion; concurrent `UserAdmin` `change=False` creation races and leaks `IntegrityError`. Raw `.update(role='founder', founder_slot=...)` can race with `create_user` up to the DB partial unique index. |
| **E. Simultaneous Founder deletion & Founder creation** | **Yes (API) / Partial (ORM)** | **Yes (DB)** | API/services/Admin reject deleting Founders (`400`/`403`/`PermissionDenied`). Direct Python `founder.delete()` + `create_user(role="founder")` cannot violate `<= 2` slots because DB `UNIQUE` + `CHECK` constraints enforce `<= 2` slots atomically at commit time (though raw `User.delete()` while a user holds `PROTECT` children fails cleanly with `ProtectedError`). |
| **F. Concurrent Founder self-profile updates** | **Partial** | **Yes** | Mutual protection & self-immutability (`role`, `email`, `founder_slot`, `is_active`) hold. However, `update_user_account` (`services.py:551-575`) executes unlocked full-model `target_user.save()` with pre-transaction `old_value`, causing **lost updates** across `first_name`/`last_name`/`password` and potentially stale `AuditLog.old_value`. |
| **G. Retry exhaustion, lock errors, or unique-constraint violations** | **Gap (`FAIL` on HTTP/domain error mapping)** | **Yes** | No partial DB rows commit (`transaction.atomic` rolls back), **but** `_allocate_founder_user` re-raises raw `IntegrityError`/`OperationalError`, `UserAdmin.save_model` re-raises raw `IntegrityError` (HTTP 500), and `UserListCreateView.post` / `ClientAccountCreateView.post` do **not** catch `IntegrityError`/`OperationalError` (unhandled HTTP 500 on concurrent unique conflicts). |

---

## 6. Database Constraint Analysis (`accounts_user`)

Verified from `apps/accounts/models.py:61-83` and live `db.sqlite3` `sqlite_master`:

| Layer | Control | Enforces Max-2 Founders? | Enforces Valid Slots (`1`, `2`, `NULL`)? | Prevents Invalid Role/Slot Combos? | Survives Concurrent Multi-Process / Raw SQL? |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **Database (SQLite DDL)** | `CHECK` `valid_founder_slot_range`: `founder_slot IN (1, 2) OR founder_slot IS NULL` | Part of invariant | **Yes** | Partly | **Yes** |
| **Database (SQLite DDL)** | `CHECK` `founder_role_slot_consistency`: `(role='founder' AND founder_slot IS NOT NULL) OR (role!='founder' AND founder_slot IS NULL)` | Part of invariant | No | **Yes** | **Yes** |
| **Database (SQLite DDL)** | `UNIQUE INDEX` `unique_founder_slot_occupancy`: `ON accounts_user(founder_slot) WHERE founder_slot IS NOT NULL` | **Yes (combined with above two CHECKs)** | No | Uniqueness | **Yes** |
| **Database (SQLite DDL)** | `UNIQUE INDEX` `unique_client_user_account` (`role='client'`, `client_id IS NOT NULL`) & `email UNIQUE` | N/A | N/A | Client/email uniqueness | **Yes** |
| **ORM / Manager** | `UserManager._allocate_founder_user` (`_FOUNDER_SLOT_LOCK`, retry loop, savepoints) | Same-process only | Assigns `1` or `2` | Bypassed if explicit `founder_slot` or `User.objects.create()` | **No** (thread lock is single-process; `select_for_update` no-op on SQLite) |
| **Service / Serializer** | `UserCreateSerializer`, `UserUpdateSerializer`, `create_user_account`, `update_user_account`, `UserAdmin` | Blocks API creation/promotion; TOCTOU in `UserAdmin` add | Rejects `founder_slot` in API payload | Blocks API/service escalation | **Partial** (`UserAdmin` add and pre-save email/client checks have TOCTOU windows) |

*(Note: No DB `CHECK` constraint prevents a direct raw ORM `.update(role='admin', is_superuser=True)`; `is_superuser=False` for `ADMIN` is enforced at service/serializer level via `ROLE_FLAGS`.)*

---

## 7. Detailed Findings & Remediation Recommendations

### Finding 1 — Medium: SQLite `DEFERRED` Lock-Upgrade Deadlock Risk, No-Op `select_for_update()`, & Raw Exceptions in `UserManager`
- **File path:** [apps/accounts/managers.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/managers.py) & [config/settings.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/config/settings.py)
- **Exact class/function:** `UserManager._allocate_founder_user`, `UserManager.create_user`
- **Relevant lines:** `apps/accounts/managers.py:7, 13-81`; `config/settings.py:81-86`
- **Existing behavior:** Uses process-local `threading.RLock()` and skips row locking (`conn.features.has_select_for_update == False` on SQLite) inside `DEFERRED` SQLite transactions (`journal_mode=delete`, `OPTIONS` unset). Explicit `founder_slot` or direct `User.objects.create(role=UserRole.FOUNDER)` bypasses `_allocate_founder_user()`. Retries are capped at 5 attempts (~0.5s total backoff), and slot exhaustion raises raw `IntegrityError`.
- **Reproducible risk scenario:** Two separate Django worker processes concurrently invoke `User.objects.create_user(email=..., role=UserRole.FOUNDER)`. Both hold `DEFERRED` `SHARED` read locks from `L28`/`L31`, attempt to upgrade to write locks on `L47`, hit immediate `SQLITE_BUSY` deadlocks, or exhaust slots and raise raw `IntegrityError` / `OperationalError` rather than a controlled domain error.
- **Security/business impact:** Invariant `<= 2` Founders **holds** at DB level, but availability/reliability degrades under multi-process load and callers receive unhandled DB exceptions.
- **Minimal recommended fix:** Configure SQLite `OPTIONS: {"transaction_mode": "IMMEDIATE", "timeout": 20}` (and consider WAL mode in production deployment docs, or PostgreSQL), enforce Founder-slot handling consistently if `founder_slot` is invalid/None in `create_user`, raise a structured domain error or wrap unhandled `OperationalError` cleanly when slots are full / locks exhaust, and avoid skipping `_allocate_founder_user()` on missing slots.

### Finding 2 — Medium: `UserAdmin.save_model` Uses Unlocked TOCTOU Check & Bypasses Slot Allocation (`HTTP 500` Risk)
- **File path:** [apps/accounts/admin.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/admin.py)
- **Exact class/function:** `UserAdmin.save_model` (and missing `has_add_permission` role check)
- **Relevant lines:** `apps/accounts/admin.py:67-84, 91-123`
- **Existing behavior:** Line `118` checks `if User.objects.filter(role=UserRole.FOUNDER).count() >= 2:` outside a transaction/lock and then calls `super().save_model()`, which runs `obj.save()` directly without assigning `founder_slot` (`1` or `2`). Additionally, `has_add_permission` is not overridden to enforce `UserRole.FOUNDER`.
- **Reproducible risk scenario:** (a) A Founder adds a second Founder via `/admin/accounts/user/add/` leaving `founder_slot` blank (`blank=True`) -> triggers SQLite `CHECK` constraint `IntegrityError` (HTTP 500). (b) Two concurrent Django Admin add requests pass `count() < 2` concurrently and pick the same slot -> second request fails with raw `IntegrityError` (HTTP 500).
- **Security/business impact:** DB constraints still prevent a 3rd Founder, but Django Admin leaks HTTP 500 errors and bypasses `UserManager` slot allocation; any `ADMIN` mistakenly given Django's `add_user` permission is not gated by `UserRole.FOUNDER` on `has_add_permission`.
- **Minimal recommended fix:** Override `UserAdmin.has_add_permission` to require `UserRole.FOUNDER`; in `UserAdmin.save_model` for new `FOUNDER` creation (`not change`), route slot allocation through `User.objects` / transaction-safe slot assignment (`PermissionDenied` or `ValidationError` on slot exhaustion / `IntegrityError`), rather than an unlocked `count() >= 2` + raw `save()`.

### Finding 3 — Low-Medium: Non-Atomic Pre-Checks (`HTTP 500` on Duplicate Race) & Unlocked Self-Updates in Account Services
- **File path:** [apps/accounts/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/services.py) & [apps/accounts/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/views.py) & [apps/clients/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/views.py)
- **Exact functions:** `create_user_account`, `update_user_account`, `UserListCreateView.post`, `ClientAccountCreateView.post`
- **Relevant lines:** `services.py:387-420, 531-595`; `views.py:215-240`; `clients/views.py:404-425`
- **Existing behavior:** `create_user_account` checks duplicate client user and duplicate email before entering `transaction.atomic()` (`L403`), and neither `create_user_account` nor views catch `IntegrityError` or `OperationalError`. `update_user_account` captures `old_value` before `transaction.atomic()` (`L551`) and saves the entire `target_user` without `select_for_update` / `update_fields`.
- **Reproducible risk scenario:** Two concurrent `POST /api/users/` (or `POST /api/clients/<id>/create-account/`) requests with identical email or `client_id` pass serializer/service `.exists()` checks concurrently; the second fails on SQLite `UNIQUE` constraint and raises unhandled `IntegrityError` (`500`). Two concurrent self-updates on a Founder (`first_name` in req 1, `last_name` in req 2) overwrite each other (lost update) and record stale `old_value`.
- **Security/business impact:** Does **not** break the two-Founder invariant or Founder immutability rules, but leaks HTTP 500 instead of 400/409 on concurrent duplicate creation and causes lost updates on concurrent profile edits.
- **Minimal recommended fix:** Catch `IntegrityError` inside `create_user_account` (mapping email collision -> `UserManagementError`, `unique_client_user_account` -> `ClientLinkingError`, `founder` slot collision -> `FounderProtectionError`), refresh inside `transaction.atomic()` in `update_user_account` (using `select_for_update()` on Postgres and `update_fields` for modified profile fields), and catch `OperationalError` cleanly if needed.

### Finding 4 — Medium: Existing Tests Prove Thread Serialization Only, Not Multi-Process SQLite Races or Error Mapping
- **File path:** [apps/accounts/test_targeted_remediation.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/test_targeted_remediation.py)
- **Exact class/methods:** `FounderSlotConcurrencyTests` (`test_13_concurrent_founder_creation_assigns_distinct_slots_and_blocks_third`, `test_13b_sqlite_locked_error_retries_and_allocates_safely`)
- **Relevant lines:** `apps/accounts/test_targeted_remediation.py:683-746`
- **Existing behavior:** Uses `ThreadPoolExecutor(max_workers=4)` inside one Python process, so `_FOUNDER_SLOT_LOCK` (`threading.RLock`) runs all 4 threads sequentially without concurrent SQLite transactions. `test_13b` mocks only a single `OperationalError`.
- **Missing tests:**
  1. True multi-process (`multiprocessing`) test against a file-backed SQLite database verifying concurrent Founder creation across processes maintains `<= 2` Founders in slots `[1, 2]`.
  2. Retry exhaustion test (`5` consecutive `OperationalError` failures) verifying behavior and clean rollback (zero partial records).
  3. Concurrent `POST /api/users/` / `create_user_account` duplicate email and duplicate client account `IntegrityError` -> controlled 4xx mapping test.
  4. `UserAdmin` Founder creation / slot constraint / concurrency test (verifying `4xx`/validation handling rather than `IntegrityError`).
  5. Concurrent Founder self-profile update test verifying `first_name` + `last_name` preservation and Founder invariants.

---

## 8. Migration Need & Data Preservation

- **Is a migration required?** **No** for fixing `UserManager` exception handling, SQLite `transaction_mode="IMMEDIATE"`, `UserAdmin`, `create_user_account` `IntegrityError` mapping, and `update_user_account` field updates — because migration `0005_user_founder_slot_and_constraints.py` already installed all three database invariants on `accounts_user` (`valid_founder_slot_range`, `founder_role_slot_consistency`, `unique_founder_slot_occupancy`). *(Only an optional future DB check disallowing `role='admin' & is_superuser=True` would require a new migration.)*
- **Existing Live `db.sqlite3` Preservation (`accounts_user`, verified read-only):**
  - `9` user rows: Founder Slot 1 (`ID 4`, `agaraassociates@gmail.com`, `founder_slot=1`, `is_active=1`, `is_superuser=1`), Founder Slot 2 (`ID 34`, `rohitsharma45@gmail.com`, `founder_slot=2`, `is_active=1`, `is_superuser=1`), `4` inactive `admin` accounts (`IDs 1, 2, 3, 11`, `founder_slot=None`), and `3` active `client` accounts (`IDs 37, 51, 52`, `founder_slot=None`). Both Founder slots are occupied and consistent with DB constraints.

---

## 9. Read-Only Confirmation

No Python source files, Django migrations, test files, frontend files (`frontend_code/`), or live `db.sqlite3` records were modified during this audit (`audit` / inspection only). All findings above were verified directly from source code and read-only SQLite `sqlite_master` / `PRAGMA` inspection.

---

## 10. Recommended Next Actions (Pending User Approval)

1. Configure SQLite `OPTIONS` (`transaction_mode="IMMEDIATE"`, `timeout=20`) in `config/settings.py` (while documenting PostgreSQL for multi-worker production).
2. Map `IntegrityError` / exhausted `OperationalError` cleanly inside `UserManager._allocate_founder_user` and `create_user_account` (so API callers receive controlled `400`/`409` responses instead of unhandled HTTP 500s).
3. Harden `UserAdmin.has_add_permission` (Founder-only) and `UserAdmin.save_model` (safe slot allocation + `PermissionDenied`/`ValidationError` on slot exhaustion instead of unlocked `count() >= 2` + `IntegrityError`).
4. Scope `update_user_account` updates with inside-transaction refresh and `update_fields` on changed profile fields.
5. Add multi-process SQLite concurrency, retry exhaustion, concurrent duplicate-creation 4xx mapping, and `UserAdmin` regression tests in `apps/accounts/`.
