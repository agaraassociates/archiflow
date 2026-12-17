# Agara Architect — Backend Architecture

Authoritative architecture reference for the current backend implementation.

ArchiFlow is prototype UI branding only.

## Backend Scope

| Item | Decision |
|---|---|
| Framework | Monolithic Django + Django REST Framework |
| Database | SQLite |
| API prefix | `/api/` only |
| Authentication | DRF TokenAuthentication, email + password |
| Users | One Admin; no signup; no client login |
| Organization | Single org; **no Tenant model** |
| File storage | Cloudinary (bytes) + SQLite (metadata) |
| PDF generation | ReportLab (quotations + reports) |

## Django Apps (13)

`core`, `accounts`, `audit`, `clients`, `projects`, `materials`, `boq`, `designs`, `documents`, `quotations`, `calendar`, `dashboard`, `configuration`

**Do not create:** `finance`, `site_progress`, `reports`, `tenant`

## Capability Placement

### Finance → `projects`

Models: Invoice, Expense, Payment

APIs under `/api/projects/{id}/invoices|expenses|payments/` and top-level resource routes.

Quotation commercial totals remain in `quotations`.

Expense.category: free-text; suggested values: labour, material, consultant, travel, other

### Site Progress → `projects`

- `Project.progress_percent`
- `ProjectMilestone` (optional FK to CalendarEvent)

### Reports → selectors + URL namespace

No `reports` Django app. Read logic in selectors/services. Routes under `/api/reports/`.

Generated PDFs: ReportLab → Cloudinary → Document (type Report)

## Layering

```
Request
  → DRF View/ViewSet (thin)
  → Serializer (validation)
  → Service (writes, transactions, audit, integrations)
  → Selector (reads, aggregations, reports, dashboard)
  → Model
  → SQLite / Cloudinary
  → Response
```

`integrations/cloudinary/` and `integrations/reportlab/` isolate vendor code.

## Domain Summary

```
Client 1 → N Project
Project → services, designs, BOQ, quotations, documents, events, finance, milestones
BOQ: Floor/Area → Category → Item → Material (required)
Quotation → Version → LineItem (immutable; Superseded on old version only)
Document: Client required; Project optional; client/project consistency
```

## Project Model (Current Implementation)

**Included:** name, client, status, dates, optional `type`, `progress_percent`, `construction_metadata` (JSONField)

**Status values:** planning, in_progress, on_hold, completed, cancelled

**Active:** planning OR in_progress

**Excluded:** healthScore, budget, spent, profit

## Dashboard (read-only app)

No business models.

**Top-level aggregates:** Total Clients, Total Projects, Active Projects, Completed Projects, Active BOQ Value.

**Extended KPIs** (`kpis` in API response):

- `active_projects`, `pending_approvals`, `revenue`, `execution_percent`, `approvals_percent`
- `approval_queue` — max 6 from designs under_review + quotations sent
- `business_alerts` — 6 supported types (see `business_alerts.py`)
- `upcoming_events` — next 30 days, active projects only

Selectors: `Agara/apps/dashboard/selectors.py`

Frontend: `docs/dashboard-integration.md`

## Settings (configuration app)

Singleton `CompanySettings` (`name`, `email`, `phone`). `GET/PATCH /api/settings/`.

Frontend: `docs/settings-integration.md`

## Soft Delete & Audit

Soft delete on business entities. Restore clients/projects where supported.

Client delete blocked if any project exists (including soft-deleted).

Immutable: AuditLog, QuotationVersion, QuotationLineItem

Audit append-only from services.

## Future / Excluded Features

Team, approvals, vendors, procurement, Kanban backend, client login, JWT/OAuth, AI backend, marketing backend, signup, Tenant, separate finance/site_progress/reports/tenant apps

## Related Documentation

- `HANDOFF.md` — AI agent entry point and integration index
- `docs/frontend-backend-integration.md` — per-route mock vs API status
- `docs/dashboard-integration.md` — Dashboard UI ↔ API mapping
- `docs/settings-integration.md` — Settings UI ↔ API mapping
- `docs/api-field-mappings.md` — quick field reference
- `docs/api-architecture.md` — Required APIs
- `docs/domain-relationships.md` — entity rules
- `docs/database-architecture.md` — constraints and indexing
- `docs/workflows.md` — business flows
- `rules/16-project-scope.md` — binding scope summary
