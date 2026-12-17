# ARCHIFLOW / AGARA ARCHITECT — FINAL AUTHORIZATION ARCHITECTURE IMPLEMENTATION REPORT

**Document ID:** ARCHIFLOW-AUTH-IMPL-001 (Post-Remediation Rev 2.0)  
**Project:** Agara Architect (ArchiFlow)  
**Classification:** Backend Security & Authorization Architecture  
**Status:** **`PASS` — REMEDIATED, VERIFIED & READY FOR PRODUCTION HANDOFF (1,027 / 1,027 TESTS)**  
**Initial Date:** 27 November 2026 | **Remediation Date:** 03 December 2026  

---

## 1. Executive Summary

This report documents the remediated and verified **Two-Founder, Permission-Based Admin, and Isolated Client Authorization Architecture** for the Agara Architect (ArchiFlow) Django backend, incorporating both Phase 1 (P0) and Phase 2 (P1) security remediations:

1. **Two Equal Founders:** Exactly two Founder slots (`founder_slot` 1 and 2) backed by database CHECK and UNIQUE constraints, concurrency-safe allocation in `UserManager.create_user()`, and non-masking `User.save()`. Mutual and self-protection block cross-Founder changes, self-deactivation, self-deletion, and self-email/slot/system-flag tampering across API serializers, services, and Django `UserAdmin`.
2. **Permission-Based Admins (Default-Deny, Zero `is_superuser` Bypass):** `UserManager.create_superuser()` creates `role="admin"` with `restrictions={}`. No permission guard bypasses authorization on `is_superuser`. Admins receive zero access unless explicitly granted boolean `True` permissions from the exact **56-key canonical catalog across 15 modules**.
3. **Isolated Clients:** Client accounts access only assigned active records via explicit `client_allowed_methods`, receive omitted budgets on `ClientProjectSerializer`, receive HTTP 403 on studio-only resources (`tasks`, `issues`, `daily-logs`, `expenses`, `settings`, `communications`, `users`, deleted recycle bins), and generate `ACCESS_DENIED` audit events on cross-project access attempts (returning HTTP 404).
4. **Founder-Only Permanent Deletion:** All **13** hard-deletion API endpoints and **14** underlying permanent-delete services enforce active `UserRole.FOUNDER` strictly (`CanPermanentlyDeleteRecords` + `enforce_founder_only`).
5. **Financial Field Omission Across Dashboard, Reports, & PDFs:** Staff without `finance.view` have financial fields **omitted** completely (never zero-masked `"0.00"` or `null`), payment/financial alerts stripped, and `FINANCIAL_SUMMARY` PDF exports denied (`403` + `ACCESS_DENIED`).
6. **Append-Only Audit Logging:** `AuditLog.save()` (for updates) and `AuditLog.delete()` raise `PermissionError` at the ORM layer in addition to read-only Django admin configuration.

---

## 2. Two-Founder Equal Authority & DB Slot Architecture

- **Database Constraints (`apps/accounts/models.py`):**
  1. `valid_founder_slot_range`: `founder_slot IN (1, 2) OR founder_slot IS NULL`
  2. `unique_founder_slot_occupancy`: `UNIQUE(founder_slot) WHERE founder_slot IS NOT NULL`
  3. `founder_role_slot_consistency`: `(role = 'founder' AND founder_slot IS NOT NULL) OR (role != 'founder' AND founder_slot IS NULL)`
- **Slot Allocation & Non-Masking Save:** `UserManager.create_user()` allocates slots `1` and `2` atomically using `transaction.atomic()` + `select_for_update()` + savepoint `IntegrityError` retry when `role == "founder"` and `founder_slot` is omitted. `User.save()` delegates directly to `super().save(*args, **kwargs)` with no silent healing.
- **Preserved Production Founder Accounts (`db.sqlite3`):**
  - **Slot 1:** User ID `4` (`agaraassociates@gmail.com`)
  - **Slot 2:** User ID `34` (`rohitsharma45@gmail.com`)

---

## 3. Canonical 56-Permission Catalog Across 15 Modules

Authoritative definition in `apps/core/permissions.py` (`CANONICAL_PERMISSIONS`, exact count = **56**):

| # | Module | Exact Canonical Keys | Count |
| :-: | :--- | :--- | :---: |
| 1 | **Projects** | `projects.view`, `projects.create`, `projects.update`, `projects.delete`, `projects.restore` | 5 |
| 2 | **Client Queries** | `queries.view`, `queries.manage` | 2 |
| 3 | **Site Progress** | `site_progress.view`, `site_progress.manage` | 2 |
| 4 | **Clients & Portal** | `clients.view`, `clients.create`, `clients.update`, `clients.delete`, `clients.restore`, `clients.manage_portal` | 6 |
| 5 | **Client Communications** | `communications.view`, `communications.create` | 2 |
| 6 | **Finance** | `finance.view`, `finance.create`, `finance.update`, `finance.delete`, `finance.restore` | 5 |
| 7 | **BOQ** | `boq.view`, `boq.create`, `boq.update`, `boq.delete`, `boq.restore` | 5 |
| 8 | **Quotations** | `quotations.view`, `quotations.create`, `quotations.update`, `quotations.delete`, `quotations.restore`, `quotations.freeze`, `quotations.generate_pdf` | 7 |
| 9 | **Materials** | `materials.view`, `materials.create`, `materials.update`, `materials.delete`, `materials.restore` | 5 |
| 10 | **Designs** | `designs.view`, `designs.upload`, `designs.update`, `designs.delete`, `designs.restore` | 5 |
| 11 | **Documents** | `documents.view`, `documents.upload`, `documents.update`, `documents.delete`, `documents.restore` | 5 |
| 12 | **Calendar** | `calendar.view`, `calendar.manage` | 2 |
| 13 | **Reports & Dashboard** | `reports.view`, `reports.export` | 2 |
| 14 | **Settings** | `settings.view`, `settings.update` | 2 |
| 15 | **User Directory** | `users.view` | 1 |
| | **Total** | | **56** |

`UserCreateSerializer` and `UserUpdateSerializer` strictly accept only keys inside `CANONICAL_PERMISSIONS` with explicit `bool` values (`True` or `False`).

---

## 4. Founder-Only Permanent Deletion Routes (13 Routes)

| Resource | Route Pattern | View Class | Service Guard |
| :--- | :--- | :--- | :--- |
| **Projects** | `DELETE /api/projects/<project_id>/permanent/` | `ProjectPermanentDeleteView` | `permanent_delete_project` (`enforce_founder_only`) |
| **Clients** | `DELETE /api/clients/<client_id>/permanent/` | `ClientPermanentDeleteView` | `permanent_delete_client` (`enforce_founder_only`) |
| **BOQ** | `DELETE /api/boq/<boq_id>/permanent/` | `BoqPermanentDeleteView` | `permanent_delete_boq` (`enforce_founder_only`) |
| **Quotations** | `DELETE /api/quotations/<quotation_id>/permanent/` | `QuotationPermanentDeleteView` | `permanent_delete_quotation` (`enforce_founder_only`) |
| **Material Categories** | `DELETE /api/materials/categories/<category_id>/permanent/` | `MaterialCategoryPermanentDeleteView` | `permanent_delete_category` (`enforce_founder_only`) |
| **Material Subcategories** | `DELETE /api/materials/subcategories/<subcategory_id>/permanent/` | `MaterialSubcategoryPermanentDeleteView` | `permanent_delete_subcategory` (`enforce_founder_only`) |
| **Materials** | `DELETE /api/materials/<material_id>/permanent/` | `MaterialPermanentDeleteView` | `permanent_delete_material` (`enforce_founder_only`) |
| **Designs** | `DELETE /api/designs/<design_id>/permanent/` | `DesignPermanentDeleteView` | `permanent_delete_design` (`enforce_founder_only`) |
| **Documents** | `DELETE /api/documents/<document_id>/permanent/` | `DocumentPermanentDeleteView` | `permanent_delete_document` (`enforce_founder_only`) |
| **Invoices** | `DELETE /api/invoices/<invoice_id>/permanent/` | `InvoicePermanentDeleteView` | `permanent_delete_invoice` (`enforce_founder_only`) |
| **Expenses** | `DELETE /api/expenses/<expense_id>/permanent/` | `ExpensePermanentDeleteView` | `permanent_delete_expense` (`enforce_founder_only`) |
| **Payments** | `DELETE /api/payments/<payment_id>/permanent/` | `PaymentPermanentDeleteView` | `permanent_delete_payment` (`enforce_founder_only`) |
| **Users** | `DELETE /api/users/<pk>/` | `UserDetailView` | `permanent_delete_user_account` (Founder-only) |

*(Calendar event and project milestone permanent-delete service functions in `apps/calendar/services.py` are similarly protected by `enforce_founder_only`.)*

---

## 5. Verification Summary

- `manage.py check`: **`0 issues (0 silenced)`** (`PASS`)
- `manage.py makemigrations --check --dry-run`: **`No changes detected`** (`PASS`)
- `manage.py test apps --verbosity=1`: **`Ran 1027 tests — OK`** (`1,027 passed`, `0 failed`, `0 errors`, `0 skipped`) — **`PASS`**
- Supporting reports:
  - [AUTHORIZATION_REMEDIATION_PHASE_1_REPORT.md](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/docs/AUTHORIZATION_REMEDIATION_PHASE_1_REPORT.md)
  - [AUTHORIZATION_REMEDIATION_PHASE_2_REPORT.md](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/docs/AUTHORIZATION_REMEDIATION_PHASE_2_REPORT.md)
  - [AUTHORIZATION_REMEDIATION_TEST_REPORT.md](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/docs/AUTHORIZATION_REMEDIATION_TEST_REPORT.md)
