# Business Workflow Rules

Agara Architect — Admin-only workflows.

## Admin Login

Admin → email + password → DRF Token → Application Access

No signup. Clients do not log in.

## Client Workflow

Admin → Create Client → Validate → Save

Client soft delete blocked if any project exists (including soft-deleted projects).

Restore supported explicitly.

## Project Workflow

Admin → Select Client → Create Project → Validate → Save → Assign Project Services

Every Project must belong to a Client.

Status: planning, in_progress, on_hold, completed, cancelled

## Project Service Workflow

Admin → Select Project → Assign Services from configuration catalog

No project-team assignment.

## Design Workflow

Admin → Select Project → Select Design Type → Upload → Validate → Cloudinary → Save Metadata

Design statuses: Draft, Under Review, Reviewed

## BOQ Workflow

Admin → Project → Floor/Area → Category → BOQ Item → Material → Quantity → Rate → Validate → Save

Material mandatory. amount = quantity × rate. No tax/labour/margin at BOQ level.

## BOQ → Quotation Workflow

Admin → Select Project → Select BOQ items → Transaction:

1. Create Quotation (Draft)
2. Create QuotationVersion 1
3. Copy frozen BOQ snapshot to line items
4. Calculate totals
5. Commit

Rollback on failure.

## Manual Quotation Workflow

Admin → Select Project → Create Quotation → Version → Manual Line Items → Totals → Save

## Quotation Versioning

New revision → new immutable QuotationVersion.

Previous current version: is_superseded=True, is_current=False.

Superseded applies to QuotationVersion only — not header status.

Header: Draft, Sent, Accepted, Rejected

## Quotation PDF

ReportLab → specific QuotationVersion → Cloudinary URL on version

## Finance Workflow

Admin → Project → Create Invoice / Expense / Payment → Validate → Save

Expense.category free-text (suggest labour, material, consultant, travel, other)

Finance summary from selectors aggregating project finance records.

## Site Progress Workflow

Admin → Update Project.progress_percent → Create/update ProjectMilestone

Optional link milestone to CalendarEvent.

## Document Workflow

Admin → Select Client → Optional Project (must match client) → Upload → Cloudinary → Save

Types include Report for uploaded or generated report PDFs.

## Report Workflow

Admin → Select report type → Selector assembles data → ReportLab PDF → Cloudinary → Document (Report)

## Calendar Workflow

Admin → Project → Create Event (Site Visit, Milestone, Client Meeting)

Dashboard shows upcoming events for next 30 days on active projects.

## Soft Delete

Admin → Delete → Soft Delete → excluded from normal queries

Quotation versions and audit logs remain immutable.

## Audit

Services append audit records for important business actions.

## Future / Excluded Workflows

Team assignment, approvals, vendors, procurement, e-signature, client portal, Kanban backend, AI assistant, marketing CMS
