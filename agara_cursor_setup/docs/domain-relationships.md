# Domain Relationship Rules

Agara Architect — single organization, no Tenant model.

## Client → Project

- One Client can have multiple Projects
- Every Project belongs to exactly one Client
- Clients do not authenticate

## Project

A Project may contain:

- Project Services (metadata tags from configuration)
- Design files
- BOQ hierarchy
- Quotations
- Documents
- Calendar Events
- Finance: Invoice, Expense, Payment
- Site progress: progress_percent, ProjectMilestone

**Project fields (Current Implementation):**

- `status`: planning, in_progress, on_hold, completed, cancelled
- Active: planning OR in_progress
- Optional `type` (string)
- `progress_percent`
- `construction_metadata` (JSONField, schemaless)

**Excluded:** healthScore, budget, spent, profit, team fields

## Project Team

There is NO Project Team. Do not introduce ProjectTeam, ProjectMember, or staff assignment.

## Project Services

Admin-configurable catalog. Multiple services per project. Metadata only.

## Finance (projects app)

Invoice, Expense, Payment belong to Project.

Expense.category: free-text; suggested: labour, material, consultant, travel, other

## Site Progress (projects app)

Project.progress_percent and ProjectMilestone.

ProjectMilestone may optionally link to CalendarEvent.

## BOQ Hierarchy

Project → Floor/Area → Category → BOQ Item → Material (mandatory)

BOQ item unit independent from Material unit.

## Quotations

Project → Quotation → QuotationVersion → QuotationLineItem

Header statuses: Draft, Sent, Accepted, Rejected

Superseded on old QuotationVersion only when superseded by newer version.

Versions/lines immutable. BOQ price changes do not alter existing versions.

## Documents

Client required. Project optional.

If project set: project.client == document.client

Types: Agreement, Contract, General, Other, Report

Statuses: Active, Archived

No organization-level documents.

## Designs

Separate from Documents.

Types: Floor Plan, 3D Render, Mood Board, CAD, Other

Statuses: Draft, Under Review, Reviewed

## Calendar Events

Belong to Project. Types: Site Visit, Milestone, Client Meeting.

Upcoming events: next 30 days, active projects only.

## Dashboard (computed — no models)

Read-only aggregates via `GET /api/dashboard/`. See `docs/dashboard-integration.md`.

Business alerts derived from milestones, designs, quotations, invoices, calendar events, project status.

Approval queue derived from designs under_review and quotations sent (max 6).

## Settings (configuration app)

Singleton CompanySettings: name, email, phone. `GET/PATCH /api/settings/`.

See `docs/settings-integration.md`.

## Reports

No reports Django app. Data from selectors. PDFs stored as Document type Report.

## Client Authentication

Clients are not application users.
