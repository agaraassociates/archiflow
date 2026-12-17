# Agara Architect — Database & Cloudinary Cleanup Execution Report

**Execution Timestamp:** 17 November 2026, 14:20:45 IST (08:50:45 UTC)  
**Execution Authorization:** Granted by User on 17 November 2026  
**Final Status:**  
- **Gate C (SQLite Business Data Cleanup):** **PASS** (Committed)  
- **Gate D (Cloudinary Candidate Purge):** **PASS** (Completed & Verified Remote 404)  

---

## 1. Verified Environment & Paths

| Item | Approved Reference Path | Size / Integrity / Status |
| :--- | :--- | :--- |
| **Active SQLite Database** | `C:\Users\Admin\Downloads\agara_main_setup\agara_cursor_setup\Agara\db.sqlite3` | `PRAGMA integrity_check: ok` |
| **Pre-Cleanup Backup** | `C:\Users\Admin\Downloads\agara_main_setup\database_backups\db.sqlite3.backup_pre_cleanup_20261116_185431` | 1,818,624 bytes, verified readable & intact |
| **Cloudinary Local Archive** | `C:\Users\Admin\Downloads\agara_main_setup\database_backups\cloudinary_mock_archive_20261116_185538\` | 9 files verified with on-disk SHA-256 hashes |
| **Cloudinary Cloud Name** | `p2p2ckn6` | Verified via Django settings & Cloudinary API |

---

## 2. Gate C — SQLite Business Data Cleanup

### 2.1 Transaction Summary
- **Execution Mechanism:** Managed Django Atomic Transaction (`transaction.atomic()`).
- **Foreign-Key Constraints:** Fully active throughout execution. No constraints were disabled or bypassed.
- **Dependency Order:** Executed strictly in leaf-to-root, FK-safe order across 20 distinct model steps.
- **Commit Status:** **COMMITTED** (Transaction ID / Audit Marker appended at Step 21).

### 2.2 Numerical Reconciliation Table (20 Audited Tables)

| # | Database Table | Django Model | Baseline Count | Rows Deleted | Retained Count | Target Status |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: |
| 1 | `quotations_quotationlineitem` | QuotationLineItem | 85 | **33** | 52 | **PASS** |
| 2 | `boq_boqitem` | BOQItem | 37 | **7** | 30 | **PASS** |
| 3 | `boq_boqcategory` | BOQCategory | 19 | **7** | 12 | **PASS** |
| 4 | `boq_boqfloorarea` | BOQFloorArea | 19 | **7** | 12 | **PASS** |
| 5 | `boq_boq` | BOQ | 24 | **19** | 5 | **PASS** |
| 6 | `quotations_quotationversion` | QuotationVersion | 39 | **19** | 20 | **PASS** |
| 7 | `quotations_quotation` | Quotation | 28 | **19** | 9 | **PASS** |
| 8 | `projects_payment` | Payment | 8 | **7** | 1 | **PASS** |
| 9 | `projects_invoice` | Invoice | 14 | **11** | 3 | **PASS** |
| 10 | `projects_expense` | Expense | 33 | **20** | 13 | **PASS** |
| 11 | `projects_clientquerycomment` | ClientQueryComment | 5 | **0** | 5 | **PASS** |
| 12 | `projects_clientquery` | ClientQuery | 2 | **0** | 2 | **PASS** |
| 13 | `calendar_calendarevent` | CalendarEvent | 31 | **7** | 24 | **PASS** |
| 14 | `calendar_projectmilestone` | ProjectMilestone | 23 | **10** | 13 | **PASS** |
| 15 | `designs_design` | Design | 62 | **53** | 9 | **PASS** |
| 16 | `documents_document` | Document | 12 | **7** | 5 | **PASS** |
| 17 | `projects_project` | Project | 15 | **11** | 4 | **PASS** |
| 18 | `authtoken_token` | Token | 2 | **0** | 2 | **PASS** |
| 19 | `accounts_user` | User | 11 | **3** | 8 | **PASS** |
| 20 | `clients_client` | Client | 12 | **10** | 2 | **PASS** |
| **TOTAL** | **20 Audited Tables** | — | **481** | **250** | **231** | **PASS** |

> **Deletion Composition:**
> - Candidate Business Records: **247**
> - Mock Portal Users (IDs 38, 39, 40): **3**
> - Total Database Rows Deleted: **250**

---

### 2.3 Retained Entities Verification

#### A. Retained Clients (Exactly 2)
1. **Client ID 8**: Rajesh & Priya Mehta (`rajesh.mehta@gmail.com`) — Active, Verified.
2. **Client ID 10**: Anita Sharma (`anita.sharma@outlook.com`) — Active, Verified.

#### B. Retained Projects (Exactly 4)
1. **Project ID 11**: Skyline Villa (Owner: Client ID 8) — Active, Verified.
2. **Project ID 12**: Lakeside Residence (Owner: Client ID 10) — Active, Verified.
3. **Project ID 15**: Zen Penthouse (Owner: Client ID 10) — Active, Verified.
4. **Project ID 18**: Mehta Kitchen Renovation (Owner: Client ID 8) — Active, Verified.

#### C. Retained User Accounts (Exactly 8)
- **Founder / Admin Users (6):**
  - User ID 1: `admin@agara.local` (admin)
  - User ID 2: `smoke@boq.test` (admin)
  - User ID 3: `auth-test@agara.test` (admin)
  - User ID 4: `agaraassociates@gmail.com` (founder)
  - User ID 11: `admin@agaratest.com` (admin)
  - User ID 34: `rohitsharma45@gmail.com` (founder)
- **Client Portal Users (2):**
  - User ID 37: `anita.sharma@outlook.com` (client)
  - User ID 51: `rajesh.mehta@gmail.com` (client)
- **Deleted Mock Users (3):**
  - User ID 38 (`chaitanya12@gmail.com`): Deleted.
  - User ID 39 (`ccijcjcij@gmail.com`): Deleted.
  - User ID 40 (`babul123@gmail.com`): Deleted.

#### D. DRF Authentication Tokens (Exactly 2)
- Token for User ID 4 (`agaraassociates@gmail.com`): Preserved.
- Token for User ID 37 (`anita.sharma@outlook.com`): Preserved.

---

### 2.4 System & Catalog Data Preservation

| System Domain | Database Table | Baseline Count | Post-Execution Count | Status |
| :--- | :--- | :---: | :---: | :---: |
| **Audit Logs** | `audit_auditlog` | 1,288 | **1,289** | **PASS** (+1 Cleanup Marker appended) |
| **Django Sessions** | `django_session` | 55 | **55** | **PASS** (100% Preserved) |
| **Materials Catalog** | `materials_material` | 1,535 | **1,535** | **PASS** (100% Preserved) |
| **Material Categories** | `materials_materialcategory` | 15 | **15** | **PASS** (100% Preserved) |
| **Material Subcategories** | `materials_materialsubcategory` | 287 | **287** | **PASS** (100% Preserved) |
| **Company Settings** | `configuration_companysettings` | 1 | **1** | **PASS** (100% Preserved) |

#### Audit Log Preservation & SET_NULL Verification:
- **Historical Records 1196 & 1197**: Formerly associated with User ID 40 (`LOGIN` and `LOGOUT` events). Confirmed that their `user_id` was set to `NULL` via the native `models.SET_NULL` foreign-key behavior. Their historical metadata, timestamps, and action payloads remain completely intact.
- **Administrative Cleanup Marker**: Appended within the transaction:
  - **Audit ID:** `1289`
  - **User:** ID 1 (`admin@agara.local`)
  - **Action:** `DELETE`
  - **Entity:** `System:mock_data_cleanup`
  - **Payload:** Documents 250 deleted rows, 231 retained rows, retained clients `[8, 10]`, retained projects `[11, 12, 15, 18]`, and deleted user IDs `[38, 39, 40]`.

---

## 3. Gate D — Cloudinary Candidate Purge

### 3.1 Execution Guardrails & Validation
- **Protected Public IDs (24 Total):** Hard pre-destroy check enforced on every asset. Zero destroy calls targeted any protected or `seed/*` asset.
- **Skipped Mock/Missing References (3 Total):** Completely excluded from API deletion and recorded as `NOT_FOUND_REMOTE_SKIPPED`.
- **Local Archive:** Intact in `database_backups/cloudinary_mock_archive_20261116_185538/` (all 9 files verified with SHA-256).

### 3.2 Purge Execution & Verification Results (9 Assets)

| # | Public ID | Resource Type | DB Reference | Destroy API Result | Admin API Verification Probe |
| :---: | :--- | :---: | :--- | :---: | :---: |
| 1 | `reports/client_13/project_13/zfcwhwcnvaqtrsq5jjkq` | `image` (PDF) | Document 14 | `{'result': 'ok'}` | **CONFIRMED DELETED (404 Not Found)** |
| 2 | `reports/client_13/iblhqqwcxuir2mandj7m` | `image` (PDF) | Document 13 | `{'result': 'ok'}` | **CONFIRMED DELETED (404 Not Found)** |
| 3 | `reports/client_13/g2m5bvf9f4dmem8b6maz` | `image` (PDF) | Document 12 | `{'result': 'ok'}` | **CONFIRMED DELETED (404 Not Found)** |
| 4 | `documents/client_20/dtuhvmt6r337rtcd9m6d.txt` | `raw` | Document 11 | `{'result': 'ok'}` | **CONFIRMED DELETED (404 Not Found)** |
| 5 | `designs/project_45/sjhcoo7s6feivqyjx1gi` | `image` | Design 63 | `{'result': 'ok'}` | **CONFIRMED DELETED (404 Not Found)** |
| 6 | `quotations/project_13/spsmxcphh664wlkweuec` | `image` (PDF) | QuotationVersion 20 | `{'result': 'ok'}` | **CONFIRMED DELETED (404 Not Found)** |
| 7 | `quotations/project_13/d8wucdcl7htxonrzlipr` | `image` (PDF) | QuotationVersion 21 | `{'result': 'ok'}` | **CONFIRMED DELETED (404 Not Found)** |
| 8 | `quotations/project_13/oolxvcsfsqkl81ekavqh` | `image` (PDF) | QuotationVersion 22 | `{'result': 'ok'}` | **CONFIRMED DELETED (404 Not Found)** |
| 9 | `quotations/project_16/zdhtvar7ucoy6wfocj9c` | `image` (PDF) | QuotationVersion 25 | `{'result': 'ok'}` | **CONFIRMED DELETED (404 Not Found)** |

### 3.3 Skipped Mock/Missing References (3 Total)

| # | Public ID | Model / Context | Reason | Purge Action |
| :---: | :--- | :--- | :--- | :---: |
| 1 | `designs/project_1/test_file` | Design (Candidate tests) | Non-existent remote mock string | **SKIPPED (`NOT_FOUND_REMOTE_SKIPPED`)** |
| 2 | `designs/project_13/i9sruxo1d3r8d9wpnnjk` | Design 12 (Soft-deleted) | Already 404 on Cloudinary | **SKIPPED (`NOT_FOUND_REMOTE_SKIPPED`)** |
| 3 | `designs/project_13/vmsejbfsvssca21mbliu` | Design 10 (Soft-deleted) | Already 404 on Cloudinary | **SKIPPED (`NOT_FOUND_REMOTE_SKIPPED`)** |

---

## 4. Protected Asset Integrity Verification (24 Total)

All 24 protected Cloudinary public IDs were completely preserved and never called by the destroy endpoint:

### A. Retained Project Assets (19)
- `documents/client_10/project_12/ksz6bupvjitutfcawz8m`
- `seed/documents/doc-1`
- `seed/documents/doc-2`
- `seed/documents/doc-5`
- `seed/documents/doc-6`
- `designs/project_11/rpndvnq2unvv48gxeonh`
- `designs/project_11/test_drw`
- `designs/project_11/y2qwdfhry3u6hh5fqgz0`
- `designs/project_12/gsrl3duk6wamlhgj58tu`
- `seed/designs/drw-1`
- `seed/designs/drw-2`
- `seed/designs/drw-3`
- `seed/designs/drw-4`
- `seed/designs/drw-8`
- `quotations/project_11/ymya5pxahgz1gzgaigqt`
- `quotations/project_12/sv5udxzpy3kugaungf1r`
- `quotations/project_12/ubb2qzdwm6q6wjith3f5`
- `quotations/project_15/ic2e5rojdir0h3ze8pfb`
- `quotations/project_18/j03chwoy1mwl18q9segq`

### B. Shared Prototype Seed Assets (5)
- `seed/documents/doc-3`
- `seed/documents/doc-7`
- `seed/documents/doc-8`
- `seed/designs/drw-6`
- `seed/designs/drw-7`

---

## 5. Failures, Warnings & Partial Executions

- **Failures:** None (0).
- **Warnings:** None (0).
- **Partial Execution:** None (0).
- **Data Integrity Check:** SQLite `PRAGMA integrity_check` returned `ok`.

---

## 6. Final Gate Sign-Off

| Gate | Description | Authorized Scope | Execution Outcome | Final Gate Status |
| :---: | :--- | :--- | :--- | :---: |
| **Gate A** | SQLite Pre-Execution Backup | Online timestamped backup | Verified 1,818,624 bytes & readable | **PASS** |
| **Gate B** | Local Cloudinary Archival | 9 candidate assets | Verified on disk with SHA-256 hashes | **PASS** |
| **Gate C** | SQLite Business Data Cleanup | 250 candidate database rows | Atomic commit; exactly 231 rows retained | **PASS** |
| **Gate D** | Cloudinary Candidate Purge | 9 verified remote assets | 9 assets deleted & verified 404 remote | **PASS** |

**Conclusion:** The Agara Architect database has been cleanly purged of mock business data and is ready for fresh real-business data entry and testing.
