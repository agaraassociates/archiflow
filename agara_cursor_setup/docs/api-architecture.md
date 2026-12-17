# API Architecture Rules

Agara Architect REST API. Base path: **`/api/`** only.

## Access

All application APIs are Admin-only.

Clients do not have web, application, or API access.

## Authentication

- POST `/api/auth/login/` — email + password → DRF token
- POST `/api/auth/logout/`
- GET `/api/auth/me/`

Header: `Authorization: Token <key>`

Do not introduce JWT, OAuth, social auth, client auth, or API-key auth.

No public signup endpoint.

## API Layer

URL → View/ViewSet → Authentication → Permission → Serializer → Service/Selector → ORM → SQLite

## Required APIs

### Clients

- `/api/clients/` — list, create
- `/api/clients/{id}/` — retrieve, update, soft delete, restore

### Projects

- `/api/projects/` — list, create
- `/api/projects/{id}/` — retrieve, update, soft delete, restore
- `/api/projects/{id}/services/` — assign project services

### Materials

- `/api/materials/`, `/api/material-categories/`

### BOQ

- `/api/projects/{id}/boq/floors/`
- `/api/boq/floors/{id}/categories/`
- `/api/boq/categories/{id}/items/`
- `/api/boq/items/{id}/`

### Designs

- `/api/designs/` (project-scoped CRUD, upload)

### Documents

- `/api/documents/` (client required; project optional)

### Quotations

- `/api/quotations/`
- `/api/quotations/{id}/versions/`
- `/api/quotations/versions/{id}/line-items/`
- `/api/quotations/versions/{id}/generate-pdf/`

### Calendar

- `/api/events/` (project-scoped)

### Finance (projects domain)

- `/api/projects/{id}/invoices/`, `/api/projects/{id}/expenses/`, `/api/projects/{id}/payments/`
- `/api/projects/{id}/finance-summary/`
- `/api/invoices/`, `/api/expenses/`, `/api/payments/`

### Site Progress (projects domain)

- `/api/projects/{id}/progress/`
- `/api/projects/{id}/milestones/`, `/api/milestones/`

### Dashboard

- `GET /api/dashboard/` — aggregates, KPIs, business alerts, approval queue, upcoming events (30 days, active projects)

Response includes:

- Top-level: `total_clients`, `total_projects`, `active_projects`, `completed_projects`, `active_boq_value`
- `kpis`: `active_projects`, `pending_approvals`, `revenue`, `execution_percent`, `approvals_percent`
- `approval_queue`: max 6 items (designs under_review, then quotations sent)
- `business_alerts`: types `deadline`, `approval`, `site_visit`, `project_status`, `payment`, `calendar`
- `upcoming_events`: calendar events

See `docs/dashboard-integration.md` and `docs/api-field-mappings.md`.

### Settings & Audit

- `GET/PATCH /api/settings/` — CompanySettings singleton (`name`, `email`, `phone`)
- `/api/audit-logs/`

See `docs/settings-integration.md`.

### Reports (no Django app)

- `/api/reports/types/`
- `/api/reports/project-summary/`
- `/api/reports/boq-summary/`
- `/api/reports/financial-summary/`
- `/api/reports/client-portfolio/`
- `/api/reports/{type}/generate-pdf/`

## BOQ API

BOQ Item creation MUST require Material.

## Quotations API

Versions and line items are immutable. Superseded flag on old QuotationVersion only.

## Future / Excluded Endpoints

No endpoints for: team, approvals, vendors, procurement, client portal, signup, AI, marketing CMS.
