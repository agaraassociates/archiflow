---
description: Agara Architect backend project scope and binding decisions
alwaysApply: true
---

# Project Scope — Agara Architect

Binding scope for the current backend implementation.

## Stack

- Monolithic Django + DRF
- SQLite
- `/api/` only (no version prefix)
- DRF TokenAuthentication
- One Admin, email + password, no signup
- No Tenant model

## 13 Django Apps

`core`, `accounts`, `audit`, `clients`, `projects`, `materials`, `boq`, `designs`, `documents`, `quotations`, `calendar`, `dashboard`, `configuration`

**Not created:** `finance`, `site_progress`, `reports`, `tenant`

## Capability Placement

| Capability | Location |
|---|---|
| Finance (Invoice, Expense, Payment) | `projects` app |
| Site Progress (progress_percent, ProjectMilestone) | `projects` app |
| Reports (selectors + `/api/reports/`) | no app; PDFs via ReportLab → Document |

## Project Model (Current Implementation)

- Status: planning, in_progress, on_hold, completed, cancelled
- Active: planning OR in_progress
- Include: optional `type` (string), `progress_percent`, `construction_metadata` (JSONField)
- Exclude: healthScore, budget, spent, profit

## Finance

- Expense.category: free-text; suggested: labour, material, consultant, travel, other
- Quotation amounts stay in quotations app

## BOQ

Hierarchy: Project → Floor/Area → Category → BOQ Item → Material

amount = quantity × rate. No tax/labour/margin at BOQ level.

## Quotations

Quotation → QuotationVersion → QuotationLineItem (immutable)

Header: Draft, Sent, Accepted, Rejected

Superseded only on old QuotationVersion when superseded by newer version.

## Documents & Designs

Documents: client required, project optional, client/project consistency enforced.

Types: Agreement, Contract, General, Other, Report

Designs: separate module; Floor Plan, 3D Render, Mood Board, CAD, Other

## Dashboard

Read-only app. No business models.

**Top-level aggregates:** Total Clients, Total Projects, Active Projects, Completed Projects, Active BOQ Value.

**Extended response (`GET /api/dashboard/`):**

- `kpis.active_projects` — planning OR in_progress count
- `kpis.pending_approvals` — designs under_review + quotations sent on active projects
- `kpis.revenue` — sum paid invoice amounts (all non-deleted projects)
- `kpis.execution_percent` — avg progress_percent for in_progress projects
- `kpis.approvals_percent` — min(100, pending_approvals × 10)
- `approval_queue` — max 6 items from designs under_review then quotations sent
- `business_alerts` — 6 types: deadline, approval, site_visit, project_status, payment, calendar
- `upcoming_events` — next 30 days, active projects only

Frontend integration: `docs/dashboard-integration.md`

## Settings (configuration app)

Singleton `CompanySettings`: `name`, `email`, `phone`.

API: `GET/PATCH /api/settings/`

Frontend integration: `docs/settings-integration.md`

## Layering

Views → Serializers → Services → Selectors → Models → SQLite; `integrations/` for Cloudinary and ReportLab

## Future / Excluded Features

Team, approvals, vendors, procurement, Kanban, client login, JWT/OAuth, AI backend, marketing backend, signup, Tenant, separate finance/site_progress/reports/tenant apps
