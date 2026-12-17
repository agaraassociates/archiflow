# Reports Integration

Reports route: `/reports` → `ReportsPage.jsx` → `ReportsClient` (`reports-client.jsx`)

**UI reference:** Interactive analytics dashboard with time-series charts, project profitability cards, material cost distribution, and scoped vendor performance.

**Business data:** Primary live domain REST endpoints (`/api/projects/`, `/api/invoices/`, `/api/expenses/`, `/api/materials/`).

---

## 1. Frontend Architecture & Live Data Flow

The `/reports` page orchestrates data loading via `fetchStudioReportsData()` in `frontend_code/src/services/reportsService.js`:

```
ReportsPage mount
  └─ fetchStudioReportsData() (Promise.allSettled)
       ├─ GET /api/projects/   (required — project list & metadata budget/profit)
       ├─ GET /api/invoices/   (required — paid invoices grouped monthly for revenue)
       ├─ GET /api/expenses/   (required — project expenses grouped monthly for expenditures)
       └─ GET /api/materials/  (required — material library catalog rates grouped by category)
```

Data normalization and chart formatting are handled client-side in `frontend_code/src/lib/api/mappers/reports.js`:
- `mapReportProjects(rawProjects)`: Extracts project name, budget, and profit.
- `buildRevenueChart(rawInvoices, rawExpenses)`: Constructs continuous 12-month time-series comparing paid invoices (revenue) against expenses.
- `mapMaterialCostByCategory(rawMaterials)`: Aggregates catalog unit rates across material categories.

---

## 2. UI Display & Tab Mapping

| Tab / Element | Component | Fields Displayed | Data Source | Status |
|---|---|---|---|---|
| **Header Range** | `Button` (`3m`, `6m`, `1y`) | Active time window | Slices `revenueChart` to 3, 6, or 12 months | Client UI State |
| **Header Export** | `Button` (Download icon) | "Export" action | Triggers client toast: `"Report exported: ${range} analytics saved as PDF"` | **Simulated Toast Only** (no PDF API call or download) |
| **Revenue** | Recharts `AreaChart` | Month, Revenue (`₹L`), Expenses (`₹L`) | `buildRevenueChart` from `GET /api/invoices/` + `GET /api/expenses/` | **Live API** |
| **Projects** | `Card` Grid | Project name, Budget (`₹`), Profit (`₹`) | `mapReportProjects` from `GET /api/projects/` | **Live API** |
| **Material Costs** | Recharts `BarChart` | Category name, Cost (`₹k`) | `mapMaterialCostByCategory` from `GET /api/materials/` | **Live API** |
| **Vendor Performance** | Recharts `BarChart` | Vendor name, Rating, Delivery Days | `vendorQuotes` in `lib/mock/data.js` | **Scoped Mock Data** (Procurement out of scope) |
| **Profit Trends** | Recharts `AreaChart` | Month, Net Profit in Lakhs (`₹L`) | Derived: `(revenue - expenses) / 100,000` | **Live API Derived** |

---

## 3. Business Rule Conformance

- **Revenue Definition:** In `buildRevenueChart()`, only invoices with `status === "paid"` are credited as revenue. This matches the backend business rule in `apps/dashboard/selectors.py` (`get_portfolio_revenue()`) where revenue is calculated strictly from settled invoices.
- **Project Budget & Profit:** Per `rules/16-project-scope.md:L38`, `budget` and `profit` are explicitly excluded from the backend `Project` table. The frontend mapper safely falls back:
  `budget = Number(p.budget ?? p.construction_metadata?.budget ?? 0)`
  `profit = Number(p.profit ?? p.construction_metadata?.profit ?? (p.paid_amount - p.expense_total))`
- **Category Rates:** Material costs represent standard catalog rates by category from `GET /api/materials/`.

---

## 4. Architectural Separation: Backend `/api/reports/` vs. Frontend Dashboard

### Backend Executive Reports Suite (`Agara/apps/dashboard/`)
The backend provides a complete, tested family of structured reporting endpoints under `/api/reports/`:
- `GET /api/reports/` & `/api/reports/summary/`: Index of available report endpoints.
- `GET /api/reports/types/`: Returns the 4 supported report types (`project-summary`, `boq-summary`, `financial-summary`, `client-portfolio`).
- `GET /api/reports/project-summary/`: Tabular project summary with quotation counts, project statuses, and milestone progress.
- `GET /api/reports/boq-summary/`: BOQ financial aggregates and category/floor breakdowns.
- `GET /api/reports/financial-summary/`: Invoices, expenses, payments, paid totals, outstanding balances, and overdue invoices.
- `GET /api/reports/client-portfolio/`: Client-centric metrics (active projects, milestones, financials).
- `POST /api/reports/<str:report_type>/generate-pdf/`: Compiles ReportLab vector PDF, uploads to Cloudinary, creates a `Document` entity (`document_type='report'`), and logs an `AuditLog` entry.

### Current Integration Status
- The frontend `/reports` UI was designed as an interactive charting dashboard (area and bar charts) rather than a formal document viewer.
- The frontend computes its charts directly from primary domain APIs (`/api/projects/`, `/api/invoices/`, `/api/expenses/`, `/api/materials/`).
- The backend `/api/reports/*` endpoints are fully functional and covered by 18 automated tests, but are **not currently consumed by the React frontend**.
- The frontend "Export" button does not call `POST /api/reports/<report_type>/generate-pdf/` and does not download a file.

---

## 5. Mock Data & Fallback Boundaries

- **Vendor Performance Tab:** Uses mock `vendorQuotes` from `frontend_code/src/lib/mock/data.js`. Per `rules/16-project-scope.md:L100`, vendors and procurement are out of scope for the backend.
- **Offline / Network Resilience:** In `reportsService.js`, individual fetch failures fall back to local stores (`getAllProjects()` from `project-store.js`, `seedInvoices` from `data-seed.js`) and flag `isOffline: true` without dropping other successfully loaded live data.
- **Database Persistence:** Zero mock report rows exist in SQLite (`db.sqlite3`). The `apps.dashboard` application has no models and no database migrations.

---

## 6. Authentication & Permissions

- All primary endpoints called by the frontend (`/api/projects/`, `/api/invoices/`, `/api/expenses/`, `/api/materials/`) require `IsAuthenticated` and `IsAdminUser`.
- All backend report endpoints (`/api/reports/*`) enforce `permission_classes = [IsAuthenticated, IsAdminUser]`.
- Token authentication header: `Authorization: Token <key>`. Unauthenticated requests return `401 Unauthorized`; non-admin requests return `403 Forbidden`.

---

## 7. Verification & Tests

- **Backend Test Suite:** `python manage.py test apps.dashboard.test_reports` ran 18 tests, 100% passed (`OK`).
- **Dashboard Suite:** `python manage.py test apps.dashboard` ran 83 tests, 100% passed (`OK`).
- **Frontend Code Quality:** `npm run lint` (`oxlint`) exited with 0 errors across 280 files.
- **Frontend Build:** `npm run build` (`vite build`) compiled cleanly with exit code 0.
