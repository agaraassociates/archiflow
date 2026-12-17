# AGARA ARCHITECT — FINAL OFFICIAL BACKEND HANDOFF DOCUMENTATION

**Document Version**: 1.2.0 (Official Release — Phase B & C Feature Additions, Security Hardening & Final Regression Verification)  
**Date**: November 8, 2026  
**Audited Codebase Root**: [c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara)  
**Audience**: Senior Developers, QA/Test Automation Engineers, Reviewers, DevOps/Deployment Engineers  
**Target Runtime**: Python 3.12 | Django 5.2.17 | Django REST Framework 3.17.1 | SQLite 3  
**Verified Test State**: **764 passed, 0 failures, 0 errors, 0 skipped (100% GREEN)** (Full test suite execution: 764 tests in 2481.9s; system check: 0 issues; `makemigrations --check`: No changes detected; all migrations across 14 Django applications applied; SQLite persistent `db.sqlite3` integrity verified with zero test leakage)

---

## 1. Project Overview

**Agara Architect** is an enterprise management system designed specifically for boutique architectural practices, interior design studios, and construction management firms. The backend provides a centralized, transactional REST API servicing all practice operations:
* Client relationship management (CRM), CRM communications log, and client queries
* Project lifecycle tracking, construction phases, site milestones, and unified activity timelines
* Hierarchical Bill of Quantities (BOQ) with automated rate-based cost calculations
* Material catalog management with multi-level category taxonomy
* Architectural 2D drawings, 3D BIM models, and design version control
* Firm document vaults and site photos with role-guarded access (up to 500 MB per file)
* Quotation authoring, multi-version revisions, version freezing, and vector PDF compilation
* Project accounting: client billing invoices, site expenses, vendor disbursements, and cashflow
* Calendar scheduling, project agendas, and upcoming milestone notifications
* Business intelligence dashboard KPIs and executive analytical reports
* Firm profile and practice-wide organization configuration
* Append-only security and operational audit logging with automated data redaction and sensitive event filtering

### Architectural Role
The backend functions as a headless, stateful API server. It manages data persistence, multi-level business constraints, relational integrity, file uploads via Cloudinary, and vector document rendering via ReportLab. Frontend clients (such as the React single-page application) interact with the backend exclusively via JSON over HTTP/HTTPS. The API uses Django REST Framework `TokenAuthentication`. Clients authenticate using the `Authorization: Token <token>` header scheme.

---

## 2. Backend Scope & Boundaries

### Responsibility Statement
The backend development team is solely responsible for:
* Django project architecture, configuration, settings, and WSGI/ASGI entrypoints
* Database schema, migrations, constraints, indexes, and relational integrity
* Django REST Framework serializers, viewsets, API views, and pagination classes
* Domain service layers (atomic transactions, calculations, audit dispatch)
* Domain selectors (read queries, optimizations, analytical aggregations)
* Authentication, token lifecycle, rate throttling, and permission controls
* Cloudinary file upload validation, signed delivery, and asset destruction
* ReportLab PDF canvas compilation for quotations and executive reports
* Append-only audit logging and sensitive data sanitization
* Automated unit, integration, and regression test suites

*Frontend implementation (React, UI components, client-side routing, and styling) is strictly out of scope.*

### Functional Scope Matrix

| Domain Module | Included in Backend Scope | Intentionally Excluded / Out of Scope |
| :--- | :--- | :--- |
| **Authentication** | Studio staff and Client token login, token issuance, logout token revocation, anti-enumeration password reset, IP rate throttling | Public self-registration, third-party OAuth2, social logins |
| **User Roles** | Four-tier role model (`FOUNDER`, `CO_FOUNDER`, `ADMIN`, `CLIENT`), Co-Founder restriction flags, Client project-scoped isolation | Multi-tenant RBAC (no Tenant model), arbitrary custom permission builders |
| **Clients** | CRM profile, company metadata, GSTIN, soft deletion protection, client restore, CRM Client Communications (`ClientCommunication`) | Public client onboarding self-service |
| **Projects** | Project statuses, lifecycle phases, progress tracking, cascade soft-delete, Unified Activity Timeline, Client Queries & Comments | External real-time chat engines, Gantt chart drag-and-drop engines |
| **BOQ** | Four-tier hierarchy (BOQ $\rightarrow$ Floor $\rightarrow$ Category $\rightarrow$ Item), exact Decimal rounding, material linking | Live collaborative spreadsheet editing, external supplier procurement feeds |
| **Materials** | Two-tier category taxonomy, standard unit rates, BOQ deletion protection | Automated live scrapers for market material prices |
| **Designs** | 2D/3D metadata, CAD/BIM file formats, Cloudinary integration, version labels | In-browser WebGL 3D model rendering, real-time CAD editing engines |
| **Documents** | Firm document classification, client/project linkage, Phase C.1 Site Photos, 500 MB ceiling, Cloudinary storage | Optical Character Recognition (OCR), automated virus sandboxing |
| **Quotations** | Revision versions, BOQ importation, version freezing (immutability), ReportLab PDF | E-signature integrations (DocuSign), automated payment gateway checkouts |
| **Finance** | Invoices, project expenses, client payments, real-time project finance summary | Double-entry general ledger, automated bank reconciliation feeds (Plaid) |
| **Calendar** | Project-linked calendar events, site milestones, 30-day upcoming agenda selector | Two-way external calendar sync (Google Calendar / Outlook CalDAV) |
| **Reports** | Practice-wide aggregations (Project, BOQ, Finance, Portfolio), ReportLab PDF export | Automated scheduled cron-based email dispatches of PDF reports |
| **Configuration**| Enforced singleton studio settings (`pk=1`), partial updates | Multi-branch office configuration, multi-currency conversion engines |
| **Auditing** | Append-only transaction logging, IP tracking, sensitive key sanitization | Third-party SIEM syslog forwarding (Datadog, Splunk) |

---

## 3. Technology Stack

* **Programming Language**: Python 3.12
* **Web Framework**: Django 5.2.17
* **API Framework**: Django REST Framework (DRF) 3.17.1
* **Database**: SQLite 3 (ORM abstraction allows migration to PostgreSQL if required)
* **API Documentation**: OpenAPI 3.0 via `drf-spectacular` 0.28.0 (Swagger UI & ReDoc)
* **Cloud Storage**: Cloudinary Python SDK 1.41.0 ([integrations/cloudinary](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/integrations/cloudinary))
* **Document Rendering**: ReportLab 4.2.5 ([integrations/reportlab](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/integrations/reportlab))
* **Environment Configuration**: `python-dotenv` 1.0.1
* **Authentication Scheme**: DRF TokenAuthentication (`rest_framework.authtoken.models.Token`)

---

## 4. Backend Architecture

The backend implements a **layered architecture** enforcing separation between the transport layer, data validation, business logic execution, and database persistence:

```text
HTTP Request
     │
     ▼
[URL Routing]  ──────────> config/urls.py & config/api_urls.py
     │
     ▼
[Authentication]  ───────> TokenAuthentication (Header: "Authorization: Token <key>")
     │
     ▼
[Permissions]  ──────────> IsAdminUser (user.is_authenticated & user.is_staff)
     │
     ▼
[View Layer]  ───────────> APIView / GenericAPIView (HTTP methods, response envelope)
     │
     ▼
[Serializer Layer]  ─────> Input validation, type coercion, field constraints
     │
     ├──────────────────────────┐
     ▼                          ▼
[Service Layer]          [Selector Layer]
(Mutations, Business     (Read-only queries,
 Rules, Transactions,     Optimized joins,
 Audit Logging)           KPI aggregations)
     │                          │
     ▼                          ▼
[Model / Database]  ─────> Django ORM (SQLite / PostgreSQL)
     │
     ▼
[Integration Layer] ─────> Cloudinary (Storage) / ReportLab (PDF)
     │
     ▼
HTTP Response (Standard JSON Envelope)
```

### Layer Responsibilities
* **Models (`apps/*/models.py`)**: Define schema, field-level constraints, cascade protection (`on_delete=models.PROTECT`), custom model managers filtering soft-deleted records (`Active*Manager`), and table indexes.
* **Serializers (`apps/*/serializers.py`)**: Responsible exclusively for validating request payloads, checking file sizes and types, and transforming model instances into camelCase JSON dictionaries.
* **Views (`apps/*/views.py`)**: Handle HTTP request dispatching, URL parameter parsing, response code mapping, and pagination envelopes. Views contain **no raw database mutations or mathematical business logic**.
* **Services (`apps/*/services.py`)**: Encapsulate all state-changing mutations. They manage `@transaction.atomic` boundaries, enforce domain invariants (e.g. verifying a quotation version is not frozen before altering line items), and emit records to `AuditLog`.
* **Selectors (`apps/*/selectors.py`)**: Dedicated read-only query modules. They use `select_related()` and `prefetch_related()` to prevent N+1 query overhead and assemble statistical aggregates for dashboard KPIs and management reports.
* **Integrations (`integrations/*`)**: Adapter layer wrapping external vendor SDKs (`cloudinary`, `reportlab`). Domain services call vendor-agnostic functions; if an integration is disabled via configuration, the integration layer handles local fallback without failing transactions.

---

## 5. Repository Folder Structure

```text
Agara/
├── manage.py                           # Django CLI execution tool
├── requirements.txt                    # Pinned Python package dependencies
├── .env                                # Local environment variable declarations
├── db.sqlite3                          # Local SQLite database
├── config/                             # Application root package
│   ├── __init__.py
│   ├── settings.py                     # Central configuration & env loading
│   ├── urls.py                         # Root URL routing & Swagger redirects
│   ├── api_urls.py                     # Master /api/ routing table
│   ├── wsgi.py                         # WSGI deployment entrypoint
│   └── asgi.py                         # ASGI deployment entrypoint
├── apps/                               # Modular business domain applications
│   ├── core/                           # Base models, auth backends, permissions, seeds
│   │   ├── models.py                   # TimeStampedModel, SoftDeleteModel
│   │   ├── authentication.py           # OptionalAdminAuthentication (dev bypass)
│   │   ├── permissions.py              # IsAdminUser permission class
│   │   ├── management/commands/        # seed_demo_data command
│   │   └── tests.py
│   ├── accounts/                       # Admin user, token session, password reset
│   │   ├── models.py                   # Custom User model (email as username)
│   │   ├── serializers.py              # Login, User, PasswordReset serializers
│   │   ├── views.py                    # LoginView, LogoutView, MeView, ResetViews
│   │   ├── services.py                 # login_admin, logout_admin, reset routines
│   │   ├── throttling.py               # PasswordResetRateThrottle (5/hr)
│   │   ├── urls.py                     # /api/auth/* routes
│   │   └── tests.py
│   ├── audit/                          # Append-only audit logging & sanitization
│   │   ├── models.py                   # AuditLog model with JSON diff payloads
│   │   ├── services.py                 # log_create, log_update, log_delete, redaction
│   │   └── tests.py
│   ├── clients/                        # Client CRM profiles
│   │   ├── models.py                   # Client model with soft-delete
│   │   ├── serializers.py
│   │   ├── views.py
│   │   ├── services.py                 # Client lifecycle & project protection
│   │   ├── selectors.py
│   │   ├── urls.py                     # /api/clients/* routes
│   │   └── tests.py
│   ├── projects/                       # Projects, Finances, Site Progress
│   │   ├── models.py                   # Project, Invoice, Expense, Payment
│   │   ├── finance_views.py            # Invoice, Expense, Payment API views
│   │   ├── site_progress_views.py      # SiteMilestone, ProjectProgress API views
│   │   ├── serializers.py
│   │   ├── services.py                 # Project, Finance, Progress services
│   │   ├── selectors.py                # Finance summaries & progress selectors
│   │   ├── urls.py                     # /api/projects/* routes
│   │   └── tests.py
│   ├── materials/                      # Building materials catalog
│   │   ├── models.py                   # MaterialCategory, Subcategory, Material
│   │   ├── serializers.py
│   │   ├── views.py
│   │   ├── services.py                 # Catalog CRUD & BOQ protection
│   │   ├── selectors.py
│   │   ├── urls.py                     # /api/materials/* routes
│   │   └── tests.py
│   ├── boq/                            # Bill of Quantities tree structure
│   │   ├── models.py                   # BOQ, BOQFloorArea, BOQCategory, BOQItem
│   │   ├── serializers.py              # Tree serializer & Decimal math
│   │   ├── views.py                    # Floor, Category, Item CRUD views
│   │   ├── services.py                 # Hierarchy mutations & auto-calculations
│   │   ├── selectors.py
│   │   ├── urls.py                     # /api/boq/* routes
│   │   └── tests.py
│   ├── designs/                        # Architectural CAD, 2D/3D design assets
│   │   ├── models.py                   # Design model with Cloudinary public ID
│   │   ├── serializers.py              # Multipart validation (500 MB limit)
│   │   ├── views.py
│   │   ├── services.py                 # Upload, metadata, and asset destruction
│   │   ├── selectors.py
│   │   ├── urls.py                     # /api/designs/* routes (with slash alias)
│   │   └── tests.py
│   ├── documents/                      # Firm contracts, permits, specifications
│   │   ├── models.py                   # Document model with Client/Project linkage
│   │   ├── serializers.py              # 500 MB limit & empty-file rejection
│   │   ├── views.py
│   │   ├── services.py                 # Upload, metadata, and asset destruction
│   │   ├── selectors.py
│   │   ├── urls.py                     # /api/documents/* routes
│   │   └── tests.py
│   ├── quotations/                     # Quotations, version revisions, line items
│   │   ├── models.py                   # Quotation, QuotationVersion, LineItem
│   │   ├── serializers.py              # Line items, version freezing serializers
│   │   ├── views.py                    # Versioning, freezing, PDF views
│   │   ├── services.py                 # Revisioning, freezing, ReportLab PDF build
│   │   ├── selectors.py
│   │   ├── urls.py                     # /api/quotations/* routes
│   │   └── tests.py
│   ├── calendar/                       # Events, agendas, project milestones
│   │   ├── models.py                   # CalendarEvent, ProjectMilestone
│   │   ├── serializers.py
│   │   ├── views.py                    # Events, milestones, upcoming agenda views
│   │   ├── services.py                 # Event scheduling & milestone linking
│   │   ├── selectors.py                # 30-day upcoming agenda selector
│   │   ├── urls.py                     # /api/calendar/* routes
│   │   └── tests.py
│   ├── dashboard/                      # Analytics KPIs & Management Reports
│   │   ├── views.py                    # DashboardView, ReportViews, PDF view
│   │   ├── serializers.py              # KPI & Report data serializers
│   │   ├── services.py                 # Report PDF generation orchestrator
│   │   ├── selectors.py                # Dashboard & report aggregation engines
│   │   ├── urls.py                     # /api/reports/* routes
│   │   └── tests.py
│   └── configuration/                  # Firm profile & studio settings singleton
│       ├── models.py                   # CompanySettings (enforces pk=1)
│       ├── serializers.py
│       ├── views.py                    # SettingsView (GET, PATCH)
│       ├── services.py                 # update_company_settings
│       ├── selectors.py
│       ├── urls.py                     # /api/settings/* routes
│       └── tests.py
└── integrations/                       # Vendor abstraction layers
    ├── cloudinary/                     # Cloudinary storage integration
    │   ├── config.py                   # Credentials & feature flag helper
    │   └── service.py                  # Direct upload, delete, & 50MB check
    └── reportlab/                      # ReportLab PDF canvas integration
        ├── config.py                   # REPORTLAB_ENABLED check
        └── service.py                  # Quotation & Report vector rendering
```

---

## 6. Django Applications Breakdown

The backend contains **13 applications**:

### 1. `apps.accounts`
* **Purpose**: Identity and session management for the practice administrator.
* **Core Models**: [User](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/models.py) (custom user model extending `AbstractBaseUser` and `PermissionsMixin`; email is unique identifier; staff-only flag).
* **Key Components**: `LoginSerializer`, `UserSerializer`, `PasswordResetRequestSerializer`, `PasswordResetConfirmSerializer`, `login_admin`, `logout_admin`, `request_password_reset`, `confirm_password_reset`.
* **Endpoints**: `/api/auth/login/`, `/api/auth/logout/`, `/api/auth/me/`, `/api/auth/password-reset/`, `/api/auth/password-reset/confirm/`.

### 2. `apps.audit`
* **Purpose**: Centralized append-only audit trail capturing security and business events with automatic redaction of sensitive parameters.
* **Core Models**: [AuditLog](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/audit/models.py) (`user`, `action`, `entity_type`, `entity_id`, `old_value`, `new_value`, `ip_address`, `created_at`).
* **Key Components**: `log_create`, `log_update`, `log_delete`, `_sanitize_value` (redacts passwords, tokens, API secrets).

### 3. `apps.core`
* **Purpose**: System foundation housing abstract models, custom authentication backends, permissions, and management utilities.
* **Core Models**: [TimeStampedModel](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/models.py#L5) (`created_at`, `updated_at`), [SoftDeleteModel](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/models.py#L15) (`is_deleted`, `deleted_at`, `deleted_by`).
* **Key Components**: [OptionalAdminAuthentication](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/authentication.py#L7) (development bypass), [IsAdminUser](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/permissions.py#L5), [IsStudioStaff](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/permissions.py#L108-L119), `IsAdminOrClientReadOnly`, `scope_queryset_for_user`, `seed_demo_data` command.

### 4. `apps.clients`
* **Purpose**: Client portfolio management, contact information, GSTIN details, and soft-delete protections.
* **Core Models**: [Client](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/models.py) (`name`, `email`, `phone`, `company`, `gstin`, `city`, `type`, `notes`), [ClientCommunication](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/models.py#L103-L157) (`client`, `type`, `summary`, `details`, `date`, `time`, `logged_by`).
* **Key Components**: `ClientSerializer`, `ClientCreateSerializer`, `ClientUpdateSerializer`, `ClientCommunicationSerializer`, `ClientCommunicationListCreateView`, `create_client`, `update_client`, `soft_delete_client`, `restore_client`.
* **Endpoints**: `/api/clients/`, `/api/clients/<id>/`, `/api/clients/<id>/restore/`, `/api/clients/<id>/communications/`.

### 5. `apps.projects`
* **Purpose**: Core project lifecycle management, construction progress percentage tracking, project financial transactions (invoices, expenses, payments), and site milestones.
* **Core Models**: [Project](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/models.py#L18), [Invoice](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/models.py#L70), [Expense](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/models.py#L109), [Payment](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/models.py#L142), `ClientQuery`, `ClientQueryComment`.
* **Key Components**: `ProjectSerializer`, `InvoiceSerializer`, `ExpenseSerializer`, `PaymentSerializer`, `ClientQuerySerializer`, `ClientQueryCommentSerializer`, `ProjectActivityListView`, `update_project_progress`, `get_project_finance_summary`.
* **Endpoints**: `/api/projects/`, `/api/projects/<id>/`, `/api/projects/<id>/restore/`, `/api/projects/<id>/progress/`, `/api/projects/<id>/finance-summary/`, `/api/projects/<id>/invoices/`, `/api/projects/<id>/expenses/`, `/api/projects/<id>/payments/`, `/api/projects/<id>/milestones/`, `/api/projects/<id>/activities/`, `/api/projects/<id>/queries/`, `/api/projects/<id>/queries/<query_id>/`, `/api/projects/<id>/queries/<query_id>/comments/`, `/api/invoices/`, `/api/expenses/`, `/api/payments/`, `/api/milestones/`.

### 6. `apps.materials`
* **Purpose**: Practice material catalog structured into primary categories and subcategories with standard unit pricing.
* **Core Models**: [MaterialCategory](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/materials/models.py#L11), [MaterialSubcategory](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/materials/models.py#L30), [Material](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/materials/models.py#L62).
* **Key Components**: `MaterialSerializer`, `MaterialCreateSerializer`, `create_material`, `soft_delete_material` (blocks deletion if linked to BOQ items).
* **Endpoints**: `/api/materials/categories/`, `/api/materials/subcategories/`, `/api/materials/`, `/api/materials/<id>/restore/`.

### 7. `apps.boq`
* **Purpose**: Bill of Quantities tree authoring: Project $\rightarrow$ BOQ $\rightarrow$ Floor Area $\rightarrow$ Category $\rightarrow$ Item.
* **Core Models**: [BOQ](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/boq/models.py#L16), [BOQFloorArea](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/boq/models.py#L43), [BOQCategory](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/boq/models.py#L71), [BOQItem](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/boq/models.py#L97).
* **Key Components**: `BOQTreeSerializer`, `BOQItemSerializer`, `calculate_boq_item_amount` (`ROUND_HALF_UP` Decimal calculation).
* **Endpoints**: `/api/boq/`, `/api/boq/<id>/`, `/api/boq/<id>/floors/`, `/api/boq/floors/<id>/categories/`, `/api/boq/categories/<id>/items/`, `/api/projects/<id>/boq/`, `/api/projects/<id>/boq/floors/`.

### 8. `apps.designs`
* **Purpose**: Architectural drawings, sketches, CAD, and 3D BIM asset vault integrated with Cloudinary storage.
* **Core Models**: [Design](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/designs/models.py) (`project`, `name`, `design_type`, `version_label`, `cloudinary_public_id`, `secure_url`, `file_type`, `file_size`).
* **Key Components**: `DesignCreateSerializer` (validates 500 MB limit & allowed extensions), `create_design`, `soft_delete_design`.
* **Endpoints**: `/api/designs/`, `/api/designs/<id>/`, `/api/designs/<id>` (no-slash compatibility alias).

### 9. `apps.documents`
* **Purpose**: Practice document registry for contracts, permits, certificates, and invoices with Client/Project associations.
* **Core Models**: [Document](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/models.py) (`client`, `project`, `name`, `document_type` including `site_photo`, `cloudinary_public_id`, `secure_url`, `file_size`).
* **Key Components**: `DocumentCreateSerializer`, `DocumentUpdateSerializer` (enforcing empty file rejection & 500 MB limit), `create_document`.
* **Endpoints**: `/api/documents/`, `/api/documents/<id>/`, `/api/documents/?project_id=<id>&document_type=site_photo`.

### 10. `apps.quotations`
* **Purpose**: Quotation compilation, multi-version revisioning, BOQ line item importation, version freezing, and PDF export.
* **Core Models**: [Quotation](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/quotations/models.py#L17), [QuotationVersion](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/quotations/models.py#L51), [QuotationLineItem](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/quotations/models.py#L92).
* **Key Components**: `freeze_quotation_version` (locks version immutably), `generate_quotation_version_pdf` (ReportLab canvas generation).
* **Endpoints**: `/api/quotations/`, `/api/quotations/<id>/`, `/api/quotations/<id>/versions/`, `/api/quotations/versions/<id>/line-items/`, `/api/quotations/versions/<id>/freeze/`, `/api/quotations/versions/<id>/generate-pdf/`.

### 11. `apps.calendar`
* **Purpose**: Studio calendar events (meetings, site visits, reviews) and project milestones with forward-looking agenda selectors.
* **Core Models**: [CalendarEvent](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/calendar/models.py#L13), [ProjectMilestone](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/calendar/models.py#L47).
* **Key Components**: `get_upcoming_calendar_events` (queries active projects over an explicit **30-day** forward sliding window).
* **Endpoints**: `/api/calendar/events/`, `/api/calendar/events/<id>/`, `/api/calendar/milestones/`, `/api/calendar/milestones/<id>/`, `/api/calendar/upcoming/`.

### 12. `apps.dashboard`
* **Purpose**: Analytical dashboard KPI aggregation and executive management reports with PDF export capabilities.
* **Core Models**: None (pure analytical service).
* **Key Components**: `get_dashboard_data`, `get_project_summary_report`, `get_boq_summary_report`, `get_financial_summary_report`, `get_client_portfolio_report`, `generate_report_pdf_document`.
* **Endpoints**: `/api/dashboard/`, `/api/reports/`, `/api/reports/summary/`, `/api/reports/types/`, `/api/reports/project-summary/`, `/api/reports/boq-summary/`, `/api/reports/financial-summary/`, `/api/reports/client-portfolio/`, `/api/reports/<type>/generate-pdf/`.

### 13. `apps.configuration`
* **Purpose**: Organization profile and application configuration enforced as a database singleton record (`pk=1`).
* **Core Models**: [CompanySettings](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/configuration/models.py) (`name`, `email`, `phone`).
* **Key Components**: `CompanySettingsSerializer`, `CompanySettingsUpdateSerializer`, `update_company_settings`.
* **Endpoints**: `/api/settings/` (returns dual keys `data` and `settings`).

---

## 7. Authentication & Authorization

### Authentication Architecture
The API uses Django REST Framework `TokenAuthentication`. Clients authenticate using the `Authorization: Token <token>` header scheme:

```text
POST /api/auth/login/  --> Returns {"token": "9944b09199c62bcf9418ad846dd0e4bbdfc6ee4b", "user": {...}}
Protected API Request   --> Header: "Authorization: Token 9944b09199c62bcf9418ad846dd0e4bbdfc6ee4b"
POST /api/auth/logout/ --> Revokes and permanently deletes the token record
```

### Security Properties
1. **Authentication Scheme & CSRF**: The API uses DRF TokenAuthentication rather than session-cookie authentication. CSRF is therefore not used as the authentication mechanism for these API endpoints.
2. **No JWT Complexity**: Uses standard database-backed DRF tokens, enabling immediate token revocation upon logout or password reset.
3. **Staff Admin Authorization**: The permission class [IsAdminUser](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/permissions.py#L5) enforces that `request.user.is_authenticated` and `request.user.is_staff` must both be `True`.
4. **Development Auth Bypass**:
   * Backed by `apps.core.authentication.OptionalAdminAuthentication`.
   * Condition: Activated **only** when `DEBUG=True` **and** `AGARA_DEV_AUTH_BYPASS=True`.
   * In production (`DEBUG=False`), this backend returns `None`, strictly enforcing standard token validation.
5. **Password Reset Flow**:
   * **Anti-Enumeration**: `POST /api/auth/password-reset/` returns HTTP 200 with generic instructions regardless of whether the submitted email exists.
   * **IP Rate Limiting**: Enforces `PasswordResetRateThrottle` set to **5 requests/hour per IP**.
   * **Time-Bound Tokens**: Generates Django `default_token_generator` tokens bound by `PASSWORD_RESET_TIMEOUT` (default: 3600 seconds / 1 hour).
   * **Immediate Session Revocation**: When `POST /api/auth/password-reset/confirm/` completes, it executes `Token.objects.filter(user=user).delete()`, terminating any active sessions.
6. **Four-Tier Role Model (`UserRole`)**:
   * **Founder (`founder`)**: Super-administrative authority across practice configuration, financial management, user administration, and audit records. Bypasses restriction flags.
   * **Co-Founder (`co_founder`)**: Executive studio leadership access. Actions subject to Founder-managed restriction flags (`can_delete_projects`, `can_permanently_delete_records`, etc.).
   * **Admin (`admin`)**: Operational studio staff managing projects, clients, BOQs, quotations, and documents.
   * **Client (`client`)**: Client-tier authentication restricted strictly to projects associated with the client's profile.
7. **Studio Staff Authorization ([`IsStudioStaff`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/permissions.py#L108-L119))**:
   * Specifically validates `request.user.role in (UserRole.FOUNDER, UserRole.CO_FOUNDER, UserRole.ADMIN)`.
   * Enforced on CRM Client Communications (`/api/clients/<id>/communications/`). Rejects client-tier users with HTTP 403 Forbidden.
8. **Client Isolation & Activity Timeline Sanitization**:
   * Endpoints serving clients enforce `IsAdminOrClientReadOnly` and filter records using `scope_queryset_for_user()`.
   * On the Unified Project Activity Timeline (`/api/projects/<id>/activities/`), internal studio restriction events (`action="ACCESS_DENIED"`) are strictly scrubbed from Client responses to prevent exposure of internal administrative boundaries.

---

## 8. Database Architecture

### Relational Schema & Protection Strategy

```mermaid
erDiagram
    Client ||--o{ Project : "has (PROTECT)"
    Client ||--o{ Document : "has (PROTECT)"
    Client ||--o{ ClientCommunication : "logs (PROTECT)"
    Project ||--o{ BOQ : "has (PROTECT)"
    Project ||--o{ Design : "has (PROTECT)"
    Project ||--o{ Document : "has optional (PROTECT)"
    Project ||--o{ Quotation : "has (PROTECT)"
    Project ||--o{ Invoice : "has (PROTECT)"
    Project ||--o{ Expense : "has (PROTECT)"
    Project ||--o{ Payment : "has (PROTECT)"
    Project ||--o{ CalendarEvent : "has (PROTECT)"
    Project ||--o{ ProjectMilestone : "has (PROTECT)"
    Project ||--o{ ClientQuery : "has (PROTECT)"
    ClientQuery ||--o{ ClientQueryComment : "contains (CASCADE)"
    
    BOQ ||--o{ BOQFloorArea : "contains (PROTECT)"
    BOQFloorArea ||--o{ BOQCategory : "contains (PROTECT)"
    BOQCategory ||--o{ BOQItem : "contains (PROTECT)"
    MaterialCategory ||--o{ MaterialSubcategory : "contains (PROTECT)"
    MaterialSubcategory ||--o{ Material : "contains (PROTECT)"
    Material ||--o{ BOQItem : "references (PROTECT)"
    
    Quotation ||--o{ QuotationVersion : "revisions (PROTECT)"
    QuotationVersion ||--o{ QuotationLineItem : "contains (PROTECT)"
    BOQItem ||--o{ QuotationLineItem : "sources optional (SET_NULL)"
    
    Invoice ||--o{ Payment : "settles optional (PROTECT)"
    CalendarEvent ||--o{ ProjectMilestone : "links optional (SET_NULL)"
```

### Protection & Lifecycle Architecture

* **Relational Cascade Protection**: Business foreign keys use `on_delete=models.PROTECT` to prevent accidental cascading deletion of parent records, with explicitly documented optional relationships using `SET_NULL` where appropriate (`BOQItem` → `QuotationLineItem` and `CalendarEvent` → `ProjectMilestone`).
* **Two-Stage Lifecycle Framework (`SoftDeleteModel`)**:
  * **Fields**: `is_deleted` (boolean, indexed), `deleted_at` (datetime), `deleted_by` (FK to User).
  * **Default Filter**: Custom model managers (`ActiveClientManager`, `ActiveProjectManager`, etc.) automatically filter `is_deleted=False` on all business queries, dashboard calculations, and analytical reports.
  * **Recycle Bin Listing (`GET /api/<module>/deleted/`)**: Returns all soft-deleted records with `isDeleted`, `deletedAt`, and `deletedBy` metadata.
  * **Restore (`POST /api/<module>/<id>/restore/`)**: Clears deletion metadata (`is_deleted=False`, `deleted_at=None`, `deleted_by=None`), verifies parent/dependency conditions (e.g. rejects if already active, or if parent client/project is soft-deleted), and emits `AuditAction.UPDATE`.
  * **Permanent Delete (`DELETE /api/<module>/<id>/permanent/`)**: Purges soft-deleted records completely from the database. Rejects active records (must be soft-deleted first), enforces relational dependency checks (e.g. clients with projects, projects with child entities, materials used in BOQ items, quotations with frozen versions), and emits permanent deletion `AuditAction.DELETE`.
* **Cloudinary Two-Stage Lifecycle**:
  * Soft delete preserves remote Cloudinary assets and metadata (`cloudinary_public_id`, `secure_url`).
  * Restore checks remote file existence via `check_file_exists()`.
  * Permanent delete destroys remote Cloudinary assets via `delete_file()`. If remote deletion fails, database deletion aborts atomically, preserving data integrity.
* **BOQ Child Entities Lifecycle Caveat**:
  * `BOQFloorArea`, `BOQCategory`, and `BOQItem` do not have standalone recycle-bin, restore, or permanent-delete endpoints.
  * Their lifecycle is managed through the parent `BOQ` workflow. When an individual child item/category/floor is soft-deleted, restoring the parent `BOQ` intentionally preserves individually deleted child items in their deleted state (verified by test `test_boq_restore_preserves_individually_deleted_child_records`).
* **Quotation Line Items Lifecycle Caveat**:
  * `QuotationLineItem` belongs to `QuotationVersion`. Once a quotation version is frozen (`is_frozen=True`), line items are immutable and cannot be created, updated, or deleted.
  * Prior to version freezing, line items can be created, updated, or hard-deleted via version-nested routes (`/api/quotations/versions/<v_id>/line-items/`) or direct route (`/api/quotations/line-items/<item_id>/`) without independent soft-delete metadata.
* **Unique Constraints**:
  * `MaterialCategory.name`: Unique practice-wide.
  * `MaterialSubcategory`: Unique compound constraint on `(category, name)`.
  * `QuotationVersion`: Unique compound constraint on `(quotation, version_number)`.
  * `CompanySettings`: Enforced singleton primary key (`pk=1`).

---

## 9. API Contract Inventory

### Route Counting Methodology & Scope
The Agara backend registers **109 distinct URL patterns** resolved under `/api/` by Django's URL resolver (`config/api_urls.py`). 
* **Pre-Lifecycle Baseline (86 Routes)**: The earlier documentation count of 86 represented the baseline core REST CRUD endpoints prior to the rollout of dedicated Recycle Bin listing, restore, and permanent deletion endpoints across all business domains.
* **Current Resolver Inventory (109 Patterns)**: The 109 resolved patterns include:
  * 12 Recycle Bin listings (`/api/<module>/deleted/`)
  * 12 Permanent deletion endpoints (`/api/<module>/<id>/permanent/`)
  * 11 Restore endpoints (`/api/<module>/<id>/restore/`)
  * Direct line-item endpoints (`/api/quotations/line-items/<id>/`)
  * Project activities (`/api/projects/<id>/activities/`)
  * Compatibility aliases (e.g. `/api/designs/<id>` and `/api/designs/<id>/`)
  * System probe, schema, documentation, and authentication routes

The following table catalogs the registered API routes, including the verified lifecycle management endpoints:

| Module | Method | Canonical Endpoint | Auth | Purpose | Request Parameters / Body | Response Structure |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **System** | `GET` | `/api/` | None | API probe | None | `{"name": "Agara Architect API", "status": "ok"}` |
| **System** | `GET` | `/api/schema/` | None | OpenAPI schema | None | Raw OpenAPI YAML/JSON |
| **System** | `GET` | `/api/docs/` | None | Swagger UI | None | HTML Swagger UI |
| **System** | `GET` | `/api/redoc/` | None | ReDoc UI | None | HTML ReDoc UI |
| **System** | `GET` | `/swagger/` | None | Redirect | None | HTTP 302 to `/api/docs/` |
| **System** | `GET` | `/docs/` | None | Redirect | None | HTTP 302 to `/api/docs/` |
| **Auth** | `POST` | `/api/auth/login/` | None | Admin login | `{"email": str, "password": str}` | `{"success": true, "token": str, "user": {...}}` |
| **Auth** | `POST` | `/api/auth/logout/` | Token | Revoke session | None | `{"success": true}` |
| **Auth** | `GET` | `/api/auth/me/` | Token | Current admin | None | `{"success": true, "user": {...}}` |
| **Auth** | `POST` | `/api/auth/password-reset/` | None | Request reset | `{"email": str}` | `{"success": true, "message": str}` |
| **Auth** | `POST` | `/api/auth/password-reset/confirm/` | None | Set password | `{"uid": str, "token": str, "new_password": str}` | `{"success": true, "message": str}` |
| **Clients** | `GET` | `/api/clients/` | Token | List clients | `?search=&city=&page=` | `{"success": true, "count": N, "data": [...]}` |
| **Clients** | `GET` | `/api/clients/deleted/` | Token | Recycle bin listing | `?search=&page=` | `{"success": true, "count": N, "data": [...]}` |
| **Clients** | `POST` | `/api/clients/` | Token | Create client | `{"name": str, "email": str, "phone": str, ...}` | `{"success": true, "data": {...}}` |
| **Clients** | `GET` | `/api/clients/<id>/` | Token | Get client | None | `{"success": true, "data": {...}}` |
| **Clients** | `PATCH` | `/api/clients/<id>/` | Token | Update client | Partial client fields | `{"success": true, "data": {...}}` |
| **Clients** | `DELETE` | `/api/clients/<id>/` | Token | Soft-delete | None | `{"success": true, "message": str}` |
| **Clients** | `POST` | `/api/clients/<id>/restore/`| Token | Restore client | None | `{"success": true, "data": {...}}` |
| **Clients** | `DELETE`| `/api/clients/<id>/permanent/`| Token | Permanent delete | None | `{"success": true}` |
| **Clients** | `GET` | `/api/clients/<id>/communications/` | Token (Staff) | List communications | `?type=&page=` | `{"success": true, "count": N, "data": [...]}` |
| **Clients** | `POST` | `/api/clients/<id>/communications/` | Token (Staff) | Log communication | `{"type": str, "summary": str, "details": str, "date": str, "time": str}` | `{"success": true, "data": {...}}` |
| **Projects**| `GET` | `/api/projects/` | Token | List projects | `?client_id=&status=&search=&page=` | `{"success": true, "count": N, "data": [...]}` |
| **Projects**| `GET` | `/api/projects/deleted/` | Token | Recycle bin listing | `?search=&page=` | `{"success": true, "count": N, "data": [...]}` |
| **Projects**| `POST` | `/api/projects/` | Token | Create project | `{"client": int, "name": str, "status": str, ...}`| `{"success": true, "data": {...}}` |
| **Projects**| `GET` | `/api/projects/<id>/` | Token | Get project | None | `{"success": true, "data": {...}}` |
| **Projects**| `PATCH` | `/api/projects/<id>/` | Token | Update project | Partial project fields | `{"success": true, "data": {...}}` |
| **Projects**| `DELETE` | `/api/projects/<id>/` | Token | Soft-delete | None | `{"success": true, "message": str}` |
| **Projects**| `POST` | `/api/projects/<id>/restore/`| Token | Restore | None | `{"success": true, "data": {...}}` |
| **Projects**| `DELETE`| `/api/projects/<id>/permanent/`| Token | Permanent delete | None | `{"success": true}` |
| **Projects**| `GET` | `/api/projects/<id>/activities/`| Token | Unified activity timeline | `?limit=` | `{"success": true, "data": [...]}` |
| **Projects**| `GET` | `/api/projects/<id>/queries/` | Token | List client queries | `?status=&page=` | `{"success": true, "count": N, "data": [...]}` |
| **Projects**| `POST` | `/api/projects/<id>/queries/` | Token | Raise client query | `{"title": str, "description": str}` | `{"success": true, "data": {...}}` |
| **Projects**| `GET` | `/api/projects/<id>/queries/<query_id>/` | Token | Query & comments | None | `{"success": true, "data": {...}}` |
| **Projects**| `PATCH` | `/api/projects/<id>/queries/<query_id>/` | Token | Update query | `{"status": str, "title": str, ...}` | `{"success": true, "data": {...}}` |
| **Projects**| `POST` | `/api/projects/<id>/queries/<query_id>/comments/` | Token | Add query comment | `{"comment": str}` | `{"success": true, "data": {...}}` |
| **Projects**| `GET` | `/api/projects/<id>/progress/` | Token | Site progress | None | `{"success": true, "data": {...}}` |
| **Projects**| `PATCH` | `/api/projects/<id>/progress/` | Token | Update progress| `{"progress_percent": int}` | `{"success": true, "data": {...}}` |
| **Projects**| `GET` | `/api/projects/<id>/finance-summary/` | Token | Finance totals | None | `{"success": true, "data": {...}}` |
| **Projects**| `GET` | `/api/projects/<id>/invoices/` | Token | Project invoices| `?status=&page=` | `{"success": true, "count": N, "data": [...]}` |
| **Projects**| `POST` | `/api/projects/<id>/invoices/` | Token | Create invoice | `{"amount": dec, "issued_date": str, ...}` | `{"success": true, "data": {...}}` |
| **Projects**| `GET` | `/api/projects/<id>/expenses/` | Token | Project expenses| `?category=&page=` | `{"success": true, "count": N, "data": [...]}` |
| **Projects**| `POST` | `/api/projects/<id>/expenses/` | Token | Create expense | `{"description": str, "amount": dec, ...}` | `{"success": true, "data": {...}}` |
| **Projects**| `GET` | `/api/projects/<id>/payments/` | Token | Project payments| `?page=` | `{"success": true, "count": N, "data": [...]}` |
| **Projects**| `POST` | `/api/projects/<id>/payments/` | Token | Create payment | `{"amount": dec, "payment_date": str, ...}` | `{"success": true, "data": {...}}` |
| **Projects**| `GET` | `/api/projects/<id>/milestones/` | Token | Project milestones| `?status=&page=` | `{"success": true, "count": N, "data": [...]}` |
| **Projects**| `POST` | `/api/projects/<id>/milestones/` | Token | Create milestone| `{"title": str, "milestone_date": str, ...}` | `{"success": true, "data": {...}}` |
| **Projects**| `GET` | `/api/projects/<id>/boq/` | Token | Project BOQ | None | `{"success": true, "data": {...}}` |
| **Projects**| `POST` | `/api/projects/<id>/boq/` | Token | Ensure BOQ | None | `{"success": true, "data": {...}}` |
| **Projects**| `GET` | `/api/projects/<id>/boq/floors/` | Token | Project floors | None | `{"success": true, "data": [...]}` |
| **Finance** | `GET` | `/api/invoices/` | Token | List invoices | `?project_id=&status=&page=` | `{"success": true, "count": N, "data": [...]}` |
| **Finance** | `GET` | `/api/invoices/deleted/` | Token | Recycle bin invoices | `?project_id=&status=&page=` | `{"success": true, "count": N, "data": [...]}` |
| **Finance** | `GET` | `/api/invoices/<id>/` | Token | Get invoice | None | `{"success": true, "data": {...}}` |
| **Finance** | `PATCH` | `/api/invoices/<id>/` | Token | Update invoice | Partial invoice fields | `{"success": true, "data": {...}}` |
| **Finance** | `DELETE` | `/api/invoices/<id>/` | Token | Soft-delete | None | `{"success": true, "message": str}` |
| **Finance** | `POST` | `/api/invoices/<id>/restore/` | Token | Restore invoice | None | `{"success": true, "data": {...}}` |
| **Finance** | `DELETE`| `/api/invoices/<id>/permanent/`| Token | Permanent delete | None | `{"success": true}` |
| **Finance** | `GET` | `/api/expenses/` | Token | List expenses | `?project_id=&category=&page=` | `{"success": true, "count": N, "data": [...]}` |
| **Finance** | `GET` | `/api/expenses/deleted/` | Token | Recycle bin expenses | `?project_id=&category=&page=` | `{"success": true, "count": N, "data": [...]}` |
| **Finance** | `GET` | `/api/expenses/<id>/` | Token | Get expense | None | `{"success": true, "data": {...}}` |
| **Finance** | `PATCH` | `/api/expenses/<id>/` | Token | Update expense | Partial expense fields | `{"success": true, "data": {...}}` |
| **Finance** | `DELETE` | `/api/expenses/<id>/` | Token | Soft-delete | None | `{"success": true, "message": str}` |
| **Finance** | `POST` | `/api/expenses/<id>/restore/` | Token | Restore expense | None | `{"success": true, "data": {...}}` |
| **Finance** | `DELETE`| `/api/expenses/<id>/permanent/`| Token | Permanent delete | None | `{"success": true}` |
| **Finance** | `GET` | `/api/payments/` | Token | List payments | `?project_id=&page=` | `{"success": true, "count": N, "data": [...]}` |
| **Finance** | `GET` | `/api/payments/deleted/` | Token | Recycle bin payments | `?project_id=&page=` | `{"success": true, "count": N, "data": [...]}` |
| **Finance** | `GET` | `/api/payments/<id>/` | Token | Get payment | None | `{"success": true, "data": {...}}` |
| **Finance** | `PATCH` | `/api/payments/<id>/` | Token | Update payment | Partial payment fields | `{"success": true, "data": {...}}` |
| **Finance** | `DELETE` | `/api/payments/<id>/` | Token | Soft-delete | None | `{"success": true, "message": str}` |
| **Finance** | `POST` | `/api/payments/<id>/restore/` | Token | Restore payment | None | `{"success": true, "data": {...}}` |
| **Finance** | `DELETE`| `/api/payments/<id>/permanent/`| Token | Permanent delete | None | `{"success": true}` |
| **Milestones**| `GET` | `/api/milestones/` | Token | Global list | `?project_id=&status=&page=` | `{"success": true, "count": N, "data": [...]}` |
| **Milestones**| `POST` | `/api/milestones/` | Token | Create | `{"project": int, "title": str, ...}` | `{"success": true, "data": {...}}` |
| **Milestones**| `GET` | `/api/milestones/<id>/` | Token | Get details | None | `{"success": true, "data": {...}}` |
| **Milestones**| `PATCH` | `/api/milestones/<id>/` | Token | Update | Partial milestone fields | `{"success": true, "data": {...}}` |
| **Milestones**| `DELETE` | `/api/milestones/<id>/` | Token | Soft-delete | None | `{"success": true, "message": str}` |
| **Materials**| `GET` | `/api/materials/categories/` | Token | Categories | None | `{"success": true, "count": N, "data": [...]}` |
| **Materials**| `GET` | `/api/materials/categories/deleted/`| Token | Recycle bin categories| None | `{"success": true, "data": [...]}` |
| **Materials**| `POST` | `/api/materials/categories/` | Token | Add category | `{"name": str}` | `{"success": true, "data": {...}}` |
| **Materials**| `GET` | `/api/materials/categories/<id>/` | Token | Get category | None | `{"success": true, "data": {...}}` |
| **Materials**| `PATCH` | `/api/materials/categories/<id>/` | Token | Update category | `{"name": str}` | `{"success": true, "data": {...}}` |
| **Materials**| `DELETE`| `/api/materials/categories/<id>/` | Token | Soft-delete | None | `{"success": true, "message": str}` |
| **Materials**| `POST` | `/api/materials/categories/<id>/restore/`| Token | Restore category | None | `{"success": true, "data": {...}}` |
| **Materials**| `DELETE`| `/api/materials/categories/<id>/permanent/`| Token | Permanent delete | None | `{"success": true}` |
| **Materials**| `GET` | `/api/materials/subcategories/` | Token | Subcategories | `?category_id=` | `{"success": true, "count": N, "data": [...]}` |
| **Materials**| `GET` | `/api/materials/subcategories/deleted/`| Token | Recycle bin subcats | None | `{"success": true, "data": [...]}` |
| **Materials**| `POST` | `/api/materials/subcategories/` | Token | Add subcategory | `{"category": int, "name": str}` | `{"success": true, "data": {...}}` |
| **Materials**| `GET` | `/api/materials/subcategories/<id>/`| Token | Get subcategory| None | `{"success": true, "data": {...}}` |
| **Materials**| `PATCH` | `/api/materials/subcategories/<id>/`| Token | Update subcat | `{"name": str}` | `{"success": true, "data": {...}}` |
| **Materials**| `DELETE`| `/api/materials/subcategories/<id>/`| Token | Soft-delete | None | `{"success": true, "message": str}` |
| **Materials**| `POST` | `/api/materials/subcategories/<id>/restore/`| Token | Restore subcategory| None | `{"success": true, "data": {...}}` |
| **Materials**| `DELETE`| `/api/materials/subcategories/<id>/permanent/`| Token | Permanent delete | None | `{"success": true}` |
| **Materials**| `GET` | `/api/materials/` | Token | Catalog list | `?subcategory_id=&category_id=&search=` | `{"success": true, "count": N, "data": [...]}` |
| **Materials**| `GET` | `/api/materials/deleted/` | Token | Recycle bin materials| None | `{"success": true, "count": N, "data": [...]}` |
| **Materials**| `POST` | `/api/materials/` | Token | Add material | `{"subcategory": int, "name": str, ...}` | `{"success": true, "data": {...}}` |
| **Materials**| `GET` | `/api/materials/<id>/` | Token | Get material | None | `{"success": true, "data": {...}}` |
| **Materials**| `PATCH` | `/api/materials/<id>/` | Token | Update material| Partial material fields | `{"success": true, "data": {...}}` |
| **Materials**| `DELETE`| `/api/materials/<id>/` | Token | Soft-delete | None | `{"success": true, "message": str}` |
| **Materials**| `POST` | `/api/materials/<id>/restore/` | Token | Restore | None | `{"success": true, "data": {...}}` |
| **Materials**| `DELETE`| `/api/materials/<id>/permanent/` | Token | Permanent delete | None | `{"success": true}` |
| **BOQ** | `GET` | `/api/boq/` | Token | List BOQs | `?project_id=&page=` | `{"success": true, "count": N, "data": [...]}` |
| **BOQ** | `GET` | `/api/boq/deleted/` | Token | Recycle bin BOQs | `?project_id=` | `{"success": true, "count": N, "data": [...]}` |
| **BOQ** | `POST` | `/api/boq/` | Token | Create BOQ | `{"project": int}` | `{"success": true, "data": {...}}` |
| **BOQ** | `GET` | `/api/boq/<id>/` | Token | Full BOQ tree | None | `{"success": true, "data": {...}}` |
| **BOQ** | `DELETE`| `/api/boq/<id>/` | Token | Soft-delete | None | `{"success": true, "message": str}` |
| **BOQ** | `POST` | `/api/boq/<id>/restore/` | Token | Restore BOQ | None | `{"success": true, "data": {...}}` |
| **BOQ** | `DELETE`| `/api/boq/<id>/permanent/` | Token | Permanent delete | None | `{"success": true}` |
| **BOQ** | `GET` | `/api/boq/<id>/floors/` | Token | List floors | None | `{"success": true, "data": [...]}` |
| **BOQ** | `POST` | `/api/boq/<id>/floors/` | Token | Add floor | `{"name": str}` | `{"success": true, "data": {...}}` |
| **BOQ** | `GET` | `/api/boq/floors/<id>/` | Token | Get floor | None | `{"success": true, "data": {...}}` |
| **BOQ** | `PATCH` | `/api/boq/floors/<id>/` | Token | Update floor | `{"name": str}` | `{"success": true, "data": {...}}` |
| **BOQ** | `DELETE`| `/api/boq/floors/<id>/` | Token | Soft-delete | None | `{"success": true, "message": str}` |
| **BOQ** | `GET` | `/api/boq/floors/<id>/categories/` | Token | Floor categories| None | `{"success": true, "data": [...]}` |
| **BOQ** | `POST` | `/api/boq/floors/<id>/categories/` | Token | Add category | `{"name": str}` | `{"success": true, "data": {...}}` |
| **BOQ** | `GET` | `/api/boq/categories/<id>/` | Token | Get category | None | `{"success": true, "data": {...}}` |
| **BOQ** | `PATCH` | `/api/boq/categories/<id>/` | Token | Update category| `{"name": str}` | `{"success": true, "data": {...}}` |
| **BOQ** | `DELETE`| `/api/boq/categories/<id>/` | Token | Soft-delete | None | `{"success": true, "message": str}` |
| **BOQ** | `GET` | `/api/boq/categories/<id>/items/` | Token | Category items | None | `{"success": true, "data": [...]}` |
| **BOQ** | `POST` | `/api/boq/categories/<id>/items/` | Token | Add BOQ item | `{"material": int, "quantity": dec, ...}` | `{"success": true, "data": {...}}` |
| **BOQ** | `GET` | `/api/boq/items/<id>/` | Token | Get BOQ item | None | `{"success": true, "data": {...}}` |
| **BOQ** | `PATCH` | `/api/boq/items/<id>/` | Token | Update BOQ item| Partial BOQ item fields | `{"success": true, "data": {...}}` |
| **BOQ** | `DELETE`| `/api/boq/items/<id>/` | Token | Soft-delete | None | `{"success": true, "message": str}` |
| **Designs** | `GET` | `/api/designs/` | Token | List designs | `?project_id=&design_type=&page=` | `{"success": true, "count": N, "data": [...]}` |
| **Designs** | `GET` | `/api/designs/deleted/` | Token | Recycle bin designs| `?project_id=` | `{"success": true, "count": N, "data": [...]}` |
| **Designs** | `POST` | `/api/designs/` | Token | Upload design | Multipart: `project`, `name`, `type`, `file` | `{"success": true, "data": {...}}` |
| **Designs** | `GET` | `/api/designs/<id>/` | Token | Get design | None | `{"success": true, "data": {...}}` |
| **Designs** | `GET` | `/api/designs/<id>` | Token | Slash alias | None | `{"success": true, "data": {...}}` |
| **Designs** | `PATCH` | `/api/designs/<id>/` | Token | Update metadata| Partial design fields | `{"success": true, "data": {...}}` |
| **Designs** | `PATCH` | `/api/designs/<id>` | Token | Slash alias | Partial design fields | `{"success": true, "data": {...}}` |
| **Designs** | `DELETE`| `/api/designs/<id>/` | Token | Soft-delete | None | `{"success": true, "message": str}` |
| **Designs** | `DELETE`| `/api/designs/<id>` | Token | Slash alias | None | `{"success": true, "message": str}` |
| **Designs** | `POST` | `/api/designs/<id>/restore/`| Token | Restore design | None | `{"success": true, "data": {...}}` |
| **Designs** | `DELETE`| `/api/designs/<id>/permanent/`| Token | Permanent delete | None | `{"success": true}` |
| **Documents**| `GET` | `/api/documents/` | Token | List documents | `?client_id=&project_id=&document_type=&page=` | `{"success": true, "count": N, "data": [...]}` |
| **Documents**| `GET` | `/api/documents/?project_id=<id>&document_type=site_photo` | Token | List site photos | `?project_id=&document_type=site_photo` | `{"success": true, "count": N, "data": [...]}` |
| **Documents**| `GET` | `/api/documents/deleted/` | Token | Recycle bin docs | `?client_id=&project_id=` | `{"success": true, "count": N, "data": [...]}` |
| **Documents**| `POST` | `/api/documents/` | Token | Upload document| Multipart: `client`, `name`, `type`, `file` | `{"success": true, "data": {...}}` |
| **Documents**| `GET` | `/api/documents/<id>/` | Token | Get document | None | `{"success": true, "data": {...}}` |
| **Documents**| `PATCH` | `/api/documents/<id>/` | Token | Update document| Partial fields or new multipart file | `{"success": true, "data": {...}}` |
| **Documents**| `DELETE`| `/api/documents/<id>/` | Token | Soft-delete | None | `{"success": true, "message": str}` |
| **Documents**| `POST` | `/api/documents/<id>/restore/`| Token | Restore document | None | `{"success": true, "data": {...}}` |
| **Documents**| `DELETE`| `/api/documents/<id>/permanent/`| Token | Permanent delete | None | `{"success": true}` |
| **Quotations**| `GET` | `/api/quotations/` | Token | List quotations| `?project_id=&status=&page=` | `{"success": true, "count": N, "data": [...]}` |
| **Quotations**| `GET` | `/api/quotations/deleted/`| Token | Recycle bin quotes | `?project_id=` | `{"success": true, "count": N, "data": [...]}` |
| **Quotations**| `POST` | `/api/quotations/` | Token | Create quotation| `{"project": int, "title": str, ...}` | `{"success": true, "data": {...}}` |
| **Quotations**| `GET` | `/api/quotations/<id>/` | Token | Get quotation | None | `{"success": true, "data": {...}}` |
| **Quotations**| `PATCH` | `/api/quotations/<id>/` | Token | Update header | Partial quotation fields | `{"success": true, "data": {...}}` |
| **Quotations**| `DELETE`| `/api/quotations/<id>/` | Token | Soft-delete | None | `{"success": true, "message": str}` |
| **Quotations**| `POST` | `/api/quotations/<id>/restore/` | Token | Restore quotation | None | `{"success": true, "data": {...}}` |
| **Quotations**| `DELETE`| `/api/quotations/<id>/permanent/`| Token | Permanent delete | None | `{"success": true}` |
| **Quotations**| `GET` | `/api/quotations/<id>/versions/` | Token | List versions | None | `{"success": true, "versions": [...]}` |
| **Quotations**| `POST` | `/api/quotations/<id>/versions/` | Token | Create revision| `{"revision_notes": str, ...}` | `{"success": true, "version": {...}}` |
| **Quotations**| `GET` | `/api/quotations/versions/<id>/` | Token | Get version | None | `{"success": true, "version": {...}}` |
| **Quotations**| `GET` | `/api/quotations/versions/<id>/line-items/` | Token | Get line items | None | `{"success": true, "line_items": [...]}` |
| **Quotations**| `POST` | `/api/quotations/versions/<id>/line-items/` | Token | Add line item | `{"description": str, "rate": dec, ...}` | `{"success": true, "line_item": {...}}` |
| **Quotations**| `GET` | `/api/quotations/versions/<id>/line-items/<id>/` | Token | Version line item | None | `{"success": true, "data": {...}}` |
| **Quotations**| `PATCH` | `/api/quotations/versions/<id>/line-items/<id>/` | Token | Update version item | Partial line item fields | `{"success": true, "data": {...}}` |
| **Quotations**| `DELETE`| `/api/quotations/versions/<id>/line-items/<id>/` | Token | Delete version item | None | `{"success": true}` |
| **Quotations**| `GET` | `/api/quotations/line-items/<id>/` | Token | Get line item | None | `{"success": true, "data": {...}}` |
| **Quotations**| `PATCH` | `/api/quotations/line-items/<id>/` | Token | Update line item | Partial line item fields | `{"success": true, "data": {...}}` |
| **Quotations**| `DELETE`| `/api/quotations/line-items/<id>/` | Token | Delete line item | None | `{"success": true}` |
| **Quotations**| `POST` | `/api/quotations/versions/<id>/freeze/` | Token | Freeze version | None | `{"success": true, "version": {...}}` |
| **Quotations**| `POST` | `/api/quotations/versions/<id>/generate-pdf/` | Token | Compile PDF | None | `{"success": true, "version": {...}}` |
| **Calendar** | `GET` | `/api/calendar/events/` | Token | List events | `?project_id=&event_type=&page=` | `{"success": true, "count": N, "data": [...]}` |
| **Calendar** | `POST` | `/api/calendar/events/` | Token | Create event | `{"project": int, "title": str, ...}` | `{"success": true, "data": {...}}` |
| **Calendar** | `GET` | `/api/calendar/events/<id>/` | Token | Get event | None | `{"success": true, "data": {...}}` |
| **Calendar** | `PATCH` | `/api/calendar/events/<id>/` | Token | Update event | Partial event fields | `{"success": true, "data": {...}}` |
| **Calendar** | `DELETE` | `/api/calendar/events/<id>/` | Token | Soft-delete | None | `{"success": true, "message": str}` |
| **Calendar** | `GET` | `/api/calendar/milestones/` | Token | List milestones| `?project_id=&status=&page=` | `{"success": true, "count": N, "data": [...]}` |
| **Calendar** | `POST` | `/api/calendar/milestones/` | Token | Create milestone| `{"project": int, "title": str, ...}` | `{"success": true, "data": {...}}` |
| **Calendar** | `GET` | `/api/calendar/milestones/<id>/` | Token | Get milestone | None | `{"success": true, "data": {...}}` |
| **Calendar** | `PATCH` | `/api/calendar/milestones/<id>/` | Token | Update milestone| Partial milestone fields | `{"success": true, "data": {...}}` |
| **Calendar** | `DELETE` | `/api/calendar/milestones/<id>/` | Token | Soft-delete | None | `{"success": true, "message": str}` |
| **Calendar** | `GET` | `/api/calendar/upcoming/` | Token | 30-day agenda | `?days=30&limit=` | `{"success": true, "count": N, "data": [...]}` |
| **Dashboard** | `GET` | `/api/dashboard/` | Token | Practice KPIs | None | `{"success": true, "data": {...}}` |
| **Reports** | `GET` | `/api/reports/` | Token | Report catalog | None | `{"success": true, "reports": [...]}` |
| **Reports** | `GET` | `/api/reports/summary/` | Token | Catalog alias | None | `{"success": true, "reports": [...]}` |
| **Reports** | `GET` | `/api/reports/types/` | Token | Type slugs | None | `{"success": true, "types": [...]}` |
| **Reports** | `GET` | `/api/reports/project-summary/` | Token | Project report | `?client_id=&project_id=&status=` | `{"success": true, "data": {...}}` |
| **Reports** | `GET` | `/api/reports/boq-summary/` | Token | BOQ report | `?client_id=&project_id=` | `{"success": true, "data": {...}}` |
| **Reports** | `GET` | `/api/reports/financial-summary/` | Token | Finance report | `?client_id=&project_id=` | `{"success": true, "data": {...}}` |
| **Reports** | `GET` | `/api/reports/client-portfolio/` | Token | Client report | `?client_id=` | `{"success": true, "data": {...}}` |
| **Reports** | `POST` | `/api/reports/<type>/generate-pdf/` | Token | Report PDF | `{"client_id": int, "project_id": int, ...}` | `{"success": true, "result": {...}}` |
| **Settings** | `GET` | `/api/settings/` | Token | Studio settings| None | `{"success": true, "data": {...}, "settings": {...}}`|
| **Settings** | `PATCH` | `/api/settings/` | Token | Update settings| `{"name": str, "email": str, "phone": str}` | `{"success": true, "data": {...}, "settings": {...}}`|

---

## 10. API Response Standards & Envelopes

### Standard Success Format
Single object endpoints return:
```json
{
  "success": true,
  "data": {
    "id": 1,
    "name": "Villa Horizon",
    "createdAt": "2026-10-05T12:00:00Z"
  }
}
```

Paginated list endpoints return:
```json
{
  "success": true,
  "count": 24,
  "next": "http://localhost:8000/api/projects/?page=2",
  "previous": null,
  "data": [
    { "id": 1, "name": "Villa Horizon" }
  ]
}
```

### Documented Implementation Exceptions
1. **API Root (`GET /api/`)**: `{"name": "Agara Architect API", "status": "ok"}`
2. **OpenAPI Schema (`GET /api/schema/`)**: Pure YAML/JSON specification.
3. **Quotation Versions (`GET /api/quotations/<id>/versions/`)**: `{"success": true, "versions": [...]}`
4. **Quotation Line Items (`GET /api/quotations/versions/<id>/line-items/`)**: `{"success": true, "line_items": [...]}`
5. **Report Catalog (`GET /api/reports/` and `GET /api/reports/types/`)**: `{"success": true, "reports": [...]}` and `{"success": true, "types": [...]}`
6. **Studio Settings (`GET /api/settings/` and `PATCH /api/settings/`)**:
   ```json
   {
     "success": true,
     "data": { "name": "Agara Studio", "email": "studio@agara.local", "phone": "+91 98765 43210" },
     "settings": { "name": "Agara Studio", "email": "studio@agara.local", "phone": "+91 98765 43210" }
   }
   ```
   *The dual `data` and `settings` keys are intentionally implemented for compatibility with legacy and current frontend settings mappers.*

---

## 11. Error Handling Architecture

All error responses strictly implement the following structure:
```json
{
  "success": false,
  "message": "Human-readable summary of the failure.",
  "errors": {
    "field_name": [
      "Field validation error message."
    ],
    "non_field_errors": [
      "Domain invariant violation message."
    ]
  }
}
```

### Standard Status Code Mappings
* **400 Bad Request**: Validation failure, non-positive quantities, oversized/empty file uploads, or attempts to edit frozen quotations.
* **401 Unauthorized**: Missing, invalid, or expired `Authorization: Token ...` header.
* **403 Forbidden**: Request authenticated by non-staff user account.
* **404 Not Found**: Querying an ID that does not exist or has been soft-deleted.
* **429 Too Many Requests**: Triggered when password reset requests exceed 5 requests/hour from the same IP address.

---

## 12. Verified Domain Business Rules

* **Clients**:
  * Cannot be soft-deleted if active projects reference them (`Cannot delete client with active projects`).
  * Restoring a client restores visibility but preserves project statuses.
* **Projects**:
  * Statuses: `PLANNING`, `IN_PROGRESS`, `ON_HOLD`, `COMPLETED`, `CANCELLED`.
  * Active projects are strictly `PLANNING` or `IN_PROGRESS`.
  * `progress_percent` must be between `0` and `100`.
  * Soft-deleting a project soft-deletes linked BOQs, Invoices, Expenses, Payments, and Milestones.
* **Bill of Quantities (BOQ)**:
  * Strict hierarchy: `BOQ` $\rightarrow$ `BOQFloorArea` $\rightarrow$ `BOQCategory` $\rightarrow$ `BOQItem`.
  * Item quantity must be $> 0$ (`min=0.01`). Item rate must be $\ge 0$.
  * Amount is calculated server-side: `quantize(quantity * rate, Decimal('0.01'), ROUND_HALF_UP)`.
* **Materials Catalog**:
  * Primary category names are globally unique.
  * Subcategory names are unique per parent category.
  * Materials referenced by any BOQ item cannot be soft-deleted.
* **Quotations**:
  * Only one version can be `is_current=True`.
  * Creating a revision marks the existing version `is_superseded=True` and `is_current=False`.
  * Frozen versions (`is_frozen=True`) are immutable: line items cannot be created or modified.
  * Generating a quotation PDF requires the version to be frozen first.
* **Documents & Designs**:
  * Supported design extensions: `.jpg`, `.jpeg`, `.png`, `.webp`, `.gif`, `.pdf`, `.zip`, `.dwg`, `.dxf`, `.skp`, `.rvt`, `.cad`.
  * Supported document extensions: All design extensions plus `.doc`, `.docx`, `.xls`, `.xlsx`, `.txt`.
  * Files with `size <= 0` are rejected immediately ("Uploaded file is empty.").
  * Files with `size > 524,288,000` (500 MB) are rejected immediately ("Uploaded file exceeds the maximum allowed size of 500 MB.").
* **Calendar Agenda**:
  * Upcoming events query defaults to an explicit **30-day forward window** (`days=30`).
  * Only includes events and milestones belonging to active projects (`PLANNING`, `IN_PROGRESS`).

---

## 13. File Upload & Cloud Storage Pipeline

* **Multipart Handling**: Design and document uploads use `multipart/form-data`.
* **Maximum File Size**: **500 MB (524,288,000 bytes)** enforced for both Designs and Documents.
* **Cloudinary Configuration**:
  * `CLOUDINARY_ENABLED = _env_bool("CLOUDINARY_ENABLED", False)` in [config/settings.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/config/settings.py).
  * When `True`: Streams file to Cloudinary folder (`designs/`, `documents/`, `quotations/`, `reports/`) and stores `cloudinary_public_id` and `secure_url`.
  * When `False`: Generates synthetic metadata with placeholder URLs (`https://res.cloudinary.com/demo/...`), enabling local and test-suite execution without external credentials.
* **Two-Stage Deletion & Storage Lifecycle**:
  * **Soft Delete**: Preserves the remote Cloudinary asset and all metadata (`cloudinary_public_id`, `secure_url`). Remote files are never destroyed on soft delete, ensuring that restored records remain fully functional with accessible files. Emits `AuditAction.DELETE`.
  * **Restore**: Validates remote asset availability via `check_file_exists()`, clears deletion flags (`is_deleted=False`, `deleted_at=None`, `deleted_by=None`), and emits `AuditAction.UPDATE`.
  * **Permanent Delete**: Permanently destroys the remote Cloudinary asset via `delete_file()` before removing the database record. If remote Cloudinary deletion fails, the database record is preserved, the transaction aborts, and HTTP 502 Bad Gateway is returned. (Attempting permanent deletion on an active record that has not first been soft-deleted returns HTTP 400 Bad Request). Emits permanent deletion `AuditAction.DELETE` atomically.

---

## 14. ReportLab PDF Generation Architecture

* **Integration Module**: [integrations/reportlab/service.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/integrations/reportlab/service.py).
* **Configuration Switch**:
  ```python
  REPORTLAB_ENABLED = _env_bool("REPORTLAB_ENABLED", False)
  ```
  `REPORTLAB_ENABLED` defaults to `False`. Set it to `True` in local development when PDF generation needs to be tested.
* **Quotation PDF Generation**: Renders A4 canvas vector layouts detailing project metadata, client information, itemized rate tables, subtotals, tax calculations, and grand total.
* **Report PDF Generation**: Renders vector management summaries for `project-summary`, `boq-summary`, `financial-summary`, and `client-portfolio`.
* **Disabled Behavior**: If `REPORTLAB_ENABLED=False`, calling PDF endpoints returns HTTP 400 with `{"success": false, "errors": {"pdf": ["ReportLab integration is not enabled."]}}`.

---

## 15. Audit Logging Architecture

* **Model**: [AuditLog](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/audit/models.py) in `apps.audit`.
* **Append-Only Integrity**: The backend provides no update or delete views for `AuditLog`. Records cannot be modified via the API.
* **Audited Operations**: `LOGIN`, `LOGOUT`, `FAILED_LOGIN`, `PASSWORD_RESET_REQUEST`, `PASSWORD_RESET_CONFIRM`, `CREATE`, `UPDATE`, `DELETE`.
* **Data Sanitization**: Before storing JSON diffs, the recursive sanitizer in [apps/audit/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/audit/services.py#L40) scrubs the following keys, replacing their values with `"[redacted]"`:
  ```python
  SENSITIVE_KEYS = {
      "password", "token", "secret", "api_key", "api_secret",
      "authorization", "cloudinary_api_secret", "new_password", "reset_token"
  }
  ```

---

## 16. Password Reset Subsystem

* **Request (`POST /api/auth/password-reset/`)**:
  * Accepts `{"email": "<str>"}`.
  * Emits `PASSWORD_RESET_REQUEST` audit event.
  * Rate limited to **5 requests/hour per IP**.
  * Returns generic HTTP 200 message to prevent account enumeration.
  * Sends multipart HTML/plain-text email with reset link containing `uid` (base64) and `token` (Django crypto token).
* **Confirmation (`POST /api/auth/password-reset/confirm/`)**:
  * Accepts `{"uid": "<str>", "token": "<str>", "new_password": "<str>"}`.
  * Validates password against `AUTH_PASSWORD_VALIDATORS`.
  * Updates user password hash via `user.set_password()`.
  * Revokes all active DRF tokens: `Token.objects.filter(user=user).delete()`.
  * Emits `PASSWORD_RESET_CONFIRM` audit event.

---

## 17. Environment Configuration Reference

The following environment variables control system behavior in [config/settings.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/config/settings.py):

| Variable | Description | Required | Default Setting |
| :--- | :--- | :--- | :--- |
| `SECRET_KEY` | Django cryptographic secret key for signing | Yes (Prod) | Hardcoded dev key |
| `DEBUG` | Enables debug mode and console email backend | Yes (Prod) | `True` |
| `ALLOWED_HOSTS` | Comma-separated list of allowed host headers | Yes (Prod) | `localhost,127.0.0.1,testserver` |
| `AGARA_DEV_AUTH_BYPASS`| Auto-authenticates admin when DEBUG=True | No | `False` |
| `FRONTEND_URL` | Base URL used to build password reset links | No | `http://localhost:5173` |
| `PASSWORD_RESET_TIMEOUT` | Expiration window for reset tokens in seconds | No | `3600` (1 hour) |
| `EMAIL_BACKEND` | Email delivery backend class | No | Console (DEBUG) / SMTP (Prod) |
| `EMAIL_HOST` | Outgoing SMTP mail server | No | `localhost` |
| `EMAIL_PORT` | Outgoing SMTP mail port | No | `25` |
| `EMAIL_HOST_USER` | SMTP authentication username | No | `""` |
| `EMAIL_HOST_PASSWORD` | SMTP authentication password | No | `""` |
| `EMAIL_USE_TLS` | Enable TLS for SMTP connections | No | `False` |
| `DEFAULT_FROM_EMAIL` | Sender address on transactional emails | No | `Agara Architect <noreply@agara.local>` |
| `CLOUDINARY_ENABLED` | Enables remote Cloudinary asset uploads | No | `False` |
| `CLOUDINARY_CLOUD_NAME`| Cloudinary cloud account name | No | `""` |
| `CLOUDINARY_API_KEY` | Cloudinary API access key | No | `""` |
| `CLOUDINARY_API_SECRET`| Cloudinary API secret | No | `""` |
| `REPORTLAB_ENABLED` | Enables ReportLab vector PDF compilation | No | `False` |

---

## 18. Local Setup & Verification Guide

### 1. Clone & Activate Environment
```bash
# Windows (PowerShell)
cd c:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\Agara
python -m venv venv
.\venv\Scripts\Activate.ps1

# Linux / macOS
cd /path/to/Agara
python3 -m venv venv
source venv/bin/activate
```

### 2. Install Dependencies
```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Configure Local Environment (`.env`)
Create `.env` in the `Agara/` root directory:
```env
SECRET_KEY=local-dev-secret-key-change-in-production
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
FRONTEND_URL=http://localhost:5173
AGARA_DEV_AUTH_BYPASS=False
CLOUDINARY_ENABLED=False
REPORTLAB_ENABLED=True
```
> [!NOTE]
> `REPORTLAB_ENABLED` defaults to `False`. Set it to `True` in local development when PDF generation needs to be tested.

### 4. Execute Migrations & Integrity Checks
```bash
python manage.py migrate
python manage.py check
python manage.py makemigrations --check --dry-run
```
*Expected output: `No changes detected`*

### 5. Run Complete Test Suite
```bash
python manage.py test
```
*Expected output: `Ran 764 tests in ... OK` (Verified full regression run: 764 passed, 0 failures, 0 errors, 0 skipped in 2481.9s; system check: 0 issues; `makemigrations --check`: No changes detected; all migrations applied across 14 Django applications; SQLite persistent `db.sqlite3` integrity verified with zero test leakage)*

### 6. Seed Demo Data & Start Server
```bash
python manage.py seed_demo_data
python manage.py runserver
```

---

## 19. Interactive API Documentation

* **Interactive Swagger UI**: [http://localhost:8000/api/docs/](http://localhost:8000/api/docs/) (redirects from `/docs/` and `/swagger/`).
* **ReDoc Technical Interface**: [http://localhost:8000/api/redoc/](http://localhost:8000/api/redoc/).
* **OpenAPI 3.0 Schema**: [http://localhost:8000/api/schema/](http://localhost:8000/api/schema/).

---

## 20. Intentional Low Compatibility Aliases

The backend intentionally retains two compatibility aliases:
1. **Milestones Dual Routing**:
   * Global Route: `/api/milestones/` and `/api/milestones/<id>/` (via `apps.projects.site_progress_views`).
   * Calendar Route: `/api/calendar/milestones/` and `/api/calendar/milestones/<id>/` (via `apps.calendar.views`).
   * *Rationale*: Both operate on `ProjectMilestone`, providing domain-appropriate routing for site construction tracking and calendar scheduling components.
2. **Design Detail Trailing-Slash Alias**:
   * Routes: `/api/designs/<id>/` and `/api/designs/<id>` (in [apps/designs/urls.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/designs/urls.py)).
   * *Rationale*: Guarantees client compatibility regardless of trailing-slash normalization during file uploads and deletions.

---

## 21. Frontend ↔ Backend Contract Verification

Inspection of the React API client ([frontend_code/src/lib/api/client.js](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/lib/api/client.js)) and service mappers confirms full compatibility with the backend:
* **Authorization Header**: Client transmits `Authorization: Token <token>` (**MATCH**).
* **Authentication Envelope**: Client consumes `json.token` and `json.user` from `POST /api/auth/login/` (**MATCH**).
* **Current User**: Client retrieves `json.user` from `GET /api/auth/me/` (**MATCH**).
* **Settings Envelope**: Client handles the dual `data` and `settings` response from `GET /api/settings/` (**MATCH**).
* **Dashboard Envelope**: Client unpacks `json.data` from `GET /api/dashboard/` (**MATCH**).
* **BOQ Hierarchy**: Client requests `/api/boq/`, `/api/boq/<id>/floors/`, `/api/boq/floors/<id>/categories/`, and `/api/boq/categories/<id>/items/` (**MATCH**).
* **Design Uploads**: Client submits `FormData` with `file`, `name`, `design_type`, and `project_id` (**MATCH**).
* **Milestone Routes**: Client targets `/api/projects/<id>/milestones/` with fallback to `/api/milestones/` (**MATCH**).
* **Finance Endpoints**: Client targets `/api/invoices/`, `/api/expenses/`, and `/api/projects/<id>/invoices/` (**MATCH**).
* **Contract Mismatches**: **0 mismatches detected**.

### User-Reported Browser Smoke-Test Results (October 26, 2026)

On October 26, 2026, exploratory user-reported browser smoke tests were conducted by pair-testing the running ArchiFlow React prototype (`http://localhost:5173`) against the active Django backend (`http://127.0.0.1:8000`):

| Workflow / Module | User-Reported Result | Observation & Verification Notes |
| :--- | :---: | :--- |
| **Login** | **PASS** | `POST /api/auth/login/` observed in DevTools Network tab with HTTP 200; successful redirect to `/dashboard`. |
| **Dashboard** | **PASS** | `GET /api/dashboard/` observed in DevTools Network tab with HTTP 200; live KPI aggregation & alerts loaded. |
| **Settings** | **PASS** | Studio Profile loaded from `GET /api/settings/`. |
| **Clients** | **PASS** | Client directory and detail views loaded. |
| **Projects** | **PASS** | Project list, details, milestones, and tabs loaded. |
| **BOQ** | **PASS** | BOQ list and multi-tier floor/category tree loaded. |
| **Quotations** | **PASS** | Quotations list, detail, and version history loaded. |
| **Materials** | **PASS** | Material catalog, categories, and subcategories loaded. |
| **Designs** | **PASS** | Design studio and folder views loaded. |
| **Documents** | **PASS** | Document vault listing and metadata loaded. |
| **Finance** | **PASS** | Studio financial overview (Invoices, Expenses, Payments) loaded. |
| **Calendar** | **PASS** | Calendar grid and upcoming milestones loaded. |
| **Logout** | **PASS (UI Behavior)** | Redirect to Sign In observed; attempting to access `/dashboard` redirected to Sign In. |

#### Verification Limitations & Caveats
1. **Network Logging**: Detailed HTTP status codes and response payloads were not captured or recorded for every individual module during the test run.
2. **Logout Request**: The `POST /api/auth/logout/` request was not visible in the Network tab during troubleshooting; backend database token revocation was not independently verified during the smoke test.
3. **Scope of Proof**: This smoke test confirms high-level UI loading and route traversal, but does not prove that every database constraint, calculation formula, or business validation rule is correct.
4. **Unobserved Actions**: No unobserved checks or actions are marked as verified.
5. **Automated Regression Status**: The authoritative backend automated regression status is the full suite execution of **764 tests passed (0 failures, 0 errors, 0 skipped)** (Ran 764 tests in 2481.9s; system check: 0 issues; `makemigrations --check`: No changes detected; all migrations across 14 Django applications applied; SQLite persistent `db.sqlite3` integrity verified with zero test leakage). The 510-test baseline preceded Phase C additions.

---

## 22. Security Posture Summary

* **Authentication**: Strict DRF `TokenAuthentication` on all business endpoints.
* **Access Control**: Active staff requirement (`IsAdminUser`) enforced across all private resources.
* **Password Hashing**: Passwords are stored using Django’s configured password-hashing framework.
* **Anti-Enumeration**: Constant-time responses for password reset requests to protect user identity.
* **IP Throttling**: 5 requests/hour per IP on password reset endpoints.
* **Token Invalidation**: Immediate session token revocation upon logout and password reset confirmation.
* **Audit Trail Protection**: Blacklist redaction ensures sensitive parameters (`password`, `token`, `secret`, `api_key`) are never written to disk or audit logs.
* **Database Access & SQL**: Database access is implemented through Django’s ORM, and no raw SQL was identified in the audited backend.

---

## 23. Files Inspected

* [Agara/config/settings.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/config/settings.py)
* [Agara/config/urls.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/config/urls.py)
* [Agara/config/api_urls.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/config/api_urls.py)
* [Agara/apps/core/models.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/models.py)
* [Agara/apps/core/authentication.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/authentication.py)
* [Agara/apps/core/permissions.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/permissions.py)
* [Agara/apps/accounts/models.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/models.py)
* [Agara/apps/accounts/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/views.py)
* [Agara/apps/accounts/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/services.py)
* [Agara/apps/accounts/throttling.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/throttling.py)
* [Agara/apps/audit/models.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/audit/models.py)
* [Agara/apps/audit/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/audit/services.py)
* [Agara/apps/clients/models.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/models.py)
* [Agara/apps/clients/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/views.py)
* [Agara/apps/clients/test_communications.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/test_communications.py)
* [Agara/apps/clients/migrations/0002_clientcommunication.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/migrations/0002_clientcommunication.py)
* [Agara/apps/projects/models.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/models.py)
* [Agara/apps/projects/finance_views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/finance_views.py)
* [Agara/apps/projects/site_progress_views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/site_progress_views.py)
* [Agara/apps/projects/test_queries.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/test_queries.py)
* [Agara/apps/projects/test_client_isolation.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/test_client_isolation.py)
* [Agara/apps/projects/test_client_portal_integration.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/test_client_portal_integration.py)
* [Agara/apps/accounts/test_cofounder_restrictions.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/test_cofounder_restrictions.py)
* [Agara/apps/materials/models.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/materials/models.py)
* [Agara/apps/materials/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/materials/views.py)
* [Agara/apps/boq/models.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/boq/models.py)
* [Agara/apps/boq/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/boq/views.py)
* [Agara/apps/designs/models.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/designs/models.py)
* [Agara/apps/designs/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/designs/views.py)
* [Agara/apps/documents/models.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/models.py)
* [Agara/apps/documents/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/views.py)
* [Agara/apps/documents/serializers.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/serializers.py)
* [Agara/apps/quotations/models.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/quotations/models.py)
* [Agara/apps/quotations/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/quotations/views.py)
* [Agara/apps/calendar/models.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/calendar/models.py)
* [Agara/apps/calendar/selectors.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/calendar/selectors.py)
* [Agara/apps/calendar/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/calendar/views.py)
* [Agara/apps/dashboard/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/views.py)
* [Agara/apps/configuration/models.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/configuration/models.py)
* [Agara/apps/configuration/views.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/configuration/views.py)
* [Agara/integrations/cloudinary/service.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/integrations/cloudinary/service.py)
* [Agara/integrations/reportlab/service.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/integrations/reportlab/service.py)
* [frontend_code/src/lib/api/client.js](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/lib/api/client.js)
* [frontend_code/src/lib/api/index.js](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/lib/api/index.js)

---

## 24. Summary of Applied Documentation Corrections

The four requested corrections have been applied:
1. **Section 1 (Architectural Role)**: Replaced the reference to "HTTP Bearer Tokens" with:
   > *"The API uses Django REST Framework `TokenAuthentication`. Clients authenticate using the `Authorization: Token <token>` header scheme."*
2. **Section 7 (Security Properties, Item 1)**: Replaced the CSRF prevention claim with:
   > *"The API uses DRF TokenAuthentication rather than session-cookie authentication. CSRF is therefore not used as the authentication mechanism for these API endpoints."*
3. **Section 22 (Security Posture Summary)**:
   * Replaced "Industry-standard Argon2 / PBKDF2 hashing" with:
     > *"Passwords are stored using Django’s configured password-hashing framework."*
   * Replaced "SQL Injection Immunity" with:
     > *"Database access is implemented through Django’s ORM, and no raw SQL was identified in the audited backend."*
4. **Sections 14 & 18 (ReportLab Configuration & Local Setup)**: Added the explicit clarification note:
   > *"REPORTLAB_ENABLED defaults to `False`. Set it to `True` in local development when PDF generation needs to be tested."*

---

## 25. Phase C Backend Implementation Specifications

All Phase C backend capabilities have been implemented, verified, and integrated with the append-only audit system and role-based permissions:

### 1. Phase C.1 — Site Photos & Supporting Documents
* **Scope**: Extended the Documents infrastructure to support site photos without breaking existing document management workflows.
* **Model**: [Document](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/models.py) utilizing [`DocumentType.SITE_PHOTO = "site_photo"`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/constants.py).
* **Storage**: Cloudinary asset upload with 500 MB limit, two-stage soft delete/restore/permanent purge lifecycle.
* **Endpoints**:
  * `GET /api/documents/?project_id=<id>&document_type=site_photo`
  * `POST /api/documents/` (accepts `document_type="site_photo"` alongside existing document types)
* **Permissions & Security**: Governed by `IsAdminOrClientReadOnly`. Studio staff (Founder, Co-Founder, Admin) have full upload/management access; Clients are strictly restricted to read-only viewing of site photos linked to their own projects.
* **Verification**: Verified via `apps.documents.tests` (17 tests passing).

### 2. Phase C.2 — Unified Project Activity Timeline
* **Scope**: Extends the project activity endpoint into a unified chronological timeline aggregating audit events across project and related child entities.
* **Endpoint**: `GET /api/projects/<id>/activities/`
* **Aggregated Entities**: `Project`, `Document`, `Design`, `Invoice`, `Payment`, `ProjectMilestone`, `BOQ`, and `Quotation`.
* **Permissions & Security**:
  * Studio staff (Founder, Co-Founder, Admin) view complete activity history.
  * Client users can only access timelines for their owned projects.
  * Security hardening: Client timeline responses strictly hide and filter out internal studio restriction events (`ACCESS_DENIED`), preventing leak of internal administrative operations.
* **Verification**: Verified via `ProjectActivitiesAPITests` in `apps.projects.tests` (31 tests passing).

### 3. Phase C.3 — Client Queries & Comments Workflow
* **Scope**: Implements a structured, project-scoped communication workflow allowing clients to raise queries and exchange comments with studio staff.
* **Models**: [ClientQuery](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/models.py) and [ClientQueryComment](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/models.py) in `apps.projects`.
* **Endpoints**:
  * `GET /api/projects/<project_id>/queries/` (list queries, filterable by `status`)
  * `POST /api/projects/<project_id>/queries/` (raise new query)
  * `GET /api/projects/<project_id>/queries/<query_id>/` (query details with nested comments)
  * `PATCH /api/projects/<project_id>/queries/<query_id>/` (update status, title, description)
  * `POST /api/projects/<project_id>/queries/<query_id>/comments/` (add comment)
* **Permissions & Security**: Clients can only query and comment on projects they own; studio staff can access and comment across all client projects. All query creations, status modifications, and comment additions emit append-only audit events.
* **Verification**: Verified via [apps/projects/test_queries.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/test_queries.py) (15 tests passing).

### 4. Phase C.4 — CRM Client Communications
* **Scope**: Persisted communication log for studio staff interactions with CRM clients.
* **Model**: [ClientCommunication](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/models.py#L103-L157) in `apps.clients`.
* **Supported Communication Types**: `meeting`, `call`, `whatsapp`, `email` (normalized case-insensitively via `CaseInsensitiveChoiceField`).
* **Fields**: `client` (FK to Client, `PROTECT`), `type` (choices), `summary` (CharField), `details` (TextField, optional), `date` (DateField, default today), `time` (CharField, default HH:MM or optional), `logged_by` (FK to User, `PROTECT`).
* **Endpoints**:
  * `GET /api/clients/<client_id>/communications/` (list communications, filterable by `?type=`, paginated)
  * `POST /api/clients/<client_id>/communications/` (create communication, auto-assigns `logged_by=request.user`)
* **Permissions & Security**: Enforced strictly by [`IsStudioStaff`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/permissions.py#L108-L119). Founder, Co-Founder, and Admin have full read/write access. Client access is strictly denied (HTTP 403 Forbidden).
* **Audit Logging**: Emits append-only `AuditLog` on creation (`action="CREATE"`, `entity_type="ClientCommunication"`).
* **Migration**: [apps/clients/migrations/0002_clientcommunication.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/migrations/0002_clientcommunication.py).
* **Verification**: Verified via [apps/clients/test_communications.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/test_communications.py) (20 tests passing).

---

## 26. Remaining Work & Non-Functional Boundaries

1. **CRM Communications Frontend Integration Pending**: The backend API (`GET/POST /api/clients/:id/communications/`) is fully implemented, tested, and migrated. However, the React frontend (`ClientDetailPage.jsx`) currently renders mock seed data from `src/lib/project-modules.js` and `src/lib/mock/data-seed.js`. Frontend API wiring remains pending.
2. **Frontend Mock Data**: Existing frontend mock data has not yet been replaced with live API service calls.
3. **No Additional Project-Level Chat or Live Messaging**: In-app communication is satisfied by Client Queries & Comments (Phase C.3) and CRM Communications (Phase C.4). No separate project-level chat, live WebSockets, Redis, Django Channels, or third-party messaging integrations are planned or included in backend scope.
4. **Production Deployment Readiness**: Full backend regression testing is complete (764 tests passed, 0 failures, 0 errors). Production deployment readiness checks (such as production WSGI/ASGI configuration, SSL/TLS reverse proxying, domain DNS, environment variable secrets, and persistent backups) remain separate operational milestones.

---

## 27. Final Backend Status

```text
Agara Architect Backend Status

API Contract: FROZEN
Database Migrations: CLEAN (All migrations across 14 Django applications applied)
Tests: 764 PASSING (0 failures, 0 errors, 0 skipped — November 2026 regression run; 2481.9s execution time)
Django System Check: 0 issues (0 silenced)
Pending Migrations: None (makemigrations --check: No changes detected)
SQLite Persistent DB Integrity: VERIFIED (Clients: 10, Users: 5, Projects: 13, AuditLogs: 1002, Communications: 0; zero test leakage)
Critical Issues: 0
High Issues: 0
Medium Issues: 0
Low Issues: 0
Frontend Contract Mismatches: 0

Final Status:
READY FOR BACKEND HANDOFF
```