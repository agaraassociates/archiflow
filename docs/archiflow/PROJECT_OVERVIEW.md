# ArchiFlow — Project Overview & Product Specification

## 1. Product Overview

**ArchiFlow** (internal code name **Agara Architect**) is a purpose-built enterprise management system designed specifically for architectural, interior design, and turnkey engineering design-build practices. The platform serves as the single source of truth for architectural projects, seamlessly connecting client management, architectural project tracking, complex Bill of Quantities (BOQ) calculations, material takeoffs, quotation versioning, drawing and document lifecycle management, financial milestones, and operational reporting.

---

## 2. Business Purpose and Main Users

### 2.1 The Problem It Solves
Architectural firms traditionally suffer from fragmented workflows:
- Architectural drawings live in cloud storage or CAD vaults.
- BOQs and material cost estimations live in disparate spreadsheets with broken formulas.
- Quotations undergo multiple rounds of revisions with no audit trail or version freezing.
- Clients lack a dedicated, transparent portal to view drawing approvals, site photos, and project milestone progress.
- Financial invoices and expenses are disconnected from physical site execution.

ArchiFlow eliminates this fragmentation by providing an integrated, secure, multi-tenant workspace with strict role-based access control (RBAC), multi-version quotation freezing, automated PDF generation, and granular audit logging.

### 2.2 Primary User Personas & Roles

ArchiFlow supports four primary user roles, strictly enforced across both backend API permissions and frontend navigation:

| Role Identifier | Role Title | Description & Responsibilities | Key Capabilities & Boundaries |
|---|---|---|---|
| `founder` | **Founder / Principal Architect** | Top-level executive and firm owner. Holds unrestricted access across all projects, settings, financial data, user rosters, and destructive operations. | Can view/edit all data, manage team users, grant/revoke permissions, permanently purge deleted records, and modify company settings. Cannot be deleted or deactivated. |
| `co_founder` | **Co-Founder / Associate Director** | Senior executive partner. Holds broad management capabilities governed by explicit permission keys. | Governed by **default-deny restriction keys** (`can_view_all_projects`, `can_edit_projects`, `can_delete_projects`, `can_manage_users`, `can_manage_finance`, `can_export_reports`). Destructive permanent purge is blocked by default. |
| `admin` | **Studio Administrator / Project Manager** | Operational staff member coordinating day-to-day project execution, team scheduling, drawings, and client communications. | Manages active projects, uploads documents/drawings, generates BOQs and draft quotations, logs site milestones. Restricted from user management, company settings, and permanent record purges. |
| `client` | **Client / Property Owner** | External client or project stakeholder accessing their assigned projects. | Strictly isolated to records matching `user.client_id`. Read-only access to their own projects, approved designs, site photos, and project progress. Blocked from internal BOQs, raw cost figures, team management, and global reports. |

---

## 3. Application Objectives

1. **Centralized Architectural Project Lifecycle**:
   - Manage projects through four distinct states: `planning`, `in_progress`, `on_hold`, and `completed`.
   - Track live site milestones, percentage progress, calendar events, and client queries with threaded discussions.
2. **Dynamic Estimations & Bill of Quantities (BOQ)**:
   - Multi-tier hierarchical BOQ structure: Project $\to$ Floor / Area $\to$ Work Category $\to$ Item Line.
   - Dynamic real-time calculation of quantities, unit rates, contractor overheads, and total cost estimations.
3. **Rigorous Quotation Management & Version Freezing**:
   - Support drafting multiple quotation revisions (`v1.0`, `v1.1`, etc.).
   - Explicit version **freeze** mechanism: locking a quotation version makes line items immutable, generates an archival ReportLab PDF, and uploads it to Cloudinary.
4. **Controlled Document & Design Distribution**:
   - Categorized document storage (drawings, permits, contracts, site photos) backed by Cloudinary CDN with SHA-256 integrity verification.
5. **Real-time Financial Transparency**:
   - Track client invoices, operational expenses, and incoming payments.
   - Generate automated financial health reports, profit margins, and cash flow breakdowns.
6. **Data Protection & Comprehensive Audit Logging**:
   - Full soft-delete lifecycle with a dedicated Recycle Bin for safe item recovery.
   - Immutable audit logging tracking who did what, when, from which IP address, with sensitive payload data automatically redacted.

---

## 4. Technology Stack

### 4.1 Frontend Stack

| Layer / Library | Version | Role in Application |
|---|---|---|
| **React** | `^19.0.0` | Declarative UI framework with modern concurrent features. |
| **Vite** | `^8.0.0` | Next-generation frontend build tool and high-speed local dev server. |
| **React Router** | `^7.1.3` | Client-side routing with nested layouts, lazy-loaded routes, and `ProtectedRoute` guards. |
| **Tailwind CSS** | `^3.4.1` | Utility-first CSS framework for atomic styling and layout structures. |
| **Sass / SCSS** | `^1.77.8` | Preprocessed stylesheets for complex component layouts (`BoqClientView.scss`, etc.). |
| **Radix UI** | Latest (`^1.x`) | Accessible, unstyled UI primitives (Dialogs, Dropdowns, Tabs, Tooltips, Select, Popover). |
| **Lucide React** | `^0.475.0` | Consistent, modern SVG iconography across all views. |
| **Recharts** | `^2.15.1` | Charting library for financial bar charts, progress area charts, and breakdown pies. |
| **Sonner** | `^1.7.4` | Opinionated toast notification engine for asynchronous feedback. |
| **Oxlint** | `^0.15.14` | Ultra-fast JavaScript and JSX linter used for code quality auditing. |

### 4.2 Backend Stack

| Layer / Library | Version | Role in Application |
|---|---|---|
| **Python** | `3.12.10` | Modern, strongly-typed Python runtime environment. |
| **Django** | `5.2.17` | High-level Python web framework providing ORM, middleware, and core dispatch. |
| **Django REST Framework (DRF)** | `3.15.2` | Robust toolkit for building RESTful APIs, serializers, and permission classes. |
| **drf-spectacular** | `0.28.0` | OpenAPI 3.0 schema generation with Swagger UI and ReDoc interactive endpoints. |
| **ReportLab** | `4.2.5` | Headless PDF generation engine for professional quotation sheets and analytical reports. |
| **Cloudinary Python SDK** | `1.41.0` | Cloud-based media storage and CDN delivery for designs, drawings, and documents. |
| **django-cors-headers** | `4.6.0` | Cross-Origin Resource Sharing middleware for frontend-backend communication. |
| **python-dotenv** | `1.0.1` | Environment variable management from `.env` files. |

### 4.3 Database & Infrastructure

| Component | Current Implementation | Production Requirement |
|---|---|---|
| **Database Engine** | **SQLite 3** (`db.sqlite3` file-based) | **PostgreSQL 16+** with connection pooling |
| **Authentication** | DRF `TokenAuthentication` (Token table) | Session / JWT with Redis or TokenAuth with rate limiting |
| **Media Storage** | Cloudinary CDN with secure HTTPS URLs | Cloudinary / AWS S3 with signed private download URLs |
| **Web Server** | Django `runserver` (Development single-threaded) | Gunicorn / Uvicorn behind Nginx reverse proxy |
| **Task Execution** | Synchronous execution inside request-response cycle | Celery / Redis background worker queue |

---

## 5. Scope & Boundary Matrix

To ensure absolute clarity during technical handoff and ongoing development, the table below documents the exact functional status of every capability across the platform:

| Functional Area | Detailed Scope | Status | Notes & Source Location |
|---|---|---|---|
| **Authentication & Profile** | Token-based login, logout, `/api/auth/me/`, password reset request & token confirm. | **Fully Implemented** | Backend: [`apps.accounts`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts). Frontend: [`LoginPage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/LoginPage.jsx). |
| **RBAC & Authorization** | 4 roles (`founder`, `co_founder`, `admin`, `client`), Co-Founder restriction keys, Client isolation. | **Fully Implemented** | Enforced at view, service, and selector levels. 123 automated security tests pass. |
| **Client Management** | Client listing, creation, editing, soft-delete, communications log, project count. | **Fully Implemented** | Backend: [`apps.clients`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients). Frontend: [`ClientsPage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/ClientsPage.jsx). |
| **Project Management** | Active & Completed projects, creation, updates, milestone progress, financial summary, soft-delete. | **Fully Implemented** | Completed Projects milestone verified. Backend: [`apps.projects`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects). Frontend: [`ProjectsPage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/ProjectsPage.jsx). |
| **BOQ Engine** | Hierarchical floors, categories, item line items, auto-rate calculation, soft-delete & recycle bin. | **Fully Implemented** | BOQ Recycle Bin milestone verified. Backend: [`apps.boq`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/boq). Frontend: [`BoqListPage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/BoqListPage.jsx). |
| **Quotations & Versions** | Revisions, line items, markup, version freezing, ReportLab PDF generation, Cloudinary sync. | **Fully Implemented** | Backend: [`apps.quotations`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/quotations). Frontend: [`QuotationDetailPage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/QuotationDetailPage.jsx). |
| **Documents & Drawings** | Cloudinary file upload, category tagging, client visibility toggle, soft-delete. | **Fully Implemented** | Backend: [`apps.documents`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents), [`apps.designs`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/designs). Frontend: [`DocumentsPage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/DocumentsPage.jsx). |
| **Finance (Invoices/Expenses)** | Project-scoped invoices, expenses, incoming payments, status tracking. | **Fully Implemented** | Backend: [`apps.projects`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects). Frontend: [`FinancePage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/FinancePage.jsx). |
| **Team User Management** | Founder & authorized Co-Founder user roster, creation, role assignment, restrictions, activation/deactivation. | **Fully Implemented** | Team User Management milestone verified. Backend: [`apps.accounts`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts). Frontend: [`TeamPage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/TeamPage.jsx). |
| **Reports Engine** | Dynamic report type discovery, summary, project-summary, boq-summary, financial-summary, client-portfolio, PDF export. | **Fully Implemented** | Dynamic Reports milestone verified. Canonical PDF export: `POST /api/reports/<str:report_type>/generate-pdf/`. |
| **Team Tasks Tab** | Project task assignments on the Team page. | **Client-Side / Local-Only** | Stored in React local state. Backend task entity is out of scope for current release. |
| **Vendor Performance Tab** | Procurement vendor metrics in Reports dashboard. | **Preview-Only** | Rendered with static placeholder UI. Export is disabled with toast explanation; Procurement backend is out of scope. |
| **Procurement & Materials Module** | Material categories, subcategories, and material items exist in backend DB; procurement UI is partially wired. | **Partially Implemented** | Backend APIs exist (`/api/materials/`). Frontend UI in [`MaterialsPage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/MaterialsPage.jsx) uses catalog; purchase order workflow is planned. |
| **AI Assistant** | Natural language queries on project and cost data. | **Planned / UI Shell** | Placeholder view at [`AiAssistantPage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/AiAssistantPage.jsx); backend agentic endpoints planned for v2. |

