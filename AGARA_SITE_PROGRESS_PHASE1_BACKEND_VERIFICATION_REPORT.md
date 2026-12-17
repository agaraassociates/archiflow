# ArchiFlow — Site Progress Phase 1 Backend Verification Audit Report

**Audit Type:** Strictly Read-Only Backend Security, Persistence, Cloudinary Consistency, and Audit Logging Audit  
**Date:** 2026-11-20  
**Target Systems:** Django Backend (`apps.calendar`, `apps.projects`, `apps.documents`, `apps.audit`, `apps.core`), SQLite Database (`Agara/db.sqlite3`), Cloudinary Integration (`integrations.cloudinary`)  
**Overall Verdict:** **PASS (Fully Verified with Robust Isolation, Persistence, and Audit Trails)**

---

## 1. Executive Summary

This audit conducted a comprehensive, strictly read-only verification of the backend implementation supporting **Phase 1 of the Site Progress module** in ArchiFlow.

Following the successful manual and automated frontend verification of:
1. **Milestone Create**
2. **Milestone Edit**
3. **Milestone Soft Delete**
4. **Site Photo Caption Edit**
5. **Site Photo Soft Delete**

This audit examined the server-side authorization controls, persistence mechanisms, soft-deletion managers, Cloudinary lifecycle policies, database state, and append-only audit logging in `db.sqlite3`.

### Key Conclusions:
- **Client Authorization & Mutation Protection:** Fully enforced server-side. All mutating endpoints (`POST`, `PATCH`, `DELETE`) require `IsAdminUser`. Because `UserRole.CLIENT` users strictly have `is_staff=False`, all mutating attempts by clients trigger an immediate HTTP `403 Forbidden`. Object-level client isolation ensures clients can only read milestones and documents belonging to their active CRM client.
- **Milestone Persistence & Soft Deletion:** `ProjectMilestone` inherits `SoftDeleteModel` and uses `ActiveProjectMilestoneManager` (`filter(is_deleted=False)`). Mutations are persisted atomically, soft deletes populate `is_deleted=True`, `deleted_at`, and `deleted_by`, and soft-deleted milestones are automatically excluded from active queries and KPI progress summaries (`get_project_milestone_summary`).
- **Site Photo Persistence & Cloudinary Lifecycle Policy:** Photo caption edits update `Document.name` without touching Cloudinary assets or modifying public IDs. Soft-deleting a site photo marks the document record deleted in the database while **intentionally retaining the remote Cloudinary asset**, allowing restoration. Permanent deletion permanently removes the Cloudinary asset (`delete_file(..., invalidate=True)`) and aborts database deletion if Cloudinary deletion fails.
- **Audit Logging:** Every mutation (`CREATE`, `UPDATE`, `DELETE`) is captured append-only in `audit_auditlog` (`AuditLog` model) with authenticated user, IP address, timestamp, and full before/after JSON payloads.
- **Database Evidence:** Real database records in `db.sqlite3` corroborate exact operational behavior, including soft-deleted milestone record ID 37 and soft-deleted site photo record ID 38, along with corresponding audit log records 1300–1305.

---

## 2. Scope A — Client Authorization Results

### 2.1 Mutating Endpoints Verification

| Endpoint | HTTP Method | View Class | Permission Classes | Client Access Result | Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `/api/projects/<id>/milestones/` | `POST` | `ProjectSiteMilestoneListCreateView` | `[IsAuthenticated, IsAdminUser]` | **HTTP 403 Forbidden** | **PASS** |
| `/api/milestones/<id>/` | `PATCH` | `SiteMilestoneDetailView` | `[IsAuthenticated, IsAdminUser]` | **HTTP 403 Forbidden** | **PASS** |
| `/api/milestones/<id>/` | `DELETE` | `SiteMilestoneDetailView` | `[IsAuthenticated, IsAdminUser]` | **HTTP 403 Forbidden** | **PASS** |
| `/api/documents/<id>/` | `PATCH` | `DocumentDetailView` | `[IsAuthenticated, IsAdminUser]` | **HTTP 403 Forbidden** | **PASS** |
| `/api/documents/<id>/` | `DELETE` | `DocumentDetailView` | `[IsAuthenticated, IsAdminUser]` | **HTTP 403 Forbidden** | **PASS** |

### 2.2 Server-Side Code Verification

1. **`IsAdminUser` Enforcement:**
   - File: [apps/core/permissions.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/permissions.py#L144-L165)
   - Code:
     ```python
     class IsAdminUser(BasePermission):
         message = "Admin authentication required."
         def has_permission(self, request, view):
             user = request.user
             if user and user.is_authenticated:
                 return bool(user.is_staff)
             ...
     ```
   - In ArchiFlow's account model ([apps/accounts/models.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/models.py#L7-L35)), client users have `role = UserRole.CLIENT`, and the system assigns `is_staff = False`. Thus, `bool(user.is_staff)` evaluates to `False`, immediately denying access with HTTP 403.

2. **Read-Only Scoping & IDOR Prevention:**
   - File: [apps/projects/site_progress_views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/site_progress_views.py#L99-L130)
   - When handling `GET /api/projects/<id>/milestones/`:
     ```python
     def get_permissions(self):
         if self.request.method == "GET":
             return [IsAuthenticated(), IsAdminOrClientReadOnly()]
         return [IsAuthenticated(), IsAdminUser()]

     def get(self, request, project_id):
         if get_active_project(project_id, user=request.user) is None:
             return _error_response({"non_field_errors": ["Project not found."]}, status.HTTP_404_NOT_FOUND)
     ```
   - `get_active_project(project_id, user=request.user)` invokes `scope_queryset_for_user`, which filters `Project` by `client_id == user.client_id`. If Client A requests Client B's project milestones, the query yields `None`, returning **HTTP 404 Not Found**, completely preventing cross-tenant information leakage.

3. **Founder / Admin / Co-Founder Access:**
   - `Founder`, `Admin`, and `Co-Founder` roles all have `is_staff = True`.
   - All three roles pass `IsAdminUser`, allowing standard milestone management and document editing.
   - High-consequence actions (permanent database deletion from the Recycle Bin) are further guarded by `enforce_cofounder_restriction` and `can_permanently_delete_records`. Standard soft-deletion on Site Progress is cleanly permitted for staff.

---

## 3. Scope B — Milestone Persistence and Audit Results

### 3.1 Creation and Updating
- **Creation Flow:** Handled by `create_project_milestone` in [apps/calendar/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/calendar/services.py#L198-L224).
  - Validates active project via `_require_active_project`.
  - If a calendar event is linked, ensures `calendar_event.project_id == project.pk`.
  - Atomically creates `ProjectMilestone` and triggers `log_create`.
- **Update Flow:** Handled by `update_project_milestone` in [apps/calendar/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/calendar/services.py#L226-L256).
  - Captures snapshot `old_value = milestone_to_audit_dict(milestone)`.
  - Updates fields (`title`, `milestone_date`, `status`, `calendar_event`).
  - Calls `milestone.save()` and triggers `log_update` inside `transaction.atomic()`.

### 3.2 Soft-Deletion Mechanics
- Handled by `soft_delete_project_milestone` in [apps/calendar/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/calendar/services.py#L259-L274):
  ```python
  def soft_delete_project_milestone(*, user, milestone, request=None):
      old_value = milestone_to_audit_dict(milestone)
      milestone.is_deleted = True
      milestone.deleted_at = timezone.now()
      milestone.deleted_by = user
      with transaction.atomic():
          milestone.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])
          log_delete(
              user=user,
              entity_type="ProjectMilestone",
              entity_id=milestone.pk,
              old_value=old_value,
              ip_address=get_client_ip(request),
          )
      return milestone
  ```
- **Manager Filtering:** [apps/calendar/models.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/calendar/models.py#L42-L46) defines:
  ```python
  class ActiveProjectMilestoneManager(models.Manager):
      def get_queryset(self):
          return super().get_queryset().filter(is_deleted=False)
  ```
  `ProjectMilestone.objects` defaults to this active manager. Any soft-deleted milestone is automatically filtered out of all listings and lookups.

### 3.3 Progress Calculations Invariance
- Handled in [apps/projects/progress_calculations.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/progress_calculations.py#L5-L14):
  ```python
  def get_project_milestone_summary(project_id):
      """Return milestone counts grouped by status for a project."""
      milestones = ProjectMilestone.objects.filter(project_id=project_id)
      return {
          "total": milestones.count(),
          "upcoming": milestones.filter(status=MilestoneStatus.UPCOMING).count(),
          "in_progress": milestones.filter(status=MilestoneStatus.IN_PROGRESS).count(),
          "completed": milestones.filter(status=MilestoneStatus.COMPLETED).count(),
          "delayed": milestones.filter(status=MilestoneStatus.DELAYED).count(),
      }
  ```
- Because it queries `ProjectMilestone.objects` (which enforces `is_deleted=False`), **soft-deleted milestones are strictly excluded from KPI totals and counts**.

---

## 4. Scope C — Site Photo Persistence and Cloudinary Results

### 4.1 Caption Edit Persistence
- When a user updates a photo caption, the frontend dispatches `PATCH /api/documents/<document_id>/` with `{ "name": newCaption }`.
- In [apps/documents/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/services.py#L164-L228) (`update_document`):
  - Captures `old_value`.
  - Updates `document.name = validated_data["name"].strip()`.
  - Because no file is uploaded, `cloudinary_public_id`, `secure_url`, and remote Cloudinary assets remain untouched.
  - Generates an audit record via `log_update` recording the caption change.

### 4.2 Cloudinary File Retention and Lifecycle Policy
The backend enforces a clear separation between **soft delete** and **permanent delete**:

1. **Soft Delete (`soft_delete_document`):**
   - File: [apps/documents/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/services.py#L231-L250)
   - Sets `is_deleted = True`, `deleted_at = timezone.now()`, `deleted_by = user`.
   - **Does NOT invoke `delete_file` from Cloudinary.**
   - The remote file is preserved in Cloudinary cloud storage so the document can be restored via `restore_document` without data loss.
2. **Permanent Delete (`permanent_delete_document`):**
   - File: [apps/documents/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/services.py#L306-L368)
   - Enforces Recycle Bin precondition: active documents are rejected with `DocumentNotDeletedError`.
   - Permanently deletes remote Cloudinary asset:
     ```python
     delete_file(public_id=public_id, resource_type=resource_type, delivery_type=delivery_type, invalidate=True)
     ```
   - **Fail-Safe Consistency:** If Cloudinary deletion throws `CloudinaryDeleteError`, the backend raises `DocumentCloudinaryDeleteError` and **aborts the database deletion transaction**, preventing orphaned cloud assets or DB-Cloud desynchronization.

---

## 5. Scope D — Audit Logging Results

Audit logs are stored in the append-only `AuditLog` table ([apps/audit/models.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/audit/models.py#L5-L35)).

### 5.1 ProjectMilestone Mutations
- **CREATE:** Records `action="CREATE"`, `old_value=None`, `new_value={ id, project_id, title, milestone_date, status, calendar_event_id, is_deleted }`.
- **UPDATE:** Records `action="UPDATE"`, `old_value`, `new_value`.
- **DELETE (Soft Delete):** Records `action="DELETE"`, `old_value` (with previous milestone attributes), `new_value=None`.

### 5.2 Document Mutations
- **CREATE:** Records complete metadata including `cloudinary_public_id`, `secure_url`, and `document_type`.
- **UPDATE:** Captures old and new document dictionaries. Caption changes appear clearly in diffs between `old_value["name"]` and `new_value["name"]`.
- **DELETE (Soft Delete):** Records `action="DELETE"`, captures pre-deletion state with `is_deleted=False`.

---

## 6. Scope E — Existing Database Evidence (`db.sqlite3`)

Inspection of the active SQLite database (`Agara/db.sqlite3`) verified real-world records reflecting the exact operations:

### 6.1 Project Milestones in Database
- **Total Milestone Records (`all_objects`):** 14
- **Active Milestones (`objects`):** 13
  - Project 11 (*Skyline Villa*): 7 active milestones (Concept Approval, Schematic Design, Working Drawings, Civil Work, Interior Finishes, Furniture & Fixtures, Final Handover).
  - Project 12 (*Lakeside Residence*): 6 active milestones (Site Mobilization, Foundation Complete, RCC Structure, Structure Complete, MEP & Finishes, Final Handover).
- **Soft-Deleted Milestones:** 1
  - **ID:** 37
  - **Project:** 15 (*Zen Penthouse*)
  - **Title:** `'Phase 1 Manual Test Man'` (originally created as `'Phase 1 Manual Test'`)
  - **Status:** `upcoming`
  - **Milestone Date:** `2026-12-12`
  - **`is_deleted`:** `True`
  - **`deleted_at`:** `2026-11-20 07:06:04.293736+00:00`
  - **`deleted_by_id`:** `4` (`agaraassociates@gmail.com`)

### 6.2 Site Photos in Database (`document_type='site_photo'`)
- **Total `site_photo` Records:** 2
  - **ID 37 (Active):** Project 18, Client 8, Name: `'Gandhi Jayanti (1)'`, Cloudinary Public ID: `documents/client_8/project_18/l9jibhqiay6yvnhjzc2g`, `is_deleted: False`.
  - **ID 38 (Soft-Deleted):** Project 15, Client 10, Name: `'Site Photo Updated Test'` (originally `'okay Docs'`), Cloudinary Public ID: `documents/client_10/project_15/skhpcpbnrwnxuaxor11m`, `is_deleted: True`, `deleted_at: 2026-11-20 07:09:24.042951+00:00`, `deleted_by_id: 4`.
  - Note: Cloudinary public ID and secure URL remain intact on the soft-deleted record, confirming Cloudinary asset retention.

### 6.3 Audit Log Evidence for Operations

#### Milestone ID 37 Lifecycle:
1. **CREATE (Log ID 1300):**
   - **Time:** `2026-11-20 07:04:07.978898+00:00` | **User:** `agaraassociates@gmail.com` | **IP:** `127.0.0.1`
   - `new_value`: `{'id': 37, 'project_id': 15, 'title': 'Phase 1 Manual Test', 'milestone_date': '2026-12-12', 'status': 'upcoming', 'calendar_event_id': None, 'is_deleted': False}`
2. **UPDATE (Log ID 1301):**
   - **Time:** `2026-11-20 07:05:32.896955+00:00` | **User:** `agaraassociates@gmail.com` | **IP:** `127.0.0.1`
   - `old_value`: `title = 'Phase 1 Manual Test'`
   - `new_value`: `title = 'Phase 1 Manual Test Man'`
3. **DELETE (Log ID 1302):**
   - **Time:** `2026-11-20 07:06:04.312717+00:00` | **User:** `agaraassociates@gmail.com` | **IP:** `127.0.0.1`
   - `old_value`: `{'id': 37, 'project_id': 15, 'title': 'Phase 1 Manual Test Man', ...}`

#### Site Photo ID 38 Lifecycle:
1. **CREATE (Log ID 1303):**
   - **Time:** `2026-11-20 07:08:13.917042+00:00` | **User:** `agaraassociates@gmail.com` | **IP:** `127.0.0.1`
   - `new_value`: `{'id': 38, 'name': 'okay Docs', 'document_type': 'site_photo', ...}`
2. **UPDATE (Log ID 1304):**
   - **Time:** `2026-11-20 07:09:01.401065+00:00` | **User:** `agaraassociates@gmail.com` | **IP:** `127.0.0.1`
   - `old_value`: `name = 'okay Docs'`
   - `new_value`: `name = 'Site Photo Updated Test'`
3. **DELETE (Log ID 1305):**
   - **Time:** `2026-11-20 07:09:24.068150+00:00` | **User:** `agaraassociates@gmail.com` | **IP:** `127.0.0.1`
   - `old_value`: `{'id': 38, 'name': 'Site Photo Updated Test', ...}`

---

## 7. Scope F — Automated Test Coverage Audit

### 7.1 Existing Python Automated Test Coverage

1. **`apps/projects/test_site_progress.py` (18 Test Cases):**
   - `test_progress_read`, `test_progress_update`, `test_invalid_progress_below_zero`, `test_invalid_progress_above_100`.
   - `test_soft_deleted_project_progress_read_returns_not_found`, `test_soft_deleted_project_progress_update_returns_not_found`.
   - `test_project_scoped_milestone_create_and_list`: Tests milestone creation and listing scoped to project.
   - `test_top_level_milestone_crud`: Full CRUD lifecycle for milestones.
   - `test_milestone_soft_delete_preserves_record`: Asserts `ProjectMilestone.all_objects.filter(pk=milestone_id, is_deleted=True).exists()`.
   - `test_milestone_audit_logging`: Asserts `[AuditAction.CREATE, AuditAction.UPDATE, AuditAction.DELETE]`.
   - `test_is_admin_user_permission`: Tests non-admin user receives `HTTP 403 Forbidden`.
   - `test_authentication_required`: Tests unauthenticated request receives `HTTP 401 Unauthorized`.
   - `test_progress_selector_includes_milestone_summary`: Verifies KPI calculations.

2. **`apps/documents/tests.py` (55+ Test Cases):**
   - `test_admin_can_upload_site_photo_success`: Tests upload of site photo documents.
   - `test_site_photo_listing_filtered_by_project_and_type`: Scoped listing of site photos.
   - `test_cross_client_isolation_for_site_photos`: Cross-tenant site photo isolation.
   - `test_soft_delete_and_audit`: Verifies soft delete sets metadata and creates audit record.
   - `test_soft_delete_never_calls_delete_file_and_preserves_asset_metadata`: Confirms Cloudinary asset is preserved on soft delete.
   - `test_permanent_delete_aborted_when_cloudinary_fails`: Verifies atomic rollback if Cloudinary fails.
   - `test_08_client_cannot_modify_is_internal_or_mutate_documents`: Asserts client cannot mutate documents.

3. **`apps/projects/test_client_isolation.py`:**
   - `test_client_cannot_mutate_business_records`: Tests that clients receive `HTTP 403 Forbidden` across projects, documents, designs, invoices, users, and settings.
   - `test_client_can_access_own_progress_and_milestones`: Tests client can view own milestones.
   - `test_client_cannot_access_other_client_progress_or_milestones`: IDOR prevention on milestones (returns 404).

4. **Frontend Automated Test Suites:**
   - `agara_cursor_setup/frontend_code/scratch/test_site_progress_phase1.mjs`: **23/23 PASSED** (milestone CRUD, photo CRUD, KPI refresh, error handling).
   - `agara_cursor_setup/frontend_code/scratch/test_site_progress_client_restrictions.mjs`: **22/22 PASSED** (client UI restrictions, mutation prevention).

---

## 8. PASS / FAIL / PARTIAL Matrix

| Verification Scope | Check Item | Expected Result | Actual Result | Verdict |
| :--- | :--- | :--- | :--- | :--- |
| **Scope A: Client Auth** | `POST /api/projects/<id>/milestones/` | Client rejected with HTTP 403 | `IsAdminUser` blocks non-staff -> 403 | **PASS** |
| **Scope A: Client Auth** | `PATCH /api/milestones/<id>/` | Client rejected with HTTP 403 | `IsAdminUser` blocks non-staff -> 403 | **PASS** |
| **Scope A: Client Auth** | `DELETE /api/milestones/<id>/` | Client rejected with HTTP 403 | `IsAdminUser` blocks non-staff -> 403 | **PASS** |
| **Scope A: Client Auth** | `PATCH /api/documents/<id>/` | Client rejected with HTTP 403 | `IsAdminUser` blocks non-staff -> 403 | **PASS** |
| **Scope A: Client Auth** | `DELETE /api/documents/<id>/` | Client rejected with HTTP 403 | `IsAdminUser` blocks non-staff -> 403 | **PASS** |
| **Scope A: Client Auth** | IDOR Isolation on Read | Other client's records return 404 | `scope_queryset_for_user` returns 404 | **PASS** |
| **Scope B: Milestone Persistence** | Create Persistence | Stored in SQLite with fields | Saved via `create_project_milestone` | **PASS** |
| **Scope B: Milestone Persistence** | Update Persistence | Updates persist in SQLite | Saved via `update_project_milestone` | **PASS** |
| **Scope B: Milestone Persistence** | Soft Delete Metadata | `is_deleted=True`, timestamp, user | Recorded in DB (e.g. Milestone 37) | **PASS** |
| **Scope B: Milestone Persistence** | Active Query Exclusion | `ProjectMilestone.objects` excludes | Handled by `ActiveProjectMilestoneManager` | **PASS** |
| **Scope B: Milestone Persistence** | KPI Progress Summary Exclusion | Excluded from progress calculation | Handled by `get_project_milestone_summary` | **PASS** |
| **Scope C: Site Photos** | Caption Update Persistence | Updates `Document.name` | Updates name, leaves Cloudinary intact | **PASS** |
| **Scope C: Site Photos** | Soft Delete Cloudinary Policy | Retains asset in Cloudinary | `delete_file` not called; asset preserved | **PASS** |
| **Scope C: Site Photos** | Permanent Delete Cloudinary Policy | Removes Cloudinary asset & aborts on fail | Cloudinary deleted; aborts DB delete on error | **PASS** |
| **Scope D: Audit Logging** | Milestone CREATE/UPDATE/DELETE | Logged in `audit_auditlog` | Verified via DB logs 1300, 1301, 1302 | **PASS** |
| **Scope D: Audit Logging** | Document CREATE/UPDATE/DELETE | Logged in `audit_auditlog` | Verified via DB logs 1303, 1304, 1305 | **PASS** |
| **Scope E: Test Coverage** | Django Test Suites | Comprehensive unit & isolation tests | 18+ milestone tests, 55+ doc tests | **PASS** |

---

## 9. Exact File Paths and Line Numbers Reference

1. **Client Authorization & Role Permissions:**
   - [apps/core/permissions.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/permissions.py#L144-L165): `IsAdminUser` definition.
   - [apps/core/permissions.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/permissions.py#L195-L232): `IsAdminOrClientReadOnly` definition.
   - [apps/core/permissions.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/permissions.py#L234-L260): `scope_queryset_for_user` logic.
   - [apps/accounts/models.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/models.py#L7-L35): `UserRole` and `User` model.
2. **Site Progress & Milestone Views:**
   - [apps/projects/site_progress_views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/site_progress_views.py#L99-L162): `ProjectSiteMilestoneListCreateView` (GET scoped, POST admin-only).
   - [apps/projects/site_progress_views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/site_progress_views.py#L214-L265): `SiteMilestoneDetailView` (GET, PATCH, DELETE admin-only).
3. **Milestone Model, Manager, and Services:**
   - [apps/calendar/models.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/calendar/models.py#L42-L78): `ActiveProjectMilestoneManager` and `ProjectMilestone`.
   - [apps/calendar/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/calendar/services.py#L198-L274): `create_project_milestone`, `update_project_milestone`, `soft_delete_project_milestone`.
   - [apps/projects/progress_calculations.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/progress_calculations.py#L5-L14): `get_project_milestone_summary`.
4. **Document Model, Manager, Services, and Views:**
   - [apps/documents/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/views.py#L156-L215): `DocumentDetailView` (GET client read-only, PATCH & DELETE admin-only).
   - [apps/documents/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/services.py#L164-L250): `update_document` and `soft_delete_document`.
   - [apps/documents/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/services.py#L306-L368): `permanent_delete_document`.
   - [apps/documents/selectors.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/selectors.py#L4-L52): `list_documents` and `get_active_document`.
5. **Audit Logging Service:**
   - [apps/audit/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/audit/services.py#L1-L70): `log_create`, `log_update`, `log_delete`.
   - [apps/audit/models.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/audit/models.py#L5-L35): `AuditLog` model.
6. **Backend Automated Tests:**
   - [apps/projects/test_site_progress.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/test_site_progress.py#L1-L440)
   - [apps/documents/tests.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/tests.py#L1-L2096)
   - [apps/projects/test_client_isolation.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/test_client_isolation.py#L1-L688)

---

## 10. Unresolved Risks and Recommended Fixes

While all Phase 1 Site Progress requirements are robustly implemented and strictly verified, this audit identifies two minor defense-in-depth opportunities for upcoming phases:

1. **Add Explicit Milestone Mutation Tests in Client Isolation Suite:**
   - *Observation:* While `apps/projects/test_site_progress.py` tests non-staff rejection via `test_is_admin_user_permission` on `/api/projects/<id>/progress/`, and `apps/projects/test_client_isolation.py` tests client rejection on `/api/projects/` and `/api/documents/`, `test_client_isolation.py` does not currently include explicit test assertions against `POST /api/projects/<id>/milestones/`, `PATCH /api/milestones/<id>/`, and `DELETE /api/milestones/<id>/`.
   - *Recommendation:* Add dedicated test cases in `apps/projects/test_client_isolation.py` specifically asserting `HTTP 403 Forbidden` when a client user attempts `POST /api/projects/<id>/milestones/`, `PATCH /api/milestones/<id>/`, and `DELETE /api/milestones/<id>/`.
2. **Standardize Soft-Delete Status Code across Endpoints:**
   - *Observation:* In `apps/projects/site_progress_views.py`, `SiteMilestoneDetailView.delete` returns `HTTP 200 OK` with `{"success": True}`. In `apps/documents/views.py`, `DocumentDetailView.delete` also returns `HTTP 200 OK` with `{"success": True}`. Both endpoints are consistent with each other and align with the frontend expectation (`res.data.success`), which is optimal. Ensure future endpoints in Phases 2–5 continue using this uniform pattern.

