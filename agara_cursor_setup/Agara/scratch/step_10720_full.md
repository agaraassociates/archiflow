# Agara Architect — Final Pre-Cleanup Verification & Execution Plan

**Date:** 2026-10-24  
**Audit Mode:** STRICT READ-ONLY VERIFICATION & PLANNING  
**Target:** Database `Agara/db.sqlite3` & Cloudinary External Storage  
**Execution Status:** NO ACTIONS EXECUTED (Zero modifications to database, schema, code, or Cloudinary assets).

---

## 1. Verification Summary

A rigorous, read-only inspection was performed across all candidate projects, clients, and their entire transitive dependency trees in `Agara/db.sqlite3`. Every related model was audited against the active backend lifecycle services in `apps/projects/services.py`, `apps/clients/services.py`, `apps/boq/services.py`, `apps/quotations/services.py`, `apps/documents/services.py`, and `apps/designs/services.py`.

### Status by Candidate Group

| Candidate | Record Type | Current Lifecycle State | Verification Status | Primary Action / Blocker |
| :--- | :--- | :--- | :---: | :--- |
| **Project 28** | Postman Test Project Updated | Soft-Deleted (`is_deleted=True`) | **BLOCKED** | Blocked by 1 active payment, 3 active milestones, 13 active BOQs, 4 active quotations. |
| **Project 29** | Postman Test Project | Soft-Deleted (`is_deleted=True`) | **BLOCKED** | Blocked by 1 active quotation (`Quotation #21`). |
| **Project 32** | E2E Luxury Villa | Active (`is_deleted=False`) | **BLOCKED** | Active project; contains 3 quotations with `is_frozen=True` which strictly block standard permanent deletion. |
| **Client 18** | Sitaram | Soft-Deleted (`is_deleted=True`) | **PASS** | 0 projects, 0 documents. Ready for direct permanent delete. |
| **Client 20** | Sitaram Updated | Soft-Deleted (`is_deleted=True`) | **BLOCKED** | Blocked by active `Document #11` (`documents/client_20/dtuhvmt6r337rtcd9m6d.txt`). |
| **Client 23** | E2E Architect Client | Active (`is_deleted=False`) | **BLOCKED** | Active client; blocked by active child `Project #32`. |
| **Client 25** | pawan kalyan | Soft-Deleted (`is_deleted=True`) | **PASS** | 0 projects, 0 documents. Ready for direct permanent delete. |
| **Client 26** | ravi | Soft-Deleted (`is_deleted=True`) | **PASS** | 0 projects, 0 documents. Ready for direct permanent delete. |
| **Project 13** | Aurora Tech Office | Soft-Deleted (`is_deleted=True`) | **PENDING USER CONFIRMATION** | Hybrid record: original seed demo project containing subsequent test artifacts (51 designs, 10 quotes). |
| **Project 24** | HQ Modernization | Active (`is_deleted=False`) | **PENDING USER CONFIRMATION** | Live audit project with 1 active invoice (`INV-LIVE-001`). Decision pending. |
| **Client 14** | Live Audit Client Pvt Ltd | Active (`is_deleted=False`) | **PENDING USER CONFIRMATION** | Parent of Project 24. Decision pending. |
| **Client 15** | Standalone Client | Active (`is_deleted=False`) | **PENDING USER CONFIRMATION** | Empty client created for lifecycle isolation test. Decision pending. |

---

## 2. Category A Candidate-by-Candidate Findings

### 2.1. Project 28 — "Postman Test Project Updated"
- **Existence & Lifecycle State:** Exists. `is_deleted = True` (in Recycle Bin). Created: `2026-09-23 10:09:13 UTC`.
- **Parent Client:** Client 13 (*Kiran Desai* — Core Demo Client).
- **Direct & Indirect Related Records:**
  - Invoices (1): `Invoice #18` (`is_deleted=True`, amount: ₹50,000.00).
  - Payments (1): `Payment #10` (**`is_deleted=False`**, amount: ₹15,000.00, `invoice_id=None`).
  - Expenses (1): `Expense #33` (`is_deleted=True`, category: "Materials", amount: ₹25,000.00).
  - Project Milestones (3): `Milestone #30`, `Milestone #33`, `Milestone #36` (**`is_deleted=False`**).
  - Calendar Events (0): None.
  - Documents (0): None.
  - Designs (0): None.
  - BOQs (13): `BOQ #12` through `BOQ #24` (**`is_deleted=False`**, containing 1 `BOQItem` total).
  - Quotations (4): `Quotation #11`, `#13`, `#14`, `#38` (**`is_deleted=False`**, all draft status).
- **Dependency Guards Blocking Permanent Deletion:**
  - `permanent_delete_project(28)` executes:
    `related_checks = [("invoice", Invoice.all_objects.filter(project=p).exists()), ...]`
  - It will raise [`ProjectPermanentDeleteBlockedError`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/services.py#L37-L43):
    `"Cannot permanently delete project. Related invoice, expense, payment, project milestone, BOQ, quotation records exist."`
- **Independent Confirmation of Linked Records:**
  - All 13 BOQs, 4 quotations, 1 payment, 1 invoice, 1 expense, and 3 milestones were confirmed created during the 2026-09-23 Postman test suite. None contain production or demo deliverables.
- **Cloudinary Assets:** None.
- **Risk to Core Demo Records:** None. Deleting Project 28 and its child items does not alter parent Client 13 or shared materials catalog.

---

### 2.2. Project 29 — "Postman Test Project"
- **Existence & Lifecycle State:** Exists. `is_deleted = True` (in Recycle Bin). Created: `2026-09-23 10:40:42 UTC`.
- **Parent Client:** Client 13 (*Kiran Desai* — Core Demo Client).
- **Direct & Indirect Related Records:**
  - Quotations (1): `Quotation #21` (**`is_deleted=False`**, title: "Happy", status: "draft", lines: 1).
  - Invoices, Payments, Expenses, Milestones, Events, Documents, Designs, BOQs: 0.
- **Dependency Guards Blocking Permanent Deletion:**
  - Blocked by `Quotation #21`. Raises `ProjectPermanentDeleteBlockedError: Related quotation records exist.`
- **Independent Confirmation of Linked Records:**
  - `Quotation #21` is an ad-hoc Postman test quotation created on 2026-09-23.
- **Cloudinary Assets:** None.
- **Risk to Core Demo Records:** None.

---

### 2.3. Project 32 — "E2E Luxury Villa"
- **Existence & Lifecycle State:** Exists. **`is_deleted = False`** (Active Project). Created: `2026-10-12 12:12:15 UTC`.
- **Parent Client:** Client 23 (*E2E Architect Client*).
- **Direct & Indirect Related Records:**
  - Quotations (3):
    - `Quotation #23`: title "Luxury Villa Interior Quotation", status "draft", version 1 has **`is_frozen = True`**, Cloudinary public ID `test/e2e-pdf`.
    - `Quotation #24`: title "Luxury Villa Interior Quotation", status "draft", version 1 has **`is_frozen = True`**, Cloudinary public ID `test/e2e-pdf`.
    - `Quotation #25`: title "Luxury Villa Interior Quotation", status "rejected", version 1 has **`is_frozen = True`**, Cloudinary public ID `test/e2e-pdf`.
  - Invoices, Payments, Expenses, Milestones, Events, Documents, Designs, BOQs: 0.
- **Dependency Guards Blocking Permanent Deletion:**
  1. `Project #32` is active. Calling `permanent_delete_project(32)` directly raises [`ProjectNotDeletedError`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/services.py#L29-L35).
  2. **CRITICAL SERVICE GUARD ON QUOTATIONS:** In [`apps/quotations/services.py#L385`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/quotations/services.py#L385):
     ```python
     if any(v.is_frozen for v in versions):
         raise QuotationPermanentDeleteBlockedError("Quotations with frozen versions cannot be permanently deleted.")
     ```
     Because all 3 quotations have frozen versions, standard API permanent deletion will abort. An explicit administrative unfreeze or database resolution is required before these quotations can be purged.
- **Independent Confirmation of Linked Records:**
  - All 3 quotations were generated during automated E2E test runs on 2026-10-12.
- **Cloudinary Assets:**
  - All 3 quotation versions reference dummy public ID `test/e2e-pdf`.
- **Risk to Core Demo Records:** None.

---

### 2.4. Client 18 — "Sitaram"
- **Existence & Lifecycle State:** Exists. `is_deleted = True`. Created: `2026-09-22 22:08:29 UTC`.
- **Direct & Indirect Related Records:** Projects: 0; Documents: 0.
- **Dependency Guards:** None. Passes [`apps/clients/services.py`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/services.py#L207-L216) checks.
- **Cloudinary Assets:** None.
- **Risk to Core Demo Records:** None. Ready for permanent delete.

---

### 2.5. Client 20 — "Sitaram Updated"
- **Existence & Lifecycle State:** Exists. `is_deleted = True`. Created: `2026-09-22 22:14:31 UTC`.
- **Direct & Indirect Related Records:**
  - Projects: 0.
  - Documents (1): `Document #11` (**`is_deleted=False`**, name: "A", Cloudinary public ID: `documents/client_20/dtuhvmt6r337rtcd9m6d.txt`).
- **Dependency Guards Blocking Permanent Deletion:**
  - In `permanent_delete_client(20)`, [`client_has_any_documents`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/services.py#L67-L79) checks `Document.all_objects.filter(client_id=20).exists()`.
  - Raises [`ClientPermanentDeleteBlockedError`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/services.py#L44-L50): `"Cannot permanently delete client. Related documents exist."`
- **Cloudinary Assets:**
  - Public ID: `documents/client_20/dtuhvmt6r337rtcd9m6d.txt`.
  - Service responsible for cleanup: [`apps.documents.services.permanent_delete_document`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/documents/services.py#L293-L340) calls `delete_file(public_id=..., resource_type='raw')`.
- **Risk to Core Demo Records:** None.

---

### 2.6. Client 23 — "E2E Architect Client"
- **Existence & Lifecycle State:** Exists. **`is_deleted = False`** (Active Client). Created: `2026-10-12 12:12:15 UTC`.
- **Direct & Indirect Related Records:**
  - Projects (1): `Project #32` (Active).
  - Documents: 0.
- **Dependency Guards Blocking Permanent Deletion:**
  - Blocked by active `Project #32`. Cannot be soft-deleted ([`ClientDeletionBlockedError`](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/clients/services.py#L6-L15)) or permanently deleted until `Project #32` is completely resolved and purged.
- **Cloudinary Assets:** None directly on client.
- **Risk to Core Demo Records:** None.

---

### 2.7. Client 25 — "pawan kalyan"
- **Existence & Lifecycle State:** Exists. `is_deleted = True`. Created: `2026-10-13 12:42:11 UTC`.
- **Direct & Indirect Related Records:** Projects: 0; Documents: 0.
- **Dependency Guards:** None. Passes all service checks.
- **Cloudinary Assets:** None.
- **Risk to Core Demo Records:** None. Ready for permanent delete.

---

### 2.8. Client 26 — "ravi"
- **Existence & Lifecycle State:** Exists. `is_deleted = True`. Created: `2026-10-14 15:00:42 UTC`.
- **Direct & Indirect Related Records:** Projects: 0; Documents: 0.
- **Dependency Guards:** None. Passes all service checks.
- **Cloudinary Assets:** None.
- **Risk to Core Demo Records:** None. Ready for permanent delete.

---

## 3. Category B Findings — All Decisions Pending User Confirmation

### 3.1. Project 13 — "Aurora Tech Office" (**PENDING USER CONFIRMATION**)
Project 13 is currently in the Recycle Bin (`is_deleted=True`, deleted at `2026-09-23 12:10:18 UTC`).  
Our deep timestamp inspection proves it is a **hybrid record** with two completely distinct operational layers:

```
                      PROJECT 13: AURORA TECH OFFICE
                                    │
         ┌──────────────────────────┴──────────────────────────┐
         ▼                                                     ▼
ORIGINAL DEMO CONTENT (2026-09-10)          SUBSEQUENT TEST ARTIFACTS (2026-09-22 to 2026-10-22)
• Invoice #9 (INV-004, ₹1,500,000)          • Invoices #13, #14, #15, #16, #17 (INV-V-13)
• Payment #4 (₹1,500,000 linked to INV-004) • Payments #5, #6, #7, #8, #9 (₹50,000 test entries)
• Expenses #8, #9, #10 (Consultancy,        • Expenses #28, #29, #30, #31, #32 (site_overhead)
  Design, Materials: ₹3,200,000 total)       • 51 Designs (mostly "Live Test ..." pointing
• Document #4 ("Space Planning Spec",         to 'designs/project_1/test_file')
  Cloudinary: seed/documents/doc-4)         • Milestones #27, #28, #29, #31, #32, #34, #35
• Calendar Events #8, #10, #12 (Client      • BOQs #6, #7, #8, #9, #10, #11 (API test runs)
  reviews and presentations)                • Quotations #6 to #19 (API test runs)
                                            • Document #14 ("Project Summary Report" export)
```

#### Detailed Inventory by Entity

| Entity Type | Original Demo Content (Preserve Candidate) | Test Artifacts (Cleanup Candidate) | Total Count |
| :--- | :--- | :--- | :---: |
| **Invoices** | `Invoice #9` (INV-004, Active, ₹1.5M) | `Invoice #13, #14, #15, #16` (Deleted), `Invoice #17` (Active) | 6 |
| **Payments** | `Payment #4` (Active, ₹1.5M linked to INV-004) | `Payment #5, #6, #7, #8, #9` (Deleted, ₹50k each) | 6 |
| **Expenses** | `Expense #8, #9, #10` (Active, ₹3.2M total) | `Expense #28, #29, #30, #31` (Deleted), `Expense #32` (Active) | 8 |
| **Documents**| `Document #4` (Deleted, `seed/documents/doc-4`)| `Document #14` (Active, export report) | 2 |
| **Designs** | None (0 designs existed in initial seed) | **51 Designs** (48 active, 3 deleted; 40+ titled "Live Test") | 51 |
| **Milestones**| None (Milestones 27-35 created during tests)| `Milestones #27, #28, #29, #31, #32, #34, #35` (Deleted) | 7 |
| **Calendar** | `Event #8, #10, #12` (Active) | None | 3 |
| **BOQs** | None | `BOQs #6, #7, #8, #9, #10, #11` (All soft-deleted) | 6 |
| **Quotations**| None | `Quotations #6, #7, #8, #9, #10, #15, #16, #17, #18, #19` | 10 |

#### User Decision Required:
- **Option 1 (Full Permanent Purge):** Delete all 51 designs, 10 quotations, 6 BOQs, 8 expenses, 6 payments, 6 invoices, 7 milestones, 2 documents, and Project 13 itself.
- **Option 2 (Selective Surgical Clean & Restore):** Purge only the test artifacts (51 test designs, 10 test quotations, test invoices 13-17, test payments 5-9, test expenses 28-32, test BOQs 6-11), restore `Document #4`, and restore `Project #13` to its pristine initial demo state.
- **Option 3 (Leave As-Is in Recycle Bin):** Take no action on Project 13.

---

### 3.2. Project 24 — "HQ Modernization" (**PENDING USER CONFIRMATION**)
- **State:** Active (`is_deleted=False`). Created: `2026-09-22 07:05:37 UTC`.
- **Parent:** Client 14 (*Live Audit Client Pvt Ltd*).
- **Related Records:** 1 Invoice (`Invoice #11`, `INV-LIVE-001`, Active, amount: ₹1,500,000.00). 0 expenses, 0 payments, 0 documents, 0 designs, 0 milestones, 0 BOQs, 0 quotations.
- **User Decision Required:** Confirm whether to keep this as an active commercial modernization demo project or mark it for lifecycle soft-delete and purge.

---

### 3.3. Client 14 — "Live Audit Client Pvt Ltd" (**PENDING USER CONFIRMATION**)
- **State:** Active (`is_deleted=False`). Created: `2026-09-22 07:05:37 UTC`.
- **Related Records:** Parent of Project 24.
- **User Decision Required:** Tied directly to the decision on Project 24.

---

### 3.4. Client 15 — "Standalone Client" (**PENDING USER CONFIRMATION**)
- **State:** Active (`is_deleted=False`). Created: `2026-09-22 07:05:37 UTC`.
- **Related Records:** 0 projects, 0 documents.
- **User Decision Required:** Confirm whether to keep as a standalone client example or delete.

---

## 4. Dependency Blockers & Required Prerequisite Actions

| Target Entity | Blocking Condition | Prerequisite Action Required | Service / Endpoint |
| :--- | :--- | :--- | :--- |
| **Client 20** | `Document #11` exists and is active | 1. Soft-delete `Document #11`<br/>2. Permanently delete `Document #11` | `soft_delete_document` (`DELETE /api/documents/11/`)<br/>`permanent_delete_document` (`DELETE /api/documents/11/permanent/`) |
| **Project 29** | `Quotation #21` exists and is active | 1. Soft-delete `Quotation #21`<br/>2. Permanently delete `Quotation #21` | `soft_delete_quotation` (`DELETE /api/quotations/21/`)<br/>`permanent_delete_quotation` (`DELETE /api/quotations/21/permanent/`) |
| **Project 28** | `Quotation #11, #13, #14, #38` exist and are active | 1. Soft-delete all 4 quotations<br/>2. Permanently delete all 4 quotations | `soft_delete_quotation`<br/>`permanent_delete_quotation` |
| **Project 28** | `BOQ #12` through `#24` exist and are active | 1. Soft-delete all 13 BOQs<br/>2. Permanently delete all 13 BOQs | `soft_delete_boq`<br/>`permanent_delete_boq` |
| **Project 28** | `Payment #10` exists and is active | 1. Soft-delete `Payment #10`<br/>2. Permanently delete `Payment #10` | `soft_delete_payment`<br/>`permanent_delete_payment` |
| **Project 28** | `Invoice #18` exists in Recycle Bin | Permanently delete `Invoice #18` | `permanent_delete_invoice` (`DELETE /api/invoices/18/permanent/`) |
| **Project 28** | `Expense #33` exists in Recycle Bin | Permanently delete `Expense #33` | `permanent_delete_expense` (`DELETE /api/expenses/33/permanent/`) |
| **Project 28** | `Milestones #30, #33, #36` exist and are active | Soft-delete all 3 milestones | `ProjectMilestone` lifecycle service |
| **Project 32** | Active project; `Quotations #23, #24, #25` have `is_frozen=True` | **BLOCKED:** Quotations cannot be permanently deleted via standard service while versions are frozen. Requires admin unfreeze or database resolution before proceeding. | Needs administrative review / approval |
| **Client 23** | `Project #32` exists and is active | Cannot be deleted until `Project #32` and its quotations are completely removed. | `permanent_delete_client` |

---

## 5. Cloudinary Asset Inventory & Deletion Risks

| Candidate | Asset Type | Database ID | Cloudinary Public ID | Cleanup Service | Deletion Risk & Safety Guard |
| :--- | :--- | :---: | :--- | :--- | :--- |
| **Client 20** | Document File | Doc 11 | `documents/client_20/dtuhvmt6r337rtcd9m6d.txt` | `apps.documents.services.permanent_delete_document` | **SAFE:** Isolated to test client 20. If Cloudinary fails, DB transaction aborts. |
| **Project 32** | Quotation PDF | QuoteVers 26, 27, 28 | `test/e2e-pdf` | `apps.quotations.services.permanent_delete_quotation` | **NEEDS REVIEW:** Dummy path `test/e2e-pdf` shared across 3 test versions. |
| **Project 13** | Document File | Doc 4 | `seed/documents/doc-4` | `apps.documents.services.permanent_delete_document` | **CRITICAL RISK:** Initial seed document asset. Must NOT be purged if Project 13 is to be restored. |
| **Project 13** | Report Export | Doc 14 | `reports/client_13/project_13/zfcwhwcnvaqtrsq5jjkq` | `apps.documents.services.permanent_delete_document` | **SAFE:** Isolated test report PDF export. |
| **Project 13** | Quotation PDFs | QuoteVers 20, 21, 22 | `quotations/project_13/...` | `apps.quotations.services.permanent_delete_quotation` | **SAFE:** Isolated to test quotations on Project 13. |
| **Project 13** | Design Drawings | Designs 1 to 51 | `designs/project_1/test_file` | `apps.designs.services.permanent_delete_design` | **SHARED ASSET RISK:** 40+ test designs share the single public ID `designs/project_1/test_file`. Purging the first one destroys the remote asset; subsequent deletes must handle missing remote assets gracefully. |

---

## 6. Proposed Cleanup Sequence (Category A Only)

If Category A cleanup is approved by the user, the execution must strictly follow this 6-phase sequence:

### Phase 1: Standalone Deleted Clients (Zero Dependencies)
1. `permanent_delete_client(client_id=18)` (`Sitaram`)
2. `permanent_delete_client(client_id=25)` (`pawan kalyan`)
3. `permanent_delete_client(client_id=26)` (`ravi`)
   - *Verification:* `Client.all_objects.filter(id__in=[18, 25, 26]).count() == 0`

### Phase 2: Client 20 Document & Client Purge
1. `soft_delete_document(document_id=11)`
2. `permanent_delete_document(document_id=11)` (purges `documents/client_20/dtuhvmt6r337rtcd9m6d.txt` from Cloudinary)
3. `permanent_delete_client(client_id=20)` (`Sitaram Updated`)
   - *Verification:* `Document.all_objects.filter(id=11).count() == 0` and `Client.all_objects.filter(id=20).count() == 0`

### Phase 3: Project 29 Children & Project Purge
1. `soft_delete_quotation(quotation_id=21)`
2. `permanent_delete_quotation(quotation_id=21)`
3. `permanent_delete_project(project_id=29)` (`Postman Test Project`)
   - *Verification:* `Project.all_objects.filter(id=29).count() == 0`

### Phase 4: Project 28 Transitive Children & Project Purge
1. Soft-delete and permanently delete Quotations 11, 13, 14, 38.
2. Soft-delete and permanently delete BOQs 12 through 24.
3. Soft-delete and permanently delete Payment 10.
4. Permanently delete soft-deleted Invoice 18.
5. Permanently delete soft-deleted Expense 33.
6. Soft-delete Milestones 30, 33, 36.
7. `permanent_delete_project(project_id=28)` (`Postman Test Project Updated`)
   - *Verification:* `Project.all_objects.filter(id=28).count() == 0`

### Phase 5: Project 32 Resolution (Subject to User Approval on Frozen Versions)
1. Resolve frozen state on Quotation versions 26, 27, 28.
2. Soft-delete and permanently delete Quotations 23, 24, 25.
3. Soft-delete Project 32 (`soft_delete_project(32)`).
4. Permanently delete Project 32 (`permanent_delete_project(32)`).
5. Soft-delete Client 23 (`soft_delete_client(23)`).
6. Permanently delete Client 23 (`permanent_delete_client(23)`).
   - *Verification:* `Project.all_objects.filter(id=32).count() == 0` and `Client.all_objects.filter(id=23).count() == 0`

---

## 7. Backup & Rollback Limitations

### Reliable Backup Procedure (Verified in System Environment)
Because the `sqlite3` CLI executable is not on the Windows system PATH, standard shell `sqlite3 .backup` commands cannot be used. Instead, Python's built-in `sqlite3` library provides an online, transactional backup API that guarantees zero corruption:

```bash
# 1. Maintenance window: Ensure no external writes are occurring.
# 2. Run the verified Python backup command:
.\venv\Scripts\python.exe -c "import sqlite3, os; os.makedirs('backups', exist_ok=True); src = sqlite3.connect('db.sqlite3'); bck = sqlite3.connect('backups/db_pre_cleanup_20261024.sqlite3'); src.backup(bck); bck.close(); src.close(); print('Backup complete.')"

# 3. Verify backup file integrity:
.\venv\Scripts\python.exe -c "import sqlite3; con = sqlite3.connect('backups/db_pre_cleanup_20261024.sqlite3'); print('Backup Integrity:', con.execute('PRAGMA integrity_check;').fetchall()); con.close()"
```

### Critical Rollback Limitations
- **Cloudinary Deletions are NOT Rollbackable:** Database transactions (`transaction.atomic()`) roll back database records on failure, but any asset deleted via `cloudinary.uploader.destroy()` is permanently erased from the remote cloud. A database restore from backup will leave records pointing to missing remote files if Cloudinary assets were purged.
- **Audit Log Preservation:** Standard lifecycle services persist audit log records with `permanent_deleted: True` to provide an immutable paper trail of who purged each entity and when.

---

## 8. Verification Commands & Expected Outcomes

Post-cleanup verification must be verified using non-destructive counts:

```bash
# Verify Category A deletions
.\venv\Scripts\python.exe manage.py shell -c "from apps.projects.models import Project; from apps.clients.models import Client; from apps.documents.models import Document;
print('Target Projects remaining:', Project.all_objects.filter(id__in=[28, 29, 32]).count(), '(expected: 0)')
print('Target Clients remaining:', Client.all_objects.filter(id__in=[18, 20, 23, 25, 26]).count(), '(expected: 0)')
print('Doc 11 remaining:', Document.all_objects.filter(id=11).count(), '(expected: 0)')
"

# Verify Core Demo preservation (Must remain 100% intact)
.\venv\Scripts\python.exe manage.py shell -c "from apps.projects.models import Project; from apps.clients.models import Client;
print('Core Projects count:', Project.objects.filter(id__in=[11, 12, 14, 15, 16, 17, 18, 19]).count(), '(expected: 8)')
print('Core Clients count:', Client.objects.filter(id__in=[8, 9, 10, 11, 12, 13]).count(), '(expected: 6)')
"
```

---

## 9. Explicit Approval Checklist Before Any Execution

Please review and confirm each item before any cleanup phase is initiated:

- [ ] **Approval A.1:** Approve permanent deletion of standalone deleted test clients: `Client #18` (Sitaram), `Client #25` (pawan kalyan), `Client #26` (ravi).
- [ ] **Approval A.2:** Approve permanent deletion of `Document #11` (and its Cloudinary file `documents/client_20/dtuhvmt6r337rtcd9m6d.txt`) followed by `Client #20` (Sitaram Updated).
- [ ] **Approval A.3:** Approve soft-delete and permanent-delete of `Quotation #21` followed by `Project #29` (Postman Test Project).
- [ ] **Approval A.4:** Approve soft-delete and permanent-delete of child records (Quotations 11, 13, 14, 38; BOQs 12-24; Payment 10; Invoice 18; Expense 33; Milestones 30, 33, 36) followed by `Project #28` (Postman Test Project Updated).
- [ ] **Approval A.5 (Project 32 & Client 23):** Approve administrative unfreeze and purge of `Quotations #23, #24, #25` followed by `Project #32` and `Client #23`.
- [ ] **Decision B.1 (Project 13):** Select strategy for `Project 13` (Option 1: Full purge; Option 2: Selective purge of test artifacts + restore to pristine demo state; Option 3: Leave as-is in Recycle Bin).
- [ ] **Decision B.2 (Project 24 & Client 14):** Approve keeping or deleting `Project #24` (HQ Modernization) and `Client #14` (Live Audit Client Pvt Ltd).
- [ ] **Decision B.3 (Client 15):** Approve keeping or deleting `Client #15` (Standalone Client).

---

## 10. Unverified Items & Remaining Risks

1. **Shared Cloudinary Asset on Project 13 Designs:** Over 40 designs under Project 13 point to the identical public ID `designs/project_1/test_file`. If Option 1 (Full purge) is chosen for Project 13, the first design deletion will destroy the remote asset in Cloudinary, requiring subsequent design deletions to gracefully tolerate a missing remote asset.
2. **Frozen Version Override on Project 32:** The `QuotationVersion` freeze lock is an intentional business logic constraint in `apps.quotations.services.permanent_delete_quotation`. Executing cleanup requires an agreed mechanism to handle the frozen state.
3. **Active Client Constraint:** `Client #23` cannot be soft-deleted until `Project #32` is deleted. Any script attempting to delete clients before projects will fail with `ClientDeletionBlockedError`.

---

### Final Stop Notice
This task has concluded in strict read-only mode. No data has been modified. Awaiting human review and explicit approval on the checklist items above.