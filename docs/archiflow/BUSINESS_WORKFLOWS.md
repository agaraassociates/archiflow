# ArchiFlow — End-to-End Business Workflows

This document details the 12 core end-to-end business workflows implemented across ArchiFlow. Each workflow describes the trigger, user actions, frontend component, API endpoint, backend service, database mutations, audit logging, and failure handling.

---

## Workflow 1: Client Creation & Management

1. **Initiation**: A studio manager or administrator onboard a new property owner or corporate developer.
2. **User Actions**: The user navigates to the Clients page, clicks "Add Client", enters organization name, contact person, email, phone, GSTIN, city, and classification, and submits the form.
3. **Frontend Component**: [`src/pages/ClientsPage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/ClientsPage.jsx) via `ClientCreateDialog`.
4. **API Endpoint**: `POST /api/clients/`
5. **Backend Service**: [`apps.clients.services.create_client`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/services.py)
6. **Database Changes**:
   - Inserts a new row in `clients_client` with `is_deleted=False`.
7. **Audit Event**:
   - `action="CREATE"`, `entity_type="Client"`, `entity_id=<client_id>`, with sanitized client details.
8. **Failure Handling**:
   - If email is duplicated or invalid, DRF returns HTTP 400 with validation errors; Sonner toast alerts the user, and the modal remains open for correction.

---

## Workflow 2: Project Creation & Lifecycle Management

1. **Initiation**: Client engagement turns into an active architectural project.
2. **User Actions**: User clicks "New Project", selects client, enters project name, project type (Residential / Commercial / Interior), estimated budget, start and target completion dates, and clicks "Create Project".
3. **Frontend Component**: [`src/pages/NewProjectPage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/NewProjectPage.jsx) / [`ProjectsPage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/ProjectsPage.jsx)
4. **API Endpoint**: `POST /api/projects/`
5. **Backend Service**: [`apps.projects.services.create_project`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/services.py)
6. **Database Changes**:
   - Inserts row into `projects_project` with `status="planning"`, `progress_percent=0`, `is_deleted=False`.
   - Stores extended project attributes (budget, dates, location, description) inside the `construction_metadata` JSONField.
   - References `Client` using `on_delete=models.PROTECT`.
7. **Audit Event**:
   - `action="CREATE"`, `entity_type="Project"`, `entity_id=<project_id>`.
8. **Failure Handling**:
   - If required fields (e.g., client or project name) are missing or invalid, serializer validation triggers HTTP 400. Form highlights missing fields.

---

## Workflow 3: Project Milestones & Site Progress

1. **Initiation**: Project moves through construction phases (Foundation, Framing, Finishes, Handover).
2. **User Actions**: The architect enters the project detail view, navigates to the "Milestones" tab, creates a milestone with target date, and marks completed milestones as finished with an updated percentage slider.
3. **Frontend Component**: [`src/pages/SiteProgressPage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/SiteProgressPage.jsx) and [`ProjectDetailPage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/ProjectDetailPage.jsx).
4. **API Endpoint**: `POST /api/projects/<id>/milestones/` and `PATCH /api/projects/<id>/progress/`
5. **Backend Service**: [`apps.projects.services.update_project_progress`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/services.py)
6. **Database Changes**:
   - Inserts row into `calendar_projectmilestone`.
   - Updates `projects_project.progress_percentage`. If progress reaches 100%, user can transition status to `"completed"`.
7. **Audit Event**:
   - `action="UPDATE"`, `entity_type="Project"`, diff contains `old_progress` and `new_progress`.
8. **Failure Handling**:
   - If progress percentage is not between 0 and 100, serializer validation rejects the request.

---

## Workflow 4: Bill of Quantities (BOQ) Creation & Calculations

1. **Initiation**: Architectural drawings are ready for detailed cost estimation.
2. **User Actions**:
   - User creates root BOQ document for project.
   - Adds Floor Areas (e.g., "Basement", "Ground Floor", "Terrace").
   - Under each floor, adds work categories (e.g., "Civil & Structural", "Joinery").
   - Adds line items specifying description, quantity, unit (sq.ft, bags, rmt), base unit rate, and contractor markup rate.
3. **Frontend Component**: [`src/pages/BoqDetailPage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/BoqDetailPage.jsx) and [`BoqListPage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/BoqListPage.jsx).
4. **API Endpoints**:
   - `POST /api/boq/`
   - `POST /api/boq/<boq_id>/floors/`
   - `POST /api/boq/floors/<floor_id>/categories/`
   - `POST /api/boq/categories/<category_id>/items/`
5. **Backend Service**: [`apps.boq.services.calculate_boq_totals`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/boq/services.py)
6. **Database Changes**:
   - Inserts rows into `boq_boq`, `boq_boqfloorarea`, `boq_boqcategory`, and `boq_boqitem`.
   - The service calculates `amount = quantity * contractor_rate` for each item and updates `boq_boq.total_amount` atomically.
7. **Audit Event**:
   - `action="UPDATE"`, `entity_type="BOQ"`, `entity_id=<boq_id>`.
8. **Failure Handling**:
   - Negative quantities or non-numeric rates trigger serializer validation errors; the UI preserves entered form values without loss.

---

## Workflow 5: Material Catalog & Takeoff Linking

1. **Initiation**: Defining standard construction materials, supplier rates, and inventory specifications.
2. **User Actions**: User browses the material library, searches items by category, and links a material item to a BOQ line item to auto-populate unit rates.
3. **Frontend Component**: [`src/pages/MaterialsPage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/MaterialsPage.jsx).
4. **API Endpoint**: `GET /api/materials/` and `PATCH /api/boq/items/<item_id>/`
5. **Backend Service**: [`apps.materials.services`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/materials/services.py)
6. **Database Changes**:
   - Sets `boq_boqitem.material_id` and copies standard rate to `unit_rate`.
7. **Audit Event**:
   - `action="UPDATE"`, `entity_type="BOQItem"`.
8. **Failure Handling**:
   - If a referenced material is soft-deleted, it cannot be linked to new BOQ items.

---

## Workflow 6: Quotation Creation, Versioning, Freezing & PDF Generation

1. **Initiation**: Creating a commercial quote for client approval based on the BOQ.
2. **User Actions**:
   - User creates Quotation, importing BOQ line items or adding custom lines.
   - Configures discount percentage and GST tax rate (e.g. 18%).
   - Clicks "Freeze Version": locks revision against future changes.
   - Clicks "Export PDF": compiles official quotation PDF and archives it to Cloudinary.
3. **Frontend Component**: [`src/pages/QuotationDetailPage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/QuotationDetailPage.jsx).
4. **API Endpoints**:
   - `POST /api/quotations/`
   - `POST /api/quotations/<id>/versions/`
   - `POST /api/quotations/versions/<version_id>/freeze/`
   - `POST /api/quotations/versions/<version_id>/generate-pdf/`
5. **Backend Service**: [`apps.quotations.services.generate_quotation_version_pdf`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/quotations/services.py) & `integrations.reportlab`
6. **Delivery Flow & Database Changes**:
   - Compiles in-memory PDF buffer via ReportLab.
   - Streams PDF buffer directly to Cloudinary (`upload_pdf_to_cloudinary`).
   - Sets `quotations_quotationversion.is_frozen = True`, `pdf_secure_url = <url>`, and `pdf_cloudinary_public_id = <public_id>`.
   - Returns JSON envelope `{ "success": true, "version": { "pdf_secure_url": ..., "is_frozen": true, ... } }` with HTTP 200 OK.
   - Frontend receives JSON response and opens the signed PDF using the returned `pdf_secure_url`.
   - Once frozen, line items become immutable (future edits return HTTP 400).
7. **Audit Event**:
   - `action="UPDATE"`, `entity_type="QuotationVersion"`, `entity_id=<version_id>`, payload contains `is_frozen: true`.
8. **Failure Handling**:
   - If already frozen, mutation attempts return HTTP 400 `{ "non_field_errors": ["Cannot modify a frozen quotation version."] }`. If Cloudinary upload fails, error is reported and transaction rolls back.

---

## Workflow 7: Document & Site Media Upload

1. **Initiation**: Architect uploads approved blueprint, municipal permit, or site inspection photos.
2. **User Actions**: User navigates to Documents, drags and drops files, selects project, category, and toggles "Client Visible", then clicks Upload.
3. **Frontend Component**: [`src/pages/DocumentsPage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/DocumentsPage.jsx).
4. **API Endpoint**: `POST /api/documents/` (multipart form)
5. **Backend Service**: [`apps.documents.services.create_document`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/services.py)
6. **Database Changes**:
   - Cloudinary upload returns HTTPS URL and `public_id`.
   - Inserts row in `documents_document` with `file_url`, `is_client_visible`, `uploaded_by=request.user`.
7. **Audit Event**:
   - `action="CREATE"`, `entity_type="Document"`, `entity_id=<id>`.
8. **Failure Handling**:
   - If Cloudinary network error occurs, the transaction rolls back cleanly; no orphan database record is created.

---

## Workflow 8: Financial Invoicing, Expenses & Payments

1. **Initiation**: Issuing project milestone invoices, logging site contractor expenses, and recording client payments.
2. **User Actions**:
   - Billing manager opens Finance page, generates Invoice `#INV-2026-001` tied to a project.
   - When client pays, clicks "Record Payment", chooses payment mode (Bank Transfer / UPI), references invoice.
   - Field supervisor logs raw materials expense with scanned receipt URL.
3. **Frontend Component**: [`src/pages/FinancePage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/FinancePage.jsx).
4. **API Endpoints**:
   - `POST /api/projects/<id>/invoices/`
   - `POST /api/projects/<id>/payments/`
   - `POST /api/projects/<id>/expenses/`
5. **Backend Service**: [`apps.projects.services.create_payment`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/services.py)
6. **Database Changes**:
   - Inserts into `projects_payment`; if payment matches or exceeds invoice amount, marks `projects_invoice.status = "paid"`.
7. **Audit Event**:
   - `action="CREATE"`, `entity_type="Payment"`, `entity_id=<id>`.
8. **Failure Handling**:
   - Deleting an invoice that has linked payments is blocked by `PROTECT` constraint.

---

## Workflow 9: Analytical Reports & PDF Export

1. **Initiation**: Executive management reviews studio performance, cash flows, and BOQ variance.
2. **User Actions**: User opens Reports page, clicks "Export PDF" button on top right, selects report type from dynamically discovered types in dialog, configures date range or project filter, and clicks "Generate PDF".
3. **Frontend Component**: [`src/pages/ReportsPage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/ReportsPage.jsx) via `ReportExportDialog`.
4. **API Endpoint**:
   - Metadata discovery: `GET /api/reports/types/`
   - Canonical Export: `POST /api/reports/<str:report_type>/generate-pdf/`
5. **Backend Service**: [`apps.dashboard.services.generate_report_pdf_document`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/dashboard/services.py) & `integrations.reportlab`
6. **Delivery Flow & Database Changes**:
   - Backend queries verified aggregation data and compiles an in-memory PDF via ReportLab.
   - Uploads in-memory PDF buffer directly to Cloudinary.
   - Creates a persistent `Document` record linked to the target client/project with category `"report"`.
   - Returns a JSON response with status `HTTP 201 Created`:
     ```json
     {
       "success": true,
       "result": {
         "report_type": "project_summary",
         "report": { ... },
         "document_id": 12,
         "document_name": "Project_Summary_Report_20261110.pdf",
         "secure_url": "https://res.cloudinary.com/...",
         "cloudinary_public_id": "archiflow/reports/..."
       }
     }
     ```
   - Frontend receives the JSON response, closes the dialog, and opens or downloads the PDF using the returned `secure_url`.
7. **Audit Event**:
   - `action="CREATE"`, `entity_type="Document"`, `entity_id=<document_id>`.
8. **Failure Handling**:
   - If user attempts to export the preview-only `vendor_performance` report, the frontend disables submission with toast: *"Vendor Performance export is not supported because Vendor/Procurement backend is out of scope."*
   - If client or project ID is invalid, returns HTTP 400 with validation message.

---

## Workflow 10: Team User Management & RBAC Provisioning

1. **Initiation**: Founder or authorized Co-Founder onboard new team members or deactivates departing staff.
2. **User Actions**:
   - Opens Team page, clicks "Add Team Member".
   - Enters email, name, temporary password, selects role (`co_founder`, `admin`, `client`).
   - If `co_founder`, toggles specific restriction keys (`can_manage_finance`, etc.).
   - Can deactivate/activate users using the status toggle dialog.
3. **Frontend Component**: [`src/pages/TeamPage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/TeamPage.jsx).
4. **API Endpoints**:
   - `GET /api/users/` (primary frontend route with query parameters)
   - `POST /api/users/`
   - `PATCH /api/users/<pk>/`
   - `POST /api/users/<pk>/activate/`
   - `POST /api/users/<pk>/deactivate/`
   *(Note: `/api/auth/users/*` endpoints are registered namespace aliases).*
5. **Backend Service**: [`apps.accounts.services.create_user`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/services.py)
6. **Database Changes**:
   - Creates or updates `accounts_user` row. Sets `is_active=False` upon deactivation.
   - Deactivated users immediately fail authentication on next request.
7. **Audit Event**:
   - `action="CREATE"` / `action="UPDATE"`, `entity_type="User"`, `new_value` contains role and restrictions (password redacted).
8. **Failure Handling**:
   - Attempting to deactivate or modify the primary `founder` account is blocked by backend validator: HTTP 400 *"The primary founder account cannot be modified or deactivated."*

---

## Workflow 11: Company Settings Configuration

1. **Initiation**: Updating firm branding, tax identity, or legal disclaimers.
2. **User Actions**: Founder opens Settings page, updates company legal name, official email, phone, and default quotation terms, and clicks Save.
3. **Frontend Component**: [`src/pages/SettingsPage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/SettingsPage.jsx).
4. **API Endpoint**: `GET /api/settings/` and `PATCH /api/settings/`
5. **Backend Service**: [`apps.configuration.services.update_settings`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/configuration/services.py)
6. **Database Changes**:
   - Updates singleton row in `configuration_companysettings`.
7. **Audit Event**:
   - `action="UPDATE"`, `entity_type="CompanySettings"`.
8. **Failure Handling**:
   - Blocked for non-founder roles with HTTP 403 Forbidden.

---

## Workflow 12: Recycle Bin Operations (Soft-Delete, Restore & Permanent Purge)

1. **Initiation**: Cleaning up cancelled projects or recovering an accidentally deleted BOQ.
2. **User Actions**:
   - **Soft Delete**: User clicks delete icon on an active project, client, quotation, or BOQ. Entity disappears from active views.
   - **View Bin**: User toggles "Recycle Bin" tab on the page.
   - **Restore**: User clicks "Restore" $\to$ entity returns to active table immediately.
   - **Permanent Purge**: Founder clicks "Permanently Delete" in confirmation dialog $\to$ entity is hard-deleted from database.
3. **Frontend Component**: Dedicated Recycle Bin tabs in [`ProjectsPage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/ProjectsPage.jsx), [`BoqListPage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/BoqListPage.jsx), etc.
4. **API Endpoints**:
   - `DELETE /api/<domain>/<id>/` (soft delete)
   - `GET /api/<domain>/deleted/` (list soft-deleted)
   - `POST /api/<domain>/<id>/restore/` (restore)
   - `DELETE /api/<domain>/<id>/permanent/` (hard delete)
5. **Backend Service**: Domain service functions (`delete_project`, `restore_project`, `permanent_delete_project`).
6. **Database Changes**:
   - Soft Delete: `is_deleted=True`, `deleted_at=timezone.now()`, `deleted_by=request.user`.
   - Restore: `is_deleted=False`, `deleted_at=None`, `deleted_by=None`.
   - Permanent: Hard SQL `DELETE FROM <table> WHERE id = <id>`.
7. **Audit Event**:
   - `action="DELETE"` or `action="UPDATE"`, `entity_type=<Domain>`, `entity_id=<id>`.
8. **Failure Handling**:
   - Permanent delete is rejected if foreign key relationships with `PROTECT` still exist (e.g., trying to hard-delete a Project that has Invoices). HTTP 400 informs the user to purge dependent records first.

