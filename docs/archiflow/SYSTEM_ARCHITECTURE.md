# ArchiFlow — System Architecture & Technical Topology

## 1. High-Level Architectural Overview

ArchiFlow is structured as a decoupled, multi-tier enterprise web application:
- **Client Tier**: A modern Single Page Application (SPA) built with React 19, Vite, Tailwind CSS, and Radix UI.
- **Application & API Tier**: A stateless RESTful service powered by Django 5.2 and Django REST Framework (DRF), organized into a domain-driven layered pattern (Views $\to$ Services $\to$ Selectors $\to$ Models).
- **Persistence Tier**: A relational database (SQLite in development, target PostgreSQL in production) enforcing referential constraints (`on_delete=models.PROTECT`).
- **External Integration Tier**:
  - **Cloudinary CDN**: Secure media storage, asset delivery, and document archiving.
  - **ReportLab Engine**: In-memory PDF compiling for quotations and analytical reports.
  - **Audit Subsystem**: Immutable event store tracking cross-cutting user actions with sensitive data redaction.

### High-Level System Architecture Diagram

```mermaid
flowchart TD
    subgraph ClientTier["Client Tier (Browser)"]
        SPA["React 19 Single Page App"]
        Router["React Router v7"]
        State["React Context & State Stores"]
        APIClient["Axios-based API Client (src/lib/api)"]
        SPA --> Router
        Router --> State
        State --> APIClient
    end

    subgraph APITier["Backend API Tier (Django / DRF)"]
        AuthMiddleware["TokenAuthentication Middleware"]
        RouterDRF["DRF URL Dispatcher (api_urls.py)"]
        Views["APIViews & Generic Views"]
        Permissions["RBAC & Permission Evaluator"]
        Services["Business Services Layer (Mutations & Atomic DB)"]
        Selectors["Selectors Layer (Read-Only Scoped Queries)"]
        AuditEngine["Audit Engine (apps.audit)"]
        
        APIClient -->|"HTTPS / JSON + Token"| AuthMiddleware
        AuthMiddleware --> RouterDRF
        RouterDRF --> Permissions
        Permissions --> Views
        Views -->|"Writes / Mutations"| Services
        Views -->|"Reads / Scopes"| Selectors
        Services --> AuditEngine
    end

    subgraph DataTier["Data Tier"]
        DB[(Relational DB: SQLite / PostgreSQL)]
        Services -->|"Write (Atomic)"| DB
        Selectors -->|"Read-Only QuerySet"| DB
        AuditEngine -->|"AuditLog Records"| DB
    end

    subgraph IntegrationTier["External Services Tier"]
        Cloudinary["Cloudinary CDN (Media & Archival PDFs)"]
        ReportLab["ReportLab PDF Engine (In-Memory Canvas)"]
        Services -->|"Upload / Delete"| Cloudinary
        Services -->|"Compile Flowables"| ReportLab
        ReportLab -->|"Sync Binary"| Cloudinary
    end
```

---

## 2. Authentication Flow

Authentication in ArchiFlow relies on standard token-based authentication via `rest_framework.authtoken`.
1. The user provides email and password via [`LoginPage.jsx`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/LoginPage.jsx).
2. The request hits `POST /api/auth/login/` handled by [`LoginView`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/accounts/views.py).
3. If credentials are valid, a durable `Token` is generated or retrieved.
4. The backend records a `LOGIN` event in [`AuditLog`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/audit/models.py) with client IP and user metadata.
5. The response returns an auth token, user object (role, name, email, client isolation ID), and restriction keys.
6. The frontend persists the token in local storage and includes `Authorization: Token <token>` in all subsequent requests.

### Authentication Sequence Diagram

```mermaid
sequenceDiagram
    autonumber
    actor User as User / Browser
    participant UI as React UI (LoginPage)
    participant AuthAPI as Backend (/api/auth/login/)
    participant AuthSvc as Account Services
    participant DB as Database (User & Token)
    participant Audit as Audit Subsystem

    User->>UI: Enters email and password
    UI->>AuthAPI: POST /api/auth/login/ { email, password }
    AuthAPI->>AuthSvc: authenticate(email, password)
    AuthSvc->>DB: Query active user & verify password hash
    alt Valid Credentials
        DB-->>AuthSvc: User instance (role, restrictions, client_id)
        AuthSvc->>DB: Get or create Token(user=user)
        DB-->>AuthSvc: Token key
        AuthSvc->>Audit: log_audit_event("LOGIN", User, client_ip)
        Audit->>DB: INSERT into audit_auditlog
        AuthSvc-->>AuthAPI: User + Token payload
        AuthAPI-->>UI: HTTP 200 { token, user: { role, restrictions, ... } }
        UI->>UI: Store token & set AuthContext
        UI-->>User: Redirect to /dashboard or /app/projects
    else Invalid Credentials
        AuthSvc->>Audit: log_audit_event("ACCESS_DENIED", "Bad Credentials")
        AuthAPI-->>UI: HTTP 400/401 { error: "Invalid credentials" }
        UI-->>User: Display error toast notification
    end
```

---

## 3. API Request Lifecycle & Layered Architecture

Every backend request passes through a strictly disciplined four-layer pipeline:

```
[ HTTP Request ]
       |
       v
+-------------------------------------------------------+
| 1. Views & Serializers (apps.<domain>.views)          |
|    - Authenticates user via TokenAuthentication.      |
|    - Verifies permissions & Co-Founder restrictions.  |
|    - Validates request payload using Serializer.      |
+-------------------------------------------------------+
       |
       +-------------------------------+
       |                               |
 (Write Mutations)               (Read Queries)
       |                               |
       v                               v
+------------------------------+ +------------------------------+
| 2. Services (services.py)    | | 3. Selectors (selectors.py)  |
|    - Wraps in transaction.   | |    - Read-only QuerySets.    |
|    - Enforces business rules.| |    - Filters active records  |
|    - Calls external APIs     | |      (is_deleted=False).     |
|      (Cloudinary, ReportLab).| |    - Scopes by user.role     |
|    - Emits AuditLog events.  | |      and user.client_id.     |
+------------------------------+ +------------------------------+
       \                               /
        \                             /
         v                           v
+-------------------------------------------------------+
| 4. Models (apps.<domain>.models)                      |
|    - Thin domain entities.                            |
|    - Abstract bases: TimeStampedModel, SoftDeleteModel|
|    - Enforces on_delete=models.PROTECT constraints.   |
+-------------------------------------------------------+
```

### Request Lifecycle Sequence Diagram

```mermaid
sequenceDiagram
    autonumber
    participant Client as Frontend Axios Client
    participant DRF as DRF Router & Middleware
    participant Perm as Permission Guard
    participant View as APIView Handler
    participant Svc as Domain Service
    participant Sel as Domain Selector
    participant DB as SQLite / PostgreSQL
    participant Audit as Audit Logger

    Client->>DRF: HTTP GET / POST with Authorization header
    DRF->>DRF: Authenticate Token -> set request.user
    DRF->>Perm: Check permissions (e.g., IsCoFounderRestricted)
    alt Permission Denied
        Perm-->>Client: HTTP 403 Forbidden { error: "Permission Denied" }
    else Permission Granted
        Perm->>View: Dispatch to view method (get/post/delete)
        alt Read Request (GET)
            View->>Sel: list_active_items(user=request.user)
            Sel->>DB: SELECT with client_id scoping & is_deleted=False
            DB-->>Sel: Models QuerySet
            Sel-->>View: QuerySet
            View-->>Client: HTTP 200 OK [ serialized data ]
        else Mutation Request (POST/PUT/DELETE)
            View->>View: Validate request payload with Serializer
            View->>Svc: execute_action(user=request.user, validated_data)
            critical Atomic DB Transaction
                Svc->>DB: Perform SQL writes / state changes
                Svc->>Audit: Record action in AuditLog
                Audit->>DB: INSERT audit record
            end
            Svc-->>View: Updated domain entity
            View-->>Client: HTTP 201 Created / 200 OK { id, ... }
        end
    end
```

---

## 4. Document & Site Media Upload Architecture

ArchiFlow stores all architectural drawings, permits, contracts, and site progress photos via Cloudinary. Uploaded assets never touch permanent local disk in production; they are streamed, validated, and signed using Cloudinary's secure upload API.

### Document Upload Flow Diagram

```mermaid
sequenceDiagram
    autonumber
    actor Architect as Architect / PM
    participant UI as DocumentsPage.jsx
    participant View as DocumentListCreateView
    participant Svc as document_service.create_document
    participant Cloud as Cloudinary API
    participant DB as Database
    participant Audit as AuditSubsystem

    Architect->>UI: Selects file (PDF/DWG/PNG) & enters metadata
    UI->>UI: Validates file type and size (< 25MB)
    UI->>View: POST /api/documents/ (multipart/form-data)
    View->>View: Validate serializer (project_id, category, title)
    View->>Svc: upload_and_create_document(user, file, data)
    Svc->>Cloud: upload_file_to_cloudinary(file, folder="archiflow/docs")
    Cloud-->>Svc: Response { secure_url, public_id, format, bytes }
    critical Persist Record
        Svc->>DB: INSERT into documents_document (file_url, public_id, is_deleted=False)
        Svc->>Audit: log_audit_event("CREATE", "Document", doc_id)
        Audit->>DB: INSERT into audit_auditlog
    end
    Svc-->>View: Document model instance
    View-->>UI: HTTP 201 Created { id, title, file_url, created_at }
    UI-->>Architect: Renders new document card with download link
```

---

## 5. ReportLab PDF Generation & Cloudinary Archiving Architecture

Professional architectural quotations and enterprise management reports are compiled using ReportLab and archived via Cloudinary. To guarantee reproducible calculations and persistent auditability, once a quotation version is frozen or a report export is requested:
1. The backend service queries verified, immutable line items or aggregates active financial figures.
2. An in-memory canvas (`io.BytesIO`) is constructed using ReportLab flowables (letterhead, project tables, financial summaries, signature blocks).
3. The generated in-memory PDF binary stream is uploaded directly to Cloudinary.
4. Cloudinary persists the document and returns storage metadata including the HTTPS `secure_url` and `public_id`.
5. The backend stores the Cloudinary URL on the entity/document record and returns a **JSON response** containing the `secure_url` and metadata (HTTP 201 Created for Reports; HTTP 200 OK for Quotation Versions).
6. The frontend receives the JSON response and opens or downloads the document using the returned Cloudinary URL.

### PDF Generation Flow Diagram

```mermaid
sequenceDiagram
    autonumber
    actor User as User / Client
    participant UI as ExportDialog / QuotationView
    participant API as PDF Export Endpoint
    participant Svc as Report / Quotation Service
    participant PDFEng as ReportLab Engine
    participant Cloud as Cloudinary CDN
    participant DB as Database
    participant Audit as Audit Log

    User->>UI: Clicks "Export PDF" / "Freeze & Export"
    UI->>API: POST /api/reports/<type>/generate-pdf/ or /quotations/versions/<id>/generate-pdf/
    API->>Svc: generate_pdf(target_entity, params)
    Svc->>DB: Query frozen line items / project financials
    DB-->>Svc: Entity details + verified amounts
    Svc->>PDFEng: Build Flowables (Header, Table, Totals, Footer)
    PDFEng->>PDFEng: Compile PDF to in-memory BytesIO buffer
    PDFEng-->>Svc: In-memory PDF byte stream
    Svc->>Cloud: Upload PDF buffer (upload_pdf_to_cloudinary)
    Cloud-->>Svc: Response { secure_url, public_id }
    critical Persist Document Reference & Audit Event
        Svc->>DB: UPDATE / INSERT entity or document record with secure_url
        Svc->>Audit: log_audit_event("EXPORT_PDF" / "FREEZE", target_type, target_id)
        Audit->>DB: Record export event in AuditLog
    end
    Svc-->>API: Result data dictionary (secure_url, document metadata)
    API-->>UI: HTTP 201 Created / 200 OK (application/json with secure_url)
    UI-->>User: Opens or downloads PDF from returned secure_url
```

---

## 6. Audit Logging & Data Sanitization

ArchiFlow enforces cross-cutting audit logging via [`apps.audit.services.log_audit_event`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/audit/services.py).
- **Tracked Operations**: `CREATE`, `UPDATE`, `DELETE`, `LOGIN`, `LOGOUT`, `PASSWORD_RESET_REQUEST`, `PASSWORD_RESET_CONFIRM`, `ACCESS_DENIED`.
- **Captured Metadata**: Timestamp (`created_at`), Acting User (`user_id`), Entity Type, Entity ID, Client IP Address (`HTTP_X_FORWARDED_FOR` or `REMOTE_ADDR`), Old State (`old_value`), and New State (`new_value`).
- **Data Sanitization**: Before any payload is persisted in the `old_value` or `new_value` JSON fields, the sanitization engine recursively strips known sensitive keys:
  ```python
  SENSITIVE_KEYS = {
      "password", "token", "secret", "api_key", "api_secret",
      "authorization", "cloudinary_api_secret", "new_password", "reset_token"
  }
  ```
  All matching values are replaced with `"[redacted]"`, preventing credential leaks in database backups and audit logs.

