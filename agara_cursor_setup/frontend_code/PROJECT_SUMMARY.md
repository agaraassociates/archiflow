# ArchiFlow Client Project Summary

## Overview

**ArchiFlow** is prototype UI branding for a React + Vite client application. The backend product name is **Agara Architect**.

The app combines marketing pages with a protected Admin workspace. The Django backend lives in `Agara/`. Core workspace modules (**Dashboard, Settings, Projects, Clients, BOQ, Quotations, Materials, Designs, Documents, Calendar, Finance, and Reports**) are integrated with live `/api/` endpoints, while preserving documented offline fallbacks, UI-only placeholders, and out-of-scope prototype boundaries.

**Start here for AI agents:** `../HANDOFF.md` at repository root.

## Tech Stack

- React 19, Vite, JavaScript/JSX, React Router DOM 7
- Sass/SCSS, Radix UI, Framer Motion, Recharts, Sonner, date-fns
- Backend: Django + DRF, SQLite, DRF Token auth (`Agara/`)

## Entry & Routing

- Entry: `src/main.jsx` → `src/App.jsx` → `src/routes/router.jsx`
- Marketing: `/`, `/projects`, `/services`, `/about`, `/journal`, `/contact`
- Auth: `/login` (API), `/signup` (no backend — excluded from scope)
- Protected workspace: dashboard, projects, clients, BOQ, quotations, materials, documents, calendar, finance, reports, settings, etc.

## Frontend ↔ Backend Integration Status

| Module | Status | Details / Documentation |
|---|---|---|
| Login | API wired | `POST /api/auth/login/`, `GET /api/auth/me/` |
| Dashboard | API wired | `../docs/dashboard-integration.md` (`GET /api/dashboard/`) |
| Settings (Studio Profile) | API wired | `../docs/settings-integration.md` (`GET/PATCH /api/settings/`) |
| Projects | API wired | `GET/POST /api/projects/`, `GET /api/projects/:id/`. Project creation wizard: Automated tests passed; browser interaction: MANUAL VERIFICATION PENDING. Planning schedule & notes are UI placeholders. |
| Clients | API wired | `GET /api/clients/`, `GET /api/clients/:id/`. Communications is a UI-only placeholder. |
| BOQ | API wired | `GET/POST /api/boq/`, `GET /api/boq/:id/`, `PATCH /api/boq/items/:id/`, Project Detail BOQ tab. |
| Quotations | API wired | `GET /api/quotations/`, `GET /api/quotations/:id/`, versions, `POST .../generate-pdf/`. |
| Materials | API wired (Hybrid) | Live catalog items & categories via `/api/materials/`, augmented with local texture swatches and offline fallback. |
| Designs | API wired | `GET/POST /api/designs/`, Cloudinary `secure_url`, Project Designs tab. |
| Documents | API wired | `../docs/documents-integration.md` (`GET/POST /api/documents/`, `fileUrl` Open action). Edit/Delete in UI is a scope-dependent feature gap. |
| Calendar | API wired | `GET/POST /api/calendar/events/`, `GET /api/calendar/upcoming/`, project milestones sync. Upcoming counter fix verified. |
| Finance | API wired | `GET /api/invoices/`, `GET /api/expenses/`, `GET /api/payments/`. |
| Reports | API wired (Primary Endpoints) | `../docs/reports-integration.md`. Live metrics aggregation from `/api/projects/`, `/api/invoices/`, `/api/expenses/`, `/api/materials/`. Vendor tab uses mock data; export triggers client toast. |
| Prototype Routes | Mock / Excluded | `/team`, `/approvals`, `/vendors`, `/procurement`, `/ai-assistant` (no backend models in approved scope). |

Full per-route table: `../docs/frontend-backend-integration.md`

## Backend (Agara Architect)

Monolithic Django + DRF, SQLite, 13 Django apps, `/api/` only.

See: `../docs/backend-architecture.md`, `../rules/16-project-scope.md`

## Future / Excluded Features (no backend in current project scope)

| Prototype route/feature | Backend status |
|---|---|
| `/signup` | Excluded — no public signup |
| `/team` | Excluded — no project team |
| `/approvals` | Excluded — no approval workflow |
| `/vendors`, `/procurement` | Excluded |
| `/ai-assistant` | Excluded — no AI backend |
| Marketing pages | Excluded — no marketing backend |
| Project budget/spent/profit/healthScore in mocks | Excluded from Project model |
| Kanban site progress UI | Backend uses progress_percent + milestones |

## Alignment with Agara Architect

When working with integrated modules:

1. Read `../HANDOFF.md` and the relevant `../docs/*-integration.md`.
2. Preserve existing UI layout; use mock code as design reference only.
3. Replace mock stores with API calls to `/api/` (DRF Token).
4. Map project status to: planning, in_progress, on_hold, completed, cancelled.
5. Finance APIs live under projects domain (`/api/projects/{id}/invoices|expenses|payments/`).
6. Reports via `/api/reports/` — not a separate frontend vendor module.
7. Keep ArchiFlow UI branding; refer to backend as Agara Architect in integration docs.

## Key Frontend Modules

- **API wired:** Dashboard, Settings (Studio Profile), Login, Projects, Clients, BOQ, Quotations, Materials (hybrid catalog), Designs, Documents, Calendar, Finance, Reports (primary endpoints)
- **UI Placeholders / Scoped Fallbacks:** Client communications timeline, Dashboard weather & progress rings, Project detail planning schedule & local notes, Reports PDF export toast
- **Mock / Out-of-Scope Prototypes:** `/team` (`team-store.js`), `/approvals` (mock store), `/vendors`, `/procurement`, `/ai-assistant`
- API client & services: `src/lib/api/`, `src/services/`, `src/lib/api/mappers/`
- Offline fallbacks & mock stores: `src/lib/store/`, `src/lib/mock/`

## Branding

- UI prototype: **ArchiFlow**
- Studio/marketing default: Agara Associates
- Backend product: **Agara Architect**

## Documentation

Authoritative project documentation is located in the repository-root `docs/` and `rules/` directories:

| Document | Purpose |
|---|---|
| `../HANDOFF.md` | AI agent entry point |
| `../docs/frontend-backend-integration.md` | Route integration status |
| `../docs/dashboard-integration.md` | Dashboard field mapping |
| `../docs/settings-integration.md` | Settings field mapping |
| `../docs/documents-integration.md` | Documents integration & verification |
| `../docs/reports-integration.md` | Reports integration & architecture |
| `../docs/api-field-mappings.md` | Quick API ↔ frontend reference |
| `../rules/17-frontend-scope.md` | Frontend vs backend scope |
| `../rules/16-project-scope.md` | Backend binding scope |
| `../docs/backend-architecture.md` | Backend architecture |
