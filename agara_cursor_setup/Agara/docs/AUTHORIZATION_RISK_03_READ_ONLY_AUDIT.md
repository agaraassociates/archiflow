# AGARA ARCHITECT — RISK-03 READ-ONLY AUDIT: `AuditLog` IMMUTABILITY

**Document ID:** `ARCHIFLOW-AUTH-RISK-03-AUDIT-001`  
**Date:** 05 December 2026  
**Baseline Reference:** [AUTHORIZATION_FINAL_SIGN_OFF_AUDIT.md](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/docs/AUTHORIZATION_FINAL_SIGN_OFF_AUDIT.md) (`RISK-03`)  
**Target Repository:** `c:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\Agara`  
**Audit Mode:** Strictly **READ-ONLY** (no source files, migrations, frontend files, or database records were modified)

---

## Verdict: **`PARTIAL`** *(Some protections exist, but gaps remain)*

Strong **ORM and Django Admin** append-only protections exist and are partially tested, and **zero HTTP endpoints** mutate or delete `AuditLog` records. However, **zero database-level protections (`BEFORE UPDATE` / `BEFORE DELETE` triggers) exist** on `audit_auditlog` in `db.sqlite3` (`sqlite_master` triggers = `[]`), meaning raw SQL, direct SQLite access, or internal Django `sql.UpdateQuery` FK `SET_NULL` writes bypass `AuditLog`'s Python-layer guards. Additionally, critical architectural interactions with `AuditLog.user` (`on_delete=models.SET_NULL` during `permanent_delete_user_account`) and Django `TransactionTestCase` (`sql_flush`) must be explicitly handled when implementing triggers.

---

## 1. Executive Summary

| Layer | Current State | Verified Result | Gap Summary |
| :--- | :--- | :---: | :--- |
| **HTTP / DRF APIs** | Empty `apps/audit/views.py`; no `/api/audit*` write routes; read-only `AuditLog.objects.filter(...)` in `ProjectActivityView` | **`PROTECTED`** | No public or staff API modifies/deletes `AuditLog` |
| **Django Admin** | `AuditLogAdmin` disables add, change, and delete permissions and sets all fields read-only | **`PROTECTED`** | Untested by automated Django Admin tests |
| **ORM Model / QuerySet / Manager** | `AuditLog.save()` blocks `pk is not None`; `delete()`, `QuerySet.update()`, `QuerySet.delete()`, `bulk_update()`, and keyword `bulk_create(update_conflicts=True)` raise `PermissionError` | **`PROTECTED` (with minor edge cases)** | Positional `bulk_create(..., True)` is not checked by `kwargs.get("update_conflicts")`; internal Django `Collector` / `sql.UpdateQuery` (`SET_NULL` on `User.delete()`) bypasses `QuerySet.update()` |
| **SQLite Database (`db.sqlite3`)** | Table `audit_auditlog` (`SQLite 3.49.1`); **`0` triggers** in `sqlite_master` | **`MISSING` (`FAIL` at DB layer)** | Any `cursor.execute("UPDATE/DELETE FROM audit_auditlog ...")` or direct `sqlite3` client succeeds unblocked |

---

## 2. Current Protection Status

### 2.1 ORM-Level Protections (Verified Present)
- **`AuditLogQuerySet`** ([apps/audit/models.py:5-20](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/audit/models.py#L5-L20)):
  - `update()` (`L8-9`) raises `PermissionError("AuditLog records are append-only and cannot be bulk-updated.")`.
  - `delete()` (`L11-12`) raises `PermissionError("AuditLog records are append-only and cannot be bulk-deleted.")`.
  - `bulk_update()` (`L14-15`) raises `PermissionError("AuditLog records are append-only and cannot be bulk-updated.")`.
  - `bulk_create()` (`L17-20`) raises `PermissionError` if `kwargs.get("update_conflicts")` is truthy, otherwise permits standard append `super().bulk_create(...)`. *(Edge case: positional passing of the 4th `bulk_create` parameter `update_conflicts=True` without keyword syntax is not intercepted by `kwargs.get(...)`.)*
- **`AuditLogManager`** ([apps/audit/models.py:23-33](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/audit/models.py#L23-L33)):
  - `get_queryset()` returns `AuditLogQuerySet`.
  - Overrides `bulk_update()` (`L29-30`) to raise `PermissionError`, and delegates `bulk_create()` (`L32-33`) to `self.get_queryset().bulk_create(...)`.
- **`AuditLog` Instance Methods** ([apps/audit/models.py:68-74](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/audit/models.py#L68-L74)):
  - `save()` (`L68-71`) raises `PermissionError("AuditLog records are append-only and cannot be modified.")` whenever `self.pk is not None`, allowing `INSERT` with auto-generated PK and blocking subsequent instance updates.
  - `delete()` (`L73-74`) unconditionally raises `PermissionError("AuditLog records are append-only and cannot be deleted.")`.

### 2.2 Django Admin Protections (Verified Present)
- **`AuditLogAdmin`** ([apps/audit/admin.py:6-37](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/audit/admin.py#L6-L37)):
  - Declares all non-PK model fields (`user`, `action`, `entity_type`, `entity_id`, `old_value`, `new_value`, `ip_address`, `created_at`) in `readonly_fields` (`L18-27`).
  - Explicitly returns `False` from `has_add_permission` (`L30-31`), `has_change_permission` (`L33-34`), and `has_delete_permission` (`L36-37`).

### 2.3 Database-Level Protections (Verified Absent)
- Read-only inspection of `sqlite_master` in live `db.sqlite3` (`SQLite 3.49.1`) confirms:
  - **`SELECT name, tbl_name, sql FROM sqlite_master WHERE type='trigger'` -> `[]` (no triggers exist).**
  - Direct raw SQL (`connection.cursor().execute(...)`, SQLite CLI/GUI clients, maintenance scripts, or SQL-level bypasses) can freely `UPDATE` or `DELETE` any row in `audit_auditlog`.

---

## 3. Exact Source Files & Line References

| File | Line Range | Purpose / Finding |
| :--- | :--- | :--- |
| [apps/audit/models.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/audit/models.py) | `L5-77` | `AuditLogQuerySet`, `AuditLogManager`, `AuditLog` (`user` FK `on_delete=SET_NULL`, `save()`, `delete()`) |
| [apps/audit/admin.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/audit/admin.py) | `L6-37` | `AuditLogAdmin` read-only fields & `has_*_permission` overrides |
| [apps/audit/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/audit/services.py) | `L1-120` | `SENSITIVE_KEYS`, `AuditAction`, `get_client_ip`, `_sanitize_value`, `log_audit`, `log_create`, `log_update`, `log_delete` |
| [apps/audit/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/audit/views.py) | `L1` | Placeholder comment only; no API views |
| [apps/audit/apps.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/audit/apps.py) | `L1-7` | `AuditConfig` (`name = "apps.audit"`) |
| [apps/audit/migrations/0001_initial.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/audit/migrations/0001_initial.py) | `L1-35` | Sole existing migration creating `AuditLog` (`audit_auditlog`) and 3 composite/single indexes |
| [apps/core/permissions.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/permissions.py) | `L100-116` | `_log_access_denied` calling `log_audit(action="ACCESS_DENIED", ...)` |
| [apps/projects/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/views.py) | `L355-363` | `ProjectActivityView` read-only query (`AuditLog.objects.filter(...)`) |
| [apps/accounts/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/services.py) | `L724-790` | `permanent_delete_user_account` calling `target_user.delete()`, triggering ORM `SET_NULL` update on `audit_auditlog.user_id` |
| [apps/accounts/test_phase2_p1_hardening.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/test_phase2_p1_hardening.py) | `L423-440` | Tests `entry.save()` and `entry.delete()` raise `PermissionError` |
| [apps/accounts/test_targeted_remediation.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/test_targeted_remediation.py) | `L496-529`, `L683-746` | Tests ORM single/bulk immutability & `bulk_create` append; defines `FounderSlotConcurrencyTests(TransactionTestCase)` |
| [config/settings.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/config/settings.py) | `L39`, `L81-86` | Registers `apps.audit.apps.AuditConfig`; configures `django.db.backends.sqlite3` (`db.sqlite3`) |

---

## 4. Actual Database Table Name & SQLite Schema

Confirmed directly from read-only inspection of `db.sqlite3` (`sqlite_master` and `PRAGMA table_info(audit_auditlog)`):

- **Actual Table Name:** **`audit_auditlog`** (Django default `<app_label>_<model_name>`, no custom `db_table`).
- **Columns (`9` total):**
  1. `id` (`INTEGER`, `NOT NULL`, `PRIMARY KEY AUTOINCREMENT`)
  2. `action` (`varchar(32)`, `NOT NULL`)
  3. `entity_type` (`varchar(128)`, `NOT NULL`)
  4. `entity_id` (`varchar(64)`, `NOT NULL`)
  5. `old_value` (`TEXT`, `NULL`, `CHECK ((JSON_VALID("old_value") OR "old_value" IS NULL))`)
  6. `new_value` (`TEXT`, `NULL`, `CHECK ((JSON_VALID("new_value") OR "new_value" IS NULL))`)
  7. `ip_address` (`char(39)`, `NULL`)
  8. `created_at` (`datetime`, `NOT NULL`)
  9. `user_id` (`bigint`, `NULL`, `REFERENCES "accounts_user" ("id") DEFERRABLE INITIALLY DEFERRED`)
- **Indexes (`4`):**
  - `audit_audit_action_86e815_idx` (`action`)
  - `audit_audit_created_2c1626_idx` (`created_at`)
  - `audit_audit_entity__9535bf_idx` (`entity_type`, `entity_id`)
  - `audit_auditlog_user_id_c1cca96c` (`user_id`)
- **Foreign Keys & SQLite FK Mode:**
  - `PRAGMA foreign_key_list(audit_auditlog)`: `(0, 0, 'accounts_user', 'user_id', 'id', 'NO ACTION', 'NO ACTION', 'NONE')`.
  - `PRAGMA foreign_keys` defaults to `0` (`OFF`) on raw SQLite connections unless enabled per connection (`on_delete=SET_NULL` is enforced by Django's Python `Collector`, not SQLite `ON DELETE SET NULL` DDL).

---

## 5. Existing `AuditLog` Creation Paths

All production `AuditLog` inserts flow through `AuditLog.objects.create(...)` in `apps/audit/services.py:73` (`log_audit`), using standard Django `INSERT` (never `UPDATE`, never `DELETE`, never `update_or_create`):

- **Canonical Service Wrappers** ([apps/audit/services.py:61-120](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/audit/services.py#L61-L120)):
  - `log_audit(...)` -> `AuditLog.objects.create(...)` (`L73`).
  - `log_create(...)`, `log_update(...)`, `log_delete(...)` -> all delegate to `log_audit(...)`.
- **Call Sites Across Production Code (`235` total audit references found across `apps/`):**
  - `apps/accounts/services.py` (`21` references: login, logout, failed login, password reset request/confirm, user create/update/activate/deactivate/delete/permanent_delete, Founder protection blocks).
  - `apps/accounts/admin.py` (`L13`: `_log_admin_founder_block` -> `log_audit`).
  - `apps/accounts/permissions.py` (`L15`: `_log_access_denied` -> `log_audit`).
  - `apps/core/permissions.py` (`L105`: `_log_access_denied` -> `log_audit` for `ACCESS_DENIED`).
  - Domain mutation services calling `log_create` / `log_update` / `log_delete` / `log_audit`: `boq/services.py` (`17`), `calendar/services.py` (`9`), `clients/services.py` (`15`), `configuration/services.py` (`2`), `dashboard/services.py` (`3`), `designs/services.py` (`6`), `documents/services.py` (`8`), `materials/services.py` (`16`), `projects/services.py` (`104`), `quotations/services.py` (`18`).
- **Verification on `INSERT` Compatibility:** Both `AuditLog.objects.create(...)` (`log_audit`) and `AuditLog.objects.bulk_create([...])` execute SQL `INSERT INTO "audit_auditlog" (...) VALUES (...)`. Adding `BEFORE UPDATE` and `BEFORE DELETE` triggers does **not** fire on or obstruct `INSERT` statements.

---

## 6. Existing Tests & Missing Test Cases

### 6.1 Existing Tests (Verified)
- [apps/accounts/test_phase2_p1_hardening.py:423-440](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/test_phase2_p1_hardening.py#L423-L440): Verifies `entry.save()` (when `pk is not None`) and `entry.delete()` raise `PermissionError`.
- [apps/accounts/test_targeted_remediation.py:496-529](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/test_targeted_remediation.py#L496-L529): Verifies `AuditLog.objects.filter(...).update()`, `AuditLog.objects.all().update()`, `bulk_update()`, `filter().bulk_update()`, `filter().delete()`, `all().delete()`, and `bulk_create(..., update_conflicts=True, ...)` all raise `PermissionError`, while normal `bulk_create()` append succeeds.
- Other suites assert creation/existence of `AuditLog` entries for business and security events (`apps/projects/tests.py`, `apps/quotations/tests.py`, `apps/accounts/test_user_management.py`, `apps/core/test_risk_01_02_remediation.py`).

### 6.2 Missing Test Cases
1. **`apps/audit/` has zero test files** (no `apps/audit/tests.py`).
2. **No raw SQL tests:** No test executes `connection.cursor().execute("UPDATE audit_auditlog ...")` or `DELETE FROM audit_auditlog ...` to verify database-level `IntegrityError` / `DatabaseError` enforcement.
3. **No `INSERT` coexistence test under DB triggers:** No test confirms `log_audit` / `AuditLog.objects.create` / `bulk_create` continue working once triggers are active.
4. **No `AuditLogAdmin` permission test:** No test verifies `AuditLogAdmin.has_add_permission`, `has_change_permission`, and `has_delete_permission` return `False` (even for `FOUNDER` superusers).
5. **No `permanent_delete_user_account` + historical `AuditLog` test:** No test verifies permanent deletion of an operational Admin/Client who *already has* `AuditLog` rows (e.g., `LOGIN` or `CREATE`) after triggers are added.
6. **No positional `bulk_create(..., update_conflicts=True)` test:** No test verifies `AuditLog.objects.bulk_create([obj], None, False, True, ["action"], ["id"])` fails closed.

---

## 7. Proposed Trigger Design & Critical Architectural Choice

### Critical Finding: `AuditLog.user` (`on_delete=models.SET_NULL`) Conflict
- `AuditLog.user` is defined with `on_delete=models.SET_NULL` ([apps/audit/models.py:43-49](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/audit/models.py#L43-L49)).
- Live `db.sqlite3` contains **`1,309`** `AuditLog` rows referencing non-null `user_id` values across 8 users (including all 4 inactive Admins).
- `permanent_delete_user_account()` ([apps/accounts/services.py:724-790](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/services.py#L724-L790)) permanently deletes an Admin or Client via `target_user.delete()`. Django's `Collector` executes:
  ```sql
  UPDATE "audit_auditlog" SET "user_id" = NULL WHERE "audit_auditlog"."id" IN (...)
  ```
- **A naive unconditional `BEFORE UPDATE ON audit_auditlog` trigger WILL BREAK `permanent_delete_user_account()`** (raising `DatabaseError` / `IntegrityError`) whenever the deleted user has even a single historical `AuditLog` row (including `LOGIN`).

### Trigger Design Options

1. **Option A — Strict Append-Only `DELETE` Trigger + Targeted `UPDATE` Trigger Preserving Django `SET_NULL` (Recommended if `permanent_delete_user_account` behavior must remain unchanged):**
   ```sql
   CREATE TRIGGER audit_auditlog_prevent_delete
   BEFORE DELETE ON audit_auditlog
   FOR EACH ROW
   BEGIN
       SELECT RAISE(ABORT, 'AuditLog records are append-only and cannot be deleted.');
   END;

   CREATE TRIGGER audit_auditlog_prevent_update
   BEFORE UPDATE ON audit_auditlog
   FOR EACH ROW
   WHEN NOT (
       OLD.user_id IS NOT NULL
       AND NEW.user_id IS NULL
       AND NEW.id IS OLD.id
       AND NEW.action IS OLD.action
       AND NEW.entity_type IS OLD.entity_type
       AND NEW.entity_id IS OLD.entity_id
       AND NEW.old_value IS OLD.old_value
       AND NEW.new_value IS OLD.new_value
       AND NEW.ip_address IS OLD.ip_address
       AND NEW.created_at IS OLD.created_at
   )
   BEGIN
       SELECT RAISE(ABORT, 'AuditLog records are append-only and cannot be updated.');
   END;
   ```
   - **Why `IS` instead of `=`:** SQLite `NEW.col IS OLD.col` is `NULL`-safe (whereas `NULL = NULL` evaluates to `NULL`/false in SQL!).
   - **Behavior:** Blocks **all** `DELETE` statements and blocks **all** `UPDATE` changes to `id`, `action`, `entity_type`, `entity_id`, `old_value`, `new_value`, `ip_address`, `created_at`, or changing `user_id` to another user; permits *only* `user_id: non-NULL -> NULL` required by `User.delete()` (`on_delete=SET_NULL`).
   - **Trade-Off:** A direct raw-SQL caller could still execute `UPDATE audit_auditlog SET user_id = NULL` (clearing actor FK attribution while leaving payloads/timestamps intact).

2. **Option B — Unconditional `BEFORE UPDATE` & `BEFORE DELETE` + `AuditLog.user` Refactor (Stricter Immutability, Alters User Deletion Policy):**
   - Block **all** updates (`BEFORE UPDATE` without `WHEN` clause), **and** either:
     - Change `AuditLog.user` `on_delete=models.PROTECT` (causing `permanent_delete_user_account` to return `409 Conflict` for any user with audit history — forcing `deactivate_user_account`), **or**
     - Denormalize an immutable `actor_email` / `actor_user_id` snapshot and change `AuditLog.user` `on_delete=models.DO_NOTHING` / `db_constraint=False`.
   - **Requirement:** Requires model/service/test changes outside `apps/audit/migrations/` and explicit product approval because `test_founder_can_permanently_delete_admin_user` currently expects `User` hard-deletion to succeed.

---

## 8. Migration, Test-DB & Rollback Impact

1. **Migration Requirement:** Yes — adding persistent SQLite triggers cleanly requires a Django migration in `apps/audit/migrations/` (e.g., `0002_auditlog_immutability_triggers.py`, `dependencies = [("audit", "0001_initial")]`) so both existing databases (`migrate`) and fresh/in-memory test databases (`TestCase` test bootstrap) receive the triggers automatically.
2. **Engine Guard:** Must be engine-gated via `migrations.RunPython(apply_triggers, drop_triggers)` checking `schema_editor.connection.vendor == "sqlite"` (using `CREATE TRIGGER IF NOT EXISTS` / `DROP TRIGGER IF EXISTS`) so migrating against PostgreSQL in the future does not fail with SQLite syntax errors (`RAISE(ABORT, ...)`). PostgreSQL deployments should pair this with a PL/pgSQL trigger branch and/or `REVOKE UPDATE, DELETE ON audit_auditlog`.
3. **Rollback Safety:**
   - Rolling back `audit` to `0001_initial` (`manage.py migrate audit 0001_initial`) executes `DROP TRIGGER IF EXISTS ...`, cleanly removing the triggers with **zero data loss** to existing `1,358` `AuditLog` rows.
   - *(Standard Django note:)* Rolling back past `0001_initial` (`migrate audit zero`) executes `DROP TABLE "audit_auditlog"`, which destroys all rows regardless of triggers (and SQLite automatically drops triggers attached to a dropped table).
4. **CRITICAL Test Database & `TransactionTestCase` (`sql_flush`) Interaction:**
   - Inspected Django 5.2's SQLite backend (`venv/Lib/site-packages/django/db/backends/sqlite3/operations.py:232-251`): `DatabaseOperations.sql_flush` has no `TRUNCATE` on SQLite and therefore emits **`DELETE FROM "audit_auditlog";`**!
   - Normal `TestCase` / `APITestCase` suites isolate tests via transaction savepoints/rollbacks and do **not** run `sql_flush` between tests, so triggers work seamlessly there.
   - **However**, `FounderSlotConcurrencyTests` ([apps/accounts/test_targeted_remediation.py:683](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/test_targeted_remediation.py#L683)) subclasses **`TransactionTestCase`**, which runs `flush` (`DELETE FROM "audit_auditlog";`) before/after execution. As long as `audit_auditlog` has `0` rows during `FounderSlotConcurrencyTests`, SQLite's `FOR EACH ROW` `BEFORE DELETE` trigger does not fire. **If any `TransactionTestCase` inserts an `AuditLog` row and lets Django `flush` run during teardown**, `flush` will fail with `CommandError: Database default couldn't be flushed` because `BEFORE DELETE` aborts `DELETE FROM "audit_auditlog"`! Any future `TransactionTestCase` creating `AuditLog` rows would need custom cleanup or must avoid `AuditLog` writes without temporarily bypassing/handling flush.

---

## 9. Existing Data Preservation Analysis

Verified from read-only inspection of live `db.sqlite3`:
- **`django_migrations` (`audit`):** Only `0001_initial` (`id=19`, applied `2026-09-09 09:13:06.282209`). No pending migrations.
- **Row Counts:** **`1,358`** `AuditLog` records (`id` range `1..1358`, `created_at` from `2026-09-09 09:21:15` to `2026-12-03 07:22:26`).
- **Action Breakdown:** `CREATE` (669), `UPDATE` (275), `DELETE` (151), `LOGIN` (146), `LOGOUT` (42), `FAILED_LOGIN` (39), `DEACTIVATE` (11), `ACCESS_DENIED` (10), `ACTIVATE` (6), `PASSWORD_RESET_REQUEST` (5), `PASSWORD_RESET_CONFIRM` (4).
- **Compatibility:** Creating `BEFORE UPDATE` / `BEFORE DELETE` triggers performs pure schema/trigger DDL (`CREATE TRIGGER ...`) and does **not** touch, rewrite, lock-migrate, or invalidate any of the `1,358` existing rows or `4` indexes. Applying and reverting `0002` leaves every row intact.

---

## 10. Risks, Threat Model & Security Limitations

- **What SQLite Triggers Meaningful Improve:**
  - Defends against accidental `cursor.execute("UPDATE/DELETE FROM audit_auditlog ...")` in application code, management commands, Django shell sessions, or third-party Django internals (`sql.UpdateQuery` / ORM extensions).
  - Defends against SQL-injection payloads attempting to erase or rewrite existing audit logs via `UPDATE`/`DELETE` DML.
  - Enforces append-only semantics inside the database file itself for every application/test connection.
- **What SQLite Triggers DO NOT Protect Against (Hard Threat-Model Boundary):**
  - SQLite runs embedded inside the host filesystem without database user roles, `GRANT`/`REVOKE`, or a separate DB server privilege boundary.
  - Triggers **do NOT protect** against an OS administrator, compromised host shell, or operator with write access to `db.sqlite3` who can execute `DROP TRIGGER`, run `PRAGMA writable_schema = ON`, open `db.sqlite3` in a SQLite editor, or overwrite/delete the `db.sqlite3` file itself.
  - Full tamper-evidence against a privileged host/DB operator requires client-server PostgreSQL with restricted application DB roles (`REVOKE UPDATE, DELETE, TRUNCATE`) and/or cryptographic hash chaining + off-host WORM log replication.

---

## 11. Exact Recommended Implementation Steps (When Approved)

1. **Confirm Product Choice on `AuditLog.user` Deletion Policy:**
   - Choose **Option A** (strict `DELETE` trigger + `WHEN` clause on `BEFORE UPDATE` allowing only `user_id: non-NULL -> NULL` for `permanent_delete_user_account`), **or Option B** (blanket `BEFORE UPDATE` + refactor `AuditLog.user` / `permanent_delete_user_account`).
2. **Add Positional-Arg Hardening in `AuditLogQuerySet.bulk_create`:**
   - In `apps/audit/models.py:17-20`, bind explicit parameters `(self, objs, batch_size=None, ignore_conflicts=False, update_conflicts=False, update_fields=None, unique_fields=None)` so positional `update_conflicts=True` is also blocked cleanly.
3. **Create Migration `apps/audit/migrations/0002_auditlog_immutability_triggers.py`:**
   - Depend on `[("audit", "0001_initial")]`.
   - Use `migrations.RunPython` gated on `schema_editor.connection.vendor == "sqlite"` with clean `reverse_sql` / `drop_triggers` helper (`DROP TRIGGER IF EXISTS ...`).
4. **Update `AuditLog` Model Docstring / Docs (Minimal):**
   - Document the DB trigger enforcement and `SET_NULL` / PostgreSQL production caveats.
5. **Add Dedicated Audit Test Suite (`apps/audit/tests.py`):**
   - Implement tests under standard `TestCase` / `APITestCase` (avoiding `TransactionTestCase` `sql_flush` failures) and run full verification (`apps.audit`, `apps.accounts`, full `apps` suite, `manage.py check`, `makemigrations --check --dry-run`).

---

## 12. Test Plan (Post-Implementation)

1. **Trigger Presence Check:** Assert `sqlite_master` contains both `BEFORE UPDATE` and `BEFORE DELETE` triggers on `audit_auditlog` on a migrated test DB.
2. **Legitimate Append Paths Succeed:** Verify `log_audit`, `log_create`, `log_update`, `log_delete`, `AuditLog.objects.create(...)`, and `AuditLog.objects.bulk_create([...])` continue inserting rows normally.
3. **Raw SQL `UPDATE` & `DELETE` Blocked:** Execute `connection.cursor().execute("UPDATE audit_auditlog SET action = 'TAMPERED' WHERE id = %s", [entry.id])` and `"DELETE FROM audit_auditlog WHERE id = %s"` and verify `DatabaseError` / `IntegrityError` is raised and the row remains unchanged (`action`, `old_value`, `new_value`, count preserved).
4. **ORM & Positional `bulk_create` Bypass Blocked:** Verify `save()`, `delete()`, `QuerySet.update()`, `QuerySet.delete()`, `bulk_update()`, keyword `bulk_create(..., update_conflicts=True)`, and positional `bulk_create([obj], None, False, True, ...)` all raise `PermissionError`.
5. **Django Admin Blocked:** Verify `AuditLogAdmin` `has_add_permission`, `has_change_permission`, and `has_delete_permission` all return `False` for `FOUNDER` and `ADMIN` request users.
6. **`permanent_delete_user_account` Compatibility:** Create an Admin with existing `AuditLog` entries (e.g., `LOGIN` + `CREATE`), invoke `permanent_delete_user_account(actor=founder, target_user=admin)`, and verify expected behavior matches chosen Option A (`user_id -> NULL`, audit event preserved) or Option B (`409 Conflict` / snapshot preservation).
7. **Migration Rollback & Reapply Check (Test/Temp DB Copy Only):** Verify `migrate audit 0001_initial` removes triggers without deleting rows, and `migrate audit 0002` restores triggers cleanly, alongside `FounderSlotConcurrencyTests` passing in full `manage.py test apps`.
