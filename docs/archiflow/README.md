# ArchiFlow — Technical Documentation & Architecture Hub

Welcome to the canonical technical documentation suite for **ArchiFlow** (formerly Agara Architect). This documentation is an exhaustive, developer-friendly reference covering the complete end-to-end architecture, domain models, backend services, frontend integrations, security controls, API catalog, and development workflows.

All documentation in this directory is grounded directly in the verified source code of the Django REST Framework backend ([`agara_cursor_setup/Agara`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara)) and the React 19 / Vite single-page application ([`agara_cursor_setup/frontend_code`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code)).

---

## Documentation Suite Index

| # | Document | Purpose & Primary Audience |
|---|---|---|
| **01** | [**`PROJECT_OVERVIEW.md`**](./PROJECT_OVERVIEW.md) | Business purpose, primary user personas, application goals, complete technology stack, current delivery status, and strict scope boundaries (implemented vs preview vs out-of-scope). |
| **02** | [**`SYSTEM_ARCHITECTURE.md`**](./SYSTEM_ARCHITECTURE.md) | Full architectural breakdown with 5 comprehensive Mermaid diagrams: High-Level System Topology, Token Authentication Flow, API Request Lifecycle, Document Upload & Processing, and ReportLab PDF Generation. |
| **03** | [**`BACKEND_DOCUMENTATION.md`**](./BACKEND_DOCUMENTATION.md) | Deep-dive into Django project structure, 13 installed apps, layered architecture (Views $\to$ Services $\to$ Selectors $\to$ Models), transaction boundaries, soft-delete pattern, signals, and error handling. |
| **04** | [**`DATABASE_DOCUMENTATION.md`**](./DATABASE_DOCUMENTATION.md) | Database schema reference: SQLite engine configuration, all 25 domain models, field constraints, foreign key referential integrity (`on_delete=PROTECT`), soft-delete indexes, and complete Mermaid ER diagram. |
| **05** | [**`API_DOCUMENTATION.md`**](./API_DOCUMENTATION.md) | Canonical catalog of all 123 registered API URL routes grouped into 11 domains. Includes HTTP verbs, auth rules, RBAC restrictions, payloads, response envelopes, error schemas, and frontend callers. |
| **06** | [**`AUTHENTICATION_AND_SECURITY.md`**](./AUTHENTICATION_AND_SECURITY.md) | Security blueprint: TokenAuthentication, complete Role-Based Access Control (RBAC) matrix, Co-Founder restriction keys, Client tenant data isolation, Cloudinary HMAC security, secret redaction, and production hardening checklist. |
| **07** | [**`BUSINESS_WORKFLOWS.md`**](./BUSINESS_WORKFLOWS.md) | Step-by-step lifecycle breakdown of 12 core business flows (e.g., Quotations, BOQ calculations, User Management, Reports export, Recycle Bin) detailing trigger, UI component, API, service, DB state, audit event, and error flow. |
| **08** | [**`FRONTEND_INTEGRATION_STATUS.md`**](./FRONTEND_INTEGRATION_STATUS.md) | Complete frontend inventory: routing table, layout hierarchy, API client and mappers, state management, live integrations, preview-only features, local state features, and the 4 completed integration milestones. |
| **09** | [**`TESTING_AND_AUDIT_REPORT.md`**](./TESTING_AND_AUDIT_REPORT.md) | Audit synthesis and quality evidence: 123/123 backend security tests, 19/19 report engine tests, 17/17 headless browser E2E test runs, Vite production build, linter baseline, and database integrity verification. |
| **10** | [**`DEVELOPER_SETUP_AND_HANDOFF.md`**](./DEVELOPER_SETUP_AND_HANDOFF.md) | Step-by-step developer onboarding guide: verified runtime environments (Python 3.12, Node 24), dependency installation, environment variables with sanitized placeholders, migration workflows, test execution, and troubleshooting. |

---

## Recommended Reading Order

Depending on your role and operational objective, we recommend following one of these reading paths:

### 1. New Full-Stack / Onboarding Developer
1. [**`PROJECT_OVERVIEW.md`**](./PROJECT_OVERVIEW.md) — Understand product context, business domains, and architectural boundaries.
2. [**`DEVELOPER_SETUP_AND_HANDOFF.md`**](./DEVELOPER_SETUP_AND_HANDOFF.md) — Set up your local environment, run backend and frontend dev servers.
3. [**`SYSTEM_ARCHITECTURE.md`**](./SYSTEM_ARCHITECTURE.md) — Review system components, data flows, and integration diagrams.
4. [**`BACKEND_DOCUMENTATION.md`**](./BACKEND_DOCUMENTATION.md) & [**`FRONTEND_INTEGRATION_STATUS.md`**](./FRONTEND_INTEGRATION_STATUS.md) — Master the code conventions and layered patterns.
5. [**`BUSINESS_WORKFLOWS.md`**](./BUSINESS_WORKFLOWS.md) — Trace how user actions traverse UI $\to$ API $\to$ DB.

### 2. Frontend Engineer
1. [**`FRONTEND_INTEGRATION_STATUS.md`**](./FRONTEND_INTEGRATION_STATUS.md) — Explore the route tree, UI component hierarchy, and client mappers.
2. [**`API_DOCUMENTATION.md`**](./API_DOCUMENTATION.md) — Review API endpoints, contract envelopes, query parameters, and error shapes.
3. [**`BUSINESS_WORKFLOWS.md`**](./BUSINESS_WORKFLOWS.md) — Understand UI state transitions and optimistic/pessimistic update flows.
4. [**`AUTHENTICATION_AND_SECURITY.md`**](./AUTHENTICATION_AND_SECURITY.md) — Check client role permissions and sidebar restriction handling.

### 3. Backend / API / Database Engineer
1. [**`BACKEND_DOCUMENTATION.md`**](./BACKEND_DOCUMENTATION.md) — Learn the strict separation of views, business services, and read selectors.
2. [**`DATABASE_DOCUMENTATION.md`**](./DATABASE_DOCUMENTATION.md) — Review schema structure, foreign key protection (`PROTECT`), and indexes.
3. [**`API_DOCUMENTATION.md`**](./API_DOCUMENTATION.md) — Endpoint registry, serializer inputs/outputs, and compatibility aliases.
4. [**`AUTHENTICATION_AND_SECURITY.md`**](./AUTHENTICATION_AND_SECURITY.md) — Token authentication, default-deny Co-Founder restrictions, and audit logging.

### 4. Security Auditor / DevOps / Release Engineer
1. [**`AUTHENTICATION_AND_SECURITY.md`**](./AUTHENTICATION_AND_SECURITY.md) — Auth mechanisms, tenant isolation, sensitive data redaction, and attack surfaces.
2. [**`TESTING_AND_AUDIT_REPORT.md`**](./TESTING_AND_AUDIT_REPORT.md) — Test suites, audit logs, and known production readiness gaps.
3. [**`DEVELOPER_SETUP_AND_HANDOFF.md`**](./DEVELOPER_SETUP_AND_HANDOFF.md) — Production environment configuration and operational deployment rules.

---

## Architectural Principles & Strict Guarantees

Across all modules in ArchiFlow, the following structural principles are strictly enforced:

1. **Layered Separation of Concerns**:
   - **Views (`views.py`)**: Accept HTTP requests, validate input through serializers, enforce authentication/permissions, call services/selectors, and return uniform JSON responses.
   - **Services (`services.py`)**: The sole location for write business logic, multi-model state mutations, atomic database transactions (`transaction.atomic()`), and automated audit logging.
   - **Selectors (`selectors.py`)**: Encapsulate complex read-only queries, filtering active (`is_deleted=False`) records, and tenant isolation scoping.
   - **Models (`models.py`)**: Thin domain entities inheriting `TimeStampedModel` and `SoftDeleteModel` with `on_delete=models.PROTECT`.
2. **Defensive Referential Integrity**:
   - Crucial business relationships cannot be cascade-deleted. If a Client has Projects or Quotations, database-level `PROTECT` blocks hard foreign key cascades.
3. **Soft-Delete with Recycle Bin**:
   - Entities are marked deleted via `is_deleted=True`, `deleted_at`, and `deleted_by`. Deleted entities are segregated and can be restored or permanently purged by authorized personnel.
4. **Co-Founder Default-Deny Access Control**:
   - Co-Founders have explicit restriction keys stored in `user.restrictions`. If a restriction key is missing or explicitly set to `False`, privileged access is rejected with HTTP 403 Forbidden.
5. **Multi-Tenant Client Isolation**:
   - Users with the `client` role are locked to their own company record (`user.client_id`). Client isolation is enforced at the database query level in selectors, preventing data leakage across clients.

---

## Project Repository Paths

- **Backend Workspace**: [`agara_cursor_setup/Agara/`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara)
- **Frontend Workspace**: [`agara_cursor_setup/frontend_code/`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code)
- **Database File**: [`agara_cursor_setup/Agara/db.sqlite3`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/db.sqlite3)
- **Technical Documentation**: [`docs/archiflow/`](file:///c:/Users/Admin/Downloads/agara_main_setup/docs/archiflow)

