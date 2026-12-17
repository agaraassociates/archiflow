# AGARA ARCHITECT — AUTHORIZATION REMEDIATION REPORT: PHASE 2 (P1)

**Document ID:** ARCHIFLOW-AUTH-REM-P2-001  
**Project:** Agara Architect / ArchiFlow (Django Backend)  
**Date:** 03 December 2026  
**Baseline Spec:** `ARCHIFLOW_FINAL_AUTHORIZATION_DESIGN_CORRECTION_AUDIT.md` (56 Canonical Keys / 15 Modules)  
**Status:** **`PASS`** (Verified via `apps.accounts.test_phase2_p1_hardening` and full 1,027-test regression run)

---

## 1. Phase 2 (P1) Hardening Scope & Objective

Phase 2 (P1) reconciled the canonical permission catalog, view/service permission keys, serializer restriction validation, Founder model/manager invariants, Client isolation & budget omission, and ORM-level AuditLog immutability.

---

## 2. Remediated P1 Defects & Exact Implementation Changes

### 2.1 Reconciliation to Exact Approved 56-Key Canonical Catalog
- **`apps/core/permissions.py`**: Reconciled `CANONICAL_PERMISSIONS` to the exact **56 approved keys** across **15 modules** (eliminating unapproved `dashboard.view`, `daily_logs.*`, `settings.manage`, `designs.create`, `designs.edit`, `documents.create`, `documents.edit`, `finance.edit`, `quotations.export`, and `*.edit` keys, and aligning `.update`, `.upload`, `reports.view`, `settings.view`, `settings.update`, `users.view`, `clients.manage_portal`, `communications.view`, `communications.create`, `quotations.freeze`, `quotations.generate_pdf`).
- Updated `LEGACY_RESTRICTION_MAP` (`can_edit_settings -> settings.update`) and `CanEditSettings` (`settings.update`).

### 2.2 View & Service Permission Key Alignment
- **`apps/projects/views.py`**: Aligned update permissions to `projects.update`.
- **`apps/clients/views.py`**: Aligned update permissions to `clients.update`.
- **`apps/boq/views.py`**: Aligned update permissions to `boq.update`.
- **`apps/materials/views.py`**: Aligned update permissions to `materials.update`.
- **`apps/quotations/views.py`**: Aligned update, freeze, and PDF generation permissions to `quotations.update`, `quotations.freeze`, and `quotations.generate_pdf`.
- **`apps/designs/views.py`**: Aligned `POST` / `PATCH`/`PUT` permissions to `designs.upload` and `designs.update`.
- **`apps/documents/views.py`**: Aligned `POST` / `PATCH`/`PUT` permissions to `documents.upload` and `documents.update`.
- **`apps/dashboard/views.py`**: Aligned `DashboardView` to `required_permission = "reports.view"` with explicit `client_allowed_methods = ("GET", "HEAD", "OPTIONS")`.
- **`apps/configuration/views.py` & `services.py`**: Removed `settings.manage` fallback; enforced exact `"settings.view"` and `"settings.update"`.
- **`apps/projects/finance_views.py` & `services.py`**: Removed `finance.edit` fallback; enforced exact `"finance.update"`.
- **`apps/projects/site_progress_views.py`**: Removed `daily_logs.view` and `daily_logs.manage`; aligned DailyLogs, Tasks, and Site Issues cleanly to `IsStudioPermission("site_progress.view")` / `IsStudioPermission("site_progress.manage")` (studio-only; Clients receive HTTP 403).

### 2.3 Removal of `can_*` Wildcard Validation Bypass
- **`apps/accounts/serializers.py`**: Removed `not key.startswith("can_")` bypass in both `UserCreateSerializer.validate_restrictions` and `UserUpdateSerializer.validate_restrictions`. Any key outside `CANONICAL_PERMISSIONS` (including arbitrary `can_*` wildcards and removed deprecated keys) is now rejected with HTTP 400 Bad Request.

### 2.4 Non-Masking `User.save()`, Concurrency-Safe Founder Slot Allocation, & Email Immutability
- **`apps/accounts/models.py`**: Removed silent auto-slot healing/overwriting in `User.save()` so invalid slot/role combinations raise DB constraint errors instead of silently masking defects.
- **`apps/accounts/managers.py`**: Wrapped Founder slot allocation in `UserManager.create_user()` inside `transaction.atomic()` with `select_for_update()` and savepoint `IntegrityError` retry handling across slots `(1, 2)`.
- **`apps/accounts/tests.py`**: Updated legacy `setUp()` fixtures that mutated `.role = FOUNDER` after `create_superuser()` so they pass `role=UserRole.FOUNDER` directly to `create_superuser()`.

### 2.5 Strict Client Isolation, Budget Field Omission, & Cross-Project `ACCESS_DENIED` Logging
- **`apps/core/permissions.py`**: Changed `IsStudioOrClientScoped.client_allowed_methods` default from generic `SAFE_METHODS` to `()` (explicit opt-in required per view). All read-only Client-scoped endpoints (`Projects`, `Finance` Invoices/Payments/Summary, `Queries`, `Designs`, `Documents`, `Dashboard`, `ProjectProgress`, `ProjectMilestones`) now explicitly declare `client_allowed_methods=("GET", "HEAD", "OPTIONS")` (with `POST`/`PATCH`/`PUT`/`DELETE` only where intentionally enabled on `Queries`).
- **`apps/projects/serializers.py`**: Removed `budget` and `expectedTotalBudget` (`get_budget`, `get_expectedTotalBudget`) completely from `ClientProjectSerializer`.
- **`apps/core/permissions.py`, `apps/projects/selectors.py`, `apps/designs/selectors.py`, `apps/documents/selectors.py`**: Added `log_cross_project_client_denial` and invoked it whenever a `CLIENT` requests an existing active `Project`, `Invoice`, `Payment`, `ClientQuery`, `Design`, or `Document` outside its client/visibility scope, returning HTTP 404 Not Found while appending an `ACCESS_DENIED` audit log entry.
- **`apps/projects/site_progress_views.py`**: Restricted `ProjectTaskListCreateView`, `TaskDetailView`, `ProjectIssueListCreateView`, `IssueDetailView`, `ProjectDailyLogListCreateView`, and `DailyLogDetailView` to `IsStudioPermission` (HTTP 403 Forbidden for Clients), while keeping `ProjectProgressView` and `ProjectSiteMilestoneListCreateView` client read-scoped (`GET`, `HEAD`, `OPTIONS`).

### 2.6 Append-Only `AuditLog` ORM Immutability & Migration Rollback Safety
- **`apps/audit/models.py`**: Overrode `AuditLog.save()` (raising `PermissionError` when `self.pk is not None`) and `AuditLog.delete()` (raising `PermissionError`), matching `AuditLogAdmin` read-only enforcement.
- **`apps/accounts/migrations/0003_migrate_existing_user_roles.py`**: Updated `reverse_existing_user_roles` to clear `founder_slot=None` for non-Founder rows when reverting under schemas carrying migration `0005`'s `founder_role_slot_consistency` CHECK constraint.

---

## 3. P1 Verification Summary
- Dedicated P1 test suite (`apps/accounts/test_phase2_p1_hardening.py`): **9 / 9 PASS**.
- Django checks (`manage.py check` & `manage.py makemigrations --check --dry-run`): **0 issues, No changes detected**.
- Full repository suite (`manage.py test apps`): **1,027 / 1,027 PASS**.
