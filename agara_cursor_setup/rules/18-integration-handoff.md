---
description: AI agent handoff and frontend-backend integration index
alwaysApply: true
---

# Integration Handoff

**Read `HANDOFF.md` at repository root first** when starting work in this repository.

## Integration Documents

| Document | Purpose |
|---|---|
| `HANDOFF.md` | Entry point, authority order, exclusions |
| `docs/frontend-backend-integration.md` | Per-route mock vs API |
| `docs/dashboard-integration.md` | Dashboard field mapping |
| `docs/settings-integration.md` | Settings field mapping |
| `docs/api-field-mappings.md` | API ↔ frontend quick reference |
| `docs/domain-relationships.md` | Backend entity relationships |

## Binding Integration Rules

1. Frontend mock/code = UI/design reference only for integrated modules.
2. Backend APIs = real business data where integrated.
3. UI placeholders = fields with no backend source in current project scope.
4. Do not revert Dashboard or Settings Studio Profile to mock business data.
5. Do not create Team, Approval workflow, Vendor, Procurement, Billing, or profile-update APIs without explicit scope change.

## Integrated Modules (Current)

- Login → `POST /api/auth/login/`
- Dashboard → `GET /api/dashboard/` (+ optional auth/settings)
- Settings Studio Profile → `GET/PATCH /api/settings/`

All other workspace routes: mock until explicitly integrated.
