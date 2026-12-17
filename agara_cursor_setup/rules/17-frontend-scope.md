---
description: Frontend prototype scope vs Agara Architect backend scope
alwaysApply: true
---

# Frontend Scope — ArchiFlow Prototype

ArchiFlow is **prototype UI branding only**. Backend product name is **Agara Architect**.

## Current Implementation (Frontend)

React + Vite prototype. Protected routes assume Admin workspace access.

### API-integrated modules (current project scope)

| Module | APIs / Integration Details |
|---|---|
| Login | `POST /api/auth/login/`, `GET /api/auth/me/` |
| Dashboard | `GET /api/dashboard/`, `GET /api/auth/me/`, `GET /api/settings/` |
| Settings (Studio Profile) | `GET/PATCH /api/settings/`, `GET /api/auth/me/` (display name; profile card only) |
| Projects | `GET/POST /api/projects/`, `GET /api/projects/:id/` (Creation wizard automated tests passed; browser interaction: MANUAL VERIFICATION PENDING. Planning schedule & notes are UI placeholders.) |
| Clients | `GET /api/clients/`, `GET /api/clients/:id/` (Communications is a UI-only placeholder) |
| BOQ | `GET/POST /api/boq/`, `GET /api/boq/:id/`, `PATCH /api/boq/items/:id/`, Project Detail BOQ tab |
| Quotations | `GET /api/quotations/`, `GET /api/quotations/:id/`, versions, `POST .../generate-pdf/` |
| Materials | `GET /api/materials/`, categories, subcategories (Hybrid: live catalog + UI textures & offline fallback) |
| Designs | `GET/POST /api/designs/`, Cloudinary `secure_url`, Project Designs tab |
| Documents | `GET/POST /api/documents/`, `fileUrl` Open action (Edit/Delete in UI is a scope-dependent feature gap) |
| Calendar | `GET/POST /api/calendar/events/`, `GET /api/calendar/upcoming/`, project milestones sync |
| Finance | `GET /api/invoices/`, `GET /api/expenses/`, `GET /api/payments/` |
| Reports | Primary endpoints: `GET /api/projects/`, `GET /api/invoices/`, `GET /api/expenses/`, `GET /api/materials/` (Vendor tab uses mock data; export triggers client toast) |

Offline fallback caches (`lib/store/`, `lib/mock/`) are retained for resilient offline operation when APIs are unreachable.

See: `docs/frontend-backend-integration.md`, `HANDOFF.md`

## Backend Integration Target

All core workspace modules are wired to Agara Architect APIs under `/api/` using DRF Token authentication. Future enhancements to UI controls (e.g. document edit/delete or projects status filter) must preserve existing serializers and selectors.

## Prototype Routes Not in Backend Scope

These UI routes exist in the prototype but have **no backend counterpart** in Current Implementation:

- `/signup` — no public signup
- `/team` — no project team
- `/approvals` — no approval workflow
- `/vendors`, `/procurement` — excluded
- `/ai-assistant` — no AI backend
- Marketing routes (`/`, `/services`, etc.) — no marketing backend

## Data Model Differences

Prototype mock data may include fields excluded from backend Project model:

- healthScore, budget, spent, profit — **excluded** from backend Project
- Kanban-style site progress — backend uses progress_percent + ProjectMilestone
- Vendor report tabs — backend reports via `/api/reports/` selectors

## Alignment Rules

When integrating frontend to backend:

1. Use Agara Architect API contracts from `docs/api-architecture.md`.
2. Do not assume prototype mock shapes match backend serializers.
3. Keep ArchiFlow branding in UI; backend/docs use Agara Architect.
4. Replace mock stores with API client calls incrementally per module.

## Future / Excluded Features

Do not implement backend support for team, approvals, vendors, procurement, client portal, or AI assistant unless explicitly added to Project Scope later.
