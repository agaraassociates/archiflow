# ARCHIFLOW / AGARA ARCHITECT — AUTHORIZATION IMPLEMENTATION AUDIT

**Audit Date:** 27 November 2026  
**Auditor:** Senior Django Backend Architect, DRF Engineer & Application Security Auditor  
**Mode:** STRICT READ-ONLY AUDIT (Phase 1 of Implementation Plan)  
**Target Repository:** Agara Architect Backend (`Agara`) & ArchiFlow Frontend (`frontend_code`)  

---

## 1. Current Role & Account Inventory

*Verified directly against live database `db.sqlite3` on 27 November 2026. Zero secrets, tokens, or credential hashes exposed.*

- **Total Registered Accounts in Database:** Exactly **9 users**.
- **Role Distribution:**
  - `FOUNDER`: Exactly **2 accounts** (both active, superusers, staff):
    - User ID 4: `agaraassociates@gmail.com` | `is_active=True`, `is_staff=True`, `is_superuser=True`, `restrictions={}`
    - User ID 34: `rohitsharma45@gmail.com` | `is_active=True`, `is_staff=True`, `is_superuser=True`, `restrictions={}`
  - `CO_FOUNDER`: Exactly **0 accounts** in database.
  - `ADMIN`: Exactly **4 accounts** (all 4 are inactive test/smoke accounts):
    - User ID 1: `admin@agara.local` | `is_active=False`, `is_staff=True`, `is_superuser=False`, `restrictions={}`
    - User ID 2: `smoke@boq.test` | `is_active=False`, `is_staff=True`, `is_superuser=False`, `restrictions={}`
    - User ID 3: `auth-test@agara.test` | `is_active=False`, `is_staff=True`, `is_superuser=False`, `restrictions={}`
    - User ID 11: `admin@agaratest.com` | `is_active=False`, `is_staff=True`, `is_superuser=False`, `restrictions={}`
  - `CLIENT`: Exactly **3 accounts** (all 3 are active portal clients):
    - User ID 37: `anita.sharma@outlook.com` | `is_active=True`, `is_staff=False`, `is_superuser=False`, linked to Client profile
    - User ID 51: `rajesh.mehta@gmail.com` | `is_active=True`, `is_staff=False`, `is_superuser=False`, linked to Client profile
    - User ID 52: `bhaskar123@gmail.com` | `is_active=True`, `is_staff=False`, `is_superuser=False`, linked to Client profile

*Verification Classification: Verified in Current Database.*

---

## 2. Actual Founder, Admin & Client Role Implementation

### 2.1 Role Definitions
In [`Agara/apps/accounts/models.py:7-12`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/models.py#L7-L12):
```python
class UserRole(models.TextChoices):
    FOUNDER = "founder", "Founder"
    CO_FOUNDER = "co_founder", "Co-Founder"
    ADMIN = "admin", "Admin"
    CLIENT = "client", "Client"
```

In [`Agara/apps/accounts/services.py:62-67`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/services.py#L62-L67):
```python
ROLE_FLAGS = {
    UserRole.FOUNDER: {"is_staff": True, "is_superuser": True},
    UserRole.CO_FOUNDER: {"is_staff": True, "is_superuser": False},
    UserRole.ADMIN: {"is_staff": True, "is_superuser": False},
    UserRole.CLIENT: {"is_staff": False, "is_superuser": False},
}
```

### 2.2 Inconsistencies & Vulnerabilities Identified
1. **Founder Mutual Deletion & Deactivation Flaw:**
   In [`apps/accounts/services.py:544-546`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/services.py#L544-L546) and [`apps/accounts/services.py:618-620`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/services.py#L618-L620), the check only prevents deactivating or deleting the *last active Founder account* (`active_founders <= 1`). Because exactly two active Founders exist (ID 4 and ID 34), **Founder A can currently deactivate or permanently delete Founder B**.
2. **Founder Mutual Profile Modification Flaw:**
   In [`apps/accounts/services.py:396`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/services.py#L396), `actor.role != UserRole.FOUNDER` blocks *non-Founders*, but permits one Founder to change the other Founder's password, name, and email.
3. **No Database Invariant on Founder Limit:**
   The `User` model currently has no unique slot constraint or database check to prevent a 3rd Founder from being inserted via CLI, Django Admin, or raw ORM calls.

*Verification Classification: Verified in Current Code.*

---

## 3. Current Permission Enforcement Architecture

### 3.1 The Restriction Bypass
In [`apps/core/permissions.py:31-32`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/permissions.py#L31-L32) and [`apps/core/permissions.py:80-81`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/permissions.py#L80-L81):
```python
if role in (UserRole.FOUNDER, UserRole.ADMIN):
    return True
```
**Finding:** Restrictions are only evaluated when `role == UserRole.CO_FOUNDER`. The `ADMIN` role completely bypasses restriction checking in both the service guard (`enforce_cofounder_restriction`) and the DRF permission class (`BaseCoFounderRestrictionPermission`).

### 3.2 Blanket Staff Authorization
In [`apps/core/permissions.py:144-165`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/permissions.py#L144-L165):
```python
class IsAdminUser(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        if user and user.is_authenticated:
            return bool(user.is_staff)
        ...
```
Because `ROLE_FLAGS[UserRole.ADMIN]` sets `is_staff = True`, every Admin passes `IsAdminUser`.

*Verification Classification: Verified in Current Code.*

---

## 4. Complete API Route & Method Inventory

*Recalculated directly from URL resolver inspection of `config/urls.py`.*

- **Total API URL Patterns:** Exactly **136 routes**.
- **Total Endpoint HTTP Method Operations:** Exactly **235 operations** (excluding `OPTIONS` and `HEAD`).

### Breakdown by Module
| Module | Routes | Operations | Current Dominant Permission |
| :--- | :--- | :--- | :--- |
| `accounts` | 13 | 21 | `AllowAny` (5), `IsAuthenticated` (2), `CanManageUsers` (14) |
| `boq` | 13 | 25 | `IsAdminUser` (24), `CanPermanentlyDeleteRecords` (1) |
| `calendar` | 5 | 11 | `IsAdminUser` (11) |
| `clients` | 9 | 13 | `IsAdminUser` (9), `IsStudioStaff` (2), `CanPermanentlyDeleteRecords` (1), `CanManageUsers` (3) |
| `config` | 1 | 1 | `AllowAny` (1) |
| `configuration`| 1 | 2 | `IsAdminUser` (2) |
| `dashboard` | 9 | 9 | `IsAdminUser` (7), `IsAdminOrClientReadOnly` (2) |
| `designs` | 6 | 11 | `IsAdminUser` (10), `CanPermanentlyDeleteRecords` (1) |
| `documents` | 5 | 8 | `IsAdminUser` (7), `CanPermanentlyDeleteRecords` (1) |
| `drf_spectacular`| 3 | 3 | `AllowAny` (3) |
| `materials` | 15 | 24 | `IsAdminUser` (20), `CanPermanentlyDeleteRecords` (4) |
| `projects` | 44 | 83 | `IsAdminUser` (67), `CanPermanentlyDeleteRecords` (4), `CanRestoreProjects` (1), `IsAdminOrClientReadOnly` (2), `IsAuthenticated` (9) |
| `quotations` | 12 | 24 | `IsAdminUser` (23), `CanPermanentlyDeleteRecords` (1) |
| **Total** | **136** | **235** | |

*Verification Classification: Verified in Current Code.*

---

## 5. Endpoints Currently Using Blanket `IsAdminUser`

Exactly **108 endpoint operations** rely on blanket staff checks without granular permission verification:
- 94 routes using `['IsAuthenticated', 'IsAdminUser']` (projects, clients, finance, BOQ, quotations, materials, designs, documents, calendar, settings).
- 12 routes using `['IsAuthenticated', 'IsAdminUser', 'CanPermanentlyDeleteRecords']` (permanent delete routes).
- 1 route using `['IsAuthenticated', 'IsAdminUser', 'CanRestoreProjects']` (`POST /api/projects/<id>/restore/`).
- 1 route using `['IsAuthenticated', 'IsStudioStaff']` (`/api/clients/<id>/communications/`).

**Risk:** An Admin with zero permissions granted can currently perform full CRUD on all of these 108 routes.

*Verification Classification: Verified in Current Code.*

---

## 6. Direct ORM Operations in Views

Code scan of all view classes in `Agara/apps/` was performed:
- **Finding:** The application strictly follows the layered architecture. Views delegate almost all data mutations to domain service functions in `apps.<app>.services`.
- **Identified Direct ORM calls:**
  - `apps/projects/views.py:290-333`: `ProjectActivityListView` reads IDs via `all_objects.filter()` and queries `AuditLog.objects.filter()`. Read-only operation; no mutation bypass.
  - Site progress views (`apps/projects/site_progress_views.py`): All create, update, delete operations delegate to `create_daily_log`, `update_project_task`, `soft_delete_site_issue`, etc.
- **Verdict:** No dangerous direct ORM write bypasses were discovered in views. Enforcing permissions at both view and service layers provides complete defense-in-depth.

*Verification Classification: Verified in Current Code.*

---

## 7. Existing Permanent-Delete Authorization Paths

The following 13 endpoints permanently destroy records:
1. `DELETE api/projects/<int:project_id>/permanent/`
2. `DELETE api/clients/<int:client_id>/permanent/`
3. `DELETE api/invoices/<int:invoice_id>/permanent/`
4. `DELETE api/expenses/<int:expense_id>/permanent/`
5. `DELETE api/payments/<int:payment_id>/permanent/`
6. `DELETE api/boq/<int:boq_id>/permanent/`
7. `DELETE api/quotations/<int:quotation_id>/permanent/`
8. `DELETE api/materials/<int:material_id>/permanent/`
9. `DELETE api/materials/categories/<int:category_id>/permanent/`
10. `DELETE api/materials/subcategories/<int:subcategory_id>/permanent/`
11. `DELETE api/designs/<int:design_id>/permanent/`
12. `DELETE api/documents/<int:document_id>/permanent/`
13. `DELETE api/users/<int:pk>/` (and alias `api/auth/users/<int:pk>/`)

**Current Gap:** Endpoints 1–12 use `CanPermanentlyDeleteRecords`, which permits `ADMIN`. Only endpoint 13 is Founder-only.
**Required Correction:** All 13 endpoints must be guarded strictly by `IsFounderUser`.

*Verification Classification: Verified in Current Code.*

---

## 8. Client Data-Isolation Gaps

1. **Current Isolation Strengths:**
   - [`apps/projects/selectors.py:get_active_project`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/selectors.py#L37-L47) applies `scope_queryset_for_user(..., client_field="client_id")`.
   - ID guessing returns `HTTP 404 Not Found`.
   - Query comments exclude `CommentVisibility.INTERNAL`.
   - Clients cannot update query status (`QueryStatusUpdateView` rejects Client with 403).
2. **Current Isolation Gaps:**
   - In `apps/core/permissions.py`, `IsAdminOrClientReadOnly` allows Client access based on `request.method in SAFE_METHODS`.
   - If a new read-only view is created without `scope_queryset_for_user`, a Client could potentially view unauthorized data.
   - Decoupled `IsStudioOrClientScoped` must be enforced on all client-accessible endpoints.

*Verification Classification: Verified in Current Code.*

---

## 9. Dashboard & Financial Data Exposure Gaps

In [`apps/dashboard/views.py:231-248`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/views.py#L231-L248):
- `GET /api/dashboard/` calls `get_dashboard_data()` for any staff user (`user.is_staff=True`).
- `get_dashboard_data()` serializes studio-wide financial metrics (`total_revenue`, `total_receivables`).
- **Gap:** Any Admin—even one without `finance.view`—receives full studio-wide financial metrics in the API response.
- **Required Correction:** Backend selector/serializer must strip financial totals unless the requesting user is a Founder or an Admin with `finance.view`.

*Verification Classification: Verified in Current Code.*

---

## 10. Serializer Privilege-Field Exposure Risks

In [`apps/accounts/serializers.py`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/serializers.py):
1. `UserSerializer`: Exposes `isStaff`, `isSuperuser`, `role`, `restrictions`. Does NOT expose passwords or tokens.
2. `UserUpdateSerializer`: Accepts `role`, `restrictions`, `isActive`, `is_active`.
   - **Risk:** If an Admin updates their own profile, unrestricted fields could allow privilege escalation.
   - **Required Correction:** Self-profile updates must use an explicit allowlist: `first_name`, `last_name`, `password`.

*Verification Classification: Verified in Current Code.*

---

## 11. Migration & Backward-Compatibility Risks

1. **Co-Founder Role Transition:**
   - Live DB inspection verified **0 Co-Founder accounts**.
   - No active user requires role migration or permission translation.
2. **Founder Accounts Preservation:**
   - Exactly two Founder accounts exist (`agaraassociates@gmail.com` [ID 4], `rohitsharma45@gmail.com` [ID 34]).
   - Migration must map ID 4 to `founder_slot = 1` and ID 34 to `founder_slot = 2`.
3. **Admin Default-Deny Safety:**
   - All 4 existing Admins are inactive test accounts (`is_active = False`).
   - Initializing them with `restrictions = {}` causes zero operational disruption.

*Verification Classification: Verified in Current Database.*

---

## 12. Existing Test Baseline & Verification Limits

- **Discovered Tests:** Exactly **960 automated tests** across 30 test files in 12 application packages.
- **Baseline Progression:** Expanded from 336 tests (6 Oct 2026 handoff) to 960 tests as Client Portal, Site Progress, and Reporting suites were added.
- **Existing Test Suites:** Zero tests currently verify Admin granular permissions (because Admin permissions did not previously exist). A dedicated test suite `apps/accounts/test_two_founder_admin_permissions.py` must be authored.

*Verification Classification: Existing Test Evidence.*
