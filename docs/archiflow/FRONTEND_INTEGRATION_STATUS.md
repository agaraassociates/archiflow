# ArchiFlow — Frontend Integration & Client Architecture

## 1. Frontend Architecture & Routing Overview

The ArchiFlow frontend is located in [`agara_cursor_setup/frontend_code`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code). Built on React 19 and Vite 8, the application uses React Router v7 with three distinct layout layers:
1. **Public Marketing Layout** ([`MainLayout`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/layouts/MainLayout.jsx)): Public landing, project portfolio showcases, architectural services, journal, and contact forms.
2. **Authentication Layout** ([`AuthLayout`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/layouts/AuthLayout.jsx)): Minimalist centered cards for `/login`, `/signup`, and `/reset-password`.
3. **Enterprise Dashboard Layout** ([`DashboardLayout`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/components/templates/dashboard-layout.jsx)): Collapsible navigation sidebar, header with global search, notifications drawer, and user profile switcher wrapped inside [`ProtectedRoute`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/components/auth/ProtectedRoute.jsx).

---

## 2. Route Inventory & Component Hierarchy

| URL Route | Page Component | Layout / Guard | Primary Features & Backend Integrations |
|---|---|---|---|
| `/` | `HomePage` | `MainLayout` | Architectural firm marketing homepage |
| `/projects`, `/projects/:id` | `MarketingProjectsPage` | `MainLayout` | Public portfolio showcase |
| `/login` | `LoginPage` | `AuthLayout` | Token authentication & credential validation |
| `/reset-password` | `ResetPasswordPage` | `AuthLayout` | Token-based password reset confirm |
| `/dashboard` | `DashboardPage` | `ProtectedRoute` $\to$ `DashboardLayout` | Studio KPIs, project counts, recent queries |
| `/app/projects` | `ProjectsPage` | `ProtectedRoute` $\to$ `DashboardLayout` | Active, Completed, and Recycle Bin projects tabs |
| `/app/projects/new` | `NewProjectPage` | `ProtectedRoute` $\to$ `DashboardLayout` | Client picker, project budget, and schedule setup |
| `/app/projects/:id` | `ProjectDetailPage` | `ProtectedRoute` $\to$ `DashboardLayout` | Project tabs: Overview, BOQ, Quotations, Progress, Photos |
| `/app/projects/:id/designs` | `DesignLibraryPage` | `ProtectedRoute` $\to$ `DashboardLayout` | Architectural drawings & 3D renders |
| `/clients` | `ClientsPage` | `ProtectedRoute` $\to$ `DashboardLayout` | CRM client listing, create dialog, communications |
| `/clients/:id` | `ClientDetailPage` | `ProtectedRoute` $\to$ `DashboardLayout` | Client profile, project history, and contacts |
| `/boq` | `BoqListPage` | `ProtectedRoute` $\to$ `DashboardLayout` | Project BOQ list, Recycle Bin tab, total cost views |
| `/boq/:id` | `BoqDetailPage` | `ProtectedRoute` $\to$ `DashboardLayout` | Hierarchical floor/category/item editor & rate calc |
| `/quotations` | `QuotationsPage` | `ProtectedRoute` $\to$ `DashboardLayout` | Commercial quotations list & status badges |
| `/quotations/:id` | `QuotationDetailPage` | `ProtectedRoute` $\to$ `DashboardLayout` | Revisions, discount/tax editor, freeze, PDF export |
| `/materials` | `MaterialsPage` | `ProtectedRoute` $\to$ `DashboardLayout` | Standard construction material catalog & rates |
| `/site-progress` | `SiteProgressPage` | `ProtectedRoute` $\to$ `DashboardLayout` | Milestone timelines, percentage sliders, inspections |
| `/documents` | `DocumentsPage` | `ProtectedRoute` $\to$ `DashboardLayout` | Cloudinary file upload, category filters, Recycle Bin |
| `/team` | `TeamPage` | `ProtectedRoute` $\to$ `DashboardLayout` | User roster, role assignment, restrictions, tasks |
| `/calendar` | `CalendarPage` | `ProtectedRoute` $\to$ `DashboardLayout` | Project event scheduling & site milestone deadlines |
| `/finance` | `FinancePage` | `ProtectedRoute` $\to$ `DashboardLayout` | Invoices, expenses, payments, cash flow charts |
| `/reports` | `ReportsPage` | `ProtectedRoute` $\to$ `DashboardLayout` | Dynamic report types, project summaries, PDF export |
| `/settings` | `SettingsPage` | `ProtectedRoute` $\to$ `DashboardLayout` | Company legal details & terms (Founder only) |
| `/ai-assistant` | `AiAssistantPage` | `ProtectedRoute` $\to$ `DashboardLayout` | Natural language analytics (Planned UI shell) |

---

## 3. API Client & Data Mapper Architecture

To decouple backend snake_case database representations from React camelCase UI conventions, all API requests pass through a standardized pipeline:

```
[ UI Component ]  <-- camelCase Objects -->  [ Domain Service (src/services) ]
                                                            |
                                                     [ API Mapper (src/lib/api/mappers) ]
                                                            |
                                              <-- snake_case JSON Payloads -->
                                                            |
                                                 [ Axios Client (src/lib/api) ]
                                                            |
                                                 [ Django Backend API ]
```

### 3.1 Domain Services (`src/services/`)
- `authService.js`: Session management, token persistence, and profile verification.
- `projectsService.js`: Active projects, completed projects, restore, and permanent deletion.
- `boqService.js`: BOQ CRUD, hierarchical items, calculations, and Recycle Bin operations.
- `quotationsService.js`: Version drafting, discount/tax calculations, and version freezing.
- `reportsService.js`: Dynamic type discovery and canonical ReportLab PDF export.
- `teamService.js`: User roster queries, role assignment, restrictions, activation/deactivation.
- `documentsService.js`: Multipart Cloudinary file upload, download links, and Recycle Bin.
- `financeService.js`: Project invoices, expenses, payments, and financial summaries.

### 3.2 Data Mappers (`src/lib/api/mappers/`)
Mappers transform raw DRF responses into reliable frontend contracts, handling defaults and null safety:
- `mapApiProject(raw)`: Maps `project_code` $\to$ `code`, `is_deleted` $\to$ `isDeleted`, `progress_percentage` $\to$ `progress`.
- `mapApiBoq(raw)`: Retains `isDeleted`, `deletedAt`, and `deletedBy` for Recycle Bin views.
- `mapApiUser(raw)`: Extracts `role`, `restrictions`, and maps `is_active` to UI state flags.
- `mapApiReportType(raw)`: Maps backend dynamic report definitions to dialog options.

---

## 4. Completed Integration Milestones (Verified in Code)

### Milestone 1: BOQ Recycle Bin UI Integration
- **Implementation**: Added dedicated Recycle Bin tab to [`BoqListPage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/BoqListPage.jsx) and integrated client view in [`boq-client-view.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/components/organisms/boq-client-view.jsx).
- **APIs Connected**:
  - `GET /api/boq/deleted/`
  - `POST /api/boq/<id>/restore/`
  - `DELETE /api/boq/<id>/permanent/`
- **Result**: Soft-deleted BOQs are cleanly partitioned, can be restored in place, or permanently purged by Founders.

### Milestone 2: Team User Management UI Integration
- **Implementation**: Connected [`TeamPage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/TeamPage.jsx) directly to Django user management APIs, eliminating mock user fallbacks.
- **APIs Connected**:
  - `GET /api/auth/users/` (listing with search & role filter)
  - `POST /api/auth/users/` (create user with role & restriction keys)
  - `PATCH /api/auth/users/<pk>/` (update profile & permissions)
  - `POST /api/auth/users/<pk>/activate/` & `deactivate/` (status toggle dialog)
- **Result**: Full multi-role team provisioning with server-side RBAC enforcement.

### Milestone 3: Completed Projects Integration
- **Implementation**: Refined [`ProjectsPage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/ProjectsPage.jsx) to connect the "Completed" tab to the backend endpoint `GET /api/projects/completed/`.
- **Key Refinements**:
  - Active tab strictly requests `status != 'completed'` (`GET /api/projects/`).
  - Completed tab queries `GET /api/projects/completed/` backed by SQLite.
  - "Move to Completed" action dialog updates `status = "completed"` with validation.
  - Client users are isolated to their own completed projects.

### Milestone 4: Dynamic Report Types Integration & PDF Export Contract
- **Implementation**: Refactored [`ReportsPage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/ReportsPage.jsx) and [`report-export-dialog.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/components/organisms/report-export-dialog.jsx) to dynamically fetch supported report types from `GET /api/reports/types/`.
- **Canonical PDF Export Contract**:
  - Connected canonical endpoint: `POST /api/reports/<str:report_type>/generate-pdf/`.
  - Exported report types: `project_summary`, `boq_summary`, `financial_summary`, `client_portfolio`.
  - Preview-only report (`vendor_performance`): Disabled export in dialog with toast notification, preventing broken network calls.

---

## 5. Scope Boundaries: Live vs Local vs Preview

| Feature Area | Execution Context | Implementation State | Architecture & Storage |
|---|---|---|---|
| **Active & Completed Projects** | Full Stack | **Live API & SQLite DB** | Backend `apps.projects` with live REST endpoints |
| **Recycle Bin (Projects & BOQ)** | Full Stack | **Live API & SQLite DB** | Filtered by `is_deleted=True` in Django selectors |
| **Team User Management** | Full Stack | **Live API & SQLite DB** | Backed by `accounts_user` table & TokenAuth |
| **Dynamic Reports & PDF Export**| Full Stack | **Live API & ReportLab** | In-memory compilation via `generate-pdf/` |
| **Team Tasks Tab** | Frontend Client-Side | **Local React State Only** | Stored in component memory; backend task entity is out of scope |
| **Vendor Performance Tab** | Frontend Presentation | **Preview-Only UI** | Static charts; export disabled; Procurement backend is out of scope |
| **AI Assistant Page** | Frontend Presentation | **UI Shell / Planned** | Interface placeholder; agentic LLM backend planned for v2 |

