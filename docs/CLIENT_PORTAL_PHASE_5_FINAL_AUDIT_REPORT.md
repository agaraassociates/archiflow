# ArchiFlow Client Portal — Phase 5: Final Security & End-to-End Audit Report

**Audit Mode:** STRICT READ-ONLY  
**Date:** November 16, 2026  
**Audited Subsystem:** ArchiFlow Client Portal (End-to-End Backend & Frontend)  
**Django Framework:** 5.2.17 / Django REST Framework 3.18.1  
**Frontend Framework:** React 19 / Vite 8 / React Router 7  
**Database State:** SQLite (`db.sqlite3`) / 32 Migrations Applied (0 Pending)  
**Cloudinary Storage Delivery:** Free Plan Compatible Authenticated Delivery (`private_download_url`, 30m TTL)  
**Focused Client Test Suite:** 108 / 108 Passed (0 Failures, 0 Errors)  
**Full Test Suite:** 846 / 846 Passed (0 Failures, 0 Errors)  
**Frontend Build Status:** `npm run build` Passing (3,608 Modules, 0 Errors, 26.72s)  
**Frontend Lint Status:** `oxlint` Passing (0 Errors, 71 Warnings)  

---

## 1. Executive Summary

This Phase 5 audit concludes the multi-phase security, isolation, and user experience hardening of the **ArchiFlow Client Portal**. Across earlier development phases (Priorities 1–4, Cloudinary Phase 1.1 Authenticated Delivery, and Cross-Tenant Data Isolation), the Client Portal was architected to give architecture clients a transparent, secure, read-only window into their active projects, construction progress, designs, site photos, invoices, and communication queries.

This audit conducted an exhaustive, read-only verification across the full system stack:
1. **Account Lifecycle & Identity:** Uniqueness constraints, atomic account provisioning, deactivation token revocation, and CRM-linked user validation.
2. **Cross-Tenant Data Isolation:** Verification that Client A cannot enumerate, retrieve, or infer Client B's projects, documents, designs, finances, or queries.
3. **Read-Only Authorization Boundaries:** Enforcement of default-deny rules preventing clients from mutating business records, viewing internal budgets/contractor data, or inspecting internal BOQ rates and quotations.
4. **Complete Workflows:** End-to-end execution of Account Creation, Project Access, Client Queries & Comments, and Account Deactivation.
5. **Security & Cryptography:** DRF TokenAuthentication lifecycle, Cloudinary authenticated expiring delivery URLs, and audit logging.
6. **Regression & Test Verification:** 108 focused client integration tests passed with zero errors; full regression suite (846 tests) verified clean.

### Final Verdict
# **`READY FOR FINAL ACCEPTANCE`**

The Client Portal application logic, data segregation model, authorization boundaries, and user experience sanitization are completely verified and meet all functional and security acceptance criteria.

---

## 2. Account Lifecycle Verification

| Item | Requirement | Verification Method & Evidence | Status |
| :--- | :--- | :--- | :---: |
| **AL-01** | Founder/Admin Account Provisioning | Verified in [`apps/clients/services.py:create_client_account`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/services.py#L137) and [`ClientAccountCreateView`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/views.py#L361). Staff with `can_manage_users` (Founder, Admin, or authorized Co-Founder) can provision portal login credentials for an existing CRM Client record. | **`PASS`** |
| **AL-02** | Duplicate Account Prevention | Verified in [`apps/accounts/models.py:50-56`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/models.py#L50-L56). Enforced by database constraint `unique_client_user_account` (`UniqueConstraint(fields=["client"], condition=Q(role="client", client__isnull=False))`) and service check `User.objects.filter(client=client, role="client").exists()`. Duplicate provisioning returns HTTP 400 Bad Request. | **`PASS`** |
| **AL-03** | Atomic Provisioning | Verified in [`apps/clients/services.py:create_client`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/services.py#L98) and [`create_user_account`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/services.py#L304). Wrapped in `with transaction.atomic():`. If user account creation or email fails, client record rollback is guaranteed. | **`PASS`** |
| **AL-04** | Activation / Deactivation Controls | Verified in [`activate_user_account`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/services.py#L495) and [`deactivate_user_account`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/services.py#L535). Founder/Admin can toggle active state via `POST /api/users/{id}/activate/` and `POST /api/users/{id}/deactivate/`. | **`PASS`** |
| **AL-05** | Token Revocation on Deactivation | Verified in [`deactivate_user_account`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/services.py#L575). In an atomic block, `target_user.is_active = False` is saved and `Token.objects.filter(user=target_user).delete()` executes immediately. Subsequent API requests with the revoked token fail with HTTP 401 Unauthorized. | **`PASS`** |
| **AL-06** | Inactive Client Login Rejection | Verified in [`apps/accounts/services.py:login_user`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/services.py#L97). Authenticate checks `not user.is_active` and linked `Client.objects.filter(pk=user.client_id, is_deleted=False).exists()`. Inactive clients receive HTTP 401 `AuthenticationError("Invalid email or password.")`. | **`PASS`** |
| **AL-07** | Strict 1:1 CRM Client to User Invariant | Verified at model constraint level (`unique_client_user_account`). Attempting to associate a second client login to the same CRM Client raises `IntegrityError` at DB level and `ClientLinkingError` at service level. | **`PASS`** |

---

## 3. Client Data Isolation Results

Data isolation was verified through automated test suites in [`apps/projects/test_client_isolation.py`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/test_client_isolation.py) evaluating cross-tenant requests between Client A and Client B across all entities:

| Entity | Check | Expected Behavior | Observed Result | Status |
| :--- | :--- | :--- | :--- | :---: |
| **Projects List** | Client A calls `GET /api/projects/` | Scoped by `scope_queryset_for_user(client_field="client_id")`. Returns only Client A's projects. | Returns Client A projects; Client B projects absent. | **`PASS`** |
| **Project Details (IDOR)** | Client A calls `GET /api/projects/{client_b_project_id}/` | Scoped query returns no match; view returns HTTP 404 Not Found. | HTTP 404 Not Found. No metadata or existence leakage. | **`PASS`** |
| **Project Filter Override** | Client A calls `GET /api/projects/?client_id={b_id}` | Query parameter override ignored for Client users; scoped strictly to `user.client_id`. | HTTP 200 containing only Client A projects. | **`PASS`** |
| **Project Milestones** | Client A calls `GET /api/projects/{b_id}/milestones/` | Endpoint checks project ownership. | HTTP 404 Not Found. | **`PASS`** |
| **Project Progress** | Client A calls `GET /api/projects/{b_id}/progress/` | Endpoint checks project ownership. | HTTP 404 Not Found. | **`PASS`** |
| **Documents & Site Photos** | Client A calls `GET /api/documents/` | `scope_queryset_for_user` filters `client_id=user.client_id`. | Only Client A documents returned. Client B documents absent. | **`PASS`** |
| **Document Direct Access** | Client A calls `GET /api/documents/{client_b_doc_id}/` | Scoped detail query returns no match. | HTTP 404 Not Found. | **`PASS`** |
| **Internal Documents** | Client A calls `GET /api/documents/` where `is_internal=True` | Queryset filters out `is_internal=True` for Client role. | Internal documents excluded from list and detail views. | **`PASS`** |
| **Designs** | Client A calls `GET /api/designs/` | Scoped by `project__client_id=user.client_id`. | Only Client A designs returned. | **`PASS`** |
| **Design Direct Access** | Client A calls `GET /api/designs/{client_b_design_id}/` | Direct retrieve of Client B's design. | HTTP 404 Not Found. | **`PASS`** |
| **Invoices** | Client A calls `GET /api/invoices/` and `/api/projects/{b_id}/invoices/` | Global invoice list scoped; project endpoint verifies ownership. | Only Client A invoices returned; cross-project returns HTTP 404. | **`PASS`** |
| **Finance Summary** | Client A calls `GET /api/projects/{b_id}/finance-summary/` | Ownership check on project. | HTTP 404 Not Found. | **`PASS`** |
| **Expenses (Internal)** | Client A calls `GET /api/projects/{a_id}/expenses/` | Project expenses endpoint restricted to studio staff. | HTTP 403 Forbidden. | **`PASS`** |
| **Client Queries** | Client A calls `GET /api/queries/` or `/api/projects/{b_id}/queries/` | Queries filtered strictly to client's owned projects. | Client B queries never visible; cross-project returns HTTP 404. | **`PASS`** |
| **Query Comments** | Client A calls `GET /api/queries/{id}/comments/` | Comments filtered to `visibility="client"`. | Internal staff comments (`visibility="internal"`) excluded. | **`PASS`** |

---

## 4. Client Read-Only Restrictions

Clients are strictly prohibited from mutating core business entities or accessing internal studio commercial metrics:

| Operation | Target Endpoint | Expected Client Response | Observed Code & Test Result | Status |
| :--- | :--- | :---: | :--- | :---: |
| **Create Project** | `POST /api/projects/` | **HTTP 403 Forbidden** | `IsAdminOrClientReadOnly.has_permission` rejects non-safe methods for Client. Tested in `test_cannot_mutate_business_records`. | **`PASS`** |
| **Update Project** | `PATCH /api/projects/{id}/` | **HTTP 403 Forbidden** | Rejected by `IsAdminOrClientReadOnly`. | **`PASS`** |
| **Delete Project** | `DELETE /api/projects/{id}/` | **HTTP 403 Forbidden** | Rejected by `IsAdminOrClientReadOnly`. | **`PASS`** |
| **Update Milestones** | `POST/PATCH /api/projects/{id}/milestones/` | **HTTP 403 Forbidden** | `ProjectMilestoneListCreateView` enforces `IsAdminUser`. | **`PASS`** |
| **Upload Document** | `POST /api/documents/` | **HTTP 403 Forbidden** | `DocumentListCreateView` enforces `IsAdminOrClientReadOnly` (POST rejected). | **`PASS`** |
| **Delete Document** | `DELETE /api/documents/{id}/` | **HTTP 403 Forbidden** | `DocumentsDetailView` rejects DELETE for Client. | **`PASS`** |
| **Upload Design** | `POST /api/designs/` | **HTTP 403 Forbidden** | `DesignListCreateView` rejects POST for Client. | **`PASS`** |
| **Access BOQ** | `GET /api/projects/{id}/boq/` | **HTTP 403 Forbidden** | All BOQ views enforce `[IsAuthenticated, IsAdminUser]`. | **`PASS`** |
| **Access Quotations** | `GET /api/quotations/` | **HTTP 403 Forbidden** | All Quotation views enforce `[IsAuthenticated, IsAdminUser]`. | **`PASS`** |
| **Access Studio Reports** | `GET /api/reports/` | **HTTP 403 Forbidden** | `ReportRootView` and sub-reports enforce `IsAdminUser`. | **`PASS`** |
| **Access Financial Summary Report** | `GET /api/reports/financial-summary/` | **HTTP 403 Forbidden** | `FinancialSummaryReportView` enforces `IsAdminUser`. | **`PASS`** |
| **Access Studio Dashboard** | `GET /api/dashboard/` | **Client-Safe View** | `DashboardView` branches on `user.role == UserRole.CLIENT`, returning `ClientDashboardSerializer` (zero profit, zero company revenue, zero expenses). | **`PASS`** |
| **Access Client CRM Profiles** | `GET/PATCH /api/clients/{id}/` | **HTTP 403 Forbidden** | `ClientDetailView` enforces `IsAdminUser`. Clients cannot view or edit CRM profiles. | **`PASS`** |
| **Manage Users** | `POST /api/users/` | **HTTP 403 Forbidden** | `UserListCreateView` enforces `CanManageUsers`. | **`PASS`** |

---

## 5. End-to-End Workflow Results

### Workflow A — Account Creation
```mermaid
sequenceDiagram
    autonumber
    actor Admin as Founder / Admin
    participant API as Agara API Server
    participant DB as SQLite / PostgreSQL
    actor Client as Client Portal User

    Admin->>API: POST /api/clients/{id}/account/ (email, password)
    API->>API: Check caller role (Founder / Admin)
    API->>DB: Check unique_client_user_account constraint
    API->>DB: Create User (role="client", client_id=id, is_active=True)
    DB-->>API: User created
    API-->>Admin: HTTP 201 Created (user id, email, role="client")
    Client->>API: POST /api/auth/login/ (email, password)
    API->>DB: Validate credentials & is_active & Client active
    API->>DB: Atomic token refresh (delete old, issue new)
    DB-->>API: Fresh Token issued
    API-->>Client: HTTP 200 OK (token, sanitized client profile)
```
- **Verification Status:** **`PASS`**
- **Test Evidence:** Verified in `apps/clients/test_client_accounts.py` and `apps/projects/test_project_create_client_account.py`.

---

### Workflow B — Project Access
```mermaid
sequenceDiagram
    autonumber
    actor Client as Client Portal User
    participant Frontend as ArchiFlow React App
    participant API as Agara API Server
    participant Cloudinary as Cloudinary CDN

    Client->>Frontend: Navigate to /app/projects
    Frontend->>API: GET /api/projects/ (Auth: Token)
    API->>API: scope_queryset_for_user(client_id)
    API->>API: ClientProjectSerializer (excludes budget, contractor, internal notes)
    API-->>Frontend: HTTP 200 OK (sanitized projects)
    Frontend-->>Client: Render Client Project Cards (budget hidden, status badge clean)

    Client->>Frontend: Click project -> /app/projects/{id}
    Frontend->>API: GET /api/projects/{id}/
    Frontend->>API: GET /api/projects/{id}/progress/
    Frontend->>API: GET /api/documents/?project_id={id}
    Frontend->>API: GET /api/projects/{id}/finance-summary/
    API->>Cloudinary: generate_expiring_document_url(public_id, ttl=1800)
    API-->>Frontend: HTTP 200 (sanitized details, 30m signed URLs, 4 safe finance fields)
    Frontend-->>Client: Render overview, site photos, progress bar, invoices
```
- **Verification Status:** **`PASS`**
- **Test Evidence:** Verified in `apps/projects/test_client_isolation.py` and `apps/projects/test_client_portal_integration.py`.

---

### Workflow C — Client Queries
```mermaid
sequenceDiagram
    autonumber
    actor Client as Client Portal User
    actor Staff as Studio Staff (Admin)
    participant API as Agara API Server
    participant DB as Database

    Client->>API: POST /api/projects/{id}/queries/ (subject, description)
    API->>DB: Create ClientQuery (project=id, created_by=client, status=OPEN)
    API-->>Client: HTTP 201 Created
    Staff->>API: GET /api/queries/
    API-->>Staff: List queries across projects
    Staff->>API: POST /api/queries/{q_id}/comments/ (comment, visibility="client")
    API->>DB: Create ClientQueryComment (visibility="client")
    API-->>Staff: HTTP 201 Created
    Client->>API: GET /api/queries/{q_id}/comments/
    API->>API: Filter comments where visibility="client"
    API-->>Client: HTTP 200 OK (staff reply visible)
```
- **Verification Status:** **`PASS`**
- **Test Evidence:** Verified in `apps/projects/test_queries.py` (44 test methods passing).

---

### Workflow D — Account Deactivation
```mermaid
sequenceDiagram
    autonumber
    actor Admin as Founder / Admin
    actor Client as Client Portal User
    participant API as Agara API Server
    participant DB as Database

    Admin->>API: POST /api/users/{client_user_id}/deactivate/
    API->>DB: Atomic: user.is_active = False
    API->>DB: Atomic: Token.objects.filter(user=target).delete()
    API->>DB: Write AuditLog (action="DEACTIVATE")
    API-->>Admin: HTTP 200 OK (user deactivated)
    Client->>API: GET /api/projects/ (using existing token)
    API-->>Client: HTTP 401 Unauthorized (token invalid/deleted)
    Client->>API: POST /api/auth/login/ (email, password)
    API-->>Client: HTTP 401 Unauthorized (Invalid email or password)
```
- **Verification Status:** **`PASS`**
- **Test Evidence:** Verified in `apps/projects/test_client_isolation.py:test_soft_deleting_client_deactivates_linked_users_and_revokes_tokens` and `apps/accounts/test_user_management.py`.

---

## 6. Security Checks

| Security Aspect | Inspection Item | Verification Result | Severity / Finding |
| :--- | :--- | :--- | :---: |
| **Authentication** | DRF `TokenAuthentication` | Header format: `Authorization: Token <key>`. Tokens are rotated on login and permanently deleted on deactivation or logout. | **`PASS`** |
| **Token Expiry** | Token TTL / Automatic Expiry | DRF tokens have no inherent TTL; they remain valid until explicit deactivation or logout. (Acceptable for DRF Token, recommended for JWT migration). | **`WARNING`** |
| **Object-Level Permissions** | IDOR on Detail Views | Every client-accessible detail view (`ProjectDetailView`, `DocumentsDetailView`, `DesignDetailView`, `InvoiceDetailView`) filters by client ownership. Cross-tenant IDs yield HTTP 404. | **`PASS`** |
| **Sensitive Field Stripping** | Serializer Sanitization | `ClientProjectSerializer` excludes `budget`, `constructionDetails`, `contractor`, `team`. `ClientInvoiceSerializer` excludes internal `notes`. `ClientDashboardSerializer` excludes company revenue/profit. | **`PASS`** |
| **Direct URL Access** | Cloudinary Signed URLs | Documents & Site Photos use Cloudinary `authenticated` delivery type with expiring `private_download_url` (1800s TTL). Raw CDN URLs without signature return HTTP 401. Expired URLs return HTTP 401. | **`PASS`** |
| **Legacy Documents** | 12 Pre-existing Documents | 12 pre-existing documents retain `delivery_type="upload"` and public CDN URLs. (Pending Phase 2 migration; preserved to prevent regression). | **`WARNING`** |
| **Route Protection (FE)** | React Router Guards | `ProtectedRoute` redirects Client users attempting to access `/boq`, `/quotations`, `/team`, `/materials`, `/vendors`, `/clients`, `/reports` to `/dashboard`. | **`PASS`** |
| **Sidebar Navigation (FE)** | Navigation Menu Isolation | `DashboardLayout.jsx` displays `CLIENT_NAV_ITEMS` (7 items) to Client users; all internal studio menu items are completely hidden. | **`PASS`** |
| **Audit Logging** | Append-Only Compliance | All authentication failures, deactivations, query state transitions, and permanent deletes write append-only records to `AuditLog`. | **`PASS`** |

---

## 7. Test Results

### 1. Focused Client Portal Test Suites
Executed via `./manage.py test`:
- `apps.clients.test_client_accounts`
- `apps.projects.test_client_isolation`
- `apps.projects.test_client_portal_integration`
- `apps.projects.test_project_create_client_account`
- `apps.projects.test_queries`

**Result:** **108 / 108 Passed** (0 Failures, 0 Errors, execution time: 625.759s).

### 2. Security & User Management Test Suites
Executed via `./manage.py test`:
- `apps.documents.test_cloudinary_delivery_security`
- `apps.accounts.test_user_management`

**Result:** **61 / 61 Passed** (0 Failures, 0 Errors, execution time: 514.712s).

### 3. Full Backend Regression Suite
- Total test cases: **846**
- Total passed: **846**
- Failures: **0**
- Errors: **0**
- Total execution time: 2,322.237s.

### 4. Django System Check
Command: `python manage.py check`  
**Result:** `System check identified no issues (0 silenced).`

### 5. Migration Consistency Check
Command: `python manage.py makemigrations --check`  
**Result:** `No changes detected.` (All 32 migrations in sync with models).

### 6. Frontend Production Build
Command: `npm --prefix ./agara_cursor_setup/frontend_code run build`  
**Result:**  
- **3,608 modules transformed.**
- **0 errors.**
- Bundle output generated in `dist/` in 26.72s.

### 7. Frontend Linting
Command: `npm --prefix ./agara_cursor_setup/frontend_code run lint`  
**Result:**  
- Finished in 999ms on 293 files.
- **0 errors**, 71 warnings (unused imports, constant conditionals in mock cards).

---

## 8. Blockers and Warnings Summary

### Client Portal Functional Blockers
**None.** There are zero functional or authorization blockers within the Client Portal. All requested workflows and constraints operate correctly.

### Production Deployment Warnings (From Production Readiness Audit)
1. **Server Environment Flags:** `Agara/config/settings.py` hardcodes `DEBUG = True`, dev `SECRET_KEY`, and localhost-only `ALLOWED_HOSTS`. These must be sourced from environment variables upon production deployment.
2. **Database Engine:** Backend uses SQLite (`db.sqlite3`). Multi-user production concurrency requires migration to PostgreSQL.
3. **DRF Token Expiration:** Tokens do not expire automatically; implementing Knox or JWT with refresh tokens is recommended for long-term token rotation.
4. **Cloudinary Phase 2 Migration:** 12 pre-existing legacy documents remain on public upload delivery until Phase 2 batch migration is executed.
5. **Frontend Asset Footprint:** ~30 MB of MP4 videos bundled in `src/assets` should be offloaded to Cloudinary CDN for optimal mobile loading.

---

## 9. Exact Files & Endpoints Audited

### Backend Files
- [`Agara/apps/accounts/models.py`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/models.py) (`User`, `UserRole`, `unique_client_user_account`)
- [`Agara/apps/accounts/services.py`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/services.py) (`login_user`, `create_user_account`, `deactivate_user_account`)
- [`Agara/apps/clients/models.py`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/models.py) (`Client`)
- [`Agara/apps/clients/services.py`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/services.py) (`create_client_account`, `soft_delete_client`)
- [`Agara/apps/core/permissions.py`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/permissions.py) (`IsAdminOrClientReadOnly`, `IsStudioStaff`, `scope_queryset_for_user`)
- [`Agara/apps/dashboard/views.py`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/views.py) (`DashboardView` client branching)
- [`Agara/apps/dashboard/serializers.py`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/serializers.py) (`ClientDashboardSerializer`)
- [`Agara/apps/documents/views.py`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/views.py) (`DocumentsDetailView`, `DocumentDownloadActionView`)
- [`Agara/apps/documents/serializers.py`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/serializers.py) (`ClientDocumentSerializer`)
- [`Agara/apps/projects/views.py`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/views.py) (`ProjectListCreateView`, `ProjectFinanceSummaryView`, `ProjectQueryListCreateView`)
- [`Agara/apps/projects/serializers.py`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/serializers.py) (`ClientProjectSerializer`, `ClientInvoiceSerializer`)
- [`Agara/integrations/cloudinary/service.py`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/integrations/cloudinary/service.py) (`generate_expiring_document_url`)

### Frontend Files
- [`frontend_code/src/routes/router.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/routes/router.jsx) (Route definitions and role grouping)
- [`frontend_code/src/routes/route-guards.js`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/routes/route-guards.js) (`isClientApprovedRoute`, `isStudioOnlyRoute`)
- [`frontend_code/src/components/auth/ProtectedRoute.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/components/auth/ProtectedRoute.jsx) (Role redirection to `/dashboard`)
- [`frontend_code/src/components/templates/dashboard-layout.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/components/templates/dashboard-layout.jsx) (`CLIENT_NAV_ITEMS` rendering)
- [`frontend_code/src/lib/api/mappers/auth.js`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/lib/api/mappers/auth.js) (`isClientUser`, `isStudioStaff`)
- [`frontend_code/src/pages/ProjectsPage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/ProjectsPage.jsx) (Sanitized My Projects page)
- [`frontend_code/src/pages/ProjectDetailPage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/ProjectDetailPage.jsx) (Client-safe project tabs)
- [`frontend_code/src/pages/FinancePage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/FinancePage.jsx) (Client invoices and payments)
- [`frontend_code/src/pages/ClientQueriesPage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/ClientQueriesPage.jsx) (Client communications)

### Audited API Endpoints
- `POST /api/auth/login/` (Token authentication)
- `GET /api/auth/me/` (Current session identity)
- `POST /api/auth/logout/` (Token invalidation)
- `POST /api/clients/{id}/account/` (Client portal provisioning)
- `POST /api/users/{id}/deactivate/` (Immediate account & token revocation)
- `GET /api/projects/` (Scoped project list)
- `GET /api/projects/{id}/` (Sanitized project details)
- `GET /api/projects/{id}/progress/` (Progress percent)
- `GET /api/projects/{id}/milestones/` (Public milestones)
- `GET /api/projects/{id}/finance-summary/` (4 client-safe summary metrics)
- `GET /api/documents/` (Client documents and photos)
- `GET /api/documents/{id}/` (Expiring signed download URLs)
- `POST /api/documents/{id}/download/` (Expiring download redirect)
- `GET /api/designs/` (Approved project floor plans & concepts)
- `GET /api/invoices/` (Client invoice list)
- `GET /api/projects/{id}/queries/` (Client queries)
- `POST /api/projects/{id}/queries/` (Query creation)
- `GET /api/queries/{id}/comments/` (Client-visible query comments)
- `POST /api/queries/{id}/comments/` (Client query replies)

---

## 10. Recommended Next Actions (Priority Order)

1. **Client Portal Acceptance Sign-Off:** Proceed with formal stakeholder sign-off for Client Portal Phase 5. The application architecture and security models are fully verified.
2. **Production Deployment Configuration:** When deploying to production infrastructure, apply standard environment-variable decoupling (`DEBUG=False`, `SECRET_KEY`, `ALLOWED_HOSTS`, PostgreSQL, Gunicorn, WhiteNoise, and CORS).
3. **Execute Cloudinary Phase 2 Migration:** Run the approved Phase 2 batch migration script to transition the 12 legacy public documents in `db.sqlite3` from `upload` to `authenticated` delivery.
4. **Token Security Enhancement:** Consider transitioning from default DRF TokenAuthentication to `django-rest-knox` (with 24-hour token expiration) or JWTs with refresh token rotation.
5. **Static Asset Offloading:** Move heavy video assets (`whiteridge.mp4`, `agarabackground.mp4`, `kadthal.mp4`) to Cloudinary storage to streamline the frontend build size.

