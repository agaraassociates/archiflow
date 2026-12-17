# AGARA ARCHITECT — RISK-04 REMEDIATION REPORT: FOUNDER CONCURRENCY, ADMIN SECURITY, ACCOUNT SERVICES & TESTING

**Document ID:** `ARCHIFLOW-AUTH-RISK-04-REM-001`  
**Date:** 05 December 2026  
**Baseline Audit:** [AUTHORIZATION_RISK_04_READ_ONLY_AUDIT.md](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/docs/AUTHORIZATION_RISK_04_READ_ONLY_AUDIT.md) (`ARCHIFLOW-AUTH-RISK-04-AUDIT-001`)  
**Target Repository:** `c:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\Agara`  

---

## 1. Verdict: **RISK-04 = `PASS`** *(Overall Repository Posture: `PARTIAL` due to out-of-scope `RISK-05`–`RISK-07`)*

All approved **RISK-04** remediations (`A`–`E`) are implemented cleanly without modifying React/frontend files, live user records, `db.sqlite3` data, global SQLite transaction settings (`config/settings.py`), or database migrations (`0` new migrations). All **1,077** automated backend tests across **40** modules pass cleanly post-edit, `manage.py check` reports `0` issues, `makemigrations --check --dry-run` reports `No changes detected`, and live database state (users, Founder slots, AuditLog checksum, and RISK-03 triggers) is preserved identically.

---

## 2. Exact Files Inspected

- [apps/accounts/models.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/models.py) (`L1-89`)
- [apps/accounts/managers.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/managers.py) (`L1-163`)
- [apps/accounts/admin.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/admin.py) (`L1-158`)
- [apps/accounts/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/services.py) (`L1-941`)
- [apps/accounts/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/views.py) (`L1-490`)
- [apps/accounts/permissions.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/permissions.py) (`L1-230`)
- [apps/accounts/serializers.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/serializers.py) (`L1-365`)
- [apps/accounts/migrations/0005_user_founder_slot_and_constraints.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/migrations/0005_user_founder_slot_and_constraints.py) (`L1-71`)
- [apps/clients/urls.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/urls.py), [apps/clients/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/views.py), [apps/clients/serializers.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/serializers.py), [apps/clients/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/services.py)
- [apps/projects/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/views.py), [apps/projects/serializers.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/serializers.py), [apps/projects/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/services.py)
- [config/settings.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/config/settings.py) *(read-only; left unmodified)*
- Existing test suites in `apps/accounts/` (`tests.py`, `test_targeted_remediation.py`, `test_two_founder_admin_permissions.py`, `test_phase1_p0_remediation.py`, `test_phase2_p1_hardening.py`, `test_user_management.py`)

---

## 3. Exact Files Modified & Created

| File | Exact Lines Changed / Added | Remediation |
| :--- | :--- | :--- |
| [apps/accounts/managers.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/managers.py) | `L10-149` | **Remediation A:** Added `FounderSlotBusyError`, `_is_sqlite_lock_error`, `allocate_and_save_founder()`, and centralized `_allocate_founder_user()` for all `create_user(..., role="founder")` paths regardless of explicit `founder_slot` input. |
| [apps/accounts/admin.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/admin.py) | `L4`, `L68-71`, `L123-145` | **Remediation B:** Restricted `UserAdmin.has_add_permission` to `UserRole.FOUNDER`; routed new Founder saves directly on the same unsaved `obj` via `User.objects.allocate_and_save_founder(obj)` and converted `IntegrityError`/`OperationalError` to `PermissionDenied`. |
| [apps/accounts/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/services.py) | `L2-6`, `L61-99`, `L445-505`, `L591-742` | **Remediations C & D:** Added `AccountConflictError`, `_map_user_integrity_error`, lock retry & outside-`atomic` `IntegrityError`/`OperationalError` mapping in `create_user_account` & `update_user_account`, in-transaction `fresh_user` reload, accurate `old_value`/`new_value` audit snapshots, and minimal `update_fields` saves. |
| [apps/accounts/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/views.py) | `L18`, `L237-241`, `L325-329`, `L419-423`, `L468-472` | **Remediation C:** Mapped `AccountConflictError` to structured `HTTP 409 Conflict` across user management views without leaking raw DB exceptions. |
| [apps/clients/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/views.py) | `L16`, `L121-135`, `L432-446`, `L508-522`, `L580-592` | **Remediation C:** Caught `ClientLinkingError`, `AccountConflictError` (`409`), and `UserManagementError` (`400`) on client & client-account creation/toggle endpoints. |
| [apps/projects/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/views.py) | `L135-174`, `L248-288`, `L457-497` | **Remediation C:** Caught `AccountConflictError` (`409`) and `UserManagementError` (`400`) alongside `ClientLinkingError` / `PrivilegeEscalationError` on project+client-account creation endpoints. |
| [apps/accounts/test_risk_04_remediation.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/test_risk_04_remediation.py) | `L1-494` *(new file)* | **Remediation E:** Added `7` regression tests including an isolated temporary file-backed SQLite 4-process test. |

---

## 4. Root Causes & Technical Fixes

### Remediation A — Centralized Founder Slot Allocation (`apps/accounts/managers.py`)
- **Root Cause:** `UserManager.create_user()` checked `if role == "founder" and not explicit_slot_provided:`, allowing callers passing `founder_slot=1` or `founder_slot=None` to skip `_allocate_founder_user()` (its RLock, case-insensitive email guard, savepoint collision fallback, and SQLite lock retry loop), and retry exhaustion re-raised raw SQLite `OperationalError`.
- **Technical Fix:**
  - `UserManager.create_user` (`L137-144`) now routes **every** `role == "founder"` call through `_allocate_founder_user()`, popping explicit `founder_slot` into `preferred_slot` (rejecting non-`(None, 1, 2)` values with `IntegrityError` before any DB write, prioritizing `preferred_slot` only if unoccupied, and otherwise allocating an open slot in `(1, 2)` via savepoint fallback without overwriting occupied slots).
  - Extracted `allocate_and_save_founder(self, user_instance, *, preferred_slot=None)` (`L114-125`) so external callers holding an unsaved `User` instance (such as `UserAdmin`) share the exact same atomic allocation loop.
  - Increased bounded retry attempts to `6` (`0.05..0.30s` backoff) for SQLite lock/busy `OperationalError`s and introduced sanitized `FounderSlotBusyError(OperationalError)` (`L10-13`) on retry exhaustion so raw SQLite details never leak upward. Global `config/settings.py` SQLite transaction settings were intentionally **not** modified.

### Remediation B — Django Admin Founder Creation (`apps/accounts/admin.py`)
- **Root Cause:** `UserAdmin.has_add_permission` did not enforce `UserRole.FOUNDER`, and `UserAdmin.save_model` relied on an unlocked TOCTOU `User.objects.filter(role=UserRole.FOUNDER).count() >= 2` check followed by raw `super().save_model()` — bypassing `_allocate_founder_user()` and risking unhandled `IntegrityError` HTTP 500s on blank/raced `founder_slot`.
- **Technical Fix:**
  - Added `UserAdmin.has_add_permission(request)` (`L68-71`) requiring `getattr(request.user, "role", None) == UserRole.FOUNDER`.
  - Updated `UserAdmin.save_model` (`L123-143`) for new `FOUNDER` creation (`not change`): removes the unlocked `count() >= 2` gate, verifies actor role, ensures `is_staff=True` & `is_superuser=True`, and saves **the exact same unsaved `obj` instance** (preserving its hashed password and setting `obj.pk` cleanly without creating a second `User` instance) via `User.objects.allocate_and_save_founder(obj)`.
  - Catches `IntegrityError` and `OperationalError` **outside** the rolled-back atomic block in `allocate_and_save_founder` and maps slot exhaustion, duplicate email, invalid slots, and DB lock contention to `PermissionDenied` (`403`) without leaking raw SQLite strings.

### Remediation C — Account Creation Service & API Conflict Handling (`services.py`, `views.py`)
- **Root Cause:** `create_user_account` ran `.exists()` pre-checks outside `transaction.atomic()` and did not catch `IntegrityError` or lock `OperationalError`; additionally `ClientListCreateView.post` and `ProjectListCreateView.post` did not catch `UserManagementError` / `AccountConflictError` raised by inline client account creation.
- **Technical Fix:**
  - In `create_user_account` (`apps/accounts/services.py:445-505`), wrapped `with transaction.atomic():` in a narrow `try / except IntegrityError / except OperationalError` **outside** the rolled-back `atomic()` block (never catching general `Exception`).
  - `_map_user_integrity_error()` (`L72-99`) queries outside the rolled-back transaction (matching existing `UserManagementError` for email collisions -> `400`, `ClientLinkingError` for client-account collisions -> `400`, `FounderProtectionError` -> `400`, and `AccountConflictError` -> `409 Conflict` for other DB conflicts or lock-retry exhaustion), exposing zero raw SQLite messages.
  - Updated `apps/accounts/views.py`, `apps/clients/views.py`, and `apps/projects/views.py` to handle `AccountConflictError` (`409`), `ClientLinkingError` (`400`), and `UserManagementError` (`400`).

### Remediation D — Concurrent Profile Updates & Audit Snapshots (`apps/accounts/services.py`)
- **Root Cause:** `update_user_account` captured `old_value` outside `transaction.atomic()` and executed `target_user.save()` without reloading fresh DB state or restricting `update_fields`, enabling stale `User` instances to clobber newer DB fields (`first_name`/`last_name`/`password`) and write stale `old_value` audit snapshots.
- **Technical Fix:**
  - Inside `with transaction.atomic():` (`apps/accounts/services.py:610-725`), `update_user_account` now reloads `fresh_user` from the DB (using `select_for_update()` where supported, e.g. PostgreSQL, while recognizing SQLite `has_select_for_update == False`), re-checks Founder/client invariants against `fresh_user`, captures `old_value = user_to_audit_dict(fresh_user)` from the reloaded row, applies **only** fields present in `validated_data`, and saves with `fresh_user.save(update_fields=deduped_fields)` so non-overlapping profile edits never overwrite unrelated newer fields even on SQLite. Syncs updated attributes back to `target_user`, retries transient SQLite lock `OperationalError`s up to `4` attempts, and maps `IntegrityError`/lock exhaustion outside `atomic()`.

---

## 5. New Regression Tests Added (`apps/accounts/test_risk_04_remediation.py`)

1. `test_explicit_founder_slot_uses_centralized_allocator_without_bypass` — Verifies `founder_slot=1` (when slot 1 is occupied) falls back safely to slot 2 via `_allocate_founder_user()`, `3rd` Founder raises `IntegrityError`, `founder_slot=None` allocates slot 2, and invalid `founder_slot=3` is rejected.
2. `test_founder_allocation_transient_lock_retry_and_exhaustion_rollback` — Verifies 2 transient SQLite lock errors retry and allocate cleanly, and persistent lock exhaustion rolls back completely with sanitized `FounderSlotBusyError`.
3. `test_django_admin_founder_permissions_and_single_instance_slot_allocation` — Verifies `UserAdmin.has_add_permission` denies `ADMIN` (even with `is_superuser=True`), permits `FOUNDER`, allocates slot `2` on the **same unsaved `obj`** while preserving its password hash, and raises `PermissionDenied` on a 3rd Founder.
4. `test_service_and_api_conflict_handling_without_leaking_raw_db_errors` — Verifies duplicate email, duplicate client account, and lock-exhaustion DB exceptions map cleanly to `UserManagementError` / `ClientLinkingError` (`400`) and `AccountConflictError` (`409`) across `create_user_account`, `POST /api/users/`, and `POST /api/clients/<id>/account/` with zero raw SQLite messages leaked.
5. `test_concurrent_duplicate_api_creation_threads_yield_one_201_and_one_controlled_4xx` — Verifies duplicate `/api/users/` creation yields `201` then controlled `400` and exactly 1 DB user.
6. `test_stale_user_instance_update_preserves_newer_fields_and_accurate_audit_snapshots` — Verifies saving `first_name` through a stale `User` instance preserves newer DB `last_name` and records accurate `AuditLog.old_value` / `new_value`.
7. `test_genuine_multiprocess_founder_creation_on_isolated_file_backed_sqlite` — Migrates an isolated `TemporaryDirectory()` SQLite file (`override` verified in subprocess so `.env` `AGARA_DB_NAME` cannot redirect to live DB) and spawns `4` concurrent OS worker processes calling `User.objects.create_user(..., role=FOUNDER)`, verifying `1 <= founders <= 2` in distinct slots within `{1, 2}` and zero extra users.

---

## 6. Test Execution, Django System & Migration Check Results

| Suite / Check | Task | Result (`Exit 0`) | Exact Observed Output / Counts |
| :--- | :---: | :---: | :--- |
| Focused RISK-04 suite (`manage.py test apps.accounts.test_risk_04_remediation --verbosity=2`) | `task-37820` | **`PASS`** (`exit 0`) | **7 passed, 0 failed, 0 errors, 0 skipped** (`85.811s`) |
| **Full Backend Suite (`manage.py test apps --verbosity=2`)** | **`task-37826`** | **`PASS`** (`exit 0`) | **1,077 passed, 0 failed, 0 errors, 0 skipped** across **40** modules (`3830.505s`) |
| *Subset in `task-37826`:* `apps.accounts.test_risk_04_remediation` | `task-37826` | **`PASS`** | `7/7` **`ok`** |
| *Subset in `task-37826`:* `FounderSlotConcurrencyTests` (`test_targeted_remediation`) | `task-37826` | **`PASS`** | `2/2` **`ok`** (`test_targeted_remediation`: `11/11`) |
| *Subset in `task-37826`:* `RISK-01` & `RISK-02` (`apps.core.test_risk_01_02_remediation`) | `task-37826` | **`PASS`** | `8/8` **`ok`** |
| *Subset in `task-37826`:* `RISK-03` (`apps.audit.tests`) | `task-37826` | **`PASS`** | `9/9` **`ok`** |
| *Subset in `task-37826`:* Accounts perms/mgmt/profile (`apps.accounts.*`, all 10 modules) | `task-37826` | **`PASS`** | `268/268` **`ok`** (`test_accounts_authorization_remediation`: 5, `test_cofounder_restrictions`: 59, `test_phase1_p0_remediation`: 12, `test_phase2_p1_hardening`: 9, `test_phase_b1`: 15, `test_risk_04_remediation`: 7, `test_targeted_remediation`: 11, `test_two_founder_admin_permissions`: 46, `test_user_management`: 50, `tests`: 54) |
| Django System Check (`manage.py check`) | `task-37836` | **`PASS`** (`exit 0`) | `System check identified no issues (0 silenced).` |
| Migration Check (`manage.py makemigrations --check --dry-run`) | `task-37836` | **`PASS`** (`exit 0`) | `No changes detected` |

---

## 7. Live Database Preservation Verification (`db.sqlite3`)

Verified read-only before implementation (`verify_live_migration.py BASELINE`, `task-37681` era) and after all edits + full test run (`task-37836`):

| Check | Before Edits | After Edits & Tests | Preserved? |
| :--- | :--- | :--- | :---: |
| Total `accounts_user` rows | `9` (`founder`: 2, `admin`: 4, `client`: 3) | `9` (`founder`: 2, `admin`: 4, `client`: 3) | **Yes** |
| Founder Slot 1 | `ID 4`, `agaraassociates@gmail.com`, `founder_slot=1`, `is_active=1` | `ID 4`, `agaraassociates@gmail.com`, `founder_slot=1`, `is_active=1` | **Yes** |
| Founder Slot 2 | `ID 34`, `rohitsharma45@gmail.com`, `founder_slot=2`, `is_active=1` | `ID 34`, `rohitsharma45@gmail.com`, `founder_slot=2`, `is_active=1` | **Yes** |
| `audit_auditlog` rows & SHA-256 | `1,358` rows (`fd654f3d197fce21250183e12622039ddc04b97e072ff9e51a20c1c4ae921960`) | `1,358` rows (`fd654f3d197fce21250183e12622039ddc04b97e072ff9e51a20c1c4ae921960`) | **Yes (Identical)** |
| RISK-03 SQLite Triggers | `audit_auditlog_prevent_delete`, `audit_auditlog_prevent_update` | `audit_auditlog_prevent_delete`, `audit_auditlog_prevent_update` | **Yes** |
| Applied Migrations (`accounts`, `audit`) | `accounts` (`0001..0005`), `audit` (`0001..0002`) | `accounts` (`0001..0005`), `audit` (`0001..0002`) | **Yes** |

---

## 8. Remaining Limitations & Out-of-Scope Items

1. **Global SQLite Mode Left Unchanged (Intentional Constraint):** Per project rules, global `transaction_mode="IMMEDIATE"` / `timeout` / WAL mode in [config/settings.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/config/settings.py#L81-L86) were **not** altered. Under heavy multi-worker contention on SQLite `DELETE` journal + `DEFERRED` transactions, SQLite still lacks native `SELECT ... FOR UPDATE` row locking; moving high-concurrency production workloads to PostgreSQL (where `select_for_update()` executes natively) or explicitly approving SQLite `IMMEDIATE`+WAL configuration remains recommended for multi-worker deployments.
2. **Direct Unmanaged ORM/SQL Calls:** Direct low-level `User.objects.create(...)` / `QuerySet.update(...)` calls outside `UserManager.create_user`, `allocate_and_save_founder`, `UserAdmin`, and `services.py` still bypass application validation, though SQLite DB constraints (`valid_founder_slot_range`, `founder_role_slot_consistency`, `unique_founder_slot_occupancy`) continue to enforce the maximum-two-Founder invariant unconditionally.
3. **Out-of-Scope Risks As Of 05 Dec 2026 (`RISK-05`–`RISK-07`):** Unauthenticated OpenAPI docs (`AllowAny` schema routes), non-finance direct Python service callers, and config/code hygiene items in [AUTHORIZATION_FINAL_SIGN_OFF_AUDIT.md](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/docs/AUTHORIZATION_FINAL_SIGN_OFF_AUDIT.md) were not modified during RISK-04. *(Closure Update `2026-12-08`: Subsequent remediations closed `RISK-05` and `RISK-06` (`M1–M5: Accepted`, **`RISK-06 – COMPLETE / CLOSED`**); see [AUTHORIZATION_FINAL_SIGN_OFF_AUDIT.md](./AUTHORIZATION_FINAL_SIGN_OFF_AUDIT.md) and [RISK_06_M5_FINAL_VERIFICATION_REPORT.md](./RISK_06_M5_FINAL_VERIFICATION_REPORT.md). `RISK-07` remains **Pending** separate audit and approval.)*
