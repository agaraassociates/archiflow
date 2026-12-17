# Agara Architect — Pre-Cleanup Demo Data Inventory & Safety Report

**Date:** 2026-10-24  
**Audit Mode:** STRICT READ-ONLY INVESTIGATION  
**Target:** Database `Agara/db.sqlite3` & Cloudinary External Assets  
**Scope:** Inventory of test/demo candidates, dependency counts, classification, and safe cleanup order.

---

## 1. Candidate Classification & Evidence

Every project and client in the database was inspected against creation timestamps, naming patterns, associated client companies, and activity history.

### Category A: Explicitly Confirmed Test Data (Safe to Clean Upon Approval)

| Entity Type | ID | Name | Parent / Association | Evidence | Current Status |
| :--- | :---: | :--- | :--- | :--- | :---: |
| **Project** | **28** | Postman Test Project Updated | Client 13 (Kiran Desai) | Explicit "Postman Test Project" naming marker; created 2026-09-23 during API validation suite. | `is_deleted=True` (Recycle Bin) |
| **Project** | **29** | Postman Test Project | Client 13 (Kiran Desai) | Explicit "Postman Test Project" naming marker; created 2026-09-23 during API validation suite. | `is_deleted=True` (Recycle Bin) |
| **Project** | **32** | E2E Luxury Villa | Client 23 (E2E Architect Client) | Explicit "E2E" marker in project and client name; dummy Cloudinary public IDs (`test/e2e-pdf`); created 2026-10-12 during end-to-end tests. | `is_deleted=False` (Active) |
| **Client** | **23** | E2E Architect Client | Company: "E2E Studio" | Test client created specifically for automated E2E testing of Project 32. | `is_deleted=False` (Active) |
| **Client** | **25** | pawan kalyan | Company: None | Ad-hoc manual UI testing entry; created 2026-10-13; 0 projects, 0 documents. | `is_deleted=True` (Recycle Bin) |
| **Client** | **26** | ravi | Company: None | Ad-hoc manual UI testing entry; created 2026-10-14; 0 projects, 0 documents. | `is_deleted=True` (Recycle Bin) |
| **Client** | **18** | Sitaram | Company: Sitaram Pvt Company | Test client created during client lifecycle testing; 0 projects, 0 documents. | `is_deleted=True` (Recycle Bin) |
| **Client** | **20** | Sitaram Updated | Company: Sitaram Pvt Company | Test client created during client lifecycle testing; 0 projects; 1 test document. | `is_deleted=True` (Recycle Bin) |

---

### Category B: Hybrid & Scratchpad Records (NEEDS USER CONFIRMATION)

| Entity Type | ID | Name | Parent / Association | Evidence & Context | Current Status | Decision Required |
| :--- | :---: | :--- | :--- | :--- | :---: | :--- |
| **Project** | **13** | Aurora Tech Office | Client 13 (Kiran Desai) | **Originally seeded as a core demo project** on 2026-09-10, but subsequently used as a scratchpad for lifecycle testing. Soft-deleted and accumulated **51 designs** (mostly named "Live Test ..."), 10 quotations, and test invoices/payments. | `is_deleted=True` (Recycle Bin) | **CONFIRMATION NEEDED:** Should Project 13 be permanently purged, or restored with its test designs/quotations cleaned up to return it to clean demo state? |
| **Project** | **24** | HQ Modernization | Client 14 (Live Audit Client Pvt Ltd) | Created 2026-09-22 during "Live Audit" verification. Has 1 active invoice (`INV-LIVE-001`). | `is_deleted=False` (Active) | **CONFIRMATION NEEDED:** Purge as test artifact, or keep as a demo project? |
| **Client** | **14** | Live Audit Client Pvt Ltd | Company: Live Audit Group | Created 2026-09-22 as parent for Project 24. | `is_deleted=False` (Active) | **CONFIRMATION NEEDED:** Purge or keep? |
| **Client** | **15** | Standalone Client | Company: None | Created 2026-09-22 to verify client lifecycle without projects. Has 0 projects and 0 documents. | `is_deleted=False` (Active) | **CONFIRMATION NEEDED:** Purge or keep as an example of a new client? |

---

### Category C: Core Demo Portfolio Records (MUST NOT BE DELETED)

These records represent the baseline, realistic architectural demonstration data created on 2026-09-10. They contain complete, interconnected client workspaces, quotations, BOQs, materials, documents, and invoices representing real architectural deliverables:
- **Core Clients (6):**
  - ID 8: Rajesh & Priya Mehta (*Mehta Family Trust*)
  - ID 9: Vikram Kapoor (*Kapoor Textiles Pvt Ltd*)
  - ID 10: Anita Sharma
  - ID 11: Srinivas Reddy (*Reddy Hospitality Group*)
  - ID 12: Nisha Patel (*Patel Retail Chain*)
  - ID 13: Kiran Desai (*TechCorp India*)
- **Core Projects (8):**
  - ID 11: Skyline Villa (Rajesh & Priya Mehta)
  - ID 12: Lakeside Residence (Anita Sharma)
  - ID 14: Emerald Retail Flagship (Nisha Patel)
  - ID 15: Zen Penthouse (Anita Sharma)
  - ID 16: Royal Banquet Hall (Srinivas Reddy)
  - ID 17: Kapoor Textiles Showroom (Vikram Kapoor)
  - ID 18: Mehta Kitchen Renovation (Rajesh & Priya Mehta)
  - ID 19: Green Leaf Café (Nisha Patel)
- **Materials Catalog:**
  - 15 Categories, 287 Subcategories, 1,535 Construction Materials.

---

## 2. Related-Record Counts for Candidate Projects

| Candidate Project | Invoices (Act / Del) | Expenses (Act / Del) | Payments (Act / Del) | Documents (Act / Del) | Designs (Act / Del) | Milestones / Events | BOQs (Act / Del) | Quotations (Act / Del) | Cloudinary Assets |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **Project 28** (*Postman Test*) | 0 / 1 | 0 / 1 | 1 / 0 | 0 / 0 | 0 / 0 | 3 / 0 | 13 / 0 | 4 / 0 | None |
| **Project 29** (*Postman Test*) | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 1 / 0 | None |
| **Project 32** (*E2E Luxury Villa*)| 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 3 / 0 | 3 Quotation PDFs (`test/e2e-pdf`) |
| **Project 24** (*HQ Modernization*)| 1 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | None |
| **Project 13** (*Aurora Tech* — *Hybrid*)| 2 / 4 | 4 / 4 | 1 / 5 | 1 / 1 | 48 / 3 | 7 / 3 | 0 / 6 | 8 / 2 | Doc 14, Doc 4 (`seed/documents/doc-4`), QuoteVers 20–22, 51 Designs |

### Candidate Clients Related Data (Category A Clients)
- **Client 25 (pawan kalyan):** 0 Projects, 0 Documents.
- **Client 26 (ravi):** 0 Projects, 0 Documents.
- **Client 18 (Sitaram):** 0 Projects, 0 Documents.
- **Client 20 (Sitaram Updated):** 0 Projects, 1 Document (ID 11: `documents/client_20/dtuhvmt6r337rtcd9m6d.txt`).
- **Client 23 (E2E Architect Client):** 1 Project (Project 32), 0 Documents.

---

## 3. Dependency-Aware Cleanup Sequence

Due to Django foreign key `on_delete=models.PROTECT` rules and the explicit dependency checks inside [`apps/projects/services.py`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/services.py#L207-L224) and [`apps/clients/services.py`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/services.py#L207-L216), cleanup of any candidate project and client must occur in the following strict order:

```mermaid
flowchart TD
    S1["1. Delete Quotation Line Items & Quotations<br/>(Releases PROTECT on BOQ items; purges Cloudinary PDFs)"]
    S2["2. Delete BOQ Items, Categories, Floors, & BOQs<br/>(Releases PROTECT on Project & Materials)"]
    S3["3. Delete Financial Records<br/>(Payments first, then Invoices, then Expenses)"]
    S4["4. Delete Project Milestones & Calendar Events"]
    S5["5. Delete Documents & Designs<br/>(Purges Cloudinary assets via delete_file service)"]
    S6["6. Delete Projects<br/>(Requires project to be soft-deleted first, then permanent delete)"]
    S7["7. Delete Client Records<br/>(Only after all linked projects and documents are purged)"]

    S1 --> S2
    S2 --> S3
    S3 --> S4
    S4 --> S5
    S5 --> S6
    S6 --> S7
```

### Critical Dependency Rules Enforced by Services:
1. **Quotation Line Items before BOQ:** `QuotationLineItem.boq_item` is protected (`models.PROTECT`). Attempting to delete a BOQ while a quotation references it raises [`BoqPermanentDeleteBlockedError`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/boq/services.py#L46-L50).
2. **Payments before Invoices:** `Invoice.permanent_delete_invoice` explicitly checks `Payment.all_objects.filter(invoice=invoice).exists()` and raises [`InvoicePermanentDeleteBlockedError`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/services.py#L800-L804).
3. **All Project Dependencies before Project:** `Project.permanent_delete_project` verifies 9 related entities (`Invoice`, `Expense`, `Payment`, `Document`, `Design`, `CalendarEvent`, `ProjectMilestone`, `BOQ`, `Quotation`). Any single remaining record will block project deletion.
4. **All Projects and Documents before Client:** `Client.permanent_delete_client` verifies that 0 projects and 0 documents reference the client.
5. **Soft-Delete Precondition:** Every permanent delete service requires `record.is_deleted == True`. Active records (e.g. Project 32, Payment 10, Milestones 30/33/36) must be soft-deleted before they can be permanently deleted.

---

## 4. External Asset & Cloudinary Safety

1. **Remote Assets To Purge (If Category A Candidates Approved):**
   - Document ID 11 under Client 20: `documents/client_20/dtuhvmt6r337rtcd9m6d.txt`
   - Quotation PDFs for Project 32: `test/e2e-pdf`
2. **Protected Remote Assets (DO NOT PURGE):**
   - Seed documents (`seed/documents/doc-1` through `seed/documents/doc-8`).
   - Project 11, 12, 14, 16, 17, 18 contracts and drawings.
   - Any Cloudinary asset associated with Category C projects.

---

## 5. Backup & Verification Procedure

Before any cleanup operations are authorized or executed:
1. **Database Snapshot:**
   - Stop the running background server.
   - Create a copy of the SQLite file:
     `Copy-Item Agara\db.sqlite3 -Destination Agara\backups\db_backup_pre_cleanup.sqlite3`
   - Run SQLite integrity check: `PRAGMA integrity_check;`
2. **Dry-Run Validation:**
   - Execute the cleanup logic inside a `transaction.atomic()` block with `rollback` to verify that all dependency guards pass without errors.
3. **Audit Log Preservation:**
   - All permanent deletions must be routed through standard lifecycle services (`permanent_delete_project`, `permanent_delete_client`, etc.) so that audit logs record the actions with `permanent_deleted: True` and entity IDs.
4. **Post-Cleanup Health Check:**
   - Re-run `manage.py test apps.projects apps.clients` to confirm database referential integrity.

---

## 6. Minimal Safe Next Step

The audit is complete and the system remains strictly untouched.

To proceed safely, please confirm:
1. **Category A Candidates:** Do you approve the permanent deletion of confirmed test projects **ID 28** (*Postman Test Project Updated*), **ID 29** (*Postman Test Project*), **ID 32** (*E2E Luxury Villa*), and test clients **ID 18, 20, 23, 25, 26**?
2. **Category B Candidates:** What is your decision on **Project 13** (*Aurora Tech Office*), **Project 24** (*HQ Modernization*), **Client 14**, and **Client 15**?