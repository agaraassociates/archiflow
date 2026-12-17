# Dashboard Integration

Dashboard route: `/dashboard` → `DashboardPage.jsx` → `DashboardClient`

**UI reference:** existing frontend components and SCSS — not `getDashboardData()` mock.

**Business data:** `GET /api/dashboard/` (+ auxiliary auth/settings).

## API Flow

```
DashboardPage mount
  ├─ GET /api/dashboard/     (required — failure shows error state)
  ├─ GET /api/settings/     (optional — studio name; failure keeps CURRENT_STUDIO fallback)
  └─ GET /api/auth/me/      (optional — user name; failure keeps session/CURRENT_USER fallback)
```

Implementation: `frontend_code/src/pages/DashboardPage.jsx`

## Backend Response (`GET /api/dashboard/`)

Source: `Agara/apps/dashboard/selectors.py` → `get_dashboard_data()`

```json
{
  "success": true,
  "dashboard": {
    "total_clients": 0,
    "total_projects": 0,
    "active_projects": 0,
    "completed_projects": 0,
    "active_boq_value": "0.00",
    "kpis": {
      "active_projects": 0,
      "pending_approvals": 0,
      "revenue": "0.00",
      "execution_percent": 0,
      "approvals_percent": 0
    },
    "approval_queue": [],
    "upcoming_events": [],
    "business_alerts": []
  }
}
```

## UI Field Mapping

### Welcome bar stats (real API)

| UI label | Frontend key | Backend source |
|---|---|---|
| Active | `kpis.runningProjects` | `kpis.active_projects` — projects with status `planning` or `in_progress` |
| Pending | `kpis.pendingApprovals` | `kpis.pending_approvals` — count of designs `under_review` + quotations `sent` on active projects |
| Revenue | `kpis.revenue` | `kpis.revenue` — sum of paid invoice amounts across all non-deleted projects |

Mapper: `mapDashboardKpis()` in `lib/api/mappers/dashboard.js`

### Progress pills

| Pill | Source | Backend? |
|---|---|---|
| Execution | `kpis.executionPercent` | **Yes** — average `Project.progress_percent` for `in_progress` projects |
| Approvals | `kpis.approvalsPercent` | **Yes** — `min(100, pending_approvals × 10)` |
| Design | `placeholders.design` (35) | **No** — UI-only (`lib/dashboard/ui-placeholders.js`) |
| On Budget | `placeholders.onBudget` (92) | **No** — UI-only |

### Hero / profile area

| Field | Source | Backend? |
|---|---|---|
| User name | `GET /api/auth/me/` or session | **Yes** (display only) |
| Studio name | `GET /api/settings/` → `name` | **Yes** |
| User role | `DASHBOARD_UI_USER_ROLE` | **No** — UI-only |
| Avatar | `CURRENT_USER.avatar` in hero | **No** — UI-only |
| Weather | `DASHBOARD_UI_WEATHER` | **No** — UI-only |
| On-Track % | `placeholders.onTrack` (87) | **No** — UI-only |

### Business Alerts panel (real API)

Source: `dashboard.business_alerts` → `mapBusinessAlerts()`

**Supported alert types only** (backend `business_alerts.py`):

| Type | Backend source |
|---|---|
| `deadline` | ProjectMilestone (upcoming/delayed) |
| `approval` | Design under_review, Quotation sent |
| `site_visit` | CalendarEvent type site_visit |
| `project_status` | Project on_hold |
| `payment` | Overdue pending invoices |
| `calendar` | CalendarEvent type client_meeting |

**Not used** (old mock types): `active_project`, `activity`, `budget`, `material`, `workload`

Frontend panel: `ProjectAlertsPanel` — unknown types are ignored with console warning.

### Approval Queue (real API)

Source: `dashboard.approval_queue` → `mapApprovalQueue()`

Derivation (`get_approval_queue(limit=6)`):

1. Designs with `status=under_review` on active projects (newest first), up to 6
2. Remaining slots: Quotations with `status=sent` on active projects

**Not included:** Approval model, procurement, team, tasks, vendors, inventory.

Component: `ImmediateActionsPanel`

### Quick Actions

Static navigation links — not dashboard API data.

## Files

| Role | Path |
|---|---|
| Page | `frontend_code/src/pages/DashboardPage.jsx` |
| UI shell | `frontend_code/src/components/features/dashboard/dashboard-client.jsx` |
| UI placeholders | `frontend_code/src/lib/dashboard/ui-placeholders.js` |
| Mappers | `frontend_code/src/lib/api/mappers/dashboard.js` |
| API | `frontend_code/src/lib/api/index.js` → `getDashboard()` |
| Backend selectors | `Agara/apps/dashboard/selectors.py` |
| Business alerts | `Agara/apps/dashboard/business_alerts.py` (do not change logic without explicit request) |

## Explicit Exclusions

Do not wire these mock Dashboard values to backend:

- Design progress percentage (no design progress field)
- On Budget (budget/spent/profit excluded from Project)
- On-Track / healthScore (excluded)
- Weather, role, avatar
- Mock alert types listed above
- Procurement-style approval queue items

## Mock Still Used Elsewhere (Not Dashboard Route)

- `lib/mock/dashboard.js` → `ReportsPage.jsx`, `lib/calendar-events.js`
