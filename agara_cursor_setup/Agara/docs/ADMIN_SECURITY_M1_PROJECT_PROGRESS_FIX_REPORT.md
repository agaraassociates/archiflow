# Admin Security Remediation – M1: Project Progress PATCH Split-Brain Fix Report

**Document ID:** `ARCHIFLOW-ADMIN-SEC-M1-001`  
**Completion Date:** `2026-12-08` (Verified through `2026-12-09`)  
**Milestone Scope:** `ADMIN SECURITY REMEDIATION – M1 (Project Progress PATCH Split-Brain Fix ONLY)`  
**M2–M6 Status:** **NOT STARTED / NOT AUTHORIZED**

---

## 1. Root Cause

In [site_progress_views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/site_progress_views.py#L96-L136), `ProjectProgressView.patch()` accepted `PATCH /api/projects/<project_id>/progress/` for Admins holding `site_progress.manage=True` without `site_progress.view`:

1. `ProjectProgressView.get_permissions()` (`L97-100`) required `"site_progress.manage"` on `PATCH`.
2. `ProjectProgressView.patch()` (`L125`) called `update_project_progress(...)`, which enforced `"site_progress.manage"` and committed both the `Project.progress_percent` change and its `AuditLog(UPDATE)` record inside its own `with transaction.atomic():` block (`apps/projects/services.py:887-900`).
3. Immediately after commit, `ProjectProgressView.patch()` (`L132`) called `get_project_site_progress(project_id, user=request.user)` to serialize the response. Although [selectors.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/selectors.py#L349-L361) passed `("site_progress.view", "site_progress.manage")` on its initial guard, line `359` hardcoded `get_active_project(project_id, user=user, required_permission="site_progress.view")`, raising `PermissionDenied` (`HTTP 403`) + logging `ACCESS_DENIED` **after** the DB update had already committed.

---

## 2. Exact Production & Test Files Changed

- **Production files modified (`2` files, minimal scoped diff):**
  1. [apps/projects/selectors.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/selectors.py#L349-L371) (`+22 / -10` lines)
  2. [apps/projects/site_progress_views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/site_progress_views.py#L113-L148) (`+15 / -2` lines)
- **Test files modified (`1` file):**
  1. [apps/projects/test_site_progress.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/test_site_progress.py#L1-L10,L442-L709) (`+268 / -1` lines; added `ProjectProgressPermissionMatrixTests`)
- **Documentation created (`1` file):**
  1. [docs/ADMIN_SECURITY_M1_PROJECT_PROGRESS_FIX_REPORT.md](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/docs/ADMIN_SECURITY_M1_PROJECT_PROGRESS_FIX_REPORT.md)
- **Untouched:** `apps/projects/services.py` (`update_project_progress` unchanged), all other views/selectors/serializers/models/URLs, frontend files, settings, migrations, other Phase 1 findings (Findings 2–5), and live [db.sqlite3](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/db.sqlite3).

---

## 3. Implementation Approach & Justification

Added an explicit, keyword-only parameter `required_permission="site_progress.view"` to `get_project_site_progress(project_id, user=None, *, required_permission="site_progress.view")` in [apps/projects/selectors.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/selectors.py#L349-L371):

- **Default Read Path (`required_permission="site_progress.view"`, unchanged for `GET` & direct callers):** Calls `authorize_scoped_object(user, "site_progress.view", ...)` and `get_active_project(project_id, user=user, required_permission="site_progress.view")`. An Admin with `site_progress.manage=True` and `site_progress.view=False` remains denied on `GET` and on default `get_project_site_progress(...)` calls.
- **Explicit Manage Post-Write Path (`required_permission="site_progress.manage"`):** Calls `authorize_studio_object(user, "site_progress.manage", ...)` (strictly studio-only; rejects Clients, unauthenticated/inactive, and unpermitted Admins) and `get_active_project(project_id, user=user, required_permission="site_progress.manage")`.
- **Fail-Closed Allowlist:** Any value of `required_permission` other than `"site_progress.view"` or `"site_progress.manage"` raises `PermissionDenied("Invalid site progress permission requested.")`.
- **`ProjectProgressView.patch()` ([site_progress_views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/site_progress_views.py#L113-L148)):**
  - Pre-checks `get_active_project(project_id, user=request.user, required_permission="site_progress.manage")` cleanly instead of the broad 22-key fallback.
  - Invokes `update_project_progress(...)` unchanged (preserving atomic transaction and audit semantics).
  - Reloads response payload via `get_project_site_progress(project_id, user=request.user, required_permission="site_progress.manage")` (preserving `wraps=get_project_site_progress` compatibility for RISK-06 Milestone 2 spy tests) with a defensive `404` check if `progress is None`.

---

## 4. Approved Permission Behavior & Before/After Comparison

| Actor / Profile | Endpoint & Method | Before M1 | After M1 |
|---|---|---|---|
| Admin (`site_progress.manage=True`, `site_progress.view=False`) | `PATCH /api/projects/<id>/progress/` | DB mutated (`75%`) + `UPDATE` AuditLog, **then HTTP `403` + `ACCESS_DENIED` AuditLog** | DB mutated (`75%`) + `UPDATE` AuditLog, **HTTP `200` + updated progress response, `0` `ACCESS_DENIED`** |
| Admin (`site_progress.manage=True`, `site_progress.view=False`) | `GET /api/projects/<id>/progress/` | HTTP `403` (`ACCESS_DENIED`) | **HTTP `403` (`ACCESS_DENIED`) — unchanged** |
| Admin (`site_progress.view=True`, `site_progress.manage=False`) | `GET` / `PATCH` | `GET` `200`, `PATCH` `403` (no write) | **`GET` `200`, `PATCH` `403` (no write) — unchanged** |
| Admin (`{}` empty restrictions) | `GET` / `PATCH` | `403` / `403` (no write) | **`403` / `403` (no write) — unchanged** |
| Admin (`site_progress.view=True`, `site_progress.manage=True`) | `GET` / `PATCH` | `200` / `200` | **`200` / `200` — unchanged** |
| Founder | `GET` / `PATCH` | `200` / `200` | **`200` / `200` — unchanged** |
| Client | `GET` (own) / `GET` (other) / `PATCH` | `200` / `404` / `403` | **`200` / `404` / `403` — unchanged** |

---

## 5. Test Cases Added ([test_site_progress.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/test_site_progress.py))

Added `ProjectProgressPermissionMatrixTests(APITestCase)` (`5` new test methods):

1. `test_admin_manage_only_can_patch_progress_and_get_remains_denied`: Verifies `PATCH` returns `200` with complete envelope/field contract (`success`, `data` keys `projectId`, `projectName`, `status`, `isActive`, `progress`, `milestoneSummary`), persists DB progress (`75`), records exact `UPDATE` `AuditLog` (`old_value=25`, `new_value=75`, actor=`admin_manage_only`), generates `0` `ACCESS_DENIED` logs, and confirms `GET` (`403`) + direct `get_project_site_progress(..., user=admin_manage_only)` (`PermissionDenied`) stay denied.
2. `test_admin_without_manage_denied_patch_with_no_mutation_or_update_audit`: Verifies empty `{}` Admin and `site_progress.view`-only Admin receive `403` on `PATCH` with unchanged `progress_percent` and `0` new `UPDATE` `AuditLog`s.
3. `test_admin_view_only_and_both_permissions_contracts`: Verifies `view`-only `GET` (`200`) and `view + manage` `GET`/`PATCH` (`200`).
4. `test_founder_and_client_progress_contracts_preserved`: Verifies Founder `GET`/`PATCH` (`200`), Client own `GET` (`200`), cross-client `GET` (`404`), and Client `PATCH` (`403`, unchanged DB, `0` new `UPDATE` `AuditLog`s).
5. `test_invalid_progress_rejected_without_mutation_or_audit`: Verifies out-of-range `progress_percent=150` by permitted `manage`-only Admin fails with `400` and `0` DB/`UPDATE` audit side effects.

---

## 6. Verification Results (Executed Post-Final Edit)

| Check / Suite | Command | Exit Code | Result |
|---|---|---|---|
| **Focused Regression Suites** | `agara_cursor_setup\Agara\venv\Scripts\python.exe agara_cursor_setup\Agara\manage.py test apps.projects.test_site_progress apps.projects.test_client_isolation apps.core.test_risk_06_milestone2 apps.core.test_risk_06_milestone3 apps.core.test_risk_06_milestone4 --verbosity=2` | `0` (`OK`) | **`75` tests executed, `75` passed, `0` failed, `0` errors, `0` skipped** (`705.896s`) |
| **Full Backend Test Suite** | `agara_cursor_setup\Agara\venv\Scripts\python.exe agara_cursor_setup\Agara\manage.py test apps --verbosity=2` | `0` (`OK`) | **`1,138` tests executed, `1,138` passed, `0` failed, `0` errors, `0` skipped** (`4380.721s` / `1h13m23s`) |
| **Django System Check** | `agara_cursor_setup\Agara\venv\Scripts\python.exe agara_cursor_setup\Agara\manage.py check` | `0` | `System check identified no issues (0 silenced).` |
| **Migration Consistency Check** | `agara_cursor_setup\Agara\venv\Scripts\python.exe agara_cursor_setup\Agara\manage.py makemigrations --check --dry-run` | `0` | `No changes detected` |

---

## 7. Live Database Integrity Verification (`db.sqlite3`)

| Metric | Pre-M1 Baseline | Post-M1 Verification | Delta |
|---|---|---|---|
| **Database Path** | [db.sqlite3](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/db.sqlite3) | [db.sqlite3](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/db.sqlite3) | Unchanged |
| **File Size** | `1,941,504` bytes | `1,941,504` bytes | `0` |
| **Modification Timestamp** | `2026-12-08 11:51:07` | `2026-12-08 11:51:07` | Unchanged |
| **SHA-256 Hash** | `8020afd91aedacfaf09099833ec5084823d1bb3fdfb02ba8089b1a18a8ac0620` | `8020afd91aedacfaf09099833ec5084823d1bb3fdfb02ba8089b1a18a8ac0620` | **Exact Match** |
| **User Count** | `9` | `9` | `0` |
| **Client Count** | `4` | `4` | `0` |
| **AuditLog Count** | `1,378` | `1,378` | `0` |
| **AuditLog Triggers** | `audit_auditlog_prevent_delete`, `audit_auditlog_prevent_update` (`2`) | `audit_auditlog_prevent_delete`, `audit_auditlog_prevent_update` (`2`) | **Identical** |

---

## 8. Remaining Limitations & Scope Status

- Other Phase 1 verified defects (Finding 2 implicit Client creation, Finding 3 `ProjectActivityListView` cross-module exposure, Finding 4 Client Dashboard quotation leakage, and Finding 5 nested `project-task-detail` signature mismatch) and general permission-matrix HTTP test gaps remain untouched out of M1 scope.
- Workspace has no `.git` directory; file modification scope verified via filesystem timestamps across `agara_cursor_setup`.

**M1 STATUS: COMPLETE & VERIFIED**  
**M2–M6 STATUS: NOT STARTED / NOT AUTHORIZED** *(Stopped cleanly for user review and explicit authorization before M2.)*
