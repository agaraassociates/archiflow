---
description: Frontend prototype scope vs Agara Architect backend scope
alwaysApply: true
---

# Frontend Scope — ArchiFlow Prototype

ArchiFlow is **prototype UI branding only**. Backend product name is **Agara Architect**.

## Current Implementation (Frontend)

React + Vite prototype. Protected routes assume Admin workspace access.

### API-integrated modules (current project scope)

| Module | APIs |
|---|---|
| Login | `POST /api/auth/login/` |
| Dashboard | `GET /api/dashboard/`, `GET /api/auth/me/`, `GET /api/settings/` |
| Settings (Studio Profile) | `GET/PATCH /api/settings/`, `GET /api/auth/me/` (display name) |

All other workspace routes still use mock stores (`lib/store/`, `lib/mock/`).

See: `docs/frontend-backend-integration.md`, `HANDOFF.md`

## Backend Integration Target

Remaining modules will call Agara Architect APIs under `/api/` with DRF Token authentication incrementally per module.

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
