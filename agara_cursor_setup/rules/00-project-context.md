---
description: Authoritative Agara Architect project context and business requirements
alwaysApply: true
---

# Agara Architect Project Context

Agara Architect is a centralized architectural project-management platform.

ArchiFlow is prototype UI branding only. The product and backend name is **Agara Architect**.

## Project Scope — Required Modules

- Dashboard
- Clients
- Projects
- Design
- BOQ
- Materials
- Quotations
- Documents
- Calendar
- Settings
- Finance
- Site Progress
- Reports

Finance, Site Progress, and Reports are product capabilities. They are **not** separate Django apps.

## Business Model

- Single organization. **No Tenant model.**
- One Client can have multiple Projects.
- Only one Admin has application/web access.
- Clients do not have application login or web access.
- There is no project team.
- Project services are maintained.
- Business records use soft delete where applicable.

## Backend Scope

- Monolithic Django + Django REST Framework
- SQLite database
- REST API under `/api/` only (no `/api/v1/`)
- DRF TokenAuthentication
- Admin login by email + password
- No public signup
- Cloudinary for file storage
- ReportLab for PDF generation

## Explicit Exclusions (Future / Excluded Features)

Do not implement in the current backend scope:

- Client portal / client login
- Project team / roles
- Approvals workflow
- E-signature
- Vendors
- Procurement
- Kanban
- JWT / OAuth / social authentication
- Multi-tenant infrastructure
- AI Assistant backend
- Marketing website backend
- Separate Django apps: `finance`, `site_progress`, `reports`, `tenant`

## Current Business Rules

- BOQ Item → Material is mandatory (exactly one Material per BOQ Item).
- Admin creates and manages quotations.
- No separate quotation approval role.
- BOQ uses Quantity × Rate only at BOQ level (no tax/labour/margin on BOQ).
- Quotation versions are immutable; Superseded applies to old QuotationVersion records only.

## Architecture

Use a modular Django + Django REST Framework monolith.

Request flow:

Browser
  → Django URL Router
  → DRF View/ViewSet
  → Serializer
  → Service / Selector
  → Django ORM
  → SQLite / Cloudinary
  → Response

Do not introduce microservices unless explicitly requested.
