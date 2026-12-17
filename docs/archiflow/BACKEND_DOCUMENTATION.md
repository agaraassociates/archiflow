# ArchiFlow — Backend Architecture & Django Deep-Dive

## 1. Django Project Structure & Configuration

The ArchiFlow backend is located in [`agara_cursor_setup/Agara`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara). It is constructed as a modular Django 5.2 application powered by Django REST Framework (DRF).

### 1.1 Directory Layout

```
agara_cursor_setup/Agara/
├── manage.py                          # Django CLI entrypoint
├── db.sqlite3                         # SQLite database file
├── config/                            # Core project configuration
│   ├── __init__.py
│   ├── asgi.py
│   ├── wsgi.py
│   ├── settings.py                    # Canonical project settings
│   ├── urls.py                        # Root URL dispatcher
│   └── api_urls.py                    # Centralized /api/ v1 router
├── apps/                              # Domain-driven Django applications
│   ├── core/                          # Abstract base models & utilities
│   ├── accounts/                      # Users, auth tokens, RBAC & restrictions
│   ├── audit/                         # Immutable audit logs & redaction
│   ├── clients/                       # Client directory & communications
│   ├── projects/                      # Projects, invoices, expenses, payments
│   ├── materials/                     # Materials catalog & categories
│   ├── boq/                           # Bill of Quantities engine & hierarchies
│   ├── designs/                       # Design folders & CAD/drawing files
│   ├── documents/                     # Site photos, permits & legal documents
│   ├── quotations/                    # Quotation versions, line items & freeze
│   ├── calendar/                      # Events & project site milestones
│   ├── dashboard/                     # Metrics aggregation & ReportLab engine
│   └── configuration/                 # Company-wide enterprise settings
└── integrations/                      # Third-party SDK integrations
    ├── cloudinary.py                  # Cloudinary upload, signing & deletion
    └── reportlab/                     # Custom PDF styles, canvas & tables
```

---

## 2. Installed Applications & Domain Responsibilities

ArchiFlow divides architectural business capabilities into 13 modular Django applications:

| Application | Package Name | Responsibility & Domain Scope |
|---|---|---|
| **Core** | `apps.core` | Provides project-wide abstract base models (`TimeStampedModel`, `SoftDeleteModel`), pagination classes, and common utility functions. Contains no concrete database tables. |
| **Accounts** | `apps.accounts` | Custom `User` model, token authentication, role enumeration (`founder`, `co_founder`, `admin`, `client`), Co-Founder restriction keys, password reset flows, and user activation/deactivation. |
| **Audit** | `apps.audit` | Cross-cutting event logging. Captures user actions (`CREATE`, `UPDATE`, `DELETE`, `LOGIN`, `ACCESS_DENIED`), client IPs, and state diffs with automatic redaction of sensitive credentials. |
| **Clients** | `apps.clients` | Client organization registry, contact records, client communications log, and soft-delete capabilities. Forms the multi-tenant isolation anchor for client users. |
| **Projects** | `apps.projects` | Core architectural projects (`Project`), site milestones, client queries (`ClientQuery`, `ClientQueryComment`), financial tracking (`Invoice`, `Expense`, `Payment`), and activity streams. |
| **Materials** | `apps.materials` | Material catalog divided into `MaterialCategory`, `MaterialSubcategory`, and `Material` items with unit prices, specifications, and vendor references. |
| **BOQ** | `apps.boq` | Multi-tier Bill of Quantities: `BOQ` $\to$ `BOQFloorArea` $\to$ `BOQCategory` $\to$ `BOQItem`. Real-time auto-calculation of item costs and totals. |
| **Designs** | `apps.designs` | Architectural drawings, 3D renderings, and moodboards categorized into folders, with Cloudinary storage links and client approval flags. |
| **Documents** | `apps.documents` | Project documents (contracts, permits, site inspection reports, site photos) with client visibility controls and soft-delete support. |
| **Quotations** | `apps.quotations` | Quotations (`Quotation`), revisions (`QuotationVersion`), and line items (`QuotationLineItem`). Supports version freezing, discount/tax calculations, and archival PDF generation. |
| **Calendar** | `apps.calendar` | Event scheduling (`CalendarEvent`) and critical deadline tracking (`ProjectMilestone`) linked to architectural projects. |
| **Dashboard** | `apps.dashboard` | Read-only analytics engine: overview KPIs, project summaries, financial burn rates, dynamic report type metadata, and PDF report compilation. Contains no database tables. |
| **Configuration**| `apps.configuration` | Singleton enterprise settings (`CompanySettings`): company legal name, contact email, phone, address, and default quotation terms. |

---

## 3. Layered Design Pattern: Views $\to$ Services $\to$ Selectors $\to$ Models

To prevent the common Django anti-pattern of "fat models" or "fat views", ArchiFlow strictly adheres to a four-layer architecture:

```
[ HTTP Client ]
      |
      v
+------------------+
|     Views        |  apps.<domain>.views
|  (HTTP & Auth)   |  - Validates request payload via Serializers
+------------------+  - Enforces IsAuthenticated and RBAC permissions
      |
      +--------------------+
      |                    |
 (State Changes)     (Data Retrieval)
      v                    v
+------------------+ +------------------+
|    Services      | |    Selectors     |  apps.<domain>.services / selectors
|   (Mutations)    | |     (Reads)      |  - Services: transaction.atomic(), audit logs, external APIs
+------------------+ +------------------+  - Selectors: read-only QuerySets, tenant isolation, soft-delete filtering
      \                    /
       \                  /
        v                v
+---------------------------------------+
|                Models                 |  apps.<domain>.models
|         (Domain Entities)             |  - Inherit TimeStampedModel, SoftDeleteModel
+---------------------------------------+  - Enforce on_delete=models.PROTECT
```

### 3.1 Why Each Layer Exists

1. **Views (`views.py`)**:
   - Handle HTTP protocol concerns: query parameters, body parsing, status codes, and content negotiation.
   - Guarded by DRF permission classes (`IsAuthenticated`, `IsFounderOrCoFounder`, `IsCoFounderRestricted`).
   - Delegates all business logic to services or selectors; views contain **zero direct ORM mutation logic**.

2. **Services (`services.py`)**:
   - The **exclusive location** for database writes, updates, and deletes.
   - Enforces transactional integrity using `@transaction.atomic`. If any step fails (e.g., Cloudinary upload or audit log write), the entire transaction rolls back.
   - Emits structured audit log events via `apps.audit.services.log_audit_event`.

3. **Selectors (`selectors.py`)**:
   - The **exclusive location** for reading data from the database.
   - Automatically filters out soft-deleted records (`is_deleted=False`).
   - Applies tenant isolation rules (e.g., if `user.role == 'client'`, filters by `client_id=user.client_id`).
   - Optimizes queries using `select_related` and `prefetch_related` to eliminate N+1 query bottlenecks.

4. **Models (`models.py`)**:
   - Define schema structure, database column types, constraints, and indexes.
   - Inherit common behavior from abstract base models (`TimeStampedModel`, `SoftDeleteModel`).
   - Guard referential integrity using `on_delete=models.PROTECT`.

---

## 4. Abstract Base Models & Soft-Delete Architecture

All domain models inherit from two foundational abstract models in [`apps.core.models`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/models.py):

### 4.1 `TimeStampedModel`
```python
class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True, db_index=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
```
Guarantees automatic timestamp tracking for creation and modification on every entity.

### 4.2 `SoftDeleteModel`
```python
class SoftDeleteModel(models.Model):
    is_deleted = models.BooleanField(default=False, db_index=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    deleted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+"
    )

    class Meta:
        abstract = True
```

### 4.3 Soft-Delete Lifecycle & Recycle Bin
1. **Soft Deletion**:
   - When a user deletes an entity, the view calls `service.delete_<entity>(instance, user=request.user)`.
   - The service sets `is_deleted = True`, `deleted_at = timezone.now()`, and `deleted_by = user`.
   - The record remains in the database table, but standard selectors exclude it.
2. **Recycle Bin Viewing**:
   - Each domain provides a `/deleted/` endpoint (e.g., `GET /api/projects/deleted/`, `GET /api/boq/deleted/`).
   - The view calls `selector.get_deleted_<entities>()` which filters `is_deleted=True`.
3. **Restoration**:
   - The user calls `POST /api/<domain>/<id>/restore/`.
   - The service sets `is_deleted = False`, `deleted_at = None`, and `deleted_by = None`, restoring it to active views.
4. **Permanent Purge**:
   - The user calls `DELETE /api/<domain>/<id>/permanent/`.
   - Restricted to `founder` or authorized `co_founder` (via `can_delete_projects`).
   - Calls `instance.delete()`, executing a hard SQL `DELETE`.
   - If foreign key references exist with `PROTECT`, the database blocks deletion, and DRF returns an informative error.

---

## 5. Model Relationships & Foreign Key Protection (`on_delete=PROTECT`)

To prevent catastrophic accidental cascading deletes, ArchiFlow strictly avoids `on_delete=models.CASCADE` on primary business entities.

### Foreign Key Protection Rules:
1. **`on_delete=models.PROTECT`**: Applied to all primary domain relationships.
   - `Project.client` $\to$ `on_delete=models.PROTECT` (A client with active or archived projects cannot be deleted from the database).
   - `BOQ.project` $\to$ `on_delete=models.PROTECT`
   - `Quotation.project` $\to$ `on_delete=models.PROTECT`
   - `QuotationLineItem.version` $\to$ `on_delete=models.PROTECT`
   - `Invoice.project`, `Expense.project`, `Payment.project` $\to$ `on_delete=models.PROTECT`
2. **`on_delete=models.SET_NULL`**: Applied only to optional references and audit metadata.
   - `SoftDeleteModel.deleted_by` $\to$ `on_delete=models.SET_NULL, null=True` (Deleting a user account preserves deleted records without breaking FK constraints).
   - `AuditLog.user` $\to$ `on_delete=models.SET_NULL, null=True`
   - `ProjectMilestone.calendar_event` $\to$ `on_delete=models.SET_NULL, null=True`
3. **`on_delete=models.CASCADE`**: Restricted strictly to tight parent-child ownership where child entities have no independent existence outside the parent:
   - `ClientCommunication.client` $\to$ `CASCADE`
   - `ClientQueryComment.query` $\to$ `CASCADE`

---

## 6. Permissions, Signals, Transactions & Tasks

### 6.1 Permission Architecture
Defined in [`apps.accounts.permissions`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/permissions.py):
- `IsFounder`: Requires `request.user.role == 'founder'`.
- `IsFounderOrCoFounder`: Requires `request.user.role in ['founder', 'co_founder']`.
- `IsCoFounderRestricted(permission_key)`: Evaluates dynamic keys in `request.user.restrictions`. Employs **default-deny**: if the key is missing or false, denies access.
- `IsAdminOrHigher`: Accessible by `founder`, `co_founder`, and `admin`.
- `IsClient`: Scopes queries to `user.client_id`.

### 6.2 Absence of Implicit Django Signals
ArchiFlow **intentionally avoids Django signals** (`post_save`, `post_delete`, `m2m_changed`).
- *Rationale*: Signals obscure execution order, bypass transaction boundaries, create hidden side-effects, and make unit testing unpredictable.
- *Pattern*: All cross-cutting operations (audit logging, Cloudinary file uploads, ReportLab PDF generation) are invoked **imperatively and explicitly inside domain services**.

### 6.3 Transaction Management
All state-modifying service functions wrap their database operations in `django.db.transaction.atomic`:
```python
with transaction.atomic():
    instance.save()
    log_audit_event(action=AuditAction.UPDATE, ...)
```
If an exception occurs during audit logging or external calls, the database transaction rolls back cleanly, maintaining 100% database consistency.

### 6.4 Background & Scheduled Tasks
- **Current State**: All operations (including ReportLab PDF compilation and Cloudinary uploads) execute synchronously within the HTTP request cycle.
- **Production Roadmap**: Long-running operations (such as high-resolution CAD rendering and multi-project PDF generation) will be migrated to asynchronous Celery worker queues backed by Redis.

