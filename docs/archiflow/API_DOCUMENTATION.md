# ArchiFlow — Complete API Catalog & Endpoint Reference

## 1. Overview & API Conventions

All ArchiFlow backend endpoints are served under the `/api/` prefix, routed through [`config/api_urls.py`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/config/api_urls.py).

### 1.1 Architectural Standards
- **Authentication**: Token-based authentication via the `Authorization: Token <token>` header.
- **Content Type**: `application/json` for standard requests; `multipart/form-data` for file uploads.
- **Response Format**: Predictable JSON response envelopes:
  - List views return arrays `[ { ... }, { ... } ]` or paginated structures `{ "count": N, "next": URL, "previous": URL, "results": [ ... ] }`.
  - Detail and mutation views return the serialized resource `{ "id": 1, ... }`.
  - Error responses return standard DRF structures `{ "detail": "..." }` or field-specific validation errors `{ "<field>": ["Error message"] }`.
- **Status Codes**:
  - `200 OK`: Successful read or update.
  - `201 Created`: Resource successfully created.
  - `204 No Content`: Successful deletion.
  - `400 Bad Request`: Payload validation failed or business rule violation.
  - `401 Unauthorized`: Token missing or invalid.
  - `403 Forbidden`: Insufficient role or Co-Founder restriction denied.
  - `404 Not Found`: Entity not found or soft-deleted.

---

## 2. API Domain Index (123 Total Registered Routes)

| Domain Area | Route Count | Primary Path Prefix | Canonical vs Compatibility Aliases |
|---|---|---|---|
| **1. Accounts & Authentication** | 13 | `/api/auth/` and `/api/users/` | `/api/users/` (primary frontend client route) & `/api/auth/users/` (namespace alias) |
| **2. Clients & CRM** | 6 | `/api/clients/` | Fully canonical |
| **3. Projects, Queries & Site Finance** | 34 | `/api/projects/`, `/api/queries/`, `/api/invoices/`, `/api/expenses/`, `/api/payments/`, `/api/milestones/` | Project-nested vs top-level finance routes |
| **4. Bill of Quantities (BOQ)** | 13 | `/api/boq/`, `/api/projects/<id>/boq/` | Hierarchical floor/category/item endpoints |
| **5. Quotations & Revisions** | 12 | `/api/quotations/` | Versioning, freezing, and PDF export |
| **6. Materials Catalog** | 15 | `/api/materials/` | Categories, subcategories, catalog items |
| **7. Documents & Site Media** | 5 | `/api/documents/` | Multi-category uploads and recycle bin |
| **8. Architectural Designs** | 6 | `/api/designs/` | Design folders and drawing revisions |
| **9. Calendar & Milestones** | 5 | `/api/calendar/` | Events and schedule tracking |
| **10. Dashboard & Dynamic Reports** | 9 | `/api/dashboard/`, `/api/reports/` | Dynamic type discovery & ReportLab PDF export |
| **11. Configuration & OpenAPI Specs** | 5 | `/api/`, `/api/settings/`, `/api/schema/`, `/api/docs/`, `/api/redoc/` | Root overview and Swagger/ReDoc docs |

---

## 3. Domain Endpoints Catalog

### 3.1 Domain 1: Accounts & Authentication (13 Routes)

| Method | Endpoint Path | Roles | Purpose & Description | Request / Response Structure | Frontend Service |
|---|---|---|---|---|---|
| `POST` | `/api/auth/login/` | Any (Public) | Authenticates user credentials and issues durable auth token. | **In**: `{ email, password }`<br>**Out**: `{ token, user: { id, email, role, restrictions, client_id } }` | `authService.login` |
| `POST` | `/api/auth/logout/` | Authenticated | Deletes active token and records logout audit event. | **In**: None<br>**Out**: `{ detail: "Successfully logged out." }` | `authService.logout` |
| `GET` | `/api/auth/me/` | Authenticated | Retrieves current authenticated user profile and permissions. | **Out**: `{ id, email, first_name, last_name, role, restrictions, client_id }` | `authService.getMe` |
| `POST` | `/api/auth/password-reset/` | Any (Public) | Initiates password reset email flow. | **In**: `{ email }`<br>**Out**: `{ detail: "Password reset email sent." }` | `authService.resetPassword` |
| `POST` | `/api/auth/password-reset/confirm/` | Any (Public) | Confirms token and applies new password. | **In**: `{ token, new_password }`<br>**Out**: `{ detail: "Password reset successful." }` | `authService.confirmPassword` |
| `GET` | `/api/users/` | `founder`, `co_founder`* | Lists internal team users with search/filter (primary frontend route). | **Out**: `[ { id, email, first_name, last_name, role, is_active } ]` | `teamService.fetchStudioTeam` / `getUsers` |
| `POST` | `/api/users/` | `founder`, `co_founder`* | Creates new team user with role and restrictions. | **In**: `{ email, password, first_name, last_name, role, restrictions }`<br>**Out**: `{ id, email, ... }` | `teamService.createTeamMember` / `createUser` |
| `GET` | `/api/users/<int:pk>/` | `founder`, `co_founder`* | Retrieves detailed user profile and restriction flags. | **Out**: User detail object | `teamService.fetchUserDetails` / `getUserById` |
| `PATCH` | `/api/users/<int:pk>/` | `founder`, `co_founder`* | Updates user profile, role, or restrictions. | **In**: `{ first_name, last_name, role, restrictions }` | `teamService.updateTeamMember` / `updateUser` |
| `POST` | `/api/users/<int:pk>/activate/` | `founder`, `co_founder`* | Activates a deactivated user account. | **Out**: `{ id, is_active: true }` | `teamService.activateTeamMember` / `activateUser` |
| `POST` | `/api/users/<int:pk>/deactivate/`| `founder`, `co_founder`* | Deactivates user account (blocks login). | **Out**: `{ id, is_active: false }` | `teamService.deactivateTeamMember` / `deactivateUser` |

*\*Note: Co-Founders require `can_manage_users=True` in restrictions. Top-level Founder cannot be modified or deactivated.*
*Registered Namespace Aliases*: `/api/auth/users/`, `/api/auth/users/<pk>/`, `/api/auth/users/<pk>/activate/`, and `/api/auth/users/<pk>/deactivate/` are also registered via `apps/accounts/urls.py` and map to the exact same view logic.

---

### 3.2 Domain 2: Clients & CRM (6 Routes)

| Method | Endpoint Path | Roles | Purpose & Description | Request / Response Structure | Frontend Service |
|---|---|---|---|---|---|
| `GET` | `/api/clients/` | Staff (`founder`, `co_founder`, `admin`) | Lists all active clients with project counts. | **Out**: `[ { id, name, company, email, phone, city, type, active_projects_count } ]` | `clientService.getClients` |
| `POST` | `/api/clients/` | Staff | Creates a new client profile. | **In**: `{ name, email, phone, company, gstin, city, type, notes }` | `clientService.createClient` |
| `GET` | `/api/clients/deleted/` | Staff | Recycle Bin: lists soft-deleted clients. | **Out**: `[ { id, name, deleted_at, deleted_by } ]` | `clientService.getDeleted` |
| `GET` | `/api/clients/<int:client_id>/` | Staff or Isolated Client | Retrieves single client details. | **Out**: Client detail object | `clientService.getClient` |
| `PATCH` | `/api/clients/<int:client_id>/` | Staff | Updates client details. | **In**: Partial client fields | `clientService.updateClient` |
| `DELETE` | `/api/clients/<int:client_id>/` | Staff (`founder`, `co_founder`*) | Soft-deletes client (`is_deleted=True`). | **Out**: HTTP 204 No Content | `clientService.deleteClient` |
| `POST` | `/api/clients/<int:client_id>/restore/` | Staff | Restores client from Recycle Bin. | **Out**: Restored client object | `clientService.restoreClient` |
| `DELETE` | `/api/clients/<int:client_id>/permanent/` | `founder` | Permanently deletes client from database. | Blocked if protected by existing projects | `clientService.purgeClient` |
| `GET` | `/api/clients/<int:client_id>/communications/` | Staff | Lists communication logs for client. | **Out**: `[ { id, type, subject, notes, author_name, communication_date } ]` | `clientService.getComms` |
| `POST` | `/api/clients/<int:client_id>/communications/` | Staff | Logs meeting, call, or email. | **In**: `{ type, subject, notes, communication_date }` | `clientService.addComm` |

---

### 3.3 Domain 3: Projects, Queries & Site Finance (34 Routes)

#### Projects Core
| Method | Endpoint Path | Roles | Purpose & Description | Frontend Caller |
|---|---|---|---|---|
| `GET` | `/api/projects/` | Authenticated | Lists active projects (`is_deleted=False`, `status != 'completed'`). Clients see own only. | `projectService.getProjects` |
| `POST` | `/api/projects/` | Staff | Creates new architectural project with initial budget and timeline. | `projectService.createProject` |
| `GET` | `/api/projects/completed/` | Authenticated | Dedicated list of completed projects (`status == 'completed'`). | `projectService.getCompletedProjects` |
| `GET` | `/api/projects/deleted/` | Staff | Recycle Bin: lists soft-deleted projects. | `projectService.getDeletedProjects` |
| `GET` | `/api/projects/<int:project_id>/` | Authenticated | Project details, client profile, milestones, budget metrics. | `projectService.getProject` |
| `PATCH` | `/api/projects/<int:project_id>/` | Staff | Updates project details, status, or progress percentage. | `projectService.updateProject` |
| `DELETE` | `/api/projects/<int:project_id>/` | Staff (`can_delete_projects`) | Soft-deletes project. | `projectService.deleteProject` |
| `POST` | `/api/projects/<int:project_id>/restore/` | Staff | Restores soft-deleted project. | `projectService.restoreProject` |
| `DELETE` | `/api/projects/<int:project_id>/permanent/` | `founder` only | Permanently purges project. Blocked if child records exist. | `projectService.purgeProject` |
| `GET` | `/api/projects/<int:project_id>/activities/` | Authenticated | Project activity audit timeline. | `projectService.getActivities` |
| `GET` | `/api/projects/<int:project_id>/progress/` | Authenticated | Milestone progress summary. | `projectService.getProgress` |
| `GET` | `/api/projects/<int:project_id>/finance-summary/` | Staff | Real-time budget vs invoices vs payments. | `projectService.getFinanceSummary` |

#### Client Queries & Discussions
| Method | Endpoint Path | Roles | Purpose |
|---|---|---|---|
| `GET` / `POST` | `/api/projects/<int:project_id>/queries/` | Authenticated | Lists and opens project support queries / site questions. |
| `GET` / `PATCH` | `/api/queries/<int:query_id>/` | Authenticated | Query details and description updates. |
| `POST` | `/api/queries/<int:query_id>/status/` | Staff | Updates query status (`open`, `in_review`, `resolved`, `closed`). |
| `GET` / `POST` | `/api/queries/<int:query_id>/comments/` | Authenticated | Threaded discussion comments on a query. |

#### Financial Invoices, Expenses & Payments
| Method | Endpoint Path | Roles | Purpose |
|---|---|---|---|
| `GET` / `POST` | `/api/projects/<int:project_id>/invoices/` | Staff | Lists and creates invoices tied to a project. |
| `GET` / `POST` | `/api/projects/<int:project_id>/expenses/` | Staff | Lists and logs expenses tied to a project. |
| `GET` / `POST` | `/api/projects/<int:project_id>/payments/` | Staff | Lists and records inward payments for a project. |
| `GET` | `/api/invoices/`, `/api/expenses/`, `/api/payments/` | Staff | Global lists across all projects. |
| `GET` | `/api/invoices/deleted/`, `/expenses/deleted/`, `/payments/deleted/` | Staff | Recycle Bin endpoints for financial entities. |
| `POST` | `/api/<entity>/<id>/restore/` | Staff | Restores financial entity from Recycle Bin. |
| `DELETE`| `/api/<entity>/<id>/permanent/` | `founder` | Permanently deletes financial record. |

---

### 3.4 Domain 4: Bill of Quantities (BOQ) (13 Routes)

| Method | Endpoint Path | Roles | Purpose & Description | Frontend Service |
|---|---|---|---|---|---|
| `GET` | `/api/boq/` | Staff | Lists active BOQ summaries across projects. | `boqService.getBoqs` |
| `POST` | `/api/boq/` | Staff | Creates root BOQ document for a project. | `boqService.createBoq` |
| `GET` | `/api/boq/deleted/` | Staff | Recycle Bin: lists soft-deleted BOQs. | `boqService.getDeletedBoqs` |
| `GET` | `/api/boq/<int:boq_id>/` | Staff | Full BOQ structure with floors, categories, and items. | `boqService.getBoq` |
| `PATCH` | `/api/boq/<int:boq_id>/` | Staff | Updates BOQ title, status, or notes. | `boqService.updateBoq` |
| `DELETE` | `/api/boq/<int:boq_id>/` | Staff | Soft-deletes BOQ (`is_deleted=True`). | `boqService.deleteBoq` |
| `POST` | `/api/boq/<int:boq_id>/restore/` | Staff | Restores BOQ from Recycle Bin. | `boqService.restoreBoq` |
| `DELETE` | `/api/boq/<int:boq_id>/permanent/` | `founder` only | Permanently purges BOQ from database. | `boqService.permanentDeleteBoq` |
| `GET` / `POST` | `/api/boq/<int:boq_id>/floors/` | Staff | Lists/creates floor areas (e.g., "Ground Floor"). | `boqService.manageFloors` |
| `PATCH` / `DELETE`| `/api/boq/floors/<int:floor_id>/` | Staff | Updates or removes a floor area. | `boqService.manageFloor` |
| `GET` / `POST` | `/api/boq/floors/<int:floor_id>/categories/` | Staff | Lists/creates work categories under a floor. | `boqService.manageCategories` |
| `PATCH` / `DELETE`| `/api/boq/categories/<int:category_id>/` | Staff | Updates or removes a work category. | `boqService.manageCategory` |
| `GET` / `POST` | `/api/boq/categories/<int:category_id>/items/` | Staff | Adds line item (quantity, unit rate, contractor rate). | `boqService.manageItems` |
| `PATCH` / `DELETE`| `/api/boq/items/<int:item_id>/` | Staff | Updates rate or quantity; auto-recalculates total. | `boqService.manageItem` |

---

### 3.5 Domain 5: Quotations & Versions (12 Routes)

| Method | Endpoint Path | Roles | Purpose & Description |
|---|---|---|---|
| `GET` / `POST` | `/api/quotations/` | Staff | Lists and creates quotations for projects. |
| `GET` | `/api/quotations/deleted/` | Staff | Recycle Bin: lists soft-deleted quotations. |
| `GET` / `PATCH` / `DELETE` | `/api/quotations/<int:quotation_id>/` | Staff | Detail, update status, or soft-delete quotation. |
| `POST` | `/api/quotations/<int:quotation_id>/restore/` | Staff | Restores quotation from Recycle Bin. |
| `DELETE` | `/api/quotations/<int:quotation_id>/permanent/` | `founder` | Permanently deletes quotation. |
| `GET` / `POST` | `/api/quotations/<int:quotation_id>/versions/` | Staff | Lists revisions or creates new revision (v1, v2). |
| `GET` / `PATCH` | `/api/quotations/versions/<int:version_id>/` | Staff | Revision detail, discounts, taxes, and grand totals. |
| `GET` / `POST` | `/api/quotations/versions/<int:version_id>/line-items/` | Staff | Line items belonging to this version. |
| `PATCH` / `DELETE`| `/api/quotations/versions/<int:version_id>/line-items/<int:id>/` | Staff | Updates item price/qty (blocked if version is frozen). |
| `POST` | `/api/quotations/versions/<int:version_id>/freeze/` | Staff | **Freezes version**: line items become immutable, compiles archival PDF, uploads to Cloudinary. |
| `POST` | `/api/quotations/versions/<int:version_id>/generate-pdf/` | Staff | Compiles ReportLab PDF, uploads to Cloudinary, and returns updated version JSON with `pdf_secure_url`. |

---

### 3.6 Domain 6: Dynamic Reports & PDF Export (9 Routes)

| Method | Endpoint Path | Roles | Purpose & Description | Canonical Contract |
|---|---|---|---|---|
| `GET` | `/api/dashboard/` | Authenticated | High-level metrics: project counts, pending queries, total billed. | Root KPIs |
| `GET` | `/api/reports/` | Staff | Reports overview and root aggregate summaries. | Canonical |
| `GET` | `/api/reports/summary/` | Staff | Compatibility alias for `/api/reports/`. | Alias |
| `GET` | `/api/reports/types/` | Staff | Dynamic discovery of all registered report types, labels, and parameters. | **Dynamic Type API** |
| `GET` | `/api/reports/project-summary/` | Staff | Comprehensive progress, phase, and budget status across all projects. | Data API |
| `GET` | `/api/reports/boq-summary/` | Staff | Material estimation totals, variance, and floor allocations. | Data API |
| `GET` | `/api/reports/financial-summary/` | Staff (`can_manage_finance`) | Invoices vs expenses vs payments, net margins, and receivables. | Data API |
| `GET` | `/api/reports/client-portfolio/` | Staff | Cross-client project distributions and active engagement health. | Data API |
| `POST` | `/api/reports/<str:report_type>/generate-pdf/` | Staff (`can_export_reports`) | **Canonical PDF Export**: Compiles ReportLab PDF, archives to Cloudinary, and returns metadata with `secure_url`. | **Status**: `201 Created`<br>**In**: `{ "client_id": int, "project_id"?: int, "status"?: str, "date_from"?: date, "date_to"?: date }`<br>**Out**: `{ "success": true, "result": { "report_type": str, "report": dict, "document_id": int, "document_name": str, "secure_url": str, "cloudinary_public_id": str } }` |

*Note: The canonical endpoint is `POST /api/reports/<str:report_type>/generate-pdf/`. The response is JSON containing the Cloudinary `secure_url` (status HTTP 201 Created), not a direct binary stream. The hypothetical path `/api/reports/export/` does NOT exist in backend URLs.*

---

### 3.7 Domain 7: Documents & Drawings (11 Routes)

- `/api/documents/`: `GET` (list), `POST` (multipart upload to Cloudinary).
- `/api/documents/deleted/`: `GET` (Recycle Bin).
- `/api/documents/<int:document_id>/`: `GET`, `PATCH`, `DELETE`.
- `/api/documents/<int:document_id>/restore/`: `POST`.
- `/api/documents/<int:document_id>/permanent/`: `DELETE`.
- `/api/designs/`: `GET` (drawings list), `POST` (CAD/render upload).
- `/api/designs/deleted/`: `GET` (Recycle Bin).
- `/api/designs/<int:design_id>/`: `GET`, `PATCH`, `DELETE`.
- `/api/designs/<int:design_id>/restore/`: `POST`.
- `/api/designs/<int:design_id>/permanent/`: `DELETE`.

---

### 3.8 Domain 8: Calendar & Milestones (5 Routes)

- `/api/calendar/events/`: `GET`, `POST` (create project meetings / site visits).
- `/api/calendar/events/<int:event_id>/`: `GET`, `PATCH`, `DELETE`.
- `/api/calendar/milestones/`: `GET`, `POST` (project delivery milestones).
- `/api/calendar/milestones/<int:milestone_id>/`: `GET`, `PATCH`, `DELETE`.
- `/api/calendar/upcoming/`: `GET` (aggregated upcoming 30-day schedule).

---

### 3.9 Domain 9: System Settings & OpenAPI Specs (5 Routes)

- `/api/`: `GET` (`api_root` endpoint with service directory).
- `/api/settings/`: `GET`, `PATCH` (singleton `CompanySettings`).
- `/api/schema/`: `GET` (OpenAPI 3.0 schema generation via `drf-spectacular`).
- `/api/docs/`: `GET` (Interactive Swagger UI documentation).
- `/api/redoc/`: `GET` (ReDoc interactive API documentation).

