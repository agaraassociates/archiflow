# Settings Integration

Settings route: `/settings` → `SettingsPage.jsx` → `SettingsForm`

**UI reference:** existing card layout in `settings-form.jsx` — do not redesign.

## API-Wired Section: Studio Profile

### Load (mount)

```
GET /api/settings/
  → mapCompanySettings()
  → studioName, email, phone form state
  → displayStudioName (Your Profile card studio line)
```

Optional parallel load:

```
GET /api/auth/me/
  → profileName in Your Profile card (display only)
```

Implementation: `frontend_code/src/components/organisms/settings-form.jsx`

**Not used for business data:** `getStudioSettingsSnapshot()`, `updateStudioSettings()` from `team-store.js`

### Save

```
PATCH /api/settings/
Body: { "name": studioName, "email": email, "phone": phone }
```

Frontend helper: `updateSettings()` in `lib/api/index.js`

Mapper to API: `mapCompanySettingsToApi()` in `lib/api/mappers/settings.js`

### Field mapping

| UI label | Frontend state | Backend field | Writable |
|---|---|---|---|
| Studio Name | `studioName` | `name` | Yes — cannot be blank |
| Email | `email` | `email` | Yes — may be blank |
| Phone | `phone` | `phone` | Yes — may be blank |

### Save behavior

- Button: **Save Changes** — shows "Saving..." while submitting
- Validates trimmed studio name is non-empty before PATCH
- Success: toast + sync form and `displayStudioName` from response
- Error: inline message + error toast (includes API field validation messages)
- Load error: shows message; disables Save until resolved

## UI-Only Sections (unchanged)

| Card | Data source | Action behavior |
|---|---|---|
| **Your Profile** | Avatar + role: `CURRENT_USER`; name: auth/session; studio line: `displayStudioName` synced from API | Read-only — no profile update API |
| **Team Members** | `getTeamMembers()` from `team-store.js` | Display only |
| **Invite Team Member** | — | Toast: "Invite link copied to clipboard" |
| **Integrations** (WhatsApp, Tally) | Hardcoded labels | Toast on Connect |
| **Billing Plan** | Hardcoded "Professional Plan" | Toast on Manage Subscription |

Do not create Team, Integration, Billing, Subscription, or Invite backend models/APIs for these sections.

## Backend: CompanySettings

Model: `Agara/apps/configuration/models.py`

| Field | Type | Notes |
|---|---|---|
| `name` | CharField | Required on create; PATCH cannot set blank |
| `email` | EmailField | Optional |
| `phone` | CharField | Optional |

Singleton PK = 1. API: `GET/PATCH /api/settings/` (`SettingsView`)

Audit: changes logged via `update_company_settings()` service.

Seed: `Agara/seed_data/company_settings.json`

## Files

| Role | Path |
|---|---|
| Page | `frontend_code/src/pages/SettingsPage.jsx` |
| Form | `frontend_code/src/components/organisms/settings-form.jsx` |
| Styles | `frontend_code/src/assets/styles/components/SettingsForm.scss` |
| Mappers | `frontend_code/src/lib/api/mappers/settings.js` |
| API | `lib/api/index.js` → `getSettings()`, `updateSettings()` |
| Backend | `Agara/apps/configuration/` |

## Relationship to Dashboard

Dashboard loads studio name independently via `GET /api/settings/` on DashboardPage.

After saving Settings, Dashboard reflects new studio name on next Dashboard visit (no cross-page live sync required).

## team-store.js

Still used for:

- Settings → Team Members list
- TeamPage

Studio settings functions (`getStudioSettingsSnapshot`, `updateStudioSettings`) remain in file for legacy/other use but **Settings Studio Profile does not call them**.
