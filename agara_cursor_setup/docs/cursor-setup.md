# Cursor Setup Rules

## Purpose

How Cursor should work on Agara Architect backend documentation and code.

## Before Coding

1. Read `rules/16-project-scope.md` and relevant domain rules.
2. Inspect repository (once backend exists).
3. Identify affected domain.
4. Implement smallest compatible change.

## Documentation Authority

Binding order:

1. Explicit current business requirements (`rules/16-project-scope.md`)
2. Domain rules in `rules/` and `docs/`
3. Repository implementation (once exists)

Do not invent model names, endpoints, or business rules.

## Business Rules Summary

- Single organization; no Tenant
- Client → Project
- One Admin; email + password; DRF Token; no signup
- No project team, approvals, vendors, procurement
- Finance and Site Progress in `projects` app
- Reports via selectors + `/api/reports/` (no reports app)
- BOQ Material mandatory
- Quotation versions immutable; Superseded on old version only
- Documents: client required; no org-level docs
- Soft delete; client delete blocked with projects
- SQLite + Cloudinary + ReportLab

## Architecture

Views → Serializers → Services → Selectors → Models → SQLite

Keep views thin. Use transactions for multi-model workflows.

## API

Base `/api/` only. Search for existing endpoints before creating new ones.

## Testing

Update model, API, workflow, and security tests for meaningful changes.

## Security

Never commit passwords, tokens, Cloudinary credentials, or SECRET_KEY.

## Forbidden Without Explicit Requirement

Client portal, client auth, project team, e-signature, JWT, OAuth, Tenant, finance/site_progress/reports/tenant apps, microservices, AI backend, marketing backend

## Completion Checklist

Requirement implemented, permissions checked, validation done, soft-delete checked, transactions reviewed, audit reviewed, tests updated, security reviewed.
