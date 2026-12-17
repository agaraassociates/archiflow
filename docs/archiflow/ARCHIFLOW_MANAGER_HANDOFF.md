# ArchiFlow — Final Manager Handoff & Technical Project Consolidation

**Document Title**: ArchiFlow (Agara Architect) Engineering Handoff & Technical Management Review  
**Date**: November 10, 2026  
**Audience**: Engineering Director, Technical Product Manager, Security & Compliance Reviewers, Lead Full-Stack Engineers  
**Target Codebase**:  
- Backend: [`agara_cursor_setup/Agara/`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara) (Python 3.12 | Django 5.2.17 | DRF 3.15.2 | SQLite 3)  
- Frontend: [`agara_cursor_setup/frontend_code/`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code) (React 19 | Vite 8 | React Router v7 | Tailwind CSS)  
- Reference Documentation: [`docs/archiflow/`](file:///c:/Users/Admin/Downloads/agara_main_setup/docs/archiflow)  
**System Status**: **READY FOR MANAGER HANDOFF (AFTER MINOR PRODUCTION CORRECTIONS)**

---

## 1. Executive Summary

**ArchiFlow** (internal architecture code name **Agara Architect**) is a purpose-built, enterprise-grade practice management system designed specifically for boutique architectural studios, interior design practices, and turnkey design-build firms.

The platform unifies what has historically been a fragmented operational workflow: client relationship management, multi-stage project lifecycle tracking, hierarchical Bill of Quantities (BOQ) with dynamic rate calculation, material takeoff catalogs, multi-version quotation drafting and version freezing, architectural drawing vault storage with Cloudinary CDN integration, financial tracking (invoices, expenses, and inward client payments), site milestone inspections, and executive business intelligence reports.

This document consolidates all historical architectural documentation, recent integration audits, and the verified November 10, 2026 technical state into a single, canonical technical management handoff. Every claim, endpoint, role rule, and database detail in this document has been verified against the live repository.

---

## 2. Business Objectives

The ArchiFlow platform addresses five critical business objectives:

1. **Eliminate Estimation & Quoting Spreadsheets**: Replace error-prone manual spreadsheets with a structured, hierarchical BOQ engine and quotation versioning system with mathematical integrity and archival PDF compiling.
2. **Protect Against Financial Margin Erosion**: Provide real-time visibility into project profitability by comparing budgeted line items against actual site expenses, vendor purchase disbursements, and client invoice receipts.
3. **Institutionalize Design & Document Governance**: Centralize blueprints, municipal permits, 3D renders, and site inspection photos in a single secure vault with SHA-256 Cloudinary verification and role-guarded client visibility toggles.
4. **Enforce Role-Based Executive Delegation (RBAC)**: Support studio partners and project administrators with a 4-tier role hierarchy featuring default-deny Co-Founder restrictions, preventing accidental data loss or unauthorized financial alterations.
5. **Zero Data Loss via Defensive Architecture**: Implement a robust soft-delete lifecycle and practice-wide Recycle Bin across all 12 operational domains, reinforced with `on_delete=models.PROTECT` referential constraints at the database level.

---

## 3. Technology Stack & System Topology

### 3.1 Frontend Stack
- **Framework**: React 19 (`^19.2.7`) with concurrent rendering features.
- **Build Tool**: Vite 8 (`^8.1.1`) with Rollup-based asset optimization and tree-shaking.
- **Routing**: React Router v7 (`^7.18.1`) supporting nested layouts (`MainLayout`, `AuthLayout`, `DashboardLayout`) and protected route guards (`ProtectedRoute`).
- **UI Primitives & Styling**: Tailwind CSS 3.4, Sass/SCSS, and Radix UI accessible primitives (Dialogs, Dropdowns, Tabs, Selectors, Tooltips).
- **Visualization**: Recharts 3.9 for financial trend charts, budget variance, and progress tracking.
- **Notifications**: Sonner 2.0 opinionated toast notifications for asynchronous mutation feedback.
- **Linter**: Oxlint 1.71 (0 errors across 285 inspected source files).

### 3.2 Backend Stack
- **Runtime**: Python 3.12.10 (64-bit).
- **Core Framework**: Django 5.2.17 providing the ORM, migration engine, and security middleware.
- **API Framework**: Django REST Framework (DRF) 3.15.2 with `TokenAuthentication`.
- **API Documentation**: OpenAPI 3.0 schema generation via `drf-spectacular` 0.28, serving interactive Swagger UI (`/api/docs/`) and ReDoc (`/api/redoc/`).
- **PDF Compilation Engine**: ReportLab 4.2.5 for in-memory vector PDF generation.
- **Media & CDN Service**: Cloudinary Python SDK 1.41 for media storage, signed uploads, and asset purging.
- **Security Middleware**: `django-cors-headers` 4.6.0.

### 3.3 Database & Infrastructure
- **Current Database Engine**: SQLite 3 (`db.sqlite3` file-based), configured with active foreign key constraint checks.
- **Target Production Database**: PostgreSQL 16+ with persistent connection pooling (`CONN_MAX_AGE=600`) and SSL enforcement.
- **Application Server (Target)**: Gunicorn / Uvicorn worker cluster behind an Nginx reverse proxy terminating TLS/SSL.

```mermaid
flowchart TD
    subgraph Client["Client Tier (React 19 / Vite SPA)"]
        UI["Web Browser / Client UI"]
        Router["React Router v7"]
        Store["State Stores & Contexts"]
        ClientAPI["Axios API Client (src/lib/api)"]
        UI --> Router --> Store --> ClientAPI
    end

    subgraph Server["API Tier (Django 5.2 / DRF)"]
        AuthMid["TokenAuth & CORS Middleware"]
        URLRouter["URL Dispatcher (config/api_urls.py)"]
        Views["APIViews (123 Registered Routes)"]
        Services["Domain Services (Atomic Transactions)"]
        Selectors["Domain Selectors (Tenant Isolated Reads)"]
        Audit["Audit Engine (apps.audit)"]
        
        ClientAPI -->|"HTTPS / JSON + Token"| AuthMid
        AuthMid --> URLRouter --> Views
        Views -->|"Writes / State Changes"| Services
        Views -->|"Reads / Scoped Queries"| Selectors
        Services --> Audit
    end

    subgraph Storage["Storage Tier"]
        DB[(Database: SQLite / PostgreSQL)]
        Cloudinary["Cloudinary CDN (Media & Documents)"]
        ReportLab["ReportLab PDF Engine"]
        Services -->|"SQL (on_delete=PROTECT)"| DB
        Selectors -->|"Filtered QuerySets"| DB
        Audit -->|"INSERT AuditLog"| DB
        Services -->|"Stream Buffer"| ReportLab
        ReportLab -->|"Upload In-Memory PDF"| Cloudinary
        Cloudinary -->|"Return secure_url"| Services
    end
```

---

## 4. Backend Application Structure

The backend code is organized into 13 domain-focused Django applications in [`agara_cursor_setup/Agara/apps/`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps):

| Application | Domain Responsibility | Models Managed | Key Capabilities |
|---|---|---|---|
| **`apps.core`** | System foundations & base models | None (Abstract bases only) | Defines `TimeStampedModel`, `SoftDeleteModel`, and shared pagination classes. |
| **`apps.accounts`** | Identity, authentication & RBAC | `User` | Token issuance, 4-tier roles, Co-Founder restriction keys, activation/deactivation. |
| **`apps.audit`** | Compliance & event history | `AuditLog` | Append-only event tracking (`CREATE`, `UPDATE`, `DELETE`, `LOGIN`, `ACCESS_DENIED`) with automated credential redaction. |
| **`apps.clients`** | Client relationship management | `Client`, `ClientCommunication` | Client profiles, communication call/meeting logs, and multi-tenant isolation anchors. |
| **`apps.projects`** | Core architectural projects | `Project`, `Invoice`, `Expense`, `Payment`, `ClientQuery`, `ClientQueryComment` | Project lifecycle, progress milestones, financial tracking, client Q&A discussions. |
| **`apps.materials`** | Material master catalog | `MaterialCategory`, `MaterialSubcategory`, `Material` | Two-tier category taxonomy, standard unit rates, and BOQ takeoff linking. |
| **`apps.boq`** | Bill of Quantities engine | `BOQ`, `BOQFloorArea`, `BOQCategory`, `BOQItem` | Multi-tier cost estimation, auto-rate calculations, and Recycle Bin support. |
| **`apps.designs`** | Architectural CAD & 3D renders | `Design` | Drawing revisions, folder organization, Cloudinary links, approval tracking. |
| **`apps.documents`** | Documents & site inspection photos | `Document` | Contracts, permits, site inspection photos, client visibility toggles. |
| **`apps.quotations`** | Commercial quotation authoring | `Quotation`, `QuotationVersion`, `QuotationLineItem` | Quotation revisions, discount/tax calculations, version freezing, and PDF export. |
| **`apps.calendar`** | Agendas & deadline milestones | `CalendarEvent`, `ProjectMilestone` | Project meeting scheduling, site deadline tracking, and upcoming alerts. |
| **`apps.dashboard`** | Analytical intelligence & reporting | None (Aggregation engine) | Studio overview KPIs, project/financial summaries, dynamic report type discovery, and PDF export. |
| **`apps.configuration`** | Firm enterprise configuration | `CompanySettings` | Singleton studio profile, legal organization details, and default quotation terms. |

---

## 5. Functional Module Overview & Scope Reconciliation

To resolve conflicts between early planning documents and the current codebase, the matrix below specifies the exact implementation status of each functional area:

| Module / Capability | Implementation State | Actual Repository Evidence | Historical Scope Note |
|---|:---:|---|---|
| **Authentication & Profile** | **Fully Implemented** | `apps.accounts`, `TokenAuthentication`, `/api/auth/login/`, `/api/auth/me/`. | Unchanged; fully implemented. |
| **Four-Tier RBAC & Restrictions** | **Fully Implemented** | `User.role` (`founder`, `co_founder`, `admin`, `client`), `IsCoFounderRestricted`. | Replaces early "single Admin" concept (Migrations 0002 & 0003). |
| **Team User Management** | **Fully Implemented** | `TeamPage.jsx` $\to$ `/api/users/` $\to$ `UserListCreateView`. | Originally out-of-scope; integrated in Milestone 2. |
| **Client Portal & Tenant Isolation** | **Fully Implemented** | `apps.projects.selectors` filters by `client_id=user.client_id`; `boq-client-view.jsx`. | Originally out-of-scope; integrated in Phase C. |
| **Project Management** | **Fully Implemented** | Active & Completed tabs (`GET /api/projects/`, `GET /api/projects/completed/`). | Completed projects milestone integrated. |
| **Hierarchical BOQ & Takeoffs** | **Fully Implemented** | Floor $\to$ Category $\to$ Item calculations; Recycle Bin tab (`/api/boq/deleted/`). | BOQ Recycle Bin milestone integrated. |
| **Quotations & Version Freeze** | **Fully Implemented** | Immutable version freeze, discount/tax rules, ReportLab $\to$ Cloudinary PDF generation. | Fully implemented. |
| **Materials Master Catalog** | **Fully Implemented** | `/api/materials/` catalog, categories, subcategories, unit rates. | Connected in commit `179a496`. |
| **Procurement & Purchase Orders** | **Out of Scope** | No backend `Vendor` or `PurchaseOrder` models exist. | Procurement remains out of scope for current release. |
| **Dynamic Reports & PDF Export** | **Fully Implemented** | `/api/reports/types/` discovery; canonical `POST /api/reports/<type>/generate-pdf/`. | Dynamic report types milestone integrated. |
| **Vendor Performance Report Tab** | **Preview-Only UI** | Static presentation in `ReportsPage.jsx`; export disabled via toast notification. | Procurement backend is out of scope. |
| **Team Tasks Tab** | **Local State Only** | Stored in React component state (`TeamPage.jsx`); no backend `Task` model. | Out of scope for backend persistence. |
| **Recycle Bin & Permanent Purge**| **Fully Implemented** | Soft-delete across 12 domains (`/deleted/`, `/restore/`, `/permanent/`). | Fully implemented across all domain entities. |

---

## 6. Authentication, RBAC & Co-Founder Governance

### 6.1 Role Definitions
- **`founder`**: Top-level executive and practice owner. Unrestricted access across all financial figures, system settings, user rosters, and destructive purges. The primary founder account cannot be edited, demoted, or deactivated by any user.
- **`co_founder`**: Senior studio partner. Access is governed by dynamic restriction keys evaluated using **default-deny** logic. Permanent purges are blocked by default.
- **`admin`**: Studio project manager / administrator. Coordinates day-to-day project milestones, uploads drawings, drafts BOQs, and logs site expenses. Restricted from team user management, practice settings, and permanent record purges.
- **`client`**: External client or property owner. Access is locked strictly to projects matching `user.client_id`. Receives read-only access to drawings, site progress, and approved quotations. Raw cost markups, internal BOQ rates, and management reports are strictly hidden.

### 6.2 Co-Founder Restriction Engine (Default-Deny)
Implemented in [`apps.accounts.permissions.IsCoFounderRestricted`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/permissions.py), Co-Founders are evaluated against explicit keys in `user.restrictions`:
- `can_view_all_projects`: View practice-wide projects rather than only assigned studios.
- `can_edit_projects`: Create and modify project budgets and schedules.
- `can_delete_projects`: Soft-delete projects to the Recycle Bin.
- `can_manage_users`: Create team members and adjust permissions.
- `can_manage_finance`: Issue invoices, approve expenses, and freeze quotation versions.
- `can_export_reports`: Generate and download financial and management PDF reports.

> [!IMPORTANT]
> **Default-Deny Rule**: If a restriction key is omitted, set to `null`, or set to `False`, access is immediately denied with HTTP 403 Forbidden, and an `ACCESS_DENIED` security audit event is logged.

---

## 7. Client Portal & Data Isolation Architecture

1. **Database Scoping**:
   Client isolation is implemented in the read selectors ([`apps.projects.selectors`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/selectors.py)). If `request.user.role == 'client'`, all queries automatically append `.filter(client_id=user.client_id)`.
2. **Defensive Object-Level Protection**:
   Direct primary key lookups (e.g., `GET /api/projects/42/`) by an unauthorized client fail at the database query level, returning `HTTP 404 Not Found` rather than leaking competitor project metadata.
3. **Payload Sanitization**:
   Client serializers exclude internal contractor rates, material markup formulas, and team allocation costs.

---

## 8. API & Database Architecture

### 8.1 API Conventions & Route Inventory
- **Total Registered API Routes**: **123 routes** registered under `/api/` in [`config/api_urls.py`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/config/api_urls.py).
- **Route Counting Reconciliation**:
  $$\text{Total API Resolver Routes (123)} - \text{Lifecycle Endpoints (36)} - \text{Trailing Slash Alias (1)} = \text{Baseline Core CRUD Routes (86)}$$
  The historical 86-route count represents the baseline CRUD endpoints prior to adding the 36 Recycle Bin lifecycle endpoints (`12 deleted/`, `12 restore/`, `12 permanent/`) and the 1 slash alias.
- **User Management Route Convention**:
  The primary frontend client actively invokes `/api/users/`, `/api/users/<pk>/`, `/api/users/<pk>/activate/`, and `/api/users/<pk>/deactivate/`. The path `/api/auth/users/*` is a registered namespace alias.
- **Canonical Report Export Endpoint**:
  `POST /api/reports/<str:report_type>/generate-pdf/` is the canonical route. The response is `HTTP 201 Created` with a JSON envelope containing the Cloudinary `secure_url`. The path `/api/reports/export/` does **not** exist.

### 8.2 Database Architecture & Native Schema Specification
- **Database Engine**: SQLite 3 (`db.sqlite3`), with full transactional support.
- **Model Inventory**: Exactly **25 custom domain models** across 10 functional apps, plus 2 abstract base models (`TimeStampedModel`, `SoftDeleteModel`).
- **Project Model Schema Clarification**:
  In [`apps.projects.models.Project`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/models.py), the native table columns are:
  `id`, `client_id`, `name`, `type`, `status`, `progress_percent`, `construction_metadata` (`JSONField`), `created_at`, `updated_at`, `is_deleted`, `deleted_at`, and `deleted_by_id`.
  - Attributes such as `budget`, `startDate`, `expectedCompletion`, `location`, `city`, `serviceTypes`, and `description` are JSON sub-fields stored in `construction_metadata`.
  - Serializers expose these attributes as top-level camelCase properties for the frontend.
  - Project completion date is derived dynamically by the frontend mapper (`mapApiProject`) from `updatedAt` (or `createdAt`) when `status === 'completed'`; no physical `completed_at` column exists in the database.
- **Referential Integrity**:
  All primary business relationships (`Project.client`, `BOQ.project`, `Quotation.project`, `Invoice.project`) use `on_delete=models.PROTECT`. Cascade deletion of business records is strictly blocked by the database.

---

## 9. End-to-End Business Workflows

The platform coordinates 12 core end-to-end workflows:

1. **Client Management**: Creation, profile updates, and communication logs via `apps.clients.services`.
2. **Project Lifecycle**: Transitioning through `planning`, `in_progress`, `on_hold`, and `completed`.
3. **Site Milestones**: Setting deadline dates, tracking completion statuses, and recording percentage progress.
4. **BOQ Calculations**: Adding floor zones, work categories, and item takeoffs; contractor markups and totals are calculated atomically.
5. **Material Catalog Takeoffs**: Linking standard material inventory items to BOQ items to auto-populate unit rates.
6. **Quotation Freezing & PDF Export**: Locking revisions against edits; compiling ReportLab vector PDF; streaming to Cloudinary; returning JSON with `pdf_secure_url`.
7. **Document Vault**: Uploading blueprint CADs and site inspection photos to Cloudinary CDN with SHA-256 validation.
8. **Financial Lifecycle**: Issuing project milestone invoices, logging site contractor expenses, and recording client payments against invoices.
9. **Executive Reports & PDF Generation**: Querying dynamic report types (`/api/reports/types/`); generating ReportLab PDF; uploading to Cloudinary; returning `HTTP 201 Created` with `secure_url`.
10. **Team User Management**: Managing team accounts, assigning roles, configuring restriction keys, and toggling active/inactive status.
11. **Practice Configuration**: Managing legal organization profile, official tax headers, and quotation legal disclaimers.
12. **Recycle Bin Operations**: Soft-deleting records (`is_deleted=True`), viewing domain recycle bins, restoring in place, or executing permanent hard deletes by authorized Founders.

---

## 10. Data Lifecycle & Recycle Bin Architecture

```
[ Active Entity ] 
       |
       |  DELETE /api/<domain>/<id>/
       v
[ Soft-Deleted Entity (is_deleted=True, deleted_at=now, deleted_by=user) ]
       |
       +------------------------------------+
       |                                    |
 (POST .../restore/)               (DELETE .../permanent/)
       |                                    |
       v                                    v
[ Active Entity Restored ]           [ Hard SQL Deletion ]
(is_deleted=False, deleted_at=None)  (Blocked if protected FK references exist)
```

- **Domain Scope**: Implemented across Clients, Projects, BOQs, Quotations, Materials, Documents, Designs, Invoices, Expenses, Payments, and Calendar Milestones.
- **Referential Protection**: Attempting to permanently purge an entity that has active foreign key dependencies protected by `models.PROTECT` (e.g., a Project with Invoices) triggers a `ProtectedError`, returning HTTP 400.

---

## 11. Security, Audit Logging & Secret Redaction

1. **Authentication Token Storage**: Stored in `rest_framework.authtoken.models.Token`. Tokens are revoked upon logout.
2. **Comprehensive Audit Engine**:
   - Implemented in [`apps.audit.services.log_audit_event`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/audit/services.py).
   - Tracks: Actor User, Action (`CREATE`, `UPDATE`, `DELETE`, `LOGIN`, `LOGOUT`, `ACCESS_DENIED`), Entity Type, Entity ID, Client IP Address, and State Diffs (`old_value`, `new_value`).
3. **Automated Credential Redaction**:
   Before writing diffs to the database, the sanitization engine recursively strips sensitive keys:
   `password`, `token`, `secret`, `api_key`, `api_secret`, `authorization`, `cloudinary_api_secret`, `new_password`, `reset_token`.
   All matched values are replaced with `"[redacted]"`.
4. **Cloudinary Asset Security**:
   API Secrets are loaded exclusively on the backend from environment variables; zero third-party credentials or tokens are exposed to the client bundle.

---

## 12. Frontend Integration Status

- **Architecture**: Standardized client in `src/lib/api/index.js`, 15 domain services in `src/services/`, and 15 data mappers in `src/lib/api/mappers/`.
- **Verified Completed Milestones**:
  1. *BOQ Recycle Bin UI*: Fully integrated in `BoqListPage.jsx` and `boq-client-view.jsx`.
  2. *Team User Management UI*: Fully integrated in `TeamPage.jsx` with zero mock fallbacks on mutations.
  3. *Completed Projects Integration*: Completed tab connected to `/api/projects/completed/` with status transitions.
  4. *Dynamic Report Types*: Reports page dynamically queries `/api/reports/types/` and calls canonical PDF export.
- **Local & Preview Boundaries**:
  - `Team Tasks`: Client-side only. Held in React component state.
  - `Vendor Performance Tab`: Preview-only. Export disabled with explanatory toast notification.

---

## 13. Testing, Verification & QA Evidence

To ensure transparent reporting, testing evidence is categorized by execution context:

| Category | Suite / Execution Target | Tests | Status | Verification Context |
|---|---|:---:|:---:|---|
| **Freshly Verified (Current Turn)** | `apps.dashboard.test_reports` | **19** | **19 Passed (100% GREEN)** | Freshly executed on Nov 10, 2026 in **38.49s**. System check: 0 issues. |
| **Historical Audit Result** | `apps.accounts.test_cofounder_restrictions`<br>`apps.accounts.test_user_management`<br>`apps.projects.test_client_isolation` | **123** | **123 Passed (100% GREEN)** | Milestone 5 security audit (609.62s execution). |
| **Historical Regression Baseline** | Full Backend Test Suite | **764** | **764 Passed (100% GREEN)** | Reported in backend handoff v1.2.0 (November 8, 2026; 2481.9s execution). |
| **Browser E2E Automation** | Headless Chrome Protocol Suite | **17** | **17 Passed (100% GREEN)** | Verified role access, dialog rendering, and client access denial. |
| **Frontend Production Build** | Vite Production Compiler (`npm run build`) | **1** | **Passed (0 errors)** | Production build succeeds in 18.64s. Output in `dist/`. |
| **Static Code Quality** | Oxlint (`npm run lint`) | **285 files** | **0 errors, 82 warnings** | Clean syntax; non-blocking warnings on unused variables. |
| **Database Baseline Integrity** | SQLite Record Count Inspection | **3 tables** | **Verified Intact** | Verified unchanged at **13 projects, 11 documents, 5 users**. |

---

## 14. Known Limitations

1. **Procurement & Vendor Purchase Orders**:
   - The materials catalog is fully operational, but purchase orders, vendor bidding, and goods receipt workflows are not implemented in the backend.
2. **Team Tasks Persistence**:
   - The "Tasks" tab on the Team page operates entirely in local React state. Closing the browser clears task state.
3. **Synchronous File Compilation**:
   - ReportLab PDF generation and Cloudinary uploads execute synchronously inside the HTTP request cycle. Under heavy concurrent load, large reports could experience HTTP request timeouts.
4. **Development Security Posture**:
   - The current repository settings use `DEBUG=True`, a hardcoded `SECRET_KEY`, and SQLite.

---

## 15. Production Readiness Requirements (Go-Live Checklist)

Before releasing ArchiFlow to a public production environment, the following engineering tasks must be executed:

- [ ] **Inject Environment Secret Key**: Set `SECRET_KEY = os.environ["SECRET_KEY"]` and remove the default development key.
- [ ] **Disable Debug Mode**: Set `DEBUG = False` in `config/settings.py`.
- [ ] **Bind Production ALLOWED_HOSTS**: Set `ALLOWED_HOSTS = ["app.archiflow.com"]` (or target domain).
- [ ] **Migrate Database to PostgreSQL**:
  - Configure `django.db.backends.postgresql` with connection pooling (`CONN_MAX_AGE=600`).
  - Run `python manage.py migrate` on the production PostgreSQL instance.
- [ ] **Configure Production CORS Origins**: Restrict `CORS_ALLOWED_ORIGINS` to the exact production frontend HTTPS domain.
- [ ] **Enable Security Headers**: Set `SECURE_SSL_REDIRECT = True`, `SESSION_COOKIE_SECURE = True`, and `CSRF_COOKIE_SECURE = True`.
- [ ] **Nginx Reverse Proxy & Static Files**: Run Gunicorn / Uvicorn workers behind an Nginx reverse proxy serving compiled frontend static assets from `dist/`.
- [ ] **Configure Asynchronous Task Queue**: Transition ReportLab PDF generation and bulk Cloudinary uploads to Celery workers backed by Redis.
- [ ] **Production Email Provider**: Replace the console email backend with Amazon SES, SendGrid, or SMTP credentials.

---

## 16. Future Engineering Roadmap (v2.0)

1. **Asynchronous Background Processing**: Offload heavy PDF compilation and high-resolution CAD rendering to Celery tasks with WebSocket progress updates.
2. **Procurement & Vendor Module**: Introduce backend `Vendor`, `PurchaseOrder`, and `VendorQuotation` models to complete the end-to-end procurement lifecycle.
3. **Database Task Management**: Introduce a persistent `ProjectTask` model to back the Team Tasks tab with server-side assignments and due dates.
4. **AI Architecture Assistant**: Connect the existing `AiAssistantPage.jsx` shell to a secure backend LLM agent for natural language project analytics, schedule risk forecasting, and automated BOQ extraction.
5. **Client E-Signatures**: Integrate legally binding cryptographic e-signatures on frozen quotation versions prior to construction kickoff.

---

## 17. Final Project Status & Handoff Sign-Off

### Project Status: **READY FOR MANAGER HANDOFF**

The core ArchiFlow application is architecturally cohesive, strictly typed, rigorously tested, and feature-complete across all scoped domains. The codebase cleanly separates business services from HTTP views, enforces defensive foreign key referential integrity, and provides end-to-end user and permission governance. 

Upon completion of the production environment configuration items detailed in Section 15, the application is ready for client demonstration, staging deployment, and production release.

