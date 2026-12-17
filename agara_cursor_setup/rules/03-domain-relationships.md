---
description: Canonical Agara Architect domain relationships
globs:
  - "apps/**/models.py"
  - "apps/**/serializers.py"
  - "apps/**/services.py"
alwaysApply: true
---

# Domain Relationships

## Client → Project

No Tenant model. Single organization.

Client 1 → N Projects

Client does not authenticate.

## Project

Each Project belongs to exactly one Client.

Project may contain:

- project services (metadata tags)
- design files
- BOQ hierarchy
- quotations
- documents
- calendar events
- finance records (Invoice, Expense, Payment)
- site progress (progress_percent, ProjectMilestone)
- construction_metadata (JSONField)

Project fields (Current Implementation):

- `status`: planning, in_progress, on_hold, completed, cancelled
- Active project: planning OR in_progress
- `type`: optional string
- `progress_percent`: optional
- `construction_metadata`: JSONField
- **Excluded:** budget, spent, profit, healthScore

## Project Services

Admin-configurable catalog in `configuration`. Multiple services per project via assignment table. Metadata only — no BOQ/quotation behavior change.

## Finance (in `projects` app)

- Invoice, Expense, Payment belong to Project
- Quotation commercial amounts remain in `quotations`
- Expense.category is free-text; suggested values: labour, material, consultant, travel, other

## Site Progress (in `projects` app)

- `Project.progress_percent`
- `ProjectMilestone` with optional FK to `CalendarEvent`

## Design

Project 1 → N DesignFile

Design types: Floor Plan, 3D Render, Mood Board, CAD, Other

Design statuses: Draft, Under Review, Reviewed

Separate from Documents module.

## BOQ

Project → Floor/Area → Category → BOQ Item → Material (mandatory, exactly one)

BOQ item unit is independent from Material unit.

## Quotation

Project → Quotation → QuotationVersion → QuotationLineItem

Header statuses: Draft, Sent, Accepted, Rejected

Superseded applies to old QuotationVersion only (not quotation header).

Versions and line items are immutable.

## Calendar

Project 1 → N CalendarEvent

Event types: Site Visit, Milestone, Client Meeting

Upcoming events: next 30 days, active projects only.

## Documents

Every Document belongs to a Client. Project is optional.

If Project is set, `project.client_id` must equal `document.client_id`.

Types: Agreement, Contract, General, Other, Report

Statuses: Active, Archived

No organization-level documents.

Report uploads and generated report PDFs use Document type Report.

## Reports (no Django app)

Report data from selectors across domains. `/api/reports/` namespace. Generated PDFs via ReportLab → Cloudinary → Document.

## Explicit Exclusions

Do not create:

- ProjectTeam, ProjectMember, ClientUser, ClientPortal
- e-signature entities
- finance, site_progress, reports, tenant Django apps
