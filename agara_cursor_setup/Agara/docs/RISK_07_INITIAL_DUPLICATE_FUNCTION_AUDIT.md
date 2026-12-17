# RISK-07 – Initial Audit: Shadowed Duplicate Function Investigation (`apps/projects/services.py`)

**Document ID:** `ARCHIFLOW-RISK-07-AUDIT-001`  
**Audit Date:** `2026-12-08`  
**Audit Mode:** STRICT READ-ONLY INVESTIGATION & DOCUMENTATION ONLY *(No Python source code, tests, migrations, settings, frontend files, RISK-06 sign-off docs, or database records were modified)*  
**Target File:** [apps/projects/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/services.py) (`3,306` lines)

---

## 1. Audit Scope & Date

- **Date:** `2026-12-08`
- **Strict Scope (Six Target Functions in [apps/projects/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/services.py)):**
  1. `create_query`
  2. `update_query_status`
  3. `create_query_comment`
  4. `create_daily_log`
  5. `update_daily_log`
  6. `soft_delete_daily_log`
- **Directly Interleaved Dependencies Found Inside Duplicate Blocks:** AST inspection of [apps/projects/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/services.py) identified **zero other duplicated functions** outside these six names, **four duplicated query exception classes** (`QueryNotFoundError`, `InactiveProjectQueryError`, `InvalidQueryStatusTransitionError`, `InternalCommentForbiddenError` — defined 5 times each alongside the query functions), and **five unique non-duplicate definitions** interleaved inside Block #1 (`L290-L671`):
  - `CommentNotFoundError` (`L324-L334`)
  - `CommentPermissionDeniedError` (`L340-L350`)
  - `QueryPermissionDeniedError` (`L353-L358`)
  - `update_query` (`L470-L549`)
  - `delete_query` (`L552-L605`)
- **Out-of-Scope RISK-07 Hygiene Items Noted Separately:** Other broader RISK-07 items documented in [AUTHORIZATION_FINAL_SIGN_OFF_AUDIT.md](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/docs/AUTHORIZATION_FINAL_SIGN_OFF_AUDIT.md) (e.g., `DEBUG = True` default, unused `ROLE_FLAGS[UserRole.CO_FOUNDER]`, unused view permission imports) were outside this audit's scope and were not altered or investigated beyond confirming non-interference with these six functions.

---

## 2. Current RISK-06 Status

- **RISK-06 Authorization Hardening:** **`COMPLETE / CLOSED`** (`2026-12-08`)
- **RISK-06 Milestones `M1–M5`:** All **Accepted** (`M5: PASS / Accepted`) per [AUTHORIZATION_FINAL_SIGN_OFF_AUDIT.md](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/docs/AUTHORIZATION_FINAL_SIGN_OFF_AUDIT.md) and [RISK_06_M5_FINAL_VERIFICATION_REPORT.md](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/docs/RISK_06_M5_FINAL_VERIFICATION_REPORT.md).
- **Latest Verified Baseline (`2026-12-08`):** `1,116/1,116` backend tests passed (`0` failed, `0` errors, `0` skipped); `manage.py check` clean; `makemigrations --check --dry-run` reported `No changes detected`; live `db.sqlite3` SHA-256 `81de80b0beabb630c6afb7138671293933fe3ceac7677692ff44e78b6e80e6e4` (`9` Users, `4` Clients, `1,375` AuditLogs, both RISK-03 triggers intact).
- **RISK-07 Status:** **Pending** — Initial read-only audit only; implementation has **NOT** started.

---

## 3. Six-Function Definition Inventory (Plus Interleaved Exception Classes)

AST parsing across [apps/projects/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/services.py) confirms the following exact top-level definitions in source order:

### 3.1 Target Mutation Functions

| Function | Def # | Exact Lines | Signature (Keyword-Only Parameters) | Decorators | Runtime Status |
| :--- | :---: | :--- | :--- | :---: | :--- |
| `create_query` | #1 | `L362-L404` | `(*, user, project_id, subject, description, request=None)` | None | **Shadowed** |
| `create_query` | #2 | `L1304-L1346` | `(*, user, project_id, subject, description, request=None)` | None | **Shadowed** |
| `create_query` | #3 | `L1545-L1587` | `(*, user, project_id, subject, description, request=None)` | None | **Shadowed** |
| `create_query` | #4 | `L1785-L1827` | `(*, user, project_id, subject, description, request=None)` | None | **Shadowed** |
| **`create_query`** | **#5** | **`L1991-L2045`** | `(*, user, project_id, subject, description, request=None)` | **None** | **EFFECTIVE** |
| `update_query_status` | #1 | `L407-L467` | `(*, user, query_id, new_status, request=None)` | None | **Shadowed** |
| `update_query_status` | #2 | `L1349-L1409` | `(*, user, query_id, new_status, request=None)` | None | **Shadowed** |
| `update_query_status` | #3 | `L1590-L1650` | `(*, user, query_id, new_status, request=None)` | None | **Shadowed** |
| `update_query_status` | #4 | `L1830-L1890` | `(*, user, query_id, new_status, request=None)` | None | **Shadowed** |
| **`update_query_status`** | **#5** | **`L2048-L2108`** | `(*, user, query_id, new_status, request=None)` | **None** | **EFFECTIVE** |
| `create_query_comment` | #1 | `L609-L671` | `(*, user, query_id, content, visibility=None, request=None)` | None | **Shadowed** |
| `create_query_comment` | #2 | `L1412-L1474` | `(*, user, query_id, content, visibility=None, request=None)` | None | **Shadowed** |
| `create_query_comment` | #3 | `L1653-L1715` | `(*, user, query_id, content, visibility=None, request=None)` | None | **Shadowed** |
| `create_query_comment` | #4 | `L1893-L1955` | `(*, user, query_id, content, visibility=None, request=None)` | None | **Shadowed** |
| **`create_query_comment`** | **#5** | **`L2111-L2189`** | `(*, user, query_id, content, visibility=None, request=None)` | **None** | **EFFECTIVE** |
| `create_daily_log` | #1 | `L2868-L2951` | `(*, user, project_id, validated_data, request=None)` | None | **Shadowed** |
| **`create_daily_log`** | **#2** | **`L3081-L3166`** | `(*, user, project_id, validated_data, request=None)` | **None** | **EFFECTIVE** |
| `update_daily_log` | #1 | `L2954-L3041` | `(*, user, daily_log, validated_data, request=None)` | None | **Shadowed** |
| **`update_daily_log`** | **#2** | **`L3169-L3259`** | `(*, user, daily_log, validated_data, request=None)` | **None** | **EFFECTIVE** |
| `soft_delete_daily_log` | #1 | `L3044-L3078` | `(*, user, daily_log, request=None)` | None | **Shadowed** |
| **`soft_delete_daily_log`** | **#2** | **`L3262-L3299`** | `(*, user, daily_log, request=None)` | **None** | **EFFECTIVE** |

### 3.2 Interleaved Duplicated Exception Classes & Unique Interleaved Definitions

| Symbol | Count | Exact Line Ranges | Effective Lines | Critical Note |
| :--- | :---: | :--- | :--- | :--- |
| `QueryNotFoundError` | 5 | `L290-295`, `L1272-1277`, `L1513-1518`, `L1753-1758`, `L1959-1964` | **`L1959-L1964`** | Identical across all 5 copies; unique `update_query` / `delete_query` (`L470-L605`) resolve `QueryNotFoundError` at runtime to `L1959`. |
| `InactiveProjectQueryError` | 5 | `L298-303`, `L1280-1285`, `L1521-1526`, `L1761-1766`, `L1967-1972` | **`L1967-L1972`** | Identical across all 5 copies. |
| `InvalidQueryStatusTransitionError` | 5 | `L306-311`, `L1288-1293`, `L1529-1534`, `L1769-1774`, `L1975-1980` | **`L1975-L1980`** | Identical across all 5 copies. |
| `InternalCommentForbiddenError` | 5 | `L314-319`, `L1296-1301`, `L1537-1542`, `L1777-1782`, `L1983-1988` | **`L1983-L1988`** | Identical across all 5 copies. |
| `CommentNotFoundError` | **1** | `L324-L334` | `L324-L334` | **UNIQUE** — inside Block #1; must NOT be deleted. |
| `CommentPermissionDeniedError` | **1** | `L340-L350` | `L340-L350` | **UNIQUE** — inside Block #1; must NOT be deleted. |
| `QueryPermissionDeniedError` | **1** | `L353-L358` | `L353-L358` | **UNIQUE** — inside Block #1; must NOT be deleted. |
| `update_query` | **1** | `L470-L549` | `L470-L549` | **UNIQUE** — inside Block #1 between shadowed `update_query_status` and `create_query_comment`; must NOT be deleted. |
| `delete_query` | **1** | `L552-L605` | `L552-L605` | **UNIQUE** — inside Block #1 immediately after `update_query`; must NOT be deleted. |

---

## 4. Effective Runtime Binding Analysis

- Python executes top-level `class` and `def` statements sequentially during `import apps.projects.services`.
- Each subsequent `def <name>` or `class <name>` rebinds that identifier in `apps.projects.services.__dict__`.
- Therefore, **only the final definition** in module order is bound on `apps.projects.services`:
  - `create_query` -> `L1991-L2045` (Def #5)
  - `update_query_status` -> `L2048-L2108` (Def #5)
  - `create_query_comment` -> `L2111-L2189` (Def #5)
  - `create_daily_log` -> `L3081-L3166` (Def #2)
  - `update_daily_log` -> `L3169-L3259` (Def #2)
  - `soft_delete_daily_log` -> `L3262-L3299` (Def #2)
  - `QueryNotFoundError`, `InactiveProjectQueryError`, `InvalidQueryStatusTransitionError`, `InternalCommentForbiddenError` -> `L1959-L1988` (Def #5)
- **Shadowed Unreachability Confirmed:** All earlier definitions (`#1–#4` for query functions/exceptions; `#1` for daily log functions) have zero decorators registering them elsewhere (no signals, no registries, no class methods), and no code inside `apps/projects/services.py` captures or invokes an earlier function object before rebinding occurs. Consequently, all shadowed definitions are completely unreachable at runtime via `apps.projects.services` or `from apps.projects.services import ...`.
- **Critical Exception Binding Subtleties:** Because `update_query` (`L470-L549`) and `delete_query` (`L552-L605`) look up `QueryNotFoundError` dynamically at call time in module globals, they raise the **effective** `QueryNotFoundError` (`L1959`). Removing `L1959` without preserving one canonical `QueryNotFoundError` above callers would alter identity or fail if another block were wrongly pruned.

---

## 5. Earlier vs Effective Implementation Comparison (`difflib` Verified)

Programmatic `difflib` comparison across all copies established two exact structural facts:

1. **Query Block Duplication (`#1` == `#2` == `#3` == `#4` byte-for-byte):**
   - Copies `#1` (`L290-467`, `L609-671`), `#2` (`L1272-1474`), `#3` (`L1513-1715`), and `#4` (`L1753-1955`) of the 4 exceptions + 3 query functions are **100% line-for-line identical** copies of the pre-RISK-06 implementation (likely left behind by repeated historical merges/append edits around finance/permanent-delete helpers at `L675-1266`, `L1478-1506`, `L1719-1747`).
   - Only Copy `#5` (`L1959-2189`) contains the **RISK-06 Milestone 4** hardening.
2. **Daily Log Duplication (`#1` vs `#2`):**
   - Copy `#1` (`L2868-3078`) is the pre-RISK-06 Milestone 4 implementation (Client-only exclusion + `get_active_project`).
   - Copy `#2` (`L3081-3299`) is identical in validation, atomicity, and audit payloads, differing **only** in adding `enforce_permission(user, ("calendar.manage", "site_progress.manage"), ...)` and replacing `get_active_project` with `Project.objects.filter(pk=project_id).first()` in `create_daily_log`.

### Behavioral Differences That Would Break if Shadowed Code Were Kept Instead of Effective Code
- **If Copy `#1–#4` of `create_query` ran:** Unauthenticated/missing/inactive users would receive `ProjectNotFoundError` (404) instead of `PermissionDenied`; staff with `queries.manage=True` and `projects.view=False` would be wrongly blocked on `get_active_project` (`projects.view`); cross-client calls would raise `ProjectNotFoundError` instead of `PermissionDenied` on direct service calls; zero-perm/CO_FOUNDER/invalid-role checks would only trigger indirectly through `projects.view`.
- **If Copy `#1–#4` of `update_query_status` ran:** `queries.view`-only Admins could transition query statuses (bypassing `queries.manage`!), and `None`/`AnonymousUser`/inactive callers would receive `QueryNotFoundError` instead of `PermissionDenied`.
- **If Copy `#1–#4` of `create_query_comment` ran:** `queries.view`-only Admins could create public or `INTERNAL` comments (bypassing `queries.manage`!), `None`/`AnonymousUser`/inactive callers would receive `QueryNotFoundError` instead of `PermissionDenied`, and cross-client Client calls would raise `QueryNotFoundError` instead of logging `ACCESS_DENIED` + `PermissionDenied`.
- **If Copy `#1` of `create_daily_log`, `update_daily_log`, `soft_delete_daily_log` ran:** **Critical RISK-06 regression** — `AnonymousUser`, inactive Founders/Admins, deprecated `CO_FOUNDER`, invalid roles, view-only Admins (`site_progress.view` / `calendar.view`), and `user=None` (on `update_daily_log`, `soft_delete_daily_log`, and `Project`-instance `create_daily_log`) would **all succeed** in mutating or deleting Daily Logs without authorization! Furthermore, `calendar.manage`-only Admins lacking `projects.view` would fail in `create_daily_log` when passing an integer `project_id`.
- **If Block #1 (`L290-671`) Were Deleted Blindly:** Unique definitions `CommentNotFoundError` (`L324`), `CommentPermissionDeniedError` (`L340`), `QueryPermissionDeniedError` (`L353`), `update_query` (`L470`), and `delete_query` (`L552`) would be destroyed!

---

## 6. Effective Business Logic Inventory

### 6.1 `create_query` (`L1991-L2045`)
- **Models:** Reads `Project` (`select_related("client")`, active manager excluding `is_deleted=True`); creates `ClientQuery`.
- **Selectors / Helpers Called:** `is_active_authenticated_user`, `has_active_client_profile`, `log_cross_project_client_denial`, `enforce_permission`, `log_create`, `get_client_ip`.
- **Validation & Business Rules:** Strips `subject` and `description`; forces `status=QueryStatus.OPEN` (`"open"`), `created_by=user`. Clients may only target active projects (`project.is_active == True`, else raises `InactiveProjectQueryError`). Authorized staff (`queries.manage`) may create queries on any non-deleted project (even `ON_HOLD`/`COMPLETED`). Missing/soft-deleted project raises `ProjectNotFoundError`.
- **Direct-Call Validation Note:** Does **not** explicitly check empty/whitespace-only or `None` `subject`/`description` inside `create_query` (`AttributeError` if `None`; empty string allowed in raw ORM if called directly without `ClientQueryWriteSerializer` in `query_views.py:L85`).
- **Transaction & Audit:** `with transaction.atomic():` creates `ClientQuery` and writes `AuditAction.CREATE` (`entity_type="ClientQuery"`). Returns `ClientQuery` instance. Zero external network/Cloudinary side effects.

### 6.2 `update_query_status` (`L2048-L2108`)
- **Models:** Queries `ClientQuery` (`select_related("project", "project__client").filter(pk=query_id, project__is_deleted=False)`); updates `ClientQuery`.
- **Selectors / Helpers Called:** `enforce_permission`, `log_update`, `get_client_ip`.
- **Validation & Business Rules:** Normalizes `new_status` (`str(new_status).strip().lower()`). Validates membership in `dict(QueryStatus.CHOICES)` (`open`, `in_progress`, `resolved`, `closed`) and enforces `VALID_QUERY_STATUS_TRANSITIONS` (`apps/projects/constants.py:L51-56`) when changing status; no-op same-status transition is allowed. Sets `resolved_at = timezone.now()` and `resolved_by = user` (only if not already set) when moving to `resolved`/`closed`; clears `resolved_at = None`, `resolved_by = None` when reopening to `open`/`in_progress`.
- **Exceptions & Audit:** Raises `PermissionDenied`, `QueryNotFoundError`, `InvalidQueryStatusTransitionError`. `with transaction.atomic():` saves `["status", "resolved_at", "resolved_by", "updated_at"]` and logs `AuditAction.UPDATE`. Returns updated `ClientQuery`.

### 6.3 `create_query_comment` (`L2111-L2189`)
- **Models:** Queries `ClientQuery` (`select_related("project").filter(pk=query_id, project__is_deleted=False)`); creates `ClientQueryComment`.
- **Selectors / Helpers Called:** `is_active_authenticated_user`, `has_active_client_profile`, `log_cross_project_client_denial`, `enforce_permission`, `log_create`, `get_client_ip`.
- **Validation & Business Rules:** Strips `content`. For `CLIENT`, defaults `visibility` to `CommentVisibility.CLIENT_VISIBLE` (`"client_visible"`) and raises `InternalCommentForbiddenError` if `"internal"` is passed. For staff (`queries.manage`), normalizes `visibility`; invalid/unknown values fall back silently to `CLIENT_VISIBLE`.
- **Audit Redaction:** Logs `AuditAction.CREATE` (`entity_type="ClientQueryComment"`): records `content_preview` (truncated at 100 chars + `"..."`) for `CLIENT_VISIBLE`, and records `{"internal": True}` (without comment text) for `INTERNAL`.
- **Direct-Call Validation Note:** Does **not** explicitly reject empty/whitespace/None `content` at the service layer (`ClientQueryCommentWriteSerializer` enforces this at HTTP boundary).
- **Transaction & Return:** Atomic create + audit; returns `ClientQueryComment`.

### 6.4 `create_daily_log` (`L3081-L3166`)
- **Models:** Reads `Project` (`Project.objects.filter(pk=project_id).first()`); creates `DailyLog`.
- **Selectors / Helpers Called:** `enforce_permission`, `daily_log_to_audit_dict`, `log_create`, `get_client_ip`.
- **Validation & Business Rules:** Accepts `project_id` as either `int` or `Project` instance (rejects `is_deleted=True` / missing with `ProjectNotFoundError`). Copies `validated_data` and strips protected keys (`project`, `project_id`, `created_by`, `created_by_id`, `is_deleted`, `deleted_at`, `deleted_by`). Validates `date` (`YYYY-MM-DD` string, `datetime`, or `date`), `workers` (non-negative int, default `0`), and non-empty stripped `summary`, raising `InvalidDailyLogError` on violations. Assigns `created_by = user`. Does **not** modify `project.progress_percent`.
- **Transaction & Return:** Atomic create + `AuditAction.CREATE` (`entity_type="DailyLog"`); returns `DailyLog`.

### 6.5 `update_daily_log` (`L3169-L3259`)
- **Models:** Checks `Project.all_objects.filter(pk=daily_log.project_id, is_deleted=True).exists()`; updates `DailyLog`.
- **Selectors / Helpers Called:** `enforce_permission`, `daily_log_to_audit_dict`, `log_update`, `get_client_ip`.
- **Validation & Business Rules:** Rejects soft-deleted `daily_log` (`DailyLogNotFoundError`) and soft-deleted parent project (`InvalidProjectError`). Rejects project reassignment via `project` or `project_id` (`InvalidProjectError`). Strips `created_by*` / deletion metadata. Validates `date`, non-negative `workers`, non-empty `summary` (`InvalidDailyLogError`). Captures `old_value` before mutating attributes, saves inside `transaction.atomic()`, logs `AuditAction.UPDATE`, leaves `project.progress_percent` untouched, and returns `daily_log`.

### 6.6 `soft_delete_daily_log` (`L3262-L3299`)
- **Models:** Soft-deletes `DailyLog` (`is_deleted=True`, `deleted_at=timezone.now()`, `deleted_by=user`, `save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])`).
- **Selectors / Helpers Called:** `enforce_permission`, `daily_log_to_audit_dict`, `log_delete`, `get_client_ip`.
- **Validation & Business Rules:** Preserves **idempotency**: after passing `enforce_permission`, if `daily_log.is_deleted` is already `True`, returns `daily_log` immediately without rewriting timestamps or duplicating `AuditAction.DELETE`. Atomic save + audit; leaves `project.progress_percent` untouched.

---

## 7. Authorization & Security Comparison

| Target Function | Shadowed Security Behavior (Pre-M4 Flaws) | Effective Security Behavior (RISK-06 Preserved) | Guard Location vs DB Write |
| :--- | :--- | :--- | :--- |
| **`create_query`** | Relied on `get_active_project`: returned `ProjectNotFoundError` for `None`/anon/inactive and blocked `queries.manage` staff missing `projects.view`; cross-client raised `ProjectNotFoundError`. | `is_active_authenticated_user` -> `PermissionDenied` on `None`/anon/inactive; Client validates `has_active_client_profile`, own-client (`log_cross_project_client_denial` + `PermissionDenied`), `is_active` (`InactiveProjectQueryError`); staff runs `enforce_permission("queries.manage")` (`CO_FOUNDER`/invalid/missing-perm Admin -> `PermissionDenied` + `ACCESS_DENIED`). | **Before** DB lookup (staff) and **before** `ClientQuery` write (Client). |
| **`update_query_status`** | Only checked `role == CLIENT`; allowed `queries.view`-only Admin, and returned `QueryNotFoundError` for `None`/anon/inactive. | Studio-only `enforce_permission(user, "queries.manage", ...)` before DB query (`None`, anon, inactive, Client, `CO_FOUNDER`, invalid role, `queries.view`-only Admin all receive `PermissionDenied` + `ACCESS_DENIED`). | **First statement** before DB query/mutation. |
| **`create_query_comment`** | Relied on `get_query`: allowed `queries.view`-only Admin (even for `INTERNAL`), returned `QueryNotFoundError` for `None`/anon/inactive/cross-client. | `is_active_authenticated_user` first; Client checks `has_active_client_profile`, `project.client_id == user.client_id` (`log_cross_project_client_denial` + `PermissionDenied`), blocks `INTERNAL` (`InternalCommentForbiddenError`); staff enforces `enforce_permission("queries.manage")` before DB query. | **Before** DB query (staff) and **before** `ClientQueryComment` write (Client). |
| **`create_daily_log`** | Only blocked `role == CLIENT`; allowed `None`/anon/inactive/`CO_FOUNDER`/invalid/unpermitted Admins (or failed with `ProjectNotFoundError` via `get_active_project`); broke `calendar.manage`-only Admin lacking `projects.view`. | `enforce_permission(user, ("calendar.manage", "site_progress.manage"), ...)` first (`None`, anon, inactive, Client, `CO_FOUNDER`, invalid role, view-only Admins -> `PermissionDenied` + `ACCESS_DENIED`); direct `Project` lookup allows `calendar.manage` OR `site_progress.manage` without requiring `projects.view`. | **First statement** before DB lookup/create. |
| **`update_daily_log`** | Only blocked `role == CLIENT`; allowed `None`, anon, inactive, `CO_FOUNDER`, invalid role, view-only Admins to mutate daily logs! | `enforce_permission(user, ("calendar.manage", "site_progress.manage"), ...)` first -> fail-closed `PermissionDenied` + `ACCESS_DENIED` on all unauthorized actors. | **First statement** before validation/mutation. |
| **`soft_delete_daily_log`** | Only blocked `role == CLIENT`; allowed `None`, anon, inactive, `CO_FOUNDER`, invalid role, view-only Admins to soft-delete daily logs! | `enforce_permission(user, ("calendar.manage", "site_progress.manage"), ...)` first -> fail-closed `PermissionDenied` before even the idempotency short-circuit (`daily_log.is_deleted`). | **First statement** before idempotency check or mutation. |

---

## 8. Complete Caller & Dependency Inventory

Backend-wide search across `apps/` and `config/` (`query_views.py`, `site_progress_views.py`, `urls.py`, `query_urls.py`, `selectors.py`, `serializers.py`, `core/seed/`, `migrations/`, and all `test*.py`) established:

- **Zero callers** in other service modules, selectors, serializers, Django signals, management commands, `apps/core/seed/`, or background tasks.
- **Zero module-alias / dynamic `getattr` / `@patch` monkeypatches** targeting these 6 functions anywhere in the repository.

### 8.1 Production DRF View Callers

| Caller File & Line | Called Function | Arguments Passed | View Permission & User Context | Exception / Return Handling & Notes |
| :--- | :--- | :--- | :--- | :--- |
| [apps/projects/query_views.py:L90](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/query_views.py#L90) (`ProjectQueryListCreateView.post`, `/api/projects/<id>/queries/`) | `create_query` | `user=request.user`, `project_id`, `subject`, `description`, `request` | `IsAuthenticated` + `IsStudioOrClientScoped("queries.manage", client_allowed_methods=("GET", "POST"))`; also calls `get_active_project(project_id, user=request.user)` at `L78` (`projects.view` for Admin). | Catches `InactiveProjectQueryError` (`400`), `ProjectNotFoundError` (`404`); serializes `ClientQuery` (`201`). *Note: `L78` requires `projects.view` for Admins over HTTP while direct `create_query` only requires `queries.manage`.* |
| [apps/projects/query_views.py:L216](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/query_views.py#L216) (`QueryStatusUpdateView.patch`, `/api/queries/<id>/status/`) | `update_query_status` | `user=request.user`, `query_id`, `new_status=serializer.validated_data["status"]`, `request` | `IsAuthenticated` + `IsStudioPermission("queries.manage")` (`L195`); rejects `CLIENT` (`L198`) and calls `get_query` (`L204`). | Catches `InvalidQueryStatusTransitionError` (`400`), `QueryNotFoundError` (`404`); returns `ClientQuery` (`200`). |
| [apps/projects/query_views.py:L291](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/query_views.py#L291) (`QueryCommentListCreateView.post`, `/api/queries/<id>/comments/`) | `create_query_comment` | `user=request.user`, `query_id`, `content`, `visibility`, `request` | `IsAuthenticated` + `IsStudioOrClientScoped("queries.manage", client_allowed_methods=("GET", "POST"))`; calls `get_query` (`L267`) and pre-blocks Client `internal` (`L281`). | Catches `InternalCommentForbiddenError` (`400`), `QueryNotFoundError` (`404`); returns `ClientQueryComment` (`201`). |
| [apps/projects/site_progress_views.py:L668](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/site_progress_views.py#L668) (`ProjectDailyLogListCreateView.post`, `/api/projects/<id>/daily-logs/`) | `create_daily_log` | `user=request.user`, `project_id`, `validated_data`, `request` | `IsAuthenticated` + `IsStudioPermission("site_progress.manage")` (`L631`); calls `get_active_project(project_id, user=request.user)` (`L656`). | Catches `ProjectNotFoundError` (`404`), `InvalidDailyLogError` (`400`); returns `DailyLog` (`201`). *(HTTP route restricts to `site_progress.manage`, stricter than service OR-rule `("calendar.manage", "site_progress.manage")`.)* |
| [apps/projects/site_progress_views.py:L728](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/site_progress_views.py#L728) (`DailyLogDetailView.patch`, `/api/projects/<id>/daily-logs/<log_id>/` & `/api/daily-logs/<log_id>/`) | `update_daily_log` | `user=request.user`, `daily_log=log`, `validated_data`, `request` | `IsAuthenticated` + `IsStudioPermission("site_progress.manage")` (`L698`); loads `log` via `get_daily_log` (`L716`). | Catches `DailyLogNotFoundError` (`404`), `InvalidDailyLogError`/`InvalidProjectError`/`ValueError` (`400`); returns `DailyLog` (`200`). |
| [apps/projects/site_progress_views.py:L761](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/site_progress_views.py#L761) (`DailyLogDetailView.delete`, `/api/projects/<id>/daily-logs/<log_id>/` & `/api/daily-logs/<log_id>/`) | `soft_delete_daily_log` | `user=request.user`, `daily_log=log`, `request` | `IsAuthenticated` + `IsStudioPermission("site_progress.manage")` (`L698`); loads `log` via `get_daily_log` (`L754`). | Returns `{"success": True, "message": "Daily log deleted successfully."}` (`200`). |

### 8.2 Interleaved Production Callers (Unique Exception Dependencies)

- [apps/projects/query_views.py:L27-40](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/query_views.py#L27-L40), `L144`, `L175`, `L334`, `L390`: imports and catches `QueryNotFoundError`, `InactiveProjectQueryError`, `InvalidQueryStatusTransitionError`, `InternalCommentForbiddenError`, `CommentNotFoundError`, `CommentPermissionDeniedError`, `QueryPermissionDeniedError`, `update_query`, `delete_query`, `update_query_comment`, `delete_query_comment`.

### 8.3 Test Callers

- [apps/core/test_risk_06_milestone4.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/test_risk_06_milestone4.py) (`L553-L691`, `L744-L761`): Direct Python service calls testing all 6 target functions across `None`, `AnonymousUser`, inactive Founder/Admin, `CO_FOUNDER`, invalid role, unauthorized Admins, authorized Admins, Founders, and own/cross-client Clients.
- [apps/projects/test_daily_logs.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/test_daily_logs.py) (`DailyLogServiceTests` `L331-L661`, `DailyLogSelectorTests` `L710-L796`, `ProjectPermanentDeleteDailyLogProtectionTests` `L828-L851`, `DailyLogAPITests` `L1250-L1259`): Direct calls to `create_daily_log`, `update_daily_log`, `soft_delete_daily_log` plus DRF HTTP tests (`L876-L1357`).
- [apps/projects/test_queries.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/test_queries.py): Exercises `create_query`, `update_query_status`, `create_query_comment` via DRF HTTP endpoints (`35` tests; zero direct imports from `apps.projects.services` — only uses class docstrings/method names `test_client_create_query_*`, `test_staff_can_update_query_status_*`).

---

## 9. Test Coverage Matrix

| Scenario | `create_query` | `update_query_status` | `create_query_comment` | `create_daily_log` | `update_daily_log` | `soft_delete_daily_log` |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Direct service success** | `test_risk_06_milestone4` (`L582, 589`) | `test_risk_06_milestone4` (`L608`) | `test_risk_06_milestone4` (`L640, 646, 652`) | `test_daily_logs` (`L331, 367`), `test_risk_06_m4` (`L751-752`) | `test_daily_logs` (`L465`), `test_risk_06_m4` (`L758`) | `test_daily_logs` (`L607`), `test_risk_06_m4` (`L759-760`) |
| **DRF API / response contract** | `test_queries` (`L100-151`) | `test_queries` (`L243-314`) | `test_queries` (`L319-415`) | `test_daily_logs` (`L987-1357`) | `test_daily_logs` (`L987-1357`) | `test_daily_logs` (`L987-1357`) |
| **Permission denials (`None`/anon/inactive/CO_FOUNDER/unpermitted Admin)** | `test_risk_06_milestone4` (`L559-579`) | `test_risk_06_milestone4` (`L597-606`) | `test_risk_06_milestone4` (`L613-631`) | `test_risk_06_milestone4` (`L746-749`), `test_daily_logs` (`L456`) | `test_risk_06_milestone4` (`L754-756`), `test_daily_logs` (`L593`) | `test_risk_06_milestone4` (`L754-756`), `test_daily_logs` (`L653`) |
| **Client own-project / cross-client rejection** | `test_risk_06_m4` (`L569-587`), `test_queries` (`L100, 139, 208`) | Blocked (`403` / `PermissionDenied`): `test_queries` (`L243`), `test_risk_06_m4` (`L597`) | `test_risk_06_m4` (`L622-645`), `test_queries` (`L319`) | Blocked: `test_daily_logs` (`L456, 1082`), `test_risk_06_m4` (`L746`) | Blocked: `test_daily_logs` (`L593, 1082`), `test_risk_06_m4` (`L754`) | Blocked: `test_daily_logs` (`L653, 1082`), `test_risk_06_m4` (`L754`) |
| **Internal comment restriction** | N/A | N/A | Direct & API: `test_risk_06_m4` (`L632`), `test_queries` (`L375`) | N/A | N/A | N/A |
| **Validation failures** | API only (`test_queries` `L126`); **Missing direct `create_query` `InactiveProjectQueryError` / bad input service test** | API only (`test_queries` `L298`); **Missing direct `InvalidQueryStatusTransitionError` / `QueryNotFoundError` service test** | API only; **Missing direct `QueryNotFoundError` / unknown visibility fallback service test** | Direct & API: `test_daily_logs` (`L381, 1199`) | Direct & API: `test_daily_logs` (`L508, 577, 1199`) | Direct & API (idempotency): `test_daily_logs` (`L607, 1138`) |
| **AuditLog & progress invariance / timeline** | API timeline + `CREATE`: `test_queries` (`L420`), `test_risk_06_m4` (`_assert_no_business_audit`) | API lifecycle (`test_queries` `L258`) + `ACCESS_DENIED` (`test_risk_06_m4`) | API redacted internal audit (`test_queries` `L437`) + `ACCESS_DENIED` | Direct & API (`test_daily_logs` `L331, 1278`) | Direct & API (`test_daily_logs` `L465, 1278`) | Direct & API (`test_daily_logs` `L607, 1278`) |
| **Soft-delete / restore / permanent-delete guard interaction** | `test_queries` (`L946, 974`); `Project.is_deleted` (`L2009`) | `ClientQuery.project__is_deleted=False` (`L2064`) | `ClientQuery.project__is_deleted=False` (`L2132, 2146`) | Soft-deleted project guard (`test_daily_logs` `L447`), permanent delete block (`L826`) | Soft-deleted log & project guards (`test_daily_logs` `L569, 577`) | Idempotent soft-delete (`L633`), permanent delete block (`L844`) |
| **Transaction rollback on audit failure** | **Missing explicit rollback test** | **Missing explicit rollback test** | **Missing explicit rollback test** | **Missing explicit rollback test** | **Missing explicit rollback test** | **Missing explicit rollback test** |

---

## 10. Per-Function Cleanup Risk Assessment

| Function | Defs | Effective | Shadowed | Key Behavioral / Security Risk | Caller Risk | Coverage Confidence | Cleanup Approach |
| :--- | :---: | :--- | :--- | :--- | :---: | :---: | :--- |
| **`create_query`** | 5 | `L1991-2045` | `L362`, `L1304`, `L1545`, `L1785` | Interleaved with unique `update_query`/`delete_query` and unique exceptions in Block #1; shadowed copies lack RISK-06 guards. | Low *(once Block #1 unique defs preserved)* | Medium-High *(direct validation/rollback tests missing)* | Remove shadowed `L362-404`, `L1304-1346`, `L1545-1587`, `L1785-1827`; keep single `L1991` effective implementation. |
| **`update_query_status`** | 5 | `L2048-2108` | `L407`, `L1349`, `L1590`, `L1830` | Shadowed copies omit `queries.manage` check; interleaved near unique `update_query` (`L470`). | Low | Medium-High *(direct `InvalidQueryStatusTransitionError`/`QueryNotFoundError` tests missing)* | Remove shadowed `L407-467`, `L1349-1409`, `L1590-1650`, `L1830-1890`; keep single `L2048` effective implementation. |
| **`create_query_comment`** | 5 | `L2111-2189` | `L609`, `L1412`, `L1653`, `L1893` | Shadowed copies allow `queries.view`-only Admin to post internal comments. | Low | Medium-High *(direct `QueryNotFoundError`/rollback tests missing)* | Remove shadowed `L609-671`, `L1412-1474`, `L1653-1715`, `L1893-1955`; keep single `L2111` effective implementation. |
| **`create_daily_log`** | 2 | `L3081-3166` | `L2868-2951` | Shadowed `#1` fails open for `None`/anon/inactive/`CO_FOUNDER`/view-only Admin and blocks `calendar.manage`-only Admin via `get_active_project`. | Very Low | High (`test_daily_logs` + `test_risk_06_milestone4`) | Remove shadowed `L2868-2951`; keep effective `L3081-3166`. |
| **`update_daily_log`** | 2 | `L3169-3259` | `L2954-3041` | Shadowed `#1` fails open for all non-client callers. | Very Low | High (`test_daily_logs` + `test_risk_06_milestone4`) | Remove shadowed `L2954-3041`; keep effective `L3169-3259`. |
| **`soft_delete_daily_log`** | 2 | `L3262-3299` | `L3044-3078` | Shadowed `#1` fails open for all non-client callers. | Very Low | High (`test_daily_logs` + `test_risk_06_milestone4`) | Remove shadowed `L3044-3078`; keep effective `L3262-3299`. |

---

## 11. Recommended Cleanup Strategy

**Recommended Approach: Surgical Removal of Exact Shadowed Definitions While Preserving Every Effective Implementation and Every Interleaved Unique Symbol.**

1. **Preserve Unique Interleaved Query Symbols (`L324-358`, `L470-605`):**
   - Retain `CommentNotFoundError`, `CommentPermissionDeniedError`, `QueryPermissionDeniedError`, `update_query`, and `delete_query` untouched (or keep them grouped cleanly in a single canonical Query Service section alongside the 4 query exception classes).
2. **Deduplicate Query Exceptions (`4` Classes):**
   - Consolidate `QueryNotFoundError`, `InactiveProjectQueryError`, `InvalidQueryStatusTransitionError`, and `InternalCommentForbiddenError` to **one** definition each, placed cleanly **above** `update_query`, `delete_query`, and the remaining query functions so module ordering is clear and linter-clean (zero `F811` redefinition warnings).
3. **Remove Only Shadowed Function Copies:**
   - Delete shadowed copies `#1–#4` of `create_query`, `update_query_status`, and `create_query_comment` (leaving effective `#5` implementations unchanged in logic and security behavior).
   - Delete shadowed copy `#1` block (`L2868-3078`: `create_daily_log`, `update_daily_log`, `soft_delete_daily_log`), preserving `DailyLogNotFoundError`, `InvalidDailyLogError`, `daily_log_to_audit_dict` (`L2839-2865`), and effective `#2` implementations (`L3081-3299`).
4. **Add AST / Import Duplicate Guard:**
   - Add an automated test asserting zero top-level duplicate `def` or `class` names across `apps/projects/services.py` (and optionally across all `apps/*/services.py`), preventing accidental re-introduction of shadowed definitions.

---

## 12. Proposed Implementation Milestones

1. **RISK-07 Milestone 1 — Deduplicate Daily Log Block (`apps/projects/services.py`):**
   - Remove shadowed `L2868-3078`; keep `L2839-2865` helpers and effective `L3081-3299` intact; verify `apps.projects.test_daily_logs`, `apps.core.test_risk_06_milestone4`, and `apps.projects`.
2. **RISK-07 Milestone 2 — Consolidate Query Exceptions & Remove Shadowed Query Functions (`apps/projects/services.py`):**
   - Define the 4 query exception classes once cleanly above `update_query`/`delete_query`; preserve `CommentNotFoundError`, `CommentPermissionDeniedError`, `QueryPermissionDeniedError`, `update_query`, `delete_query`, and effective `create_query`, `update_query_status`, `create_query_comment`; remove shadowed copies `#1–#4`.
3. **RISK-07 Milestone 3 — Missing Direct Service Regression Tests & AST Uniqueness Check:**
   - Add targeted unit tests for direct `create_query` (`InactiveProjectQueryError`), `update_query_status` (`QueryNotFoundError`, `InvalidQueryStatusTransitionError`, `resolved_at`/`resolved_by` reopen clearing), `create_query_comment` (`QueryNotFoundError`, unknown visibility fallback), rollback tests on audit failure, and an AST duplicate-symbol regression test.
4. **RISK-07 Milestone 4 — Full Verification (Optional Hygiene Follow-Up Separately Approved):**
   - Run full `manage.py test apps --verbosity=2`, `manage.py check`, `makemigrations --check --dry-run`, and DB integrity check. *(Any config hygiene from broader RISK-07 like `DEBUG=True` or dead `ROLE_FLAGS` should remain separate unless explicitly authorized.)*

---

## 13. Regression Test Requirements

Before accepting any RISK-07 cleanup patch, require:
1. All existing `1,116` tests pass (`apps.projects.test_queries`, `apps.projects.test_daily_logs`, `apps.core.test_risk_06_milestone4`, and full `apps` suite).
2. Explicit **direct Python service tests** for the previously API-only query edge cases:
   - `create_query`: `InactiveProjectQueryError` (inactive Client project), `ProjectNotFoundError` (missing/deleted project), whitespace stripping, and atomic rollback when `log_create` fails.
   - `update_query_status`: `QueryNotFoundError`, `InvalidQueryStatusTransitionError` (invalid status string & disallowed transition `closed -> resolved`), `resolved_at`/`resolved_by` clearing when transitioning `resolved/closed -> open/in_progress`, and rollback on `log_update` failure.
   - `create_query_comment`: `QueryNotFoundError`, staff unknown visibility defaulting to `client_visible`, and rollback on `log_create` failure.
   - `create_daily_log`, `update_daily_log`, `soft_delete_daily_log`: atomic rollback on `log_*` failure.
3. All `7` unique symbols imported by `apps/projects/query_views.py` (`CommentNotFoundError`, `CommentPermissionDeniedError`, `QueryPermissionDeniedError`, `QueryNotFoundError`, `InactiveProjectQueryError`, `InvalidQueryStatusTransitionError`, `InternalCommentForbiddenError`, `update_query`, `delete_query`) verified importable and active.
4. Static AST test verifying zero duplicate top-level `FunctionDef` / `AsyncFunctionDef` / `ClassDef` names in `apps/projects/services.py`.

---

## 14. Outstanding Questions & Limitations

1. **Direct-Call String Validation in `create_query` & `create_query_comment`:** Unlike `update_query` (`L514, 522`) and `create_daily_log` (`L3146`), effective `create_query` (`L2027-2028`) and `create_query_comment` (`L2163`) do not explicitly raise `ValueError` on empty/whitespace-only or `None` `subject`/`description`/`content` when invoked directly in Python without DRF serializers (`query_views.py:L85, L274`). Decision needed during cleanup planning on whether to keep existing behavior or add service validation.
2. **HTTP vs Service Permission Granularity (`ProjectQueryListCreateView.post` & Daily Log Views):**
   - `ProjectQueryListCreateView.post` (`query_views.py:L78`) calls `get_active_project` (requiring `projects.view` for Admins), whereas direct `create_query` requires only `queries.manage`.
   - `ProjectDailyLogListCreateView.post` and `DailyLogDetailView.patch/delete` (`site_progress_views.py:L631, L698`) require `site_progress.manage`, whereas direct service calls allow `("calendar.manage", "site_progress.manage")`. Keep existing view contracts unchanged unless separately requested.
3. **Broader RISK-07 Items:** Non-duplicate RISK-07 hygiene items (`DEBUG = True`, `ROLE_FLAGS[CO_FOUNDER]`, unused imports in views) were excluded per Section 1 scope and await separate scoping if desired.

---

## 15. Explicit Statement on Implementation

**NO IMPLEMENTATION WAS PERFORMED.** This audit was strictly read-only. Zero Python files, test files, frontend files, settings, migrations, database rows, `AuditLog` triggers, or RISK-06 sign-off documents were modified; only this audit report (`docs/RISK_07_INITIAL_DUPLICATE_FUNCTION_AUDIT.md`) was created.
