# Frontend ↔ Backend Integration Status

Per-route data source for the ArchiFlow prototype (`frontend_code/`).

**Principle:** Frontend mock/code is the UI reference. Backend `/api/` is the business data source where integrated.

Last aligned with: Dashboard + Settings (Studio Profile) integration.

## Authentication

| Route | Page | Data source | API |
|---|---|---|---|
| `/login` | `LoginPage.jsx` | **API** | `POST /api/auth/login/` |
| `/signup` | `SignupPage.jsx` | Mock UI only | **No backend** — excluded |

Session: DRF token in `localStorage` (`lib/auth/session.js`). Header: `Authorization: Token <key>`.

## Protected Workspace Routes

| Route | Page | Data source | Notes |
|---|---|---|---|
| `/dashboard` | `DashboardPage.jsx` | **API** | See `docs/dashboard-integration.md` |
| `/settings` | `SettingsPage.jsx` | **API wired** | Studio Profile only — see `docs/settings-integration.md` |
| `/app/projects` | `ProjectsPage.jsx` | **API wired** | Live portfolio list (`GET /api/projects/`) with project cards, progress bars, and budget formatting. Status filter UI is not implemented. Browser interaction: **MANUAL VERIFICATION PENDING**. |
| `/app/projects/new` | `NewProjectPage.jsx` | **API wired** | `ProjectCreationWizard` submits to `POST /api/projects/`. Step 1 integrates `ClientPicker`: existing client mode submits `clientId`, new client mode submits `clientName` (preserving backend auto-creation). Step 1 phone number removed. Review step resolves client display name. Creation redirects to `/app/projects/:id`. Automated tests passed (87 backend tests, lint, build); browser interaction: **MANUAL VERIFICATION PENDING**. |
| `/app/projects/:id` | `ProjectDetailPage.jsx` | **API wired** | Live project detail (`GET /api/projects/:id/`), financial summary, progress, milestones, BOQs, quotations, invoices, documents, and designs. Planning schedule table and notes are local UI placeholders. Browser interaction: **MANUAL VERIFICATION PENDING**. |
| `/clients` | `ClientsPage.jsx` | **API wired** | Live client portfolio list (`GET /api/clients/`) with dynamic project & revenue metrics. Browser interaction: **MANUAL VERIFICATION PENDING**. |
| `/clients/:id` | `ClientDetailPage.jsx` | **API wired** | Live client detail (`GET /api/clients/:id/`), linked projects, and quotations. Communications section is a scoped UI-only placeholder. Browser interaction: **MANUAL VERIFICATION PENDING**. |
| `/design-studio` | `DesignStudioPage.jsx`, `DesignLibraryPage.jsx`, `DesignFolderPage.jsx` | **API wired** | Live design portfolio list (`GET /api/designs/`), category filtering, Cloudinary asset URLs (`secure_url`), project design views (`GET /api/projects/:id/designs/`), and design uploads (`POST /api/designs/`). Virtual folder structure organized by project and design category. Browser interaction: **MANUAL VERIFICATION PENDING**. |
| `/boq` | `BoqListPage.jsx` | **API wired** | Live BOQ portfolio list (`GET /api/boq/`) with project and status badges (`BoqClientView`). Browser interaction: **MANUAL VERIFICATION PENDING**. |
| `/boq/new` | `BoqNewPage.jsx` | **API wired** | Quantity takeoff wizard (`BoqWizardClient`) compiles specification items and submits to `POST /api/boq/`. Formula estimation runs client-side before submission. Browser interaction: **MANUAL VERIFICATION PENDING**. |
| `/boq/:id` | `BoqDetailPage.jsx` | **API wired** | Live BOQ detail (`GET /api/boq/:id/`), item status toggling (`PATCH /api/boq/items/:id/`), and category/floor breakdowns. Also wired in Project Detail BOQ tab (`GET /api/projects/:id/boq/`). Browser interaction: **MANUAL VERIFICATION PENDING**. |
| `/quotations` | `QuotationsPage.jsx` | **API wired** | Live quotations portfolio list (`GET /api/quotations/`) with client and project resolution (`QuotationsClientView`). Browser interaction: **MANUAL VERIFICATION PENDING**. |
| `/quotations/:id` | `QuotationDetailPage.jsx` | **API wired** | Live quotation detail (`GET /api/quotations/:id/`), version history (`GET /api/quotations/:id/versions/`), status transitions (`PATCH /api/quotations/:id/`), and PDF generation action (`POST /api/quotations/versions/:id/generate-pdf/`). Includes fallback slug resolver for legacy navigation. Browser interaction: **MANUAL VERIFICATION PENDING**. |
| `/materials` | `MaterialsPage.jsx` | **API wired (Hybrid)** | Live catalog items, categories, and subcategories via `materialsService.fetchMaterials()` (`GET /api/materials/`, `GET /api/materials/categories/`, `GET /api/materials/subcategories/`). Augmented with rich frontend visual metadata (`material-library-data.js` swatches/textures). Resilient offline fallback to local catalog. Browser interaction: **MANUAL VERIFICATION PENDING**. |
| `/site-progress` | `SiteProgressPage.jsx` | **API wired** | Live milestone progress and tracking (`GET /api/projects/:id/milestones/`, `GET /api/projects/:id/progress/`). Browser interaction: **MANUAL VERIFICATION PENDING**. |
| `/documents` | `DocumentsPage.jsx` | **API wired** | Live portfolio documents (`GET/POST /api/documents/`), Open document action via backend `fileUrl`, and Upload Document modal dialog (`DocumentUploadDialog`). See `docs/documents-integration.md`. Browser modal interactions: **MANUAL VERIFICATION PENDING**. |
| `/calendar` | `CalendarPage.jsx` | **API wired** | Live event list and creation (`GET/POST /api/calendar/events/`, `GET /api/calendar/upcoming/`) synchronized with project milestones (`GET /api/projects/:id/milestones/`). `lib/calendar-events.js` serves as offline fallback. Browser interaction: **MANUAL VERIFICATION PENDING**. |
| `/finance` | `FinancePage.jsx` | **API wired** | Live studio financial overview aggregating invoices, expenses, and payments (`GET /api/invoices/`, `GET /api/expenses/`, `GET /api/payments/`). Local mock data used only as offline fallback. |
| `/reports` | `ReportsPage.jsx` | **API (Primary Endpoints)** | Interactive analytics dashboard (`reports-client.jsx`, `reportsService.js`) powered by live `GET /api/projects/`, `GET /api/invoices/`, `GET /api/expenses/`, and `GET /api/materials/`. Vendor Performance tab uses mock data (`vendorQuotes` in `lib/mock/data.js`) as procurement is out of Project Scope. Export button triggers client-side toast only (does not generate or download PDF). Backend `/api/reports/` summary and ReportLab PDF endpoints exist but are not consumed by frontend. See `docs/reports-integration.md`. |
| `/team` | `TeamPage.jsx` | Mock | `lib/store/team-store.js` — **no backend** |
| `/approvals` | `ApprovalsPage.jsx` | Mock | **no backend workflow** |
| `/vendors` | `VendorsPage.jsx` | Mock | **excluded from backend scope** |
| `/procurement` | `ProcurementPage.jsx` | Mock | **excluded from backend scope** |
| `/ai-assistant` | `AiAssistantPage.jsx` | Mock | **no AI backend** |

### Project Creation Wizard Integration (`/app/projects/new`)

`ProjectCreationWizard` (`frontend_code/src/components/organisms/project-creation-wizard.jsx`) implements the creation flow wired to `POST /api/projects/`.

1. **Client Selection Modes**:
   - **Existing Client Mode**: Uses `ClientPicker` (`components/molecules/client-picker.jsx`). Loads existing clients via store / `GET /api/clients/` and submits `{ clientId: Number(clientId) }`. Mapped by `ProjectCreateSerializer` directly to `client_id` foreign key.
   - **Add New Client Mode**: Toggles to text input and submits `{ clientName: newClientName.trim() }`. Backend matches existing client by name or auto-creates a new `Client` record.
2. **Phone Number Removal**:
   - Phone number input removed from Step 1, validation, and Review step to align with project creation contract.
3. **Step 1 Validation**:
   - Requires `projectName.trim() !== ""`, `projectType !== ""`, `siteAddress.trim() !== ""`, and `isClientValid()`.
   - `isClientValid()` requires non-empty `clientId` in existing mode, and non-empty `newClientName.trim()` in new mode.
   - Missing required fields block wizard navigation to Step 2.
4. **Metadata Packing**:
   - `location` (site address), `description`, `serviceTypes`, and `constructionDetails` (package, builtUpArea, agreementNumber, agreementDate, advanceAmount, remarks) are packed into `construction_metadata` by `ProjectCreateSerializer.to_internal_value`.
5. **Review Step (Step 4)**:
   - Uses `resolveClientDisplayName(clientMode, clientId, newClientName)` to display the resolved client name, never displaying numeric database IDs.
6. **Creation Response & Navigation**:
   - Backend responds with `{ success: true, data: { id: <id>, ... } }`.
   - Frontend toasts success and navigates immediately to `/app/projects/:id`.
7. **Verification**:
   - **Automated Verification**: 87 backend project & client tests passed (`apps.projects`, `apps.clients`), frontend lint passed (0 errors), and production build passed.
   - **Manual Browser Verification**: Automated tests passed; browser interaction: MANUAL VERIFICATION PENDING.

## Marketing Routes (Public)

| Route | Data source | Notes |
|---|---|---|
| `/`, `/projects`, `/services`, `/about`, `/journal`, `/contact` | Static/marketing content | No marketing backend |

## Frontend API Client (`lib/api/index.js`)

Currently exported and used:

| Function | Endpoint | Used by |
|---|---|---|
| `login` | `POST /api/auth/login/` | LoginPage |
| `logout` | `POST /api/auth/logout/` | App header |
| `getMe` | `GET /api/auth/me/` | DashboardPage, SettingsForm |
| `getDashboard` | `GET /api/dashboard/` | DashboardPage |
| `getSettings` | `GET /api/settings/` | DashboardPage, SettingsForm |
| `updateSettings` | `PATCH /api/settings/` | SettingsForm |
| `getDocuments` | `GET /api/documents/` | DocumentsPage, ProjectDocumentsTab (via `fetchDocuments`) |
| `createDocument` | `POST /api/documents/` | DocumentUploadDialog (via `uploadDocument`) |
| `updateDocument` | `PATCH /api/documents/:id/` | documentsService (`updateDocumentRecord`) — helper exported; UI controls not connected (scope-dependent feature gap) |
| `deleteDocument` | `DELETE /api/documents/:id/` | documentsService (`deleteDocumentRecord`) — helper exported; UI controls not connected (scope-dependent feature gap) |
| `getProjects` | `GET /api/projects/` | ProjectsPage, DocumentUploadDialog, ProjectTabPanels, ClientDetailPage, reportsService |
| `getProjectById` | `GET /api/projects/:id/` | ProjectDetailPage, DesignLibraryPage, DesignFolderPage |
| `createProject` | `POST /api/projects/` | ProjectCreationWizard (`/app/projects/new`) |
| `updateProject` | `PATCH /api/projects/:id/` | ProjectDetailPage (Start Project action) |
| `deleteProject` | `DELETE /api/projects/:id/` | Helper available in `lib/api` |
| `restoreProject` | `POST /api/projects/:id/restore/` | Helper available in `lib/api` |
| `getClients` | `GET /api/clients/` | ClientsPage, DocumentUploadDialog |
| `getClientById` | `GET /api/clients/:id/` | ClientDetailPage |
| `createClient` | `POST /api/clients/` | Helper available in `lib/api` |
| `updateClient` | `PATCH /api/clients/:id/` | Helper available in `lib/api` |
| `deleteClient` | `DELETE /api/clients/:id/` | Helper available in `lib/api` |
| `getInvoices` | `GET /api/invoices/` | reportsService (`fetchStudioReportsData`), finance helpers |
| `getExpenses` | `GET /api/expenses/` | reportsService (`fetchStudioReportsData`), finance helpers |
| `getMaterials` | `GET /api/materials/` | reportsService (`fetchStudioReportsData`), materialsService (`fetchMaterials`) |
| `getMaterialCategories` | `GET /api/materials/categories/` | materialsService (`fetchCategories`) |
| `getMaterialSubcategories` | `GET /api/materials/subcategories/` | materialsService (`fetchSubcategories`) |
| `getBoqs` | `GET /api/boq/` | BoqListPage (`BoqClientView`) |
| `getBoqById` | `GET /api/boq/:id/` | BoqDetailPage |
| `createBoq` | `POST /api/boq/` | BoqWizardClient (`BoqNewPage`) |
| `updateBoqItem` | `PATCH /api/boq/items/:id/` | BoqDetailPage (item status update) |
| `getBoqsByProjectId` | `GET /api/projects/:id/boq/` | ProjectDetailPage (BOQ tab) |
| `getQuotations` | `GET /api/quotations/` | QuotationsPage (`QuotationsClientView`), ProjectDetailPage |
| `getClientQuotations` | `GET /api/quotations/?client_id=` | ClientDetailPage (Quotations tab) |
| `getQuotationById` | `GET /api/quotations/:id/` | QuotationDetailPage |
| `updateQuotation` | `PATCH /api/quotations/:id/` | QuotationDetailActions (status change) |
| `getQuotationVersions` | `GET /api/quotations/:id/versions/` | QuotationDetailPage (version history) |
| `generateQuotationPdf` | `POST /api/quotations/versions/:id/generate-pdf/` | QuotationDetailActions (PDF generation) |
| `getDesigns` | `GET /api/designs/` | DesignStudioPage, DesignLibraryPage |
| `getProjectDesigns` | `GET /api/projects/:id/designs/` | DesignFolderPage, ProjectDetailPage (Designs tab) |
| `getDesignById` | `GET /api/designs/:id/` | Design detail views |
| `createDesign` | `POST /api/designs/` | Design upload actions |
| `getCalendarEvents` | `GET /api/calendar/events/` | CalendarPage |
| `getUpcomingCalendarEvents` | `GET /api/calendar/upcoming/` | CalendarPage, Dashboard upcoming events |
| `createCalendarEvent` | `POST /api/calendar/events/` | CalendarPage (Add Event action) |
| `getProjectMilestones` | `GET /api/projects/:id/milestones/` | CalendarPage, ProjectDetailPage (Planning tab) |

## Mock Data Locations

| Path | Purpose |
|---|---|
| `lib/mock/dashboard.js` | Mock dashboard — offline fallback for dashboardService, calendar-events |
| `lib/mock/data.js` | Finance, procurement/vendors mocks (used by ReportsPage Vendor Performance tab) |
| `lib/mock/activities.js` | Tasks, site visits |
| `lib/store/project-store.js` | Projects, milestones (offline fallback in reportsService) |
| `lib/store/team-store.js` | Team members, tasks; legacy studio settings (Settings page no longer uses studio snapshot) |
| `lib/constants.js` | `CURRENT_USER`, `CURRENT_STUDIO` — UI fallbacks |

## Integration Rules for New Modules

1. Preserve existing page layout and components.
2. Add GET/PATCH mappers in `lib/api/mappers/` (not dashboard-specific unless dashboard-only).
3. Load required API first; optional APIs (auth, settings) may fail independently where documented.
4. Keep excluded prototype sections as UI-only placeholders with toast actions.
5. Do not use `rules/` or `docs/` to invent fields not in backend serializers.
