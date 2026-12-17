# Agara Architect — AI Agent Handoff

**Read this file first** when opening this repository in any AI coding agent.

## Product Names

| Name | Meaning |
|---|---|
| **Agara Architect** | Backend product (Django + DRF in `Agara/`) |
| **ArchiFlow** | Frontend prototype UI branding only (`frontend_code/`) |
| **Agara Associates** | Default studio name in mock/constants and seed data |

## Repository Layout

```
agara_cursor_setup/
├── Agara/                 # Django backend (SQLite, /api/)
├── frontend_code/         # React + Vite frontend prototype
├── rules/                 # Authoritative Cursor/project rules (mirrored to .cursor/rules/)
├── docs/                  # Architecture and integration documentation
└── HANDOFF.md             # This file — start here
```

**Ignore:** `Agara/venv/` (local Python virtualenv — not source of truth).

## Authority Order

When docs and code disagree, resolve in this order:

1. Explicit business decisions in `rules/16-project-scope.md` and integration docs in `docs/*-integration.md`
2. **Repository code** (models, migrations, serializers, selectors, frontend pages)
3. Other `rules/` and `docs/` files
4. Do not invent schema, endpoints, or business rules from assumptions

See also: `docs/source-alignment.md`

## What Is Implemented Today

### Backend

- Monolithic Django + DRF, 13 core domain apps, SQLite, DRF Token auth
- Authorization model (updated `2026-12-08`): Two equal Founders (Slots 1 & 2), 56-key canonical Admin RBAC (default-deny), strict Client project-scoped isolation, deprecated `CO_FOUNDER` blocked across creation and authorization (historical sections below describe the earlier 4-tier prototype model prior to authorization remediation).
- Full REST API under `/api/` (see `docs/api-architecture.md` and `docs/AGARA_BACKEND_HANDOFF_DOCUMENTATION.md`)
- Latest verified full regression run (`2026-12-08`): **1,116 passed, 0 failures, 0 errors, 0 skipped (100% GREEN)** (Ran 1,116 tests in 5274.583s across 45 modules; `manage.py check`: 0 issues; `makemigrations --check --dry-run`: No changes detected; live SQLite `db.sqlite3` SHA-256 `81de80b0beabb630c6afb7138671293933fe3ceac7677692ff44e78b6e80e6e4` unchanged — see [`Agara/docs/RISK_06_M5_FINAL_VERIFICATION_REPORT.md`](./Agara/docs/RISK_06_M5_FINAL_VERIFICATION_REPORT.md))

### Authorization & Security Hardening Status (`RISK-06 – COMPLETE / CLOSED`, `2026-12-08`)

- **`RISK-06` Status:** **`RISK-06 – COMPLETE / CLOSED`** (`M1–M5: Accepted`; M5 verified `PASS` on `2026-12-08`).
  - M1 – UserManager role restrictions: **Accepted**
  - M2 – View-level authorization: **Accepted**
  - M3 – Selector-level authorization: **Accepted**
  - M4 – Service-level authorization: **Accepted**
  - M5 – Final regression and verification: **PASS / Accepted**
- **Authoritative Verification & Sign-Off Docs:**
  - M5 Final Verification Report: [`Agara/docs/RISK_06_M5_FINAL_VERIFICATION_REPORT.md`](./Agara/docs/RISK_06_M5_FINAL_VERIFICATION_REPORT.md) (`1,116/1,116` tests passed, `0` failures, `0` errors, `0` skipped; `manage.py check` clean; no migration changes detected; SQLite `db.sqlite3` SHA-256 `81de80b0beabb630c6afb7138671293933fe3ceac7677692ff44e78b6e80e6e4` unchanged; `9` Users, `4` Clients, `1,375` AuditLogs; both `audit_auditlog` append-only triggers intact; zero M5 source or frontend modifications).
  - Final Sign-Off Audit: [`Agara/docs/AUTHORIZATION_FINAL_SIGN_OFF_AUDIT.md`](./Agara/docs/AUTHORIZATION_FINAL_SIGN_OFF_AUDIT.md).
- **Retained Observations & Pending Follow-Up:**
  - `444` `drf-spectacular` schema warnings (`369` unresolved `OptionalAdminAuthentication`, `75` duplicate `operationId`) retained as documentation/schema quality follow-up items (not test failures).
  - Partial-permission Admin HTTP coverage limitation: dedicated HTTP tests do not cover every individual partial-permission Admin permutation on every detail route; boundaries are verified via DRF view permission inspection, selector tests, service-level tests, and caller pass-through tests.
  - Workspace has no Git repository (M5 verification used filesystem inspection and timestamps instead of Git diff/history).
  - **`RISK-07` Status:** **Pending separate audit and approval** (duplicate shadowed definitions in `Agara/apps/projects/services.py` and config/code hygiene items remain deferred; **not started**).

### Frontend integration status

| Module | Status | Details |
|---|---|---|
| Login | **API wired** | `POST /api/auth/login/` (User-reported browser smoke test: PASS) |
| Dashboard | **API wired** | Live KPI aggregation, approval queue, and business alerts (`GET /api/dashboard/`). See `docs/dashboard-integration.md`. (User-reported browser smoke test: PASS) |
| Settings (Studio Profile) | **API wired** | Live studio settings load and update (`GET/PATCH /api/settings/`). See `docs/settings-integration.md`. (User-reported browser smoke test: PASS) |
| Clients | **API wired (CRM Communications frontend pending)** | Live client portfolio list (`GET /api/clients/`) and detail page (`GET /api/clients/:id/`). Backend CRM communications API implemented (`GET/POST /api/clients/:id/communications/`), but frontend integration in `ClientDetailPage.jsx` remains pending (currently backed by mock seed data). (User-reported browser smoke test: PASS) |
| Projects | **API wired** | Live project portfolio (`GET /api/projects/`), creation wizard (`POST /api/projects/`), detail page (`GET /api/projects/:id/`), Phase C.2 Unified Activity Timeline (`GET /api/projects/:id/activities/`), and Phase C.3 Client Queries & Comments (`/api/projects/:id/queries/`). Creation wizard integrates `ClientPicker`. Automated tests passing across full suite (764 tests passed). Planning schedule table and notes on detail page are local UI placeholders. (User-reported browser smoke test: PASS) |
| BOQ | **API wired** | Live BOQ list (`GET /api/boq/`), detail (`GET /api/boq/:id/`), item status toggling (`PATCH /api/boq/items/:id/`), creation wizard (`POST /api/boq/`), and project BOQ tab (`GET /api/projects/:id/boq/`). (User-reported browser smoke test: PASS) |
| Quotations | **API wired** | Live quotations list (`GET /api/quotations/`), detail (`GET /api/quotations/:id/`), version history (`GET /api/quotations/:id/versions/`), status transitions (`PATCH /api/quotations/:id/`), and PDF generation action (`POST /api/quotations/versions/:id/generate-pdf/`). (User-reported browser smoke test: PASS) |
| Materials | **API wired (Hybrid)** | Live catalog items, categories, and subcategories (`GET /api/materials/`, `GET /api/materials/categories/`, `GET /api/materials/subcategories/`). Augmented with rich frontend visual metadata (`material-library-data.js` swatches/textures) and offline fallback. (User-reported browser smoke test: PASS) |
| Designs | **API wired** | Live design list (`GET /api/designs/`), category filtering, Cloudinary asset URLs (`secure_url`), project design views (`GET /api/projects/:id/designs/`), and uploads (`POST /api/designs/`). (User-reported browser smoke test: PASS) |
| Documents | **API wired** | Live portfolio documents (`GET/POST /api/documents/`), `fileUrl` Open action, `DocumentUploadDialog`, and Phase C.1 Site Photos support (`document_type=site_photo`). See `docs/documents-integration.md`. (User-reported browser smoke test: PASS) |
| Calendar | **API wired** | Live calendar events (`GET/POST /api/calendar/events/`, `GET /api/calendar/upcoming/`) synchronized with project milestones (`GET /api/projects/:id/milestones/`). `lib/calendar-events.js` serves as offline fallback. (User-reported browser smoke test: PASS) |
| Reports | **API wired (Primary Endpoints)** | Interactive analytics dashboard powered by live `GET /api/projects/`, `GET /api/invoices/`, `GET /api/expenses/`, and `GET /api/materials/`. Vendor Performance tab uses scoped mock data. Export button triggers client-side toast only. Backend `/api/reports/` suite exists. See `docs/reports-integration.md`. |

### User-Reported Browser Smoke Test (October 26, 2026)

On October 26, 2026, exploratory user-reported browser smoke testing was performed against the local development environment (`http://localhost:5173` fronted to `http://127.0.0.1:8000`):

| Workflow | User-Reported Result | Observation & Verification Notes |
|---|:---:|---|
| **Login** | **PASS** | `POST /api/auth/login/` request visible in DevTools Network tab with HTTP 200; redirect to `/dashboard` observed. |
| **Dashboard** | **PASS** | `GET /api/dashboard/` request visible in Network tab with HTTP 200; live KPI aggregation & alerts loaded. |
| **Settings** | **PASS** | Studio Profile settings loaded and displayed. |
| **Clients** | **PASS** | Client portfolio and detail views loaded. |
| **Projects** | **PASS** | Project portfolio list, detail page, and tabs loaded. |
| **BOQ** | **PASS** | BOQ list and hierarchical tree views loaded. |
| **Quotations** | **PASS** | Quotations list, detail view, and version history loaded. |
| **Materials** | **PASS** | Catalog grid, categories, and subcategories loaded. |
| **Designs** | **PASS** | Design studio, folder views, and project designs loaded. |
| **Documents** | **PASS** | Documents list and metadata loaded. |
| **Finance** | **PASS** | Studio finance overview (Invoices, Expenses, Payments) loaded. |
| **Calendar** | **PASS** | Calendar grid and upcoming milestones loaded. |
| **Logout** | **PASS (UI)** | Redirect to Sign In observed; navigating to protected Dashboard requested Sign In again. |

#### Verification Limitations
- Detailed HTTP status codes and response payloads were not captured or recorded for every individual module.
- The Logout API request was not visible in the Network tab during troubleshooting; backend database token revocation was not independently verified during this smoke test.
- This smoke test confirms high-level UI loading and route traversal, but does not prove every field, database value, or business rule is correct.
- Unobserved checks are not marked as verified.
- The authoritative backend regression status is the full suite execution of **764 tests passed (0 failures, 0 errors, 0 skipped)** (Ran 764 tests in 2481.9s; system check: 0 issues; `makemigrations --check`: No changes detected; all migrations across 14 Django applications applied; SQLite persistent `db.sqlite3` integrity verified with zero test leakage). The earlier 510-test count represented the pre-Phase-C test suite baseline.

### Intentionally Mock-Backed, Out-of-Scope Prototype Routes

The following routes are preserved for design reference as prototype UIs, but have no backend models, tables, or APIs per the approved Project Scope (`rules/16-project-scope.md`):
- `/team`: `lib/store/team-store.js` — no multi-user team or role models in scope.
- `/approvals`: Prototype approval queue items — no approval workflow engine in scope.
- `/vendors`: Mock vendor list (`lib/mock/data.js`) — vendor management is excluded from scope.
- `/procurement`: Mock purchase orders — procurement is excluded from backend scope.
- `/ai-assistant`: Mock chat interface — no AI backend in scope.

### UI-Only Placeholders & Frontend Fallbacks

- **UI-Only Placeholders:** Visual components without backend storage in current scope:
  - Client communications timeline (`/clients/:id`): Backend API is implemented (`GET/POST /api/clients/:id/communications/`), but frontend integration remains pending (currently backed by mock seed data).
  - Dashboard hero weather widget and Design / On-Budget progress rings (`lib/dashboard/ui-placeholders.js`)
  - Project detail planning schedule table and local notes (`/app/projects/:id`)
  - Reports simulated PDF export toast (`/reports`)
- **Resilient Offline Fallbacks:** Client services (`dashboardService.js`, `materialsService.js`, `documentsService.js`, `reportsService.js`, `calendar-events.js`) maintain graceful local fallback caches in case of network drops, without masking live API data when online.

Full route table: `docs/frontend-backend-integration.md`

## Phase C Backend Implementation Status

All Phase C backend capabilities have been implemented, verified, and integrated with the append-only audit system and role-based permissions:

### 1. Phase C.1 — Site Photos & Supporting Documents
- **Scope**: Extended the Documents infrastructure to support site photos without breaking existing document management workflows.
- **Model**: [Document](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/models.py) utilizing [`DocumentType.SITE_PHOTO = "site_photo"`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/constants.py).
- **Endpoints**:
  - `GET /api/documents/?project_id=<id>&document_type=site_photo`
  - `POST /api/documents/` (accepts `document_type="site_photo"` alongside existing document types)
- **Permissions & Security**: Governed by `IsAdminOrClientReadOnly`. Studio staff (Founder, Co-Founder, Admin) have full upload/management access; Clients are strictly restricted to read-only viewing of site photos linked to their own projects.
- **Verification**: Verified via `apps.documents.tests` (17 tests passing).

### 2. Phase C.2 — Unified Project Activity Timeline
- **Scope**: Extends the project activity endpoint into a unified chronological timeline aggregating audit events across project and related child entities.
- **Endpoint**: `GET /api/projects/<id>/activities/`
- **Aggregated Entities**: `Project`, `Document`, `Design`, `Invoice`, `Payment`, `ProjectMilestone`, `BOQ`, and `Quotation`.
- **Permissions & Security**:
  - Studio staff (Founder, Co-Founder, Admin) view complete activity history.
  - Client users can only access timelines for their owned projects.
  - Security hardening: Client timeline responses strictly hide and filter out internal studio restriction events (`ACCESS_DENIED`), preventing leak of internal administrative operations.
- **Verification**: Verified via `ProjectActivitiesAPITests` in `apps.projects.tests` (31 tests passing).

### 3. Phase C.3 — Client Queries & Comments
- **Scope**: Implements a structured, project-scoped communication workflow allowing clients to raise queries and exchange comments with studio staff.
- **Models**: [ClientQuery](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/models.py) and [ClientQueryComment](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/models.py) in `apps.projects`.
- **Endpoints**:
  - `GET /api/projects/<project_id>/queries/` (list queries, filterable by `status`)
  - `POST /api/projects/<project_id>/queries/` (raise new query)
  - `GET /api/projects/<project_id>/queries/<query_id>/` (query details with nested comments)
  - `PATCH /api/projects/<project_id>/queries/<query_id>/` (update status, title, description)
  - `POST /api/projects/<project_id>/queries/<query_id>/comments/` (add comment)
- **Permissions & Security**: Clients can only query and comment on projects they own; studio staff can access and comment across all client projects. All query creations, status modifications, and comment additions emit append-only audit events.
- **Verification**: Verified via [apps/projects/test_queries.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/test_queries.py) (15 tests passing).

### 4. Phase C.4 — CRM Client Communications
- **Scope**: Persisted communication log for studio staff interactions with CRM clients.
- **Model**: [ClientCommunication](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/models.py#L103-L157) in `apps.clients`.
- **Supported Communication Types**: `meeting`, `call`, `whatsapp`, `email` (normalized case-insensitively via `CaseInsensitiveChoiceField`).
- **Fields**: `client` (FK to Client, `PROTECT`), `type` (choices), `summary` (CharField), `details` (TextField, optional), `date` (DateField, default today), `time` (CharField, default HH:MM or optional), `logged_by` (FK to User, `PROTECT`).
- **Endpoints**:
  - `GET /api/clients/<client_id>/communications/` (list communications, filterable by `?type=`, paginated)
  - `POST /api/clients/<client_id>/communications/` (create communication, auto-assigns `logged_by=request.user`)
- **Permissions & Security**: Enforced strictly by [`IsStudioStaff`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/permissions.py#L108-L119). Founder, Co-Founder, and Admin have full read/write access. Client access is strictly denied (HTTP 403 Forbidden).
- **Audit Logging**: Emits append-only `AuditLog` on creation (`action="CREATE"`, `entity_type="ClientCommunication"`).
- **Migration**: [apps/clients/migrations/0002_clientcommunication.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/migrations/0002_clientcommunication.py).
- **Verification**: Verified via [apps/clients/test_communications.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/test_communications.py) (20 tests passing).

## Remaining Work & Non-Functional Boundaries

1. **CRM Communications Frontend Integration Pending**: The backend API (`GET/POST /api/clients/:id/communications/`) is fully implemented, tested, and migrated. However, the React frontend (`ClientDetailPage.jsx`) currently renders mock seed data from `src/lib/project-modules.js` and `src/lib/mock/data-seed.js`. Frontend API wiring remains pending.
2. **Frontend Mock Data**: Existing frontend mock data has not yet been replaced with API service calls.
3. **No Additional Project-Level Chat or Live Messaging**: In-app communication is satisfied by Client Queries & Comments (Phase C.3) and CRM Communications (Phase C.4). No separate project-level chat, live WebSockets, Redis, Django Channels, or third-party messaging integrations are planned or included in backend scope.
4. **Production Deployment Readiness & Pending Hygiene (`RISK-07`)**: Full backend authorization & regression testing is complete (`2026-12-08`: **1,116/1,116** tests passed, `0` failures, `0` errors, `0` skipped; `RISK-06 – COMPLETE / CLOSED`). **`RISK-07`** (config/code hygiene including shadowed duplicate definitions in `Agara/apps/projects/services.py`) remains **Pending separate audit and approval**, alongside operational production deployment readiness checks (production WSGI/ASGI, SSL/TLS reverse proxying, `DEBUG=False`, domain DNS, env secrets, backups).

## Relationship Documentation Index

| Document | Contents |
|---|---|
| `docs/domain-relationships.md` | Backend entity relationships (Client → Project → BOQ, etc.) |
| `rules/03-domain-relationships.md` | Same (Cursor rule form) |
| `docs/frontend-backend-integration.md` | Per-route mock vs API status |
| `docs/dashboard-integration.md` | Dashboard UI ↔ API field mapping |
| `docs/settings-integration.md` | Settings UI ↔ CompanySettings API |
| `docs/documents-integration.md` | Documents UI ↔ API integration & verification record |
| `docs/reports-integration.md` | Reports UI ↔ API architecture & verification record |
| `docs/api-field-mappings.md` | Quick reference: API fields ↔ frontend mappers |
| `docs/api-architecture.md` | All backend endpoints |
| `docs/backend-architecture.md` | Backend layering and apps |
| `rules/16-project-scope.md` | Binding backend scope |
| `rules/17-frontend-scope.md` | Frontend prototype vs backend scope |

## Integration Principles (Binding)

1. **Frontend mock/code = UI/design reference** — preserve layout, labels, components.
2. **Backend APIs = real business data** — where an API exists and scope allows.
3. **UI placeholders = visual-only fields** — no backend source in current project scope.
4. **Do not revert integrated pages to mock business data** (Dashboard, Settings Studio Profile, etc.).
5. Do not create Team, Approval workflow, Vendor, Procurement, Integration, or profile-update APIs/models unless explicitly added to project scope later.

## Explicit Exclusions (Do Not Reintroduce)

- Multi-tenant architecture (Tenant model), public self-registration/signup, third-party OAuth/social auth, WebSockets/live chat engines
- Separate Django apps: `finance`, `site_progress`, `reports`, and `tenant` are not part of the architecture. Finance, Site Progress, and Reports functionality is implemented within the existing backend apps.
- Project fields: healthScore, budget, spent, profit (backend)
- Mock alert types on Dashboard: `active_project`, `activity`, `budget`, `material`, `workload`
- Procurement-style Approval Queue items
- Terminology: **"V1"** — use **"current project scope"** instead

## Key Frontend Files (Integrated Modules)

| Module | Page | Components | API / Services |
|---|---|---|---|
| Dashboard | `frontend_code/src/pages/DashboardPage.jsx` | `components/features/dashboard/` | `lib/api/index.js`, `services/dashboardService.js` |
| Settings | `frontend_code/src/pages/SettingsPage.jsx` | `components/organisms/settings-form.jsx` | `lib/api/index.js`, `lib/api/mappers/settings.js` |
| Clients | `frontend_code/src/pages/ClientsPage.jsx`, `ClientDetailPage.jsx` | — | `lib/api/index.js`, `lib/api/mappers/clients.js` |
| Projects | `frontend_code/src/pages/ProjectsPage.jsx`, `ProjectDetailPage.jsx`, `NewProjectPage.jsx` | `components/organisms/project-creation-wizard.jsx`, `components/molecules/client-picker.jsx` | `lib/api/index.js`, `lib/api/mappers/projects.js` |
| BOQ | `frontend_code/src/pages/BoqListPage.jsx`, `BoqDetailPage.jsx`, `BoqNewPage.jsx` | `components/organisms/boq-quantity-takeoff-wizard.jsx` | `lib/api/index.js`, `lib/api/mappers/boq.js` |
| Quotations | `frontend_code/src/pages/QuotationsPage.jsx`, `QuotationDetailPage.jsx` | `components/quotations/QuotationDetailActions.jsx` | `lib/api/index.js`, `lib/api/mappers/quotations.js` |
| Materials | `frontend_code/src/pages/MaterialsPage.jsx` | `components/materials/material-library.jsx` | `services/materialsService.js`, `lib/api/index.js`, `lib/api/mappers/materials.js` |
| Designs | `frontend_code/src/pages/DesignStudioPage.jsx`, `DesignLibraryPage.jsx`, `DesignFolderPage.jsx` | `components/features/designs/` | `lib/api/index.js`, `lib/api/mappers/designs.js` |
| Documents | `frontend_code/src/pages/DocumentsPage.jsx` | `components/organisms/document-upload-dialog.jsx` | `services/documentsService.js`, `lib/api/index.js`, `lib/api/mappers/documents.js` |
| Calendar | `frontend_code/src/pages/CalendarPage.jsx` | `components/calendar/` | `lib/api/index.js`, `lib/api/mappers/calendar.js` |
| Reports | `frontend_code/src/pages/ReportsPage.jsx` | `components/features/reports/reports-client.jsx` | `services/reportsService.js`, `lib/api/mappers/reports.js` |

## Key Backend Files

| Area | Location |
|---|---|
| Dashboard selectors | `Agara/apps/dashboard/selectors.py` |
| Business alerts | `Agara/apps/dashboard/business_alerts.py` |
| Reports suite & PDF generation | `Agara/apps/dashboard/reports.py`, `Agara/apps/dashboard/report_generators.py` |
| Company settings | `Agara/apps/configuration/` |
| Core permissions & roles | `Agara/apps/core/permissions.py` (`IsStudioStaff`, `IsAdminOrClientReadOnly`, UserRole) |
| Clients & Communications | `Agara/apps/clients/` (`Client`, `ClientCommunication`, `IsStudioStaff`) |
| Projects, Timeline & Queries | `Agara/apps/projects/` (`Project`, `ClientQuery`, `ClientQueryComment`, activities) |
| BOQ | `Agara/apps/boq/` |
| Quotations | `Agara/apps/quotations/` |
| Materials catalog | `Agara/apps/materials/` |
| Designs | `Agara/apps/designs/` |
| Documents & Site Photos | `Agara/apps/documents/` (`Document`, `SITE_PHOTO`) |
| Calendar & Milestones | `Agara/apps/calendar/` |
| API routes | `Agara/config/api_urls.py` |

## Before Changing Code

1. Read the relevant `docs/*-integration.md` for the module you are touching.
2. Inspect existing frontend components — do not redesign integrated UIs.
3. Inspect backend selectors/serializers — do not add models without scope approval.
4. Run tests: `python manage.py test apps.<app>` and `npm run build` in `frontend_code/`.

## Seed Data

Demo data: `python manage.py seed_demo_data` (from `Agara/`)

Fixtures: `Agara/seed_data/` including `company_settings.json`
