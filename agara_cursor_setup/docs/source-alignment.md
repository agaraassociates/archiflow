# Source Alignment Rules

How Cursor resolves differences between documentation, business requirements, and repository implementation.

## Authority Order

1. Explicit current business requirements (`rules/16-project-scope.md`, pre-implementation review decisions)
2. Repository implementation and migrations (once backend exists)
3. `rules/` and `docs/`
4. General assumptions — do not use for schema or business rules

## Current Business Clarifications

### Organization

Single organization. **No Tenant model.**

### Client

One Client → many Projects. Clients do not log in.

### Project

Includes optional type, progress_percent, construction_metadata.

Excludes healthScore, budget, spent, profit.

### Project Team

Not supported.

### Finance

Invoice, Expense, Payment in `projects` app. Not separate finance app.

### Site Progress

progress_percent and ProjectMilestone in `projects` app. Not separate site_progress app.

### Reports

Selectors + `/api/reports/`. PDFs via ReportLab → Document. Not separate reports app.

### BOQ / Material

Material mandatory for BOQ Items. BOQ amount = quantity × rate only.

### Quotations

BOQ-based and manual creation. Versions immutable. Superseded on old QuotationVersion only.

### Approval / E-Signature

Not supported.

### Upcoming Events

Next 30 days, active projects only.

### Deletion

Soft delete. Client delete blocked if any project exists.

### Access & Auth

One Admin. DRF Token. Email + password. No signup.

## Repository Alignment

Before changing code, inspect models, migrations, serializers, views, services, selectors, URLs, permissions, tests.

For frontend integration work, read `HANDOFF.md` and the relevant `docs/*-integration.md` first.

## Unknown Details

Do not invent model/field/endpoint names. Ask when decision affects integrity or security.

## Documentation Updates

When rules change, update relevant `rules/` and `docs/` files together.

## Avoid Stale Concepts

Do NOT reintroduce: Tenant, client login, project team, e-signature, separate finance/site_progress/reports apps, "V1" terminology, "Agora Architect" naming.

Use: Project Scope, Backend Scope, Required APIs, Current Implementation, Future / Excluded Features.

Product name: **Agara Architect**.

## Final Principle

Preserve current business requirements and documented architecture. Inspect source before assumptions.
