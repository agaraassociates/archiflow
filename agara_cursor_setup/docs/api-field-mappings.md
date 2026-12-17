# API Field Mappings — Quick Reference

Frontend ↔ backend field names for integrated modules.

## Auth — `GET /api/auth/me/`

| Backend | Frontend (`mapApiUser`) | Used in UI |
|---|---|---|
| `id` | `id` | Session |
| `email` | `email` | — |
| `first_name` + `last_name` | `name` | Dashboard welcome, Settings profile name |
| `is_staff` | `isStaff` | — |
| `is_superuser` | `isSuperuser` | — |

No role, avatar, or profile PATCH on User model.

## Settings (Studio Profile) — `GET/PATCH /api/settings/`

| Backend | Frontend (`mapCompanySettings`) | PATCH body (`mapCompanySettingsToApi`) |
|---|---|---|
| `name` | `studioName` | `name` |
| `email` | `email` | `email` |
| `phone` | `phone` | `phone` |
| `id` | — (read-only) | — |
| `created_at` | — | — |
| `updated_at` | — | — |

Response wrapper: `{ "success": true, "settings": { ... } }`

## Dashboard — `GET /api/dashboard/`

Response wrapper: `{ "success": true, "dashboard": { ... } }`

### Top-level (backward compatible)

| Backend | Frontend usage |
|---|---|
| `total_clients` | Not shown on Dashboard UI |
| `total_projects` | Not shown on Dashboard UI |
| `active_projects` | Fallback in `mapDashboardKpis` |
| `completed_projects` | Not shown on Dashboard UI |
| `active_boq_value` | Not shown on Dashboard UI |
| `upcoming_events` | Serialized calendar events (not primary Dashboard cards) |

### `kpis` object → `mapDashboardKpis()`

| Backend | Frontend key | UI location |
|---|---|---|
| `active_projects` | `runningProjects` | Welcome bar — Active |
| `pending_approvals` | `pendingApprovals` | Welcome bar — Pending |
| `revenue` | `revenue` | Welcome bar — Revenue (formatted ₹XL) |
| `execution_percent` | `executionPercent` | Progress pill — Execution |
| `approvals_percent` | `approvalsPercent` | Progress pill — Approvals |

### `approval_queue[]` → `mapApprovalQueue()`

| Backend | Frontend key |
|---|---|
| `id` | `id` |
| `title` | `title` |
| `description` | `description` |
| `project_name` | `projectName` |
| `priority` | `priority` |
| `action_label` | `actionLabel` |
| `href` | `href` |

### `business_alerts[]` → `mapBusinessAlerts()`

| Backend | Frontend key |
|---|---|
| `id` | `id` |
| `type` | `type` |
| `title` | `title` |
| `description` | `description` |
| `project.name` | `projectName` |
| `due_at` | `dueAt` |
| `severity` | `severity` |
| `href` | `href` |
| `source_type` | `sourceType` |
| `source_id` | `sourceId` |
| `project` | `project` |

## Dashboard KPI Backend Calculations

| KPI | Calculation |
|---|---|
| `active_projects` | Count projects where `status` in (`planning`, `in_progress`) |
| `pending_approvals` | Count designs `under_review` + quotations `sent` on active projects |
| `revenue` | Sum `paid_amount` from finance summary across all non-deleted projects |
| `execution_percent` | Average `progress_percent` for `in_progress` projects (nulls excluded) |
| `approvals_percent` | `min(100, pending_approvals × 10)` |

Source: `Agara/apps/dashboard/selectors.py`

## UI-Only Placeholders (No API Field)

File: `frontend_code/src/lib/dashboard/ui-placeholders.js`

| Placeholder | Default | UI use |
|---|---|---|
| `design` | 35 | Dashboard progress pill |
| `onBudget` | 92 | Dashboard progress pill |
| `onTrack` | 87 | Hero On-Track badge and ring |
| Weather object | Mumbai / 31°C | Hero weather block |
| `DASHBOARD_UI_USER_ROLE` | from `CURRENT_USER.role` | Hero role text |

## Documents — `GET/POST /api/documents/`, `PATCH /api/documents/:id/`

Response wrapper: `{ "success": true, "data": [ ... ] }` / `{ "success": true, "document": { ... } }`

| Backend | Frontend (`mapApiDocument`) | UI Location / Usage |
|---|---|---|
| `id` | `id` | Card key, detail lookup |
| `name` | `name` | Document title in card header |
| `type` (`document_type`) | `type`, `documentType` | Badge in card meta |
| `status` | `status` | Document status |
| `projectId` (`project_id`) | `projectId` | Project scoping |
| `projectName` (`project.name`) | `projectName` | Subheading in card |
| `clientId` (`client_id`) | `clientId` | Client scoping |
| `size` (`format_file_size(file_size)`) | `size` | Card meta (e.g., "2 KB", "316 B") |
| `uploadedBy` (`uploaded_by`) | `uploadedBy` | Card meta / uploader credit |
| `createdAt` (`created_at`) | `createdAt` | ISO timestamp |
| `updatedAt` (`updated_at`) | `updatedAt` | Formatted date (YYYY-MM-DD) in card meta |
| `fileUrl` (`secure_url`) | `fileUrl` | **Open Document** action (`<a href={doc.fileUrl} target="_blank">`) |

## Clients — `GET/POST /api/clients/`, `GET/PATCH/DELETE /api/clients/:id/`

Response wrapper: `{ "success": true, "data": [ ... ] }` / `{ "success": true, "data": { ... } }`

| Backend | Frontend (`mapApiClient`) | UI Location / Usage |
|---|---|---|
| `id` | `id` | Card key, route parameter `/clients/:id` |
| `name` | `name` | Client name header, card title |
| `email` | `email` | Contact item |
| `phone` | `phone` | Contact item |
| `company` | `company` | Subheading / profile company |
| `gstin` | `gstin` | Business tax ID |
| `city` | `city` | Location tag in contact list |
| `type` | `type` | Client type badge (e.g., "Residential", "Commercial") |
| `notes` | `notes` | Profile card notes |
| `projectCount` | `projectCount` | Stat card: Total Projects (calculated from DB) |
| `activeProjects` | `activeProjects` | Stat card: Active Projects (calculated from DB) |
| `totalRevenue` | `totalRevenue` | Stat card: Total Revenue (calculated from paid Invoices/Payments) |
| `lastContact` | `lastContact` | Last contact date |
| `createdAt` | `createdAt` | ISO timestamp |
| `updatedAt` | `updatedAt` | ISO timestamp |

## Projects — `GET/POST /api/projects/`, `GET/PATCH/DELETE /api/projects/:id/`

Response wrapper: `{ "success": true, "count": N, "data": [ ... ] }` / `{ "success": true, "data": { ... } }`

| Backend (`ProjectSerializer`) | Frontend (`mapApiProject`) | UI Location / Usage | Notes / Calculations |
|---|---|---|---|
| `id` | `id` | Route parameter `/app/projects/:id`, key | Numeric project ID |
| `name` | `name` | Card header, detail page title | Project name |
| `clientName` (`client.name`) | `clientName` | Card meta, detail meta bar | Client full name |
| `clientId` (`client.id`) | `clientId` | Detail links, client filtering | Client foreign key ID |
| `status` | `status` | `<StatusChip status={status} />` | Serializer: `planning`, `in_progress`, `on_hold`, `completed`, `cancelled` |
| `type` | `type`, `projectType` | Card subtitle, overview scope | Project classification (e.g. `residential`, `commercial`) |
| `progress` (`progress_percent`) | `progress` | Card progress bar, progress meter | Percentage 0–100 (nulls default to 0) |
| `budget` | `budget` | Card budget value, Financial Snapshot | Number in rupees |
| `location` | `location` | Card location item, detail meta bar | Street/site address |
| `city` | `city` | Location tag in card / detail meta | City name |
| `serviceTypes` | `serviceTypes` | Card badge row, scope summary | Array of service keys (e.g. `architecture`, `construction`) |
| `description` | `description` | Detail page header subtitle, Requirements | Project brief/scope text |
| `startDate` | `startDate` | Planning timeline, Overview dates | ISO date string YYYY-MM-DD |
| `expectedCompletion` | `expectedCompletion` | Detail meta bar, Requirements | ISO date string YYYY-MM-DD |
| `team` | `team` | Timeline activities, schedule assignees | Array of assigned team member names |
| `constructionDetails` | `constructionDetails` | `<ConstructionDetailsPanel />` | Package specs, builtUpArea, agreement details |
| `createdAt` | `createdAt` | Timeline created event | ISO timestamp |

### Project Creation — `POST /api/projects/` (`ProjectCreationWizard`)

Used by `/app/projects/new` (`frontend_code/src/components/organisms/project-creation-wizard.jsx`).

#### Request Payload Contract

The backend creation contract in `ProjectCreateSerializer` (`Agara/apps/projects/serializers.py`) remains unchanged. It natively resolves client associations via `client_id` (or `clientId`) and falls back to `clientName` / `client_name`:

| Payload Field | Type | Wizard Mode / Source | Serializer Handling (`ProjectCreateSerializer.to_internal_value`) |
|---|---|---|---|
| `name` | string | Step 1 (Project Name) | Project name (`name` field) |
| `clientId` | number | **Existing Client Mode** (`ClientPicker`) | Directly mapped to `client_id` FK (links existing `Client`) |
| `clientName` | string | **New Client Mode** (`ClientPicker`) | Used when `clientId` is omitted; matches existing client by name or auto-creates new `Client` |
| `type` | string | Step 1 (Project Type) | Project type (`residential`, `commercial`, etc.) |
| `location` | string | Step 1 (Site Address) | Packed into `construction_metadata.location` |
| `description` | string | Step 1 (Description, optional) | Packed into `construction_metadata.description` |
| `serviceTypes` | array | Step 2 (Selected Services) | Packed into `construction_metadata.serviceTypes` |
| `constructionDetails` | object | Step 3 (when construction selected) | Packed into `construction_metadata.constructionDetails` (`package`, `builtUpArea`, `agreementNumber`, `agreementDate`, `advanceAmount`, `remarks`) |

#### Wizard Behavior & Validation
- **Phone Number**: Step 1 does **not** ask for a phone number. Removed to align with project creation contract.
- **Client Selection**:
  - Existing mode requires a valid selected `clientId` (dropdown populated via `ClientPicker` / `GET /api/clients/`).
  - New mode requires a non-empty `newClientName`.
  - Empty client selection or empty new client name blocks navigation.
- **Review Step (Step 4)**: Uses `resolveClientDisplayName(clientMode, clientId, newClientName)` to display human-readable client name, never displaying numeric database IDs.
- **Creation Response**: Responds with `{ "success": true, "data": { "id": <id>, ... } }`.
- **Navigation**: Frontend displays a success toast and redirects immediately to `/app/projects/:id`.

#### Verification
- **Automated Verification**: 87 backend unit/API tests passed (`apps.projects`, `apps.clients`), frontend lint passed (0 errors), and production Vite build passed.
- **Manual Browser Acceptance**: Automated tests passed; browser interaction: MANUAL VERIFICATION PENDING.

## Mapper File Locations

| Module | File |
|---|---|
| Auth | `lib/api/mappers/auth.js` |
| Settings | `lib/api/mappers/settings.js` |
| Dashboard | `lib/api/mappers/dashboard.js` (re-exports `mapCompanySettings` from settings mapper) |
| Documents | `lib/api/mappers/documents.js` |
| Clients | `lib/api/mappers/clients.js` |
| Projects | `lib/api/mappers/projects.js` |

## HTTP Client

| Method | Helper | File |
|---|---|---|
| GET | `apiGet` | `lib/api/client.js` |
| POST | `apiPost` | `lib/api/client.js` |
| PATCH | `apiPatch` | `lib/api/client.js` |
| DELETE | `apiDelete` | `lib/api/client.js` |

Auth header: `Authorization: Token <token>`

Base URL: `import.meta.env.VITE_API_URL`


