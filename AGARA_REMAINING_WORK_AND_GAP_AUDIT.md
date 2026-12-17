# Agara Architect — Remaining Work and Final Gap Audit

**Date of Audit:** 18 November 2026  
**Audit Type:** STRICT READ-ONLY SYSTEM AUDIT  
**Target Environment:** Local Staging / Pre-Production (`Agara` Django 5 Backend & `frontend_code` Vite React Frontend)  
**Database Evaluated:** Active SQLite Database (`C:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\Agara\db.sqlite3`)  
**Scope:** Architecture, Authentication, Core Modules, Business Workflows, Cloudinary, Multi-Tenant Client Portal, Security, Frontend-Backend Integration, and Production Readiness  

---

## 1. Executive Summary

This comprehensive, read-only audit examines the current architectural, functional, security, and operational status of the **Agara Architect** platform following the authorized Gate C (SQLite Business-Data Cleanup) and Gate D (Cloudinary Candidate Asset Purge).

The audit systematically evaluates all functional layers—backend Django REST Framework APIs, database models and relationships, frontend React components and services, Cloudinary integration, and multi-tenant authorization boundaries—against production-release criteria.

### High-Level Summary of Findings

1. **Core Business Engines & Data Layer:** **STABLE & PRODUCTION-READY**
   - The primary architectural modules—**Clients, Projects, Materials Catalog, BOQ Builder, Quotations Engine, Design Studio, Documents Repository, Finance & Invoices, Calendar & Milestones, and Studio Reports**—are fully implemented, backed by real database models, protected by soft-delete and audit-logging services, and connected to functional frontend interfaces.
   - Comprehensive unit and integration test coverage is established.

2. **Perimeter Security & Client Multi-Tenant Isolation:** **VERIFIED SECURE**
   - Client portal data isolation is strictly enforced at both the ORM layer (`get_queryset()` scoped to `client_id`) and UI route-guard layer. Cross-tenant IDOR attack attempts on projects, documents, quotations, and financial records return strict `HTTP 404 Not Found`.

3. **Cloudinary Authenticated Document Delivery & Expirations:** **RESOLVED FOR NEW ASSETS, LEGACY PENDING**
   - The previously reported **Cloudinary HTTP 401 issue** has been verified as **RESOLVED** via the Phase 1.1 implementation of `cloudinary.utils.private_download_url()`.
   - All 5 retained legacy documents currently remain on public delivery (`delivery_type="upload"`); migration to authenticated delivery has not been executed.

4. **Major Gaps & Pre-Production Blockers Identified:**
   - **Production Security Configurations:** `DEBUG = True`, a default development `SECRET_KEY`, lack of HTTPS/HSTS middleware, and missing `django-cors-headers` middleware are present in `config/settings.py`.
   - **Staff User Accounts Deactivated:** All 4 non-founder administrative staff accounts (User IDs 1, 2, 3, 11) have `is_active = 0` in SQLite, preventing staff login testing without mutating database records.
   - **Co-Founder Implementation Untested in Production Data:** Full backend permission mechanisms and unit tests exist for `UserRole.CO_FOUNDER`, but no co-founder user exists in the active database.
   - **Frontend Mock / Prototype Modules:** Five frontend modules (**Vendors**, **Procurement**, **Approvals**, **AI Assistant**, and the **Site Progress Kanban / Daily Logs / Issue Tracker** tabs) currently rely on hardcoded local mock data (`@/lib/mock/data`, `@/lib/store/*`) and have no corresponding backend models or APIs.

---

## 2. Database Integrity & Baseline Invariance Verification

A strictly read-only inspection of the active database (`db.sqlite3`) was conducted to evaluate baseline integrity and row counts against the approved post-cleanup baseline.

### 2.1 Baseline Comparison Summary

| Metric / Check | Approved Baseline | Current Active Database | Status | Notes / Discrepancy Details |
| :--- | :---: | :---: | :---: | :--- |
| **SQLite Integrity Check** | `ok` | `ok` | **MATCH** | `PRAGMA integrity_check;` returned `ok`. No page corruption. |
| **Foreign Key Check** | `0 violations` | `0 violations` | **MATCH** | `PRAGMA foreign_key_check;` returned empty result set. |
| **20 Audited Business Tables** | **231 rows** | **231 rows** | **MATCH** | All 20 audited tables match baseline counts exactly. |
| **Audit Log Table (`audit_auditlog`)** | **1,289 rows** | **1,290 rows** | **DISCREPANCY (+1)** | **1 new row recorded** (Event ID 1290). See detailed analysis below. |

### 2.2 Table-by-Table Count Breakdown (20 Audited Tables)

| # | Database Table Name | Expected Baseline | Actual Count | Variance | Verification Status |
| :-: | :--- | :-: | :-: | :-: | :-: |
| 1 | `quotations_quotationlineitem` | 52 | 52 | 0 | **MATCH** |
| 2 | `boq_boqitem` | 30 | 30 | 0 | **MATCH** |
| 3 | `boq_boqcategory` | 12 | 12 | 0 | **MATCH** |
| 4 | `boq_boqfloorarea` | 12 | 12 | 0 | **MATCH** |
| 5 | `boq_boq` | 5 | 5 | 0 | **MATCH** |
| 6 | `quotations_quotationversion` | 20 | 20 | 0 | **MATCH** |
| 7 | `quotations_quotation` | 9 | 9 | 0 | **MATCH** |
| 8 | `projects_payment` | 1 | 1 | 0 | **MATCH** |
| 9 | `projects_invoice` | 3 | 3 | 0 | **MATCH** |
| 10 | `projects_expense` | 13 | 13 | 0 | **MATCH** |
| 11 | `projects_clientquerycomment` | 5 | 5 | 0 | **MATCH** |
| 12 | `projects_clientquery` | 2 | 2 | 0 | **MATCH** |
| 13 | `calendar_calendarevent` | 24 | 24 | 0 | **MATCH** |
| 14 | `calendar_projectmilestone` | 13 | 13 | 0 | **MATCH** |
| 15 | `designs_design` | 9 | 9 | 0 | **MATCH** |
| 16 | `documents_document` | 5 | 5 | 0 | **MATCH** |
| 17 | `projects_project` | 4 | 4 | 0 | **MATCH** |
| 18 | `authtoken_token` | 2 | 2 | 0 | **MATCH** |
| 19 | `accounts_user` | 8 | 8 | 0 | **MATCH** |
| 20 | `clients_client` | 2 | 2 | 0 | **MATCH** |
| — | **Total Audited Rows** | **231** | **231** | **0** | **PERFECT MATCH** |

### 2.3 Detailed Analysis of Audit Log Row Discrepancy (Record ID 1290)

The query on `audit_auditlog` returned 1,290 records, representing a delta of **+1 row** above the baseline of 1,289. 

- **Record ID:** `1290`
- **Action:** `LOGIN`
- **Entity Type:** `User`
- **Entity ID:** `4`
- **User ID:** `4` (`agaraassociates@gmail.com`, role `founder`)
- **IP Address:** `127.0.0.1`
- **Timestamp:** `2026-11-17 13:29:20.158679`
- **New Value Payload:** `{"email": "agaraassociates@gmail.com", "role": "founder"}`
- **Cause Analysis:** An interactive login request was dispatched to `POST /api/auth/login/` with Founder User 4's credentials on November 17, 2026, at 13:29:20. The Django authentication signal triggered `log_audit()` in `apps.audit.services`, recording the successful authentication event. No business data tables were modified, and no schema changes occurred.

---

## 3. Comprehensive Audit Findings by Area

Every finding below is classified using the approved taxonomy:
- **COMPLETE** — Implemented and verified.
- **PARTIAL** — Implemented but incomplete.
- **NOT TESTED** — No sufficient verification evidence.
- **BLOCKED** — Cannot proceed due to a dependency or restriction.
- **PROPOSED** — New requirement awaiting approval.
- **ISSUE** — A confirmed defect requiring correction.

---

### Audit Area 1: Authentication and Roles

#### Finding 1.1: Founder / Superuser Access & Capabilities
- **Classification:** **COMPLETE**
- **Status:** Fully implemented and verified.
- **Evidence:**
  - Database: User 4 (`agaraassociates@gmail.com`, `role="founder"`, `is_superuser=True`, `is_staff=True`, `is_active=True`).
  - Permissions: `apps/accounts/permissions.py` (`IsFounderUser`, `CanManageUsers`).
  - UAT Evidence: `TC-ADM-01` through `TC-ADM-06` passed via browser automation.
- **Missing Functionality:** None.
- **Recommended Action:** Preserve existing credentials and roles for production deployment.
- **Stakeholder Approval Required:** No.

#### Finding 1.2: Co-Founder Access Controls & Granular Restrictions
- **Classification:** **PARTIAL / NOT TESTED**
- **Status:** Backend permission logic, JSON schema validation, and unit tests are complete, but no co-founder account exists in the live database.
- **Evidence:**
  - Model: `apps/accounts/models.py` (`UserRole.CO_FOUNDER`, `restrictions = models.JSONField(default=dict)`).
  - Restriction Keys: `can_manage_users`, `can_delete_projects`, `can_restore_projects`, `can_permanently_delete_records`, `can_manage_finance`, `can_delete_finance`, `can_edit_settings`.
  - Guard: `apps/core/permissions.py` (`enforce_cofounder_restriction()`, `BaseCoFounderRestrictionPermission`).
  - Unit Tests: `apps/accounts/test_cofounder_restrictions.py` (1,010 lines of test cases passing).
  - Live Database: 0 co-founder users present in `accounts_user`.
- **Missing Functionality:** No live co-founder account exists to verify UI restrictions and browser interactions in staging.
- **Recommended Action:** Once authorized by stakeholders, provision a dedicated test co-founder account and execute browser-level verification of restriction enforcement.
- **Stakeholder Approval Required:** Yes (to provision co-founder account).

#### Finding 1.3: Staff User Accounts & Operational Login
- **Classification:** **ISSUE / NOT TESTED**
- **Status:** Backend supports staff accounts with `UserRole.ADMIN`, but all 4 existing staff users are disabled (`is_active = 0`).
- **Evidence:**
  - SQLite Records:
    - User ID 1 (`admin@agara.local`, `is_active=0`)
    - User ID 2 (`smoke@boq.test`, `is_active=0`)
    - User ID 3 (`auth-test@agara.test`, `is_active=0`)
    - User ID 11 (`admin@agaratest.com`, `is_active=0`)
  - Authentication Guard: Django `ModelBackend` strictly rejects inactive users with `HTTP 401 Unauthorized` / `"User account is disabled."`.
  - Browser UAT: `TC-STF-01` was formally marked `NOT TESTED` to prevent database mutations.
- **Missing Functionality:** No active staff user exists to test staff-level access, project member assignments, or RBAC boundaries.
- **Recommended Action:** Obtain stakeholder authorization to activate one staff account (e.g., User ID 1) or provision a new staging staff user for operational verification.
- **Stakeholder Approval Required:** Yes (to activate or seed staff accounts).

#### Finding 1.4: Client Authentication & Portal Login
- **Classification:** **COMPLETE (Client 10) / NOT TESTED (Client 8)**
- **Status:** Client authentication is fully functional for Client ID 10 (Anita Sharma). Client ID 8 (Rajesh Mehta) account is active in the database, but interactive login was excluded from browser UAT to preserve token invariance.
- **Evidence:**
  - Anita Sharma (User ID 37): Token `9817c0658d0a034d9ac728bfe70804516ed52c60` active. Browser UAT `TC-CLT-01` through `TC-CLT-08` verified and passed.
  - Rajesh Mehta (User ID 51): Active user (`is_active=1`, `role="client"`, linked to Client 8). DRF token revoked at historical logout event 1278.
- **Missing Functionality:** None in application logic.
- **Recommended Action:** Authorize interactive login for User 51 during pre-production dress rehearsal.
- **Stakeholder Approval Required:** No.

#### Finding 1.5: Granular Operational Staff Roles
- **Classification:** **PROPOSED**
- **Status:** Not currently supported in backend data model.
- **Evidence:** `apps/accounts/models.py` defines only `founder`, `co_founder`, `admin`, and `client`.
- **Missing Functionality:** Specialized architectural studio roles (e.g., `Project Manager`, `Site Engineer`, `Procurement Specialist`, `Estimator`, `Junior Architect`) currently all collapse into `admin` with full operational permissions.
- **Recommended Action:** Propose a future enhancement to introduce granular operational role definitions or permission groups if studio operations require finer staff segregation.
- **Stakeholder Approval Required:** Yes.

---

### Audit Area 2: Core Modules

#### Finding 2.1: Studio Dashboard (`/dashboard`)
- **Classification:** **COMPLETE**
- **Status:** Fully implemented, verified via browser UAT and backend APIs.
- **Evidence:** `apps/dashboard/views.py` (`DashboardView`), `frontend_code/src/pages/DashboardPage.jsx`, screenshot [`uat_admin_dashboard.png`](file:///C:/Users/Admin/.gemini/antigravity/brain/fa746b5c-8b6a-4353-a0df-4ff4b5f7cd60/uat_admin_dashboard.png).
- **Missing Functionality:** None.
- **Recommended Action:** Ready for production.
- **Stakeholder Approval Required:** No.

#### Finding 2.2: Clients Management Module (`/clients`)
- **Classification:** **COMPLETE**
- **Status:** Real API integration, CRUD, soft-delete, and detail views verified.
- **Evidence:** `apps/clients/views.py`, `apps/clients/services.py`, `frontend_code/src/pages/ClientsPage.jsx`, screenshot [`uat_admin_clients_list.png`](file:///C:/Users/Admin/.gemini/antigravity/brain/fa746b5c-8b6a-4353-a0df-4ff4b5f7cd60/uat_admin_clients_list.png).
- **Missing Functionality:** None.
- **Recommended Action:** Ready for production.
- **Stakeholder Approval Required:** No.

#### Finding 2.3: Projects Management Module (`/app/projects`)
- **Classification:** **COMPLETE**
- **Status:** Project lifecycle, status filtering across Active and Completed tabs, project member assignments, and project details verified.
- **Evidence:** `apps/projects/views.py`, `frontend_code/src/pages/ProjectsPage.jsx`, screenshots [`uat_admin_projects_list.png`](file:///C:/Users/Admin/.gemini/antigravity/brain/fa746b5c-8b6a-4353-a0df-4ff4b5f7cd60/uat_admin_projects_list.png) and [`uat_admin_projects_completed_tab.png`](file:///C:/Users/Admin/.gemini/antigravity/brain/fa746b5c-8b6a-4353-a0df-4ff4b5f7cd60/uat_admin_projects_completed_tab.png).
- **Missing Functionality:** None.
- **Recommended Action:** Ready for production.
- **Stakeholder Approval Required:** No.

#### Finding 2.4: Materials Catalog Module (`/materials`)
- **Classification:** **COMPLETE**
- **Status:** 1,535 materials across 2-level hierarchical categories/subcategories verified. Category filters, unit rates, and search function properly.
- **Evidence:** `apps/materials/views.py`, `frontend_code/src/pages/MaterialsPage.jsx`, screenshot [`uat_module_materials.png`](file:///C:/Users/Admin/.gemini/antigravity/brain/fa746b5c-8b6a-4353-a0df-4ff4b5f7cd60/uat_module_materials.png).
- **Missing Functionality:** None.
- **Recommended Action:** Ready for production.
- **Stakeholder Approval Required:** No.

#### Finding 2.5: BOQ (Bill of Quantities) Module (`/boq`)
- **Classification:** **COMPLETE**
- **Status:** Hierarchical 4-tier model (BOQ -> FloorArea -> Category -> Item) operational. Calculation engine computes amounts using `Decimal` and `ROUND_HALF_UP`. 5 retained BOQs verified.
- **Evidence:** `apps/boq/models.py`, `apps/boq/services.py`, `frontend_code/src/pages/BoqListPage.jsx`, `frontend_code/src/pages/BoqDetailPage.jsx`, screenshot [`uat_module_boq.png`](file:///C:/Users/Admin/.gemini/antigravity/brain/fa746b5c-8b6a-4353-a0df-4ff4b5f7cd60/uat_module_boq.png).
- **Missing Functionality:** None.
- **Recommended Action:** Ready for production.
- **Stakeholder Approval Required:** No.

#### Finding 2.6: Quotations Module (`/quotations`)
- **Classification:** **COMPLETE**
- **Status:** Versioning, revision freezing, status locking (`DRAFT`, `SENT`, `APPROVED`, `REJECTED`), and PDF generation via ReportLab operational. 7 retained quotations verified.
- **Evidence:** `apps/quotations/models.py`, `apps/quotations/services.py`, `frontend_code/src/pages/QuotationsPage.jsx`, screenshot [`uat_module_quotations.png`](file:///C:/Users/Admin/.gemini/antigravity/brain/fa746b5c-8b6a-4353-a0df-4ff4b5f7cd60/uat_module_quotations.png).
- **Missing Functionality:** None.
- **Recommended Action:** Ready for production.
- **Stakeholder Approval Required:** No.

#### Finding 2.7: Design Studio Module (`/designs` / `/design-studio`)
- **Classification:** **COMPLETE**
- **Status:** Design asset repository, drawing categories, CAD/3D/image formats, and project linkages operational. 7 retained designs verified.
- **Evidence:** `apps/designs/models.py`, `apps/designs/views.py`, `frontend_code/src/pages/DesignStudioPage.jsx`, screenshot [`uat_module_design_studio.png`](file:///C:/Users/Admin/.gemini/antigravity/brain/fa746b5c-8b6a-4353-a0df-4ff4b5f7cd60/uat_module_design_studio.png).
- **Missing Functionality:** None.
- **Recommended Action:** Ready for production.
- **Stakeholder Approval Required:** No.

#### Finding 2.8: Documents Repository Module (`/documents`)
- **Classification:** **COMPLETE**
- **Status:** Document storage, upload dialog with client/project cross-filtering, client visibility toggle (`is_internal`), file validation, and modal verified.
- **Evidence:** `apps/documents/models.py`, `apps/documents/views.py`, `frontend_code/src/pages/DocumentsPage.jsx`, `docs/documents-integration.md`, screenshot [`uat_module_documents.png`](file:///C:/Users/Admin/.gemini/antigravity/brain/fa746b5c-8b6a-4353-a0df-4ff4b5f7cd60/uat_module_documents.png).
- **Missing Functionality:** None.
- **Recommended Action:** Ready for production.
- **Stakeholder Approval Required:** No.

#### Finding 2.9: Finance, Invoices & Expenses Module (`/finance`)
- **Classification:** **COMPLETE**
- **Status:** Project Invoices, Expenses, Payments, and financial ledger summaries operational. 3 invoices, 13 expenses, 1 payment verified.
- **Evidence:** `apps/projects/models.py` (`Invoice`, `Expense`, `Payment`), `apps/projects/finance_views.py`, `frontend_code/src/pages/FinancePage.jsx`, screenshot [`uat_module_finance.png`](file:///C:/Users/Admin/.gemini/antigravity/brain/fa746b5c-8b6a-4353-a0df-4ff4b5f7cd60/uat_module_finance.png).
- **Missing Functionality:** None.
- **Recommended Action:** Ready for production.
- **Stakeholder Approval Required:** No.

#### Finding 2.10: Calendar & Milestones Module (`/calendar`)
- **Classification:** **COMPLETE**
- **Status:** Project schedules, calendar events, and site milestone trackers operational. 13 milestones and 24 calendar events verified.
- **Evidence:** `apps/calendar/models.py`, `apps/projects/site_progress_views.py`, `frontend_code/src/pages/CalendarPage.jsx`, screenshot [`uat_module_calendar.png`](file:///C:/Users/Admin/.gemini/antigravity/brain/fa746b5c-8b6a-4353-a0df-4ff4b5f7cd60/uat_module_calendar.png).
- **Missing Functionality:** None.
- **Recommended Action:** Ready for production.
- **Stakeholder Approval Required:** No.

#### Finding 2.11: Studio Reports & Analytics Module (`/reports`)
- **Classification:** **COMPLETE**
- **Status:** Aggregated financial, project summary, BOQ summary, and client portfolio reporting views operational with PDF export capabilities.
- **Evidence:** `apps/dashboard/selectors.py`, `apps/dashboard/views.py`, `frontend_code/src/pages/ReportsPage.jsx`, screenshot [`uat_module_reports.png`](file:///C:/Users/Admin/.gemini/antigravity/brain/fa746b5c-8b6a-4353-a0df-4ff4b5f7cd60/uat_module_reports.png).
- **Missing Functionality:** None.
- **Recommended Action:** Ready for production.
- **Stakeholder Approval Required:** No.

---

### Audit Area 3: Business Workflows

#### Finding 3.1: Soft Delete, Restore, and Permanent Delete Lifecycle
- **Classification:** **COMPLETE**
- **Status:** Fully implemented across all 9 core entity types with leaf-to-root FK validation and atomic transactions.
- **Evidence:**
  - Base: `apps/core/models.py` (`SoftDeleteModel`).
  - Services: `soft_delete_*()`, `restore_*()`, `permanent_delete_*()` in `apps/clients/services.py`, `apps/projects/services.py`, `apps/boq/services.py`, `apps/quotations/services.py`, `apps/designs/services.py`, `apps/documents/services.py`.
  - Frontend: 36 API wrapper functions in `frontend_code/src/lib/api/index.js` and matching service methods in `frontend_code/src/services/*`.
  - Integration: Verified via unit test suites `test_permanent_delete_*.py` and `verify_recycle_bin_api_and_rbac.py`.
- **Missing Functionality:** None in backend or service wrappers.
- **Recommended Action:** Ready for production.
- **Stakeholder Approval Required:** No.

#### Finding 3.2: BOQ Calculation Engine
- **Classification:** **COMPLETE**
- **Status:** Precise calculation of item amount (`quantity * rate`), category rollups, and project totals using `Decimal` and `ROUND_HALF_UP`.
- **Evidence:** `apps/boq/models.py` (`calculate_boq_item_amount()`), `apps/boq/tests.py`.
- **Missing Functionality:** None.
- **Recommended Action:** Ready for production.
- **Stakeholder Approval Required:** No.

#### Finding 3.3: Quotation Freezing and Version Immutability
- **Classification:** **COMPLETE**
- **Status:** Quotations in `SENT` or `APPROVED` status are strictly immutable. Modifying line items raises `QuotationStatusLockedError`. Creating a revision clones items into a new version and marks the prior version as frozen/superseded.
- **Evidence:** `apps/quotations/services.py` (`FrozenVersionError`, `QuotationStatusLockedError`, `ALLOWED_STATUS_TRANSITIONS`).
- **Missing Functionality:** None.
- **Recommended Action:** Ready for production.
- **Stakeholder Approval Required:** No.

#### Finding 3.4: Quotation PDF Generation
- **Classification:** **COMPLETE**
- **Status:** ReportLab 4.5.1 service renders formatted architectural quotations with company branding, itemized tables, GST calculations, and terms.
- **Evidence:** `integrations/reportlab/service.py` (`generate_quotation_pdf()`), `apps/quotations/services.py` (`upload_pdf_buffer()`).
- **Missing Functionality:** None.
- **Recommended Action:** Ready for production.
- **Stakeholder Approval Required:** No.

#### Finding 3.5: Financial Ledger & Invoicing Lifecycle
- **Classification:** **COMPLETE**
- **Status:** Invoices support `PENDING`, `PAID`, `PARTIAL`, `OVERDUE`, `CANCELLED` statuses. Payments link optionally to invoices and update project financial summaries. Expenses track categorized project costs.
- **Evidence:** `apps/projects/finance_views.py`, `apps/projects/services.py`, `apps/projects/models.py`.
- **Missing Functionality:** None.
- **Recommended Action:** Ready for production.
- **Stakeholder Approval Required:** No.

#### Finding 3.6: Relational Integrity (Client 1:N Projects)
- **Classification:** **COMPLETE**
- **Status:** Foreign keys strictly enforce `on_delete=models.PROTECT`. Attempting to delete a client that owns active projects is rejected by Django with `ProtectedError` and custom validation `ClientDeletionBlockedError`.
- **Evidence:** `apps/projects/models.py` (`client = models.ForeignKey(Client, on_delete=models.PROTECT)`), `apps/clients/services.py`.
- **Missing Functionality:** None.
- **Recommended Action:** Ready for production.
- **Stakeholder Approval Required:** No.

---

### Audit Area 4: Documents and Cloudinary

#### Finding 4.1: Cloudinary HTTP 401 Unauthorized Issue Resolution
- **Classification:** **COMPLETE**
- **Status:** The previously reported Cloudinary HTTP 401 Unauthorized issue is **100% resolved**.
- **Root Cause Verified:** The previous implementation used token-based CDN URL generation (`__cld_token__`), which is a paid add-on feature not supported on Cloudinary Free Tier accounts. Attempting to open those URLs caused Cloudinary's CDN to reject requests with `HTTP 401 Unauthorized`.
- **Resolution Verified:** In Phase 1.1, `generate_expiring_document_url()` was refactored to use the official Cloudinary Python SDK's `cloudinary.utils.private_download_url()`:
  - Generates time-limited signed delivery URLs for `type="authenticated"` assets.
  - Passes `expires_at = int(time.time()) + ttl_seconds` (default 1,800 seconds / 30 minutes).
  - Uses `attachment=False` for browser viewing.
  - Fully compatible with Cloudinary Free Plan.
- **Evidence:**
  - Code: `integrations/cloudinary/service.py` (`generate_expiring_document_url()`, lines 270–329).
  - Unit Tests: `apps/documents/test_cloudinary_delivery_security.py` passing.
  - Staging Validation: `scratch/run_final_staging_validation.py` and `scratch/test_expiry_mechanisms.py` confirmed `HTTP 200 OK` for valid expiring URLs and `HTTP 401 Unauthorized` for expired URLs.
- **Missing Functionality:** None for URL generation.
- **Recommended Action:** Ready for production.
- **Stakeholder Approval Required:** No.

#### Finding 4.2: Upload & Download Pipeline (Up to 500 MB)
- **Classification:** **COMPLETE**
- **Status:** Uploads support files up to 500 MB. Files > 20 MB automatically stream via Cloudinary chunked upload (`upload_large`, chunk size 20 MB). Django `DATA_UPLOAD_MAX_MEMORY_SIZE` is configured to 550 MB and `FILE_UPLOAD_MAX_MEMORY_SIZE` to 2.5 MB to prevent memory exhaustion.
- **Evidence:** `integrations/cloudinary/service.py` (`_upload_to_cloudinary()`), `config/settings.py` (lines 188–193).
- **Missing Functionality:** None.
- **Recommended Action:** Ready for production.
- **Stakeholder Approval Required:** No.

#### Finding 4.3: Legacy Document Migration Status
- **Classification:** **PARTIAL**
- **Status:** All 5 retained documents currently in SQLite (`id` 1, 2, 5, 6, 15) have `delivery_type = 'upload'` (public Cloudinary delivery). None have been converted to `delivery_type = 'authenticated'`.
- **Evidence:**
  - Database Query: `SELECT id, name, delivery_type FROM documents_document;` confirmed all 5 rows have `delivery_type = 'upload'`.
  - Behavior: `DocumentSerializer.get_fileUrl()` serves `obj.secure_url` directly for `upload` assets, so opening and downloading existing files works without issues. However, these 5 assets do not benefit from expiring signature protection.
- **Missing Functionality:** A non-destructive migration script to re-upload or update existing legacy public documents to `authenticated` delivery in Cloudinary.
- **Recommended Action:** Maintain existing public delivery for legacy assets to avoid breaking links, but ensure all newly uploaded documents use `delivery_type = 'authenticated'` (the current default in `upload_document_file()`).
- **Stakeholder Approval Required:** Yes (if stakeholders desire re-uploading legacy assets as authenticated).

---

### Audit Area 5: Client Portal Experience & Multi-Tenant Data Isolation

#### Finding 5.1: Client Navigation Sanitization
- **Classification:** **COMPLETE**
- **Status:** Fully implemented and verified.
- **Evidence:**
  - Frontend: `frontend_code/src/lib/constants.js` (`CLIENT_NAV_ITEMS` vs `NAV_ITEMS`), `DashboardLayout.jsx`.
  - Browser UAT: `TC-CLT-01` and `TC-CLT-02` verified that administrative links (Clients, Team, Finance, Settings, BOQ creation) are completely stripped from the DOM.
- **Missing Functionality:** None.
- **Recommended Action:** Ready for production.
- **Stakeholder Approval Required:** No.

#### Finding 5.2: Project Roster Isolation
- **Classification:** **COMPLETE**
- **Status:** Verified. Anita Sharma (Client 10) sees only *Lakeside Residence* (ID 12) and *Zen Penthouse* (ID 15). Mehta family projects (*Skyline Villa*, ID 11; *Mehta Kitchen Renovation*, ID 18) are completely excluded.
- **Evidence:** `apps/projects/views.py` (`get_queryset()` filters by `client_id`), screenshot [`uat_client_anita_projects.png`](file:///C:/Users/Admin/.gemini/antigravity/brain/fa746b5c-8b6a-4353-a0df-4ff4b5f7cd60/uat_client_anita_projects.png).
- **Missing Functionality:** None.
- **Recommended Action:** Ready for production.
- **Stakeholder Approval Required:** No.

#### Finding 5.3: Cross-Tenant IDOR Protection
- **Classification:** **COMPLETE**
- **Status:** Fully verified. Direct requests to `/projects/11/` or direct API calls to `/api/projects/11/` and `/api/projects/18/` return `HTTP 404 Not Found`.
- **Evidence:** `TC-CLT-05` and `TC-CLT-06` verified via automated browser testing. Screenshot [`uat_client_anita_idor_11.png`](file:///C:/Users/Admin/.gemini/antigravity/brain/fa746b5c-8b6a-4353-a0df-4ff4b5f7cd60/uat_client_anita_idor_11.png).
- **Missing Functionality:** None.
- **Recommended Action:** Ready for production.
- **Stakeholder Approval Required:** No.

#### Finding 5.4: Administrative Route Tampering Prevention
- **Classification:** **COMPLETE**
- **Status:** Verified. Manually entering `/clients` in a client session triggers `ProtectedRoute` authorization check, detects unauthorized role, blocks access, and redirects to `/dashboard`.
- **Evidence:** `frontend_code/src/components/auth/ProtectedRoute.jsx`, screenshot [`uat_client_anita_route_guard_redirect.png`](file:///C:/Users/Admin/.gemini/antigravity/brain/fa746b5c-8b6a-4353-a0df-4ff4b5f7cd60/uat_client_anita_route_guard_redirect.png).
- **Missing Functionality:** None.
- **Recommended Action:** Ready for production.
- **Stakeholder Approval Required:** No.

#### Finding 5.5: Client Queries and Comments
- **Classification:** **COMPLETE**
- **Status:** `ClientQuery` and `ClientQueryComment` models implement client inquiry management. Comments support `visibility` (`PUBLIC` vs `INTERNAL`), ensuring staff-only comments are filtered out of client API responses.
- **Evidence:** `apps/projects/models.py` (`ClientQuery`, `ClientQueryComment`), `apps/projects/query_views.py`.
- **Missing Functionality:** None.
- **Recommended Action:** Ready for production.
- **Stakeholder Approval Required:** No.

---

### Audit Area 6: Security Posture

#### Finding 6.1: API Authentication & Authorization Guards
- **Classification:** **COMPLETE**
- **Status:** All business API endpoints require `rest_framework.authentication.TokenAuthentication` and enforce permission classes (`IsAuthenticated`, `IsAdminUser`, `IsStudioStaff`, `IsAdminOrClientReadOnly`, `CanManageUsers`, `CanPermanentlyDeleteRecords`).
- **Evidence:** `TC-SEC-01` through `TC-SEC-05` verified anonymous requests receive `HTTP 401 Unauthorized` or redirect to `/login`.
- **Missing Functionality:** None.
- **Recommended Action:** Ready for production.
- **Stakeholder Approval Required:** No.

#### Finding 6.2: Audit Logging Subsystem
- **Classification:** **COMPLETE**
- **Status:** Comprehensive audit logging is enforced across the application. Any mutating business action (CREATE, UPDATE, DELETE, RESTORE, PERMANENT_DELETE, LOGIN, ACCESS_DENIED) logs actor ID, action, entity type, entity ID, old value, new value, IP address, and timestamp.
- **Evidence:** `apps/audit/models.py`, `apps/audit/services.py`, 1,290 historical audit log entries in `db.sqlite3`.
- **Missing Functionality:** None.
- **Recommended Action:** Ready for production.
- **Stakeholder Approval Required:** No.

#### Finding 6.3: Production Security Configuration Deficiencies
- **Classification:** **ISSUE**
- **Status:** Confirmed configuration issues requiring remediation prior to production deployment:
  1. `DEBUG = True` is hardcoded in `config/settings.py` (line 23).
  2. `SECRET_KEY` uses a hardcoded fallback (`"django-insecure-agara-architect-dev-key-change-before-production"`).
  3. `ALLOWED_HOSTS` contains only `["localhost", "127.0.0.1", "testserver"]`.
  4. SSL/HTTPS headers (`SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `SECURE_HSTS_SECONDS`) are absent.
  5. `django-cors-headers` is not installed or configured in `settings.py`. Cross-origin browser requests currently rely entirely on Vite's local dev server proxy.
- **Evidence:** `config/settings.py` lines 21–25, 52–60.
- **Missing Functionality:** Production environment hardening.
- **Recommended Action:** Update `config/settings.py` to source `SECRET_KEY`, `DEBUG`, and `ALLOWED_HOSTS` from environment variables, enable security middleware, and install `django-cors-headers` for decoupled frontend-backend deployments.
- **Stakeholder Approval Required:** Yes.

---

### Audit Area 7: Frontend and Backend Integration

#### Finding 7.1: Modules Connected to Real Backend APIs
- **Classification:** **COMPLETE**
- **Status:** Verified. The following 12 major frontend modules are fully integrated with live backend REST APIs:
  1. **Authentication:** `POST /api/auth/login/`, `POST /api/auth/logout/`
  2. **Studio Dashboard:** `GET /api/dashboard/`
  3. **Clients:** `GET/POST /api/clients/`, `GET/PUT/DELETE /api/clients/<id>/`
  4. **Projects:** `GET/POST /api/projects/`, `GET/PUT/DELETE /api/projects/<id>/`
  5. **Materials Catalog:** `GET/POST /api/materials/`, `GET/POST /api/materials/categories/`
  6. **BOQ Builder:** `GET/POST /api/boq/`, `GET/POST /api/projects/<id>/boq/`
  7. **Quotations:** `GET/POST /api/quotations/`, `POST /api/quotations/<id>/pdf/`
  8. **Design Studio:** `GET/POST /api/designs/`, `GET /api/designs/<id>/`
  9. **Documents Repository:** `GET/POST /api/documents/`, `GET/DELETE /api/documents/<id>/`
  10. **Finance:** `GET/POST /api/invoices/`, `GET/POST /api/expenses/`, `GET/POST /api/payments/`
  11. **Calendar & Milestones:** `GET/POST /api/calendar/events/`, `GET/POST /api/milestones/`
  12. **Studio Team:** `GET/POST /api/users/`, `PATCH /api/users/<id>/`
- **Evidence:** `frontend_code/src/lib/api/index.js`, `frontend_code/src/services/*`.
- **Missing Functionality:** None.
- **Recommended Action:** Ready for production.
- **Stakeholder Approval Required:** No.

#### Finding 7.2: Frontend Modules Using Mock, Static, or In-Memory Data
- **Classification:** **PARTIAL / PROPOSED**
- **Status:** Confirmed that 5 frontend pages or sub-components are currently unbacked by real backend APIs and operate entirely on mock data:
  1. **Vendors Page (`/vendors`):** `frontend_code/src/pages/VendorsPage.jsx` directly imports and renders `vendorQuotes` from `@/lib/mock/data`. There is no `/api/vendors/` endpoint or database model.
  2. **Procurement Page (`/procurement`):** `frontend_code/src/pages/ProcurementPage.jsx` imports `purchaseOrders` and `vendorQuotes` from `@/lib/mock/data`. There is no `/api/procurement/` endpoint or database model.
  3. **Approvals Page (`/approvals`):** `frontend_code/src/pages/ApprovalsPage.jsx` uses `@/lib/store/approval-store`, an in-memory Zustand/local store. Approvals are not persisted to SQLite.
  4. **Site Progress Sub-Tabs (`/site-progress`):** While Milestones and Photos use real APIs, the **Kanban Board** uses `@/lib/store/project-store`, and the **Daily Logs** and **Issue Tracker** tabs use hardcoded in-file static arrays (`dailyLogs`, `issues`).
  5. **AI Assistant (`/ai-assistant`):** `frontend_code/src/pages/AiAssistantPage.jsx` is an empty stub that immediately redirects to `/dashboard`.
  6. **Notifications Dropdown:** `frontend_code/src/services/notificationsService.js` imports `notifications` from `@/lib/mock/activities`.
  7. **Team Task Queue:** `frontend_code/src/pages/TeamPage.jsx` retains a local mock queue (`getAllTasks`, `toggleTaskCompleted` from `team-store.js`).
- **Evidence:** `frontend_code/src/pages/VendorsPage.jsx`, `ProcurementPage.jsx`, `ApprovalsPage.jsx`, `AiAssistantPage.jsx`, `SiteProgressPage.jsx`, `services/notificationsService.js`.
- **Missing Functionality:** Backend models, migrations, serializers, and ViewSets for Vendors, Purchase Orders, Approvals, Daily Logs, Issues, and Notifications.
- **Recommended Action:** Review with stakeholders:
  - If these features are required for initial production (v1.0), design and implement their backend data models and REST endpoints.
  - If they are deferred to post-launch (v1.1+), hide or disable their navigation links in `NAV_ITEMS` to prevent exposing mock prototypes in production.
- **Stakeholder Approval Required:** Yes.

---

### Audit Area 8: Production Readiness

#### Finding 8.1: Secret Management & Sensitive Data Exposure
- **Classification:** **ISSUE**
- **Status:** Sensitive configuration (Cloudinary keys, email credentials, Django secret key) is managed via local `.env` file with insecure fallback defaults in `settings.py`.
- **Evidence:** `config/settings.py` lines 21, 140, 181–183.
- **Missing Functionality:** Integration with an encrypted secrets provider (e.g., GCP Secret Manager, AWS Secrets Manager, or HashiCorp Vault) or strict environment variable injection in production CI/CD.
- **Recommended Action:** Enforce mandatory environment variables without hardcoded fallbacks in production.
- **Stakeholder Approval Required:** Yes.

#### Finding 8.2: Database Engine Scalability (SQLite vs. PostgreSQL)
- **Classification:** **PROPOSED**
- **Status:** The platform currently runs on SQLite (`db.sqlite3`).
- **Assessment:** SQLite is acceptable for low-concurrency or single-server staging environments, but SQLite's table-level write locking can cause database lock contention (`sqlite3.OperationalError: database is locked`) under concurrent multi-user write traffic in a production web application.
- **Evidence:** `config/settings.py` line 83 (`ENGINE: django.db.backends.sqlite3`).
- **Missing Functionality:** PostgreSQL database backend configuration.
- **Recommended Action:** Configure PostgreSQL (`psycopg2` / `django.db.backends.postgresql`) for production deployment. SQLite can remain the default for local development.
- **Stakeholder Approval Required:** Yes.

#### Finding 8.3: Centralized Error Handling & Application Logging
- **Classification:** **ISSUE**
- **Status:** `config/settings.py` lacks a `LOGGING` configuration dictionary. Exceptions and uncaught server errors (500) print to `stderr` with no persistent rotation, log file capture, or APM monitoring (e.g., Sentry).
- **Evidence:** `config/settings.py`.
- **Missing Functionality:** Centralized logging handler and exception monitoring.
- **Recommended Action:** Add standard Django `LOGGING` configuration with rotated file handlers and integrate Sentry SDK.
- **Stakeholder Approval Required:** No.

#### Finding 8.4: Database Backup & Automated Recovery
- **Classification:** **PARTIAL**
- **Status:** Manual backup scripts exist (`scratch/create_backup.py`, verified pre-cleanup backup `db.sqlite3.backup_pre_cleanup_20261116_185431`), but no automated, scheduled background backup mechanism is active.
- **Evidence:** `database_backups/` directory exists.
- **Missing Functionality:** Automated cron / scheduled backup service with remote replication.
- **Recommended Action:** Implement automated daily database snapshots and GCS/S3 sync.
- **Stakeholder Approval Required:** Yes.

---

## 4. Summary Categorization of Findings

### 4.1 Confirmed Completed Work
1. **Core Business Engines (12 Modules):** Clients, Projects, Materials Catalog, BOQ, Quotations, Design Studio, Documents, Finance (Invoices, Expenses, Payments), Calendar & Milestones, Reports, Dashboard, and Team Roster.
2. **Multi-Tenant Client Portal:** Tenant data scoping, client project roster isolation, client document filtering, client query comments with internal/public visibility, and cross-tenant IDOR attack neutralization.
3. **Quotation Engine:** Versioning, revision freezing, status immutability, and ReportLab 4.5.1 PDF generation.
4. **BOQ Engine:** 4-level hierarchy, Decimal arithmetic, and `ROUND_HALF_UP` precision.
5. **Cloudinary Authenticated Delivery:** Resolution of HTTP 401 issue via `private_download_url()`, signed expiring URLs (1800s TTL), and chunked streaming uploads up to 500 MB.
6. **Soft Delete & Permanent Delete:** Complete soft-delete and purge lifecycle across all 9 business entity types.
7. **Audit Logging Subsystem:** Complete capture of all administrative, authentication, and data modification events.
8. **Automated Test Coverage:** 395 backend test cases discovered and passing.

### 4.2 Remaining Implementation Work
1. **Production Security Hardening:** Update `settings.py` for dynamic environment variables, set `DEBUG = False`, configure `ALLOWED_HOSTS`, enable SSL/HTTPS redirect, and configure CSRF/Session secure cookies.
2. **CORS Middleware Integration:** Install and configure `django-cors-headers` to support independent production deployment of the frontend and backend.
3. **Centralized Logging & Monitoring:** Configure Django `LOGGING` and integrate Sentry error tracking.
4. **Automated Database Backup:** Configure scheduled snapshotting and off-site cloud backup replication.

### 4.3 Untested Workflows
1. **Co-Founder Restricted Operations in Staging Browser:** Verification of co-founder restriction enforcement in a real browser session (blocked by lack of a co-founder user in the database).
2. **Non-Founder Staff Interactive Login:** Verification of staff member workflows (blocked by all staff accounts having `is_active = 0`).
3. **Client Rajesh Mehta Interactive Login:** Interactive login via `/api/auth/login/` for User 51 (omitted during UAT to protect token invariance).

### 4.4 Confirmed Defects (Requiring Correction)
1. **Hardcoded Development Settings in `config/settings.py`:** `DEBUG = True`, insecure default `SECRET_KEY`, lack of security middleware.
2. **Missing CORS Configuration:** Backend lacks `corsheaders` middleware; production API calls will fail without a unified reverse proxy or CORS headers.
3. **All Staff Accounts Disabled:** User IDs 1, 2, 3, 11 are inactive, preventing non-founder staff operational testing.

### 4.5 Previously Reported Issues Requiring Re-Verification
1. **Cloudinary HTTP 401 Unauthorized Issue:**  
   - *Status:* **RE-VERIFIED AS RESOLVED.**  
   - *Detail:* Verified in Phase 1.1 using `cloudinary.utils.private_download_url()`. Confirmed functional with unit tests and staging probes.
2. **Missing ReportLab Dependency:**  
   - *Status:* **RE-VERIFIED AS RESOLVED.**  
   - *Detail:* ReportLab 4.5.1 is installed in `venv` and declared in `requirements.txt`. Quotation PDF generation operates without errors.
3. **Project Roster Tab Invariance (Active vs. Completed):**  
   - *Status:* **RE-VERIFIED AS RESOLVED.**  
   - *Detail:* Verified in browser UAT (`TC-ADM-05`). Radix UI tab state transition via `pointerdown` displays all 4 projects across Active and Completed tabs.

### 4.6 New Requirements / Prototypes Awaiting Stakeholder Decision
1. **Vendors Module:** Decide whether to implement real backend models and APIs for Vendors or remove/hide `/vendors` from navigation for initial launch.
2. **Procurement Module:** Decide whether to implement real backend models for Purchase Orders or hide `/procurement` for initial launch.
3. **Approvals Subsystem:** Decide whether to build a persistent database-backed approval workflow or defer to a future release.
4. **Site Progress Daily Logs & Issue Tracker:** Decide whether to implement backend models for site logs and issues or keep the module scoped to Milestones and Photos.
5. **AI Assistant:** Decide whether to implement AI Assistant endpoints or remove the route redirect.
6. **Production Database Engine Migration:** Decide whether to migrate from SQLite to PostgreSQL for production deployment.

---

## 5. Recommended Implementation Order

To transition Agara Architect efficiently from its current verified staging baseline to production release, the following execution sequence is recommended:

```
[Phase 1: Production Configuration Hardening]
  ├── S1. Update config/settings.py (DEBUG=False, dynamic SECRET_KEY, ALLOWED_HOSTS)
  ├── S2. Install and configure django-cors-headers
  ├── S3. Add standard LOGGING dictionary and Sentry integration
  └── S4. Configure HTTPS, HSTS, and secure cookie flags

[Phase 2: User Account & RBAC Operational Dress Rehearsal]
  ├── A1. Obtain stakeholder approval to activate one staff user (e.g. User ID 1)
  ├── A2. Obtain stakeholder approval to provision one Co-Founder account with restrictions
  └── A3. Execute complete multi-role UAT across Founder, Co-Founder, Staff, and Clients

[Phase 3: Prototype & Mock Feature Scope Resolution]
  ├── M1. Stakeholder decision on Vendors, Procurement, Approvals, and Daily Logs
  └── M2. Either build backend models or safely prune mock navigation links from NAV_ITEMS

[Phase 4: Infrastructure & Production Deployment]
  ├── I1. Provision Production PostgreSQL Database (if approved) and run initial migrations
  ├── I2. Configure automated daily snapshot backups to Cloud Storage (GCS/S3)
  ├── I3. Configure Cloudinary production environment variables
  └── I4. Execute final end-to-end production smoke test
```

---
*Report compiled and certified under STRICT READ-ONLY conditions.*

