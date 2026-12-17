---
description: REST API conventions for Agara Architect
globs:
  - "config/urls.py"
  - "apps/**/urls.py"
  - "apps/**/views.py"
alwaysApply: true
---

# API Conventions

Base path: **`/api/`** only. Do not use `/api/v1/`.

Use plural resource names. Paginate large collections.

GET — read. POST — create. PATCH — partial update. DELETE — soft-delete business records.

Use serializers for validation. Use services for complex writes. Use selectors for complex reads.

## Required APIs (summary)

### Auth

- `/api/auth/login/`
- `/api/auth/logout/`
- `/api/auth/me/`

### Core resources

- `/api/clients/`
- `/api/projects/`
- `/api/materials/`
- `/api/material-categories/`
- `/api/boq/...` (floors, categories, items)
- `/api/designs/`
- `/api/documents/`
- `/api/quotations/`
- `/api/events/`
- `/api/dashboard/`
- `/api/settings/` (configuration app)
- `/api/audit-logs/`

### Finance (projects domain)

- `/api/projects/{id}/invoices/`
- `/api/projects/{id}/expenses/`
- `/api/projects/{id}/payments/`
- `/api/projects/{id}/finance-summary/`
- `/api/invoices/`, `/api/expenses/`, `/api/payments/`

### Site Progress (projects domain)

- `/api/projects/{id}/progress/`
- `/api/projects/{id}/milestones/`
- `/api/milestones/`

### Reports (namespace only — no reports Django app)

- `/api/reports/types/`
- `/api/reports/project-summary/`
- `/api/reports/boq-summary/`
- `/api/reports/financial-summary/`
- `/api/reports/client-portfolio/`
- `/api/reports/{type}/generate-pdf/`

Do not expose client-facing endpoints.

Do not create e-signature endpoints.

See `docs/api-architecture.md` and `docs/backend-architecture.md` for the full endpoint map.
