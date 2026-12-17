# Database Architecture Rules

Agara Architect uses **SQLite** for Current Implementation.

## Source of Truth

Once implemented, models, migrations, constraints, foreign keys, and indexes in the repository are authoritative.

Until backend exists, follow `docs/backend-architecture.md` and `rules/16-project-scope.md`.

## Logical Relationships

Client → Project (no Tenant)

Project → Project Services, BOQ, Quotations, Documents, Calendar Events, Invoice, Expense, Payment, ProjectMilestone

BOQ → Floor/Area → Category → BOQ Item → Material (non-null)

Quotation → Quotation Version → Quotation Line Item

Document → Client (required); Project (optional; must match client)

ProjectMilestone → optional CalendarEvent FK

## Project Fields

**Included:** status, optional type, progress_percent, construction_metadata (JSONField)

**Excluded:** healthScore, budget, spent, profit

**Status:** planning, in_progress, on_hold, completed, cancelled

## Mandatory BOQ Material

BOQ Item Material must be non-null. Enforce at validation and database level.

Material hard delete blocked if referenced.

## Financial Data

DecimalField for money. Never float for financial values.

BOQ: quantity × rate = amount (no tax/labour/margin at BOQ level)

Quotation: line totals, discount, tax on quotation version

## Transactions

Use atomic transactions for BOQ→Quotation, quotation versioning, multi-record finance updates.

## Indexing

Review: client_id, project_id, project status, BOQ hierarchy FKs, quotation project/status, event project/date, soft-delete filters.

## Soft Delete

Business records soft-deleted. Normal queries exclude deleted.

Client delete blocked if any project exists (including soft-deleted).

Immutable: AuditLog, QuotationVersion, QuotationLineItem

## Migrations

Every schema change requires a migration. Inspect related models and FKs before changing.
