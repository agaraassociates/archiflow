# ArchiFlow — Database Architecture & Schema Specification

## 1. Database Engine & Configuration

### 1.1 Development Configuration
- **Database Engine**: **SQLite 3** (`django.db.backends.sqlite3`)
- **File Location**: [`agara_cursor_setup/Agara/db.sqlite3`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/db.sqlite3)
- **Database Baseline**: Currently holds verified operational data (13 projects, 11 documents, 5 users).
- **Foreign Key Enforcement**: SQLite is configured with foreign key constraint checks enabled via Django's connection handler.

### 1.2 Target Production Configuration
- **Engine**: **PostgreSQL 16+** (`django.db.backends.postgresql`)
- **Connection Pooling**: PgBouncer or Django persistent database connections (`CONN_MAX_AGE = 600`).
- **Data Integrity**: Full ACID compliance, strict foreign key constraints, and transactional DDL.

---

## 2. Complete Domain Model Inventory (25 Models)

The ArchiFlow database schema comprises exactly 25 domain models distributed across 10 functional apps:

| # | Model Name | Database Table Name | Django App | Abstract Bases | Key Responsibility |
|---|---|---|---|---|---|
| 1 | `User` | `accounts_user` | `apps.accounts` | `AbstractUser` | User identity, auth, role, and restrictions |
| 2 | `AuditLog` | `audit_auditlog` | `apps.audit` | `models.Model` | Immutable audit trail & state changes |
| 3 | `Client` | `clients_client` | `apps.clients` | `TimeStampedModel`, `SoftDeleteModel` | Client organization & billing profiles |
| 4 | `ClientCommunication` | `clients_clientcommunication` | `apps.clients` | `TimeStampedModel`, `SoftDeleteModel` | Meeting notes, calls, emails with clients |
| 5 | `Project` | `projects_project` | `apps.projects` | `TimeStampedModel`, `SoftDeleteModel` | Primary architectural project entity |
| 6 | `Invoice` | `projects_invoice` | `apps.projects` | `TimeStampedModel`, `SoftDeleteModel` | Project billing invoices issued to clients |
| 7 | `Expense` | `projects_expense` | `apps.projects` | `TimeStampedModel`, `SoftDeleteModel` | Direct project expenses and vendor costs |
| 8 | `Payment` | `projects_payment` | `apps.projects` | `TimeStampedModel`, `SoftDeleteModel` | Inward payments received from clients |
| 9 | `ClientQuery` | `projects_clientquery` | `apps.projects` | `TimeStampedModel`, `SoftDeleteModel` | Support tickets & site questions from clients |
| 10 | `ClientQueryComment` | `projects_clientquerycomment` | `apps.projects` | `TimeStampedModel` | Discussion comments on client queries |
| 11 | `MaterialCategory` | `materials_materialcategory` | `apps.materials` | `TimeStampedModel`, `SoftDeleteModel` | High-level material classifications |
| 12 | `MaterialSubcategory` | `materials_materialsubcategory` | `apps.materials` | `TimeStampedModel`, `SoftDeleteModel` | Detailed material groupings |
| 13 | `Material` | `materials_material` | `apps.materials` | `TimeStampedModel`, `SoftDeleteModel` | Material catalog with base rates & units |
| 14 | `BOQ` | `boq_boq` | `apps.boq` | `TimeStampedModel`, `SoftDeleteModel` | Project Bill of Quantities root document |
| 15 | `BOQFloorArea` | `boq_boqfloorarea` | `apps.boq` | `TimeStampedModel` | Building floor or zone within a BOQ |
| 16 | `BOQCategory` | `boq_boqcategory` | `apps.boq` | `TimeStampedModel` | Work trade category (Civil, Electrical, etc.) |
| 17 | `BOQItem` | `boq_boqitem` | `apps.boq` | `TimeStampedModel` | Individual estimation line item in BOQ |
| 18 | `Design` | `designs_design` | `apps.designs` | `TimeStampedModel`, `SoftDeleteModel` | CAD drawings, 3D renders, and revisions |
| 19 | `Document` | `documents_document` | `apps.documents` | `TimeStampedModel`, `SoftDeleteModel` | Contracts, permits, site inspection photos |
| 20 | `Quotation` | `quotations_quotation` | `apps.quotations` | `TimeStampedModel`, `SoftDeleteModel` | Root quotation container for a project |
| 21 | `QuotationVersion` | `quotations_quotationversion` | `apps.quotations` | `TimeStampedModel` | Specific quotation revision (v1, v2) & freeze |
| 22 | `QuotationLineItem` | `quotations_quotationlineitem` | `apps.quotations` | `TimeStampedModel` | Detailed rate line item in quotation version |
| 23 | `CalendarEvent` | `calendar_calendarevent` | `apps.calendar` | `TimeStampedModel`, `SoftDeleteModel` | Scheduled project meetings and inspections |
| 24 | `ProjectMilestone` | `calendar_projectmilestone` | `apps.calendar` | `TimeStampedModel`, `SoftDeleteModel` | Site delivery milestones and status |
| 25 | `CompanySettings` | `configuration_companysettings` | `apps.configuration` | `TimeStampedModel` | Singleton enterprise organization settings |

---

## 3. Entity-Relationship Diagram (Mermaid ERD)

```mermaid
erDiagram
    User ||--o{ Project : "manages"
    User ||--o{ AuditLog : "triggers"
    User ||--o| Client : "associated_with (tenant)"
    
    Client ||--o{ Project : "owns"
    Client ||--o{ ClientCommunication : "receives"
    Client ||--o{ Document : "accesses"

    Project ||--o{ BOQ : "contains"
    Project ||--o{ Quotation : "contains"
    Project ||--o{ Design : "contains"
    Project ||--o{ Document : "contains"
    Project ||--o{ Invoice : "billed_via"
    Project ||--o{ Expense : "incurs"
    Project ||--o{ Payment : "funded_by"
    Project ||--o{ ClientQuery : "tracked_in"
    Project ||--o{ CalendarEvent : "scheduled_in"
    Project ||--o{ ProjectMilestone : "measured_by"

    BOQ ||--o{ BOQFloorArea : "divided_into"
    BOQFloorArea ||--o{ BOQCategory : "groups"
    BOQCategory ||--o{ BOQItem : "specifies"
    
    MaterialCategory ||--o{ MaterialSubcategory : "categorizes"
    MaterialSubcategory ||--o{ Material : "contains"
    Material ||--o{ BOQItem : "references_rate"

    Quotation ||--o{ QuotationVersion : "revisions"
    QuotationVersion ||--o{ QuotationLineItem : "contains_items"
    BOQItem ||--o{ QuotationLineItem : "linked_source"

    ClientQuery ||--o{ ClientQueryComment : "threaded_replies"
    CalendarEvent ||--o| ProjectMilestone : "linked_schedule"
```

---

## 4. Model Field & Relationship Specifications

### 4.1 Authentication & Security Models

#### `User` (`accounts_user`)
- **Primary Key**: `id` (`BigAutoField`)
- **Credentials**: `email` (`CharField(255)`, unique=True), `password` (`CharField`)
- **Personal**: `first_name` (`CharField`), `last_name` (`CharField`)
- **Role**: `role` (`CharField(30)`: `founder`, `co_founder`, `admin`, `client`)
- **Restrictions**: `restrictions` (`JSONField`, default=dict) — stores explicit Co-Founder permission flags.
- **Tenant Scope**: `client` (`ForeignKey` $\to$ `Client`, `on_delete=PROTECT`, null=True)
- **Status**: `is_active` (`BooleanField`, default=True), `is_staff` (`BooleanField`, default=False)
- **Timestamps**: `date_joined` (`DateTimeField`), `last_login` (`DateTimeField`)

#### `AuditLog` (`audit_auditlog`)
- **Primary Key**: `id` (`BigAutoField`)
- **Actor**: `user` (`ForeignKey` $\to$ `User`, `on_delete=SET_NULL`, null=True)
- **Action**: `action` (`CharField(50)`: `CREATE`, `UPDATE`, `DELETE`, `LOGIN`, `LOGOUT`, `ACCESS_DENIED`)
- **Entity**: `entity_type` (`CharField(100)`), `entity_id` (`CharField(100)`)
- **Payload Diffs**: `old_value` (`JSONField`, null=True), `new_value` (`JSONField`, null=True)
- **Network**: `ip_address` (`GenericIPAddressField`, null=True)
- **Timestamp**: `created_at` (`DateTimeField`, auto_now_add=True)
- **Indexes**: `(entity_type, entity_id)`, `(action)`, `(created_at)`

---

### 4.2 Clients & Communications

#### `Client` (`clients_client`)
- **Fields**: `name` (`CharField(255)`), `email` (`CharField(255)`), `phone` (`CharField(50)`), `company` (`CharField(255)`), `gstin` (`CharField(30)`), `city` (`CharField(100)`), `type` (`CharField(50)`), `notes` (`TextField`)
- **Soft-Delete**: `is_deleted` (`BooleanField`), `deleted_at` (`DateTimeField`), `deleted_by` (`FK` $\to$ `User`, `on_delete=SET_NULL`)
- **Indexes**: `name`, `email`, `is_deleted`

#### `ClientCommunication` (`clients_clientcommunication`)
- **Foreign Keys**: `client` (`FK` $\to$ `Client`, `on_delete=CASCADE`), `author` (`FK` $\to$ `User`, `on_delete=PROTECT`)
- **Fields**: `type` (`CharField(30)`: `call`, `email`, `meeting`, `note`), `subject` (`CharField(255)`), `notes` (`TextField`), `communication_date` (`DateTimeField`)
- **Soft-Delete**: `is_deleted`, `deleted_at`, `deleted_by`

---

### 4.3 Projects & Financial Tracking

#### `Project` (`projects_project`)
- **Foreign Keys**: `client` (`FK` $\to$ `Client`, `on_delete=models.PROTECT`), `deleted_by` (`FK` $\to$ `User`, `on_delete=models.SET_NULL`, null=True)
- **Native SQL Columns**:
  - `id` (`BigAutoField`, Primary Key)
  - `client_id` (`BigIntegerField`, Foreign Key to `clients_client`)
  - `name` (`CharField(255)`)
  - `type` (`CharField(64)`, blank=True, default="")
  - `status` (`CharField(32)`: `planning`, `in_progress`, `on_hold`, `completed`)
  - `progress_percent` (`PositiveSmallIntegerField`, null=True, blank=True, range 0–100)
  - `construction_metadata` (`JSONField`, null=True, blank=True)
  - `created_at` (`DateTimeField`, inherited from `TimeStampedModel`)
  - `updated_at` (`DateTimeField`, inherited from `TimeStampedModel`)
  - `is_deleted` (`BooleanField`, default=False, db_index=True)
  - `deleted_at` (`DateTimeField`, null=True, blank=True)
  - `deleted_by_id` (`BigIntegerField`, null=True, blank=True)
- **Indexes**: `(client, status)`, `(status)`, `(is_deleted)`

> [!NOTE] Extended Attributes via `construction_metadata`
> The `projects_project` database table does not define native SQL columns for `budget`, `code`, `start_date`, `end_date`, `location`, `city`, `service_types`, or `description`. Instead:
> - These extended architectural attributes are stored inside the `construction_metadata` JSONField.
> - [`ProjectSerializer`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/serializers.py) reads and writes these attributes via `SerializerMethodField` getters and validation logic, exposing camelCase fields (`budget`, `startDate`, `expectedCompletion`, `location`, `city`, `serviceTypes`, `description`) to the API.
> - Frontend property names like `startDate` and `expectedCompletion` must not be treated as native SQL column names.

#### `Invoice` (`projects_invoice`)
- **Foreign Keys**: `project` (`FK` $\to$ `Project`, `on_delete=PROTECT`)
- **Fields**: `invoice_number` (`CharField(50)`, unique=True), `amount` (`DecimalField(14, 2)`), `tax_amount` (`DecimalField(14, 2)`), `total_amount` (`DecimalField(14, 2)`), `status` (`CharField(30)`: `draft`, `sent`, `paid`, `overdue`), `issue_date` (`DateField`), `due_date` (`DateField`), `notes` (`TextField`)
- **Soft-Delete**: `is_deleted`, `deleted_at`, `deleted_by`

#### `Expense` (`projects_expense`)
- **Foreign Keys**: `project` (`FK` $\to$ `Project`, `on_delete=PROTECT`), `recorded_by` (`FK` $\to$ `User`, `on_delete=PROTECT`)
- **Fields**: `category` (`CharField(50)`), `amount` (`DecimalField(14, 2)`), `expense_date` (`DateField`), `vendor` (`CharField(255)`), `receipt_url` (`CharField(500)`), `description` (`TextField`)
- **Soft-Delete**: `is_deleted`, `deleted_at`, `deleted_by`

#### `Payment` (`projects_payment`)
- **Foreign Keys**: `project` (`FK` $\to$ `Project`, `on_delete=PROTECT`), `invoice` (`FK` $\to$ `Invoice`, `on_delete=SET_NULL`, null=True)
- **Fields**: `amount` (`DecimalField(14, 2)`), `payment_date` (`DateField`), `payment_method` (`CharField(50)`: `bank_transfer`, `upi`, `cheque`, `cash`), `reference_number` (`CharField(100)`), `notes` (`TextField`)
- **Soft-Delete**: `is_deleted`, `deleted_at`, `deleted_by`

---

### 4.4 Bill of Quantities (BOQ) Hierarchy

#### `BOQ` (`boq_boq`)
- **Foreign Keys**: `project` (`FK` $\to$ `Project`, `on_delete=PROTECT`)
- **Fields**: `title` (`CharField(255)`), `version` (`CharField(20)`), `status` (`CharField(30)`: `draft`, `submitted`, `approved`), `total_amount` (`DecimalField(14, 2)`), `notes` (`TextField`)
- **Soft-Delete**: `is_deleted`, `deleted_at`, `deleted_by`

#### `BOQFloorArea` (`boq_boqfloorarea`)
- **Foreign Keys**: `boq` (`FK` $\to$ `BOQ`, `on_delete=CASCADE`)
- **Fields**: `name` (`CharField(100)`: e.g. "Ground Floor", "Master Suite"), `order` (`IntegerField`)

#### `BOQCategory` (`boq_boqcategory`)
- **Foreign Keys**: `floor_area` (`FK` $\to$ `BOQFloorArea`, `on_delete=CASCADE`)
- **Fields**: `name` (`CharField(100)`: e.g. "Civil Works", "Finishes"), `order` (`IntegerField`)

#### `BOQItem` (`boq_boqitem`)
- **Foreign Keys**: `category` (`FK` $\to$ `BOQCategory`, `on_delete=CASCADE`), `material` (`FK` $\to$ `Material`, `on_delete=SET_NULL`, null=True)
- **Fields**: `description` (`TextField`), `quantity` (`DecimalField(12, 3)`), `unit` (`CharField(20)`), `unit_rate` (`DecimalField(12, 2)`), `contractor_rate` (`DecimalField(12, 2)`), `amount` (`DecimalField(14, 2)`), `order` (`IntegerField`)

---

### 4.5 Quotations & Version Freezing

#### `Quotation` (`quotations_quotation`)
- **Foreign Keys**: `project` (`FK` $\to$ `Project`, `on_delete=PROTECT`)
- **Fields**: `quotation_number` (`CharField(50)`, unique=True), `status` (`CharField(30)`: `draft`, `sent`, `accepted`, `rejected`), `total_amount` (`DecimalField(14, 2)`), `notes` (`TextField`)
- **Soft-Delete**: `is_deleted`, `deleted_at`, `deleted_by`

#### `QuotationVersion` (`quotations_quotationversion`)
- **Foreign Keys**: `quotation` (`FK` $\to$ `Quotation`, `on_delete=PROTECT`)
- **Fields**: `version_number` (`IntegerField`), `version_label` (`CharField(20)`: e.g. "v1.0"), `subtotal` (`DecimalField(14, 2)`), `discount_percentage` (`DecimalField(5, 2)`), `discount_amount` (`DecimalField(14, 2)`), `tax_percentage` (`DecimalField(5, 2)`), `tax_amount` (`DecimalField(14, 2)`), `grand_total` (`DecimalField(14, 2)`), `is_current` (`BooleanField`), `is_superseded` (`BooleanField`), `is_frozen` (`BooleanField`, default=False), `pdf_secure_url` (`CharField(500)`), `pdf_cloudinary_public_id` (`CharField(255)`)

#### `QuotationLineItem` (`quotations_quotationlineitem`)
- **Foreign Keys**: `version` (`FK` $\to$ `QuotationVersion`, `on_delete=PROTECT`), `boq_item` (`FK` $\to$ `BOQItem`, `on_delete=SET_NULL`, null=True)
- **Fields**: `source` (`CharField(20)`: `boq`, `manual`), `description` (`CharField(500)`), `quantity` (`DecimalField(12, 3)`), `unit` (`CharField(20)`), `rate` (`DecimalField(12, 2)`), `amount` (`DecimalField(14, 2)`)

---

### 4.6 Documents & Designs

#### `Document` (`documents_document`)
- **Foreign Keys**: `project` (`FK` $\to$ `Project`, `on_delete=PROTECT`), `uploaded_by` (`FK` $\to$ `User`, `on_delete=PROTECT`), `client` (`FK` $\to$ `Client`, `on_delete=SET_NULL`, null=True)
- **Fields**: `title` (`CharField(255)`), `category` (`CharField(50)`: `contract`, `permit`, `site_photo`, `drawing`), `file_url` (`CharField(500)`), `cloudinary_public_id` (`CharField(255)`), `file_size_bytes` (`BigIntegerField`), `mime_type` (`CharField(100)`), `is_client_visible` (`BooleanField`, default=True)
- **Soft-Delete**: `is_deleted`, `deleted_at`, `deleted_by`

#### `Design` (`designs_design`)
- **Foreign Keys**: `project` (`FK` $\to$ `Project`, `on_delete=PROTECT`), `uploaded_by` (`FK` $\to$ `User`, `on_delete=PROTECT`)
- **Fields**: `title` (`CharField(255)`), `folder` (`CharField(100)`: e.g. "Architectural Plans", "3D Renders"), `version` (`CharField(20)`), `file_url` (`CharField(500)`), `is_approved` (`BooleanField`, default=False)
- **Soft-Delete**: `is_deleted`, `deleted_at`, `deleted_by`

---

## 5. Referential Integrity Guarantees

Across all 25 models, referential integrity is strictly enforced at the database schema level:
1. **Protection Against Accidental Cascade**: No top-level business parent (`Project`, `Client`, `Quotation`, `BOQ`) can be cascade-deleted. Attempting to delete a client with attached projects triggers a `django.db.models.ProtectedError` and an HTTP 400 rejection.
2. **Deterministic Soft Deletion**: Entities are never purged from SQL tables during everyday operations; `is_deleted` flags control active visibility.
3. **Audit History Preservation**: All actions, including deletions, are recorded in `audit_auditlog` with actor ID and client IP, ensuring complete traceability.

