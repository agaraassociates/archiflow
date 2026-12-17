# ArchiFlow Client Portal — Final Manual User Acceptance Testing (UAT) Checklist

**Document Version:** 1.0.0  
**Date:** November 16, 2026  
**Target System:** ArchiFlow Client Portal (Frontend & Backend)  
**Status:** READY FOR MANUAL EXECUTION  
**Tester Name:** _________________________  
**Execution Date:** _________________________  
**Overall Verdict:** `[ ] PASS`  `[ ] FAIL`  `[ ] BLOCKED`  

---

## 1. Executive Summary & Testing Scope

This document provides a formal, step-by-step User Acceptance Testing (UAT) manual checklist for the **ArchiFlow Client Portal**. Following the successful completion of the Phase 5 automated audit (which confirmed 100% pass across 108 client integration tests and 846 backend suite tests), this checklist enables human QA testers and project stakeholders to manually validate all client-facing workflows in a staging web browser.

### Workflows Covered
1. **Workflow 1:** Founder/Admin creates a Client Portal login account.
2. **Workflow 2:** Client logs in and views only their own assigned projects.
3. **Workflow 3:** Client views Project Details (Overview, Design Files, Payments, Progress Tracking, Documents, Queries).
4. **Workflow 4:** Client raises a query and Founder/Admin replies (including comment visibility).
5. **Workflow 5:** Client data isolation (preventing access to another client's records via URL tampering).
6. **Workflow 6:** Client read-only restrictions (preventing access to internal BOQ, quotations, expenses, or studio tools).
7. **Workflow 7:** Founder/Admin deactivates the client account.
8. **Workflow 8:** Verification that previously issued session tokens are revoked and rejected post-deactivation.

---

## 2. Test Environment & Setup Instructions

### Environment Prerequisites
- **Frontend URL:** `http://localhost:5173` (or staging frontend URL)
- **Backend API:** `http://localhost:8000/api` (or staging API URL)
- **Supported Browsers:** Chrome, Firefox, Safari, Edge (latest versions)
- **Incognito/Private Windows:** Required to test concurrent sessions (Admin vs Client).

### Recommended Test Persona Setup
Before starting execution, ensure the following test entities exist in staging:
- **Staff User (Tester Persona A):** Founder or Admin account (`admin@archiflow.test` / password).
- **Client Org A (CRM Client A):** e.g., "Alpha Enterprises" with assigned project "Azure Residences".
- **Client Org B (CRM Client B):** e.g., "Beta Logistics" with assigned project "Opal Commercial Hub".

---

## 3. UAT Execution Scorecard

| Workflow ID | Workflow Name | Total Tests | Pass | Fail | Blocked |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **W1** | Client Account Creation & Invariants | 3 | | | |
| **W2** | Client Login & Project List Isolation | 2 | | | |
| **W3** | Project Detail Tabs & Sanitized Data | 6 | | | |
| **W4** | Client Queries & Studio Communications | 3 | | | |
| **W5** | Cross-Tenant Isolation & URL Tampering | 3 | | | |
| **W6** | Client Read-Only & Restricted Features | 3 | | | |
| **W7** | Client Account Deactivation | 2 | | | |
| **W8** | Post-Deactivation Token Revocation | 2 | | | |
| **Total** | **All Client Portal UAT Scenarios** | **24** | | | |

---

## 4. Manual Test Cases

---

### Workflow 1: Founder/Admin Creates Client Portal Account

#### Test Case ID: UAT-W1-01
- **Feature:** Provision New Client Portal Login
- **Preconditions:** Staff is logged in as Founder or Admin. CRM Client record "Alpha Enterprises" exists with no active portal user.
- **Exact UI Navigation:**
  1. Navigate to `/clients` from the left sidebar.
  2. Locate "Alpha Enterprises" in the clients table and click on the client row to open `/clients/:id`.
  3. Scroll down to the **Client Portal Access** card.
  4. Verify the status displays "No Portal Account".
  5. Click the **Create Client Login** button (`data-testid="create-client-login-btn"`).
  6. In the modal, verify the email field defaults to the client's email (`client_a@test.com`).
  7. Enter a secure password (e.g., `ClientPass123!`).
  8. Click the **Create Account** button.
- **Expected Result:**
  - Success toast appears: `"Client portal account created for Alpha Enterprises."`
  - The modal closes.
  - The Client Portal Access card refreshes immediately, displaying an **Active** status badge, the user's email, and "Last Login: Never".
- **Actual Result:**  
  `[                                                                                        ]`
- **Status:** `[ ] PASS` &nbsp; `[ ] FAIL`

---

#### Test Case ID: UAT-W1-02
- **Feature:** Duplicate Client Account Prevention (UI Invariant)
- **Preconditions:** "Alpha Enterprises" already has an active portal login account from `UAT-W1-01`.
- **Exact UI Navigation:**
  1. On the same Client Detail page (`/clients/:id`), observe the Client Portal Access card.
  2. Verify that the **Create Client Login** button is no longer visible.
  3. Verify that only **Deactivate Account** (or password reset) options are presented.
- **Expected Result:**
  - UI strictly prevents initiating a duplicate account creation flow for an existing client login.
- **Actual Result:**  
  `[                                                                                        ]`
- **Status:** `[ ] PASS` &nbsp; `[ ] FAIL`

---

#### Test Case ID: UAT-W1-03
- **Feature:** Password Validation & Field Errors
- **Preconditions:** A CRM Client without portal login exists (or create a temporary test client).
- **Exact UI Navigation:**
  1. Open the Client Detail page and click **Create Client Login**.
  2. Leave the password field empty and click **Create Account**.
  3. Observe validation feedback.
  4. Enter a password with fewer than 8 characters (e.g., `short`) and click **Create Account**.
  5. Observe validation feedback.
- **Expected Result:**
  - Form displays inline validation error: `"Password must be at least 8 characters long."`
  - The account is not created; form submission is blocked.
- **Actual Result:**  
  `[                                                                                        ]`
- **Status:** `[ ] PASS` &nbsp; `[ ] FAIL`

---

### Workflow 2: Client Logs In and Views Only Their Own Projects

#### Test Case ID: UAT-W2-01
- **Feature:** Client Portal Authentication
- **Preconditions:** Open a new **Incognito/Private** browser window. Client account exists from `UAT-W1-01`.
- **Exact UI Navigation:**
  1. Navigate to `/login`.
  2. Enter the Client email (`client_a@test.com`) and password (`ClientPass123!`).
  3. Click **Sign In**.
- **Expected Result:**
  - Login succeeds without errors.
  - User is redirected to `/dashboard` (or `/app/projects`).
  - Top navigation displays client's name/company ("Alpha Enterprises").
  - Sidebar shows exactly the 7 client navigation items: **Dashboard**, **My Projects**, **Progress & Milestones**, **Documents & Photos**, **Invoices & Payments**, **Queries & Communication**, and **Settings**.
  - Internal studio sidebar links (BOQ, Quotations, Team, Materials, Vendors, Reports, Clients) are completely hidden.
- **Actual Result:**  
  `[                                                                                        ]`
- **Status:** `[ ] PASS` &nbsp; `[ ] FAIL`

---

#### Test Case ID: UAT-W2-02
- **Feature:** My Projects List Isolation & Budget Sanitization
- **Preconditions:** Client A is logged in. Client A has project "Azure Residences". Client B has project "Opal Commercial Hub".
- **Exact UI Navigation:**
  1. Click **My Projects** (`/app/projects`) from the left sidebar.
  2. Inspect the project cards rendered on the page.
  3. Check the budget text and status badge on the card.
- **Expected Result:**
  - Only "Azure Residences" (Client A's project) is rendered.
  - "Opal Commercial Hub" (Client B's project) is NOT visible.
  - Project card displays sanitized fields: Project Title, Location/City, and Status Badge (e.g., "In Progress").
  - Budget field is completely hidden (does NOT display `₹0` or internal budgets).
- **Actual Result:**  
  `[                                                                                        ]`
- **Status:** `[ ] PASS` &nbsp; `[ ] FAIL`

---

### Workflow 3: Client Views Project Details & Sanitized Tabs

#### Test Case ID: UAT-W3-01
- **Feature:** Project Detail — Overview Tab
- **Preconditions:** Client A is logged in on `/app/projects`.
- **Exact UI Navigation:**
  1. Click the "Azure Residences" project card to open `/app/projects/:id`.
  2. Verify the active tab is **Overview**.
  3. Inspect the overview metrics, description, and action cards.
- **Expected Result:**
  - Page header displays project title, location, and progress bar.
  - Internal contractor names ("Apex Construction Corp"), labour budgets, and material margins are completely absent.
  - Tabs list shows only: **Overview**, **Design Files**, **Payments**, **Progress Tracking**, **Documents**, and **Queries**.
  - Studio tabs (**BOQ**, **Quotations**, **Planning**, **Activity**) are NOT present.
- **Actual Result:**  
  `[                                                                                        ]`
- **Status:** `[ ] PASS` &nbsp; `[ ] FAIL`

---

#### Test Case ID: UAT-W3-02
- **Feature:** Project Detail — Design Files Tab
- **Preconditions:** Client A is on `/app/projects/:id`. Admin has uploaded approved floor plans for Project A.
- **Exact UI Navigation:**
  1. Click the **Design Files** tab.
  2. Inspect the design cards and preview images.
  3. Click a design thumbnail or view action.
- **Expected Result:**
  - Only approved or released design models/drawings for Project A are listed.
  - Drawings open and render cleanly.
  - No internal file system paths, Cloudinary public IDs, or upload author staff emails are exposed.
- **Actual Result:**  
  `[                                                                                        ]`
- **Status:** `[ ] PASS` &nbsp; `[ ] FAIL`

---

#### Test Case ID: UAT-W3-03
- **Feature:** Project Detail — Payments & Financials Tab
- **Preconditions:** Client A is on `/app/projects/:id`. An invoice exists for Project A.
- **Exact UI Navigation:**
  1. Click the **Payments** tab.
  2. Inspect the Financial Summary cards at the top.
  3. Inspect the Invoices table and Payments list below.
- **Expected Result:**
  - Financial Summary displays exactly the 4 client-safe metrics: **Invoice Total**, **Paid Amount**, **Outstanding Balance**, and **Pending Invoices**.
  - Internal studio expenses, profit, contractor payments, and cost totals are completely hidden.
  - Invoices table lists invoices for Project A with amounts, due dates, and payment status badges.
  - Internal billing notes are NOT displayed.
- **Actual Result:**  
  `[                                                                                        ]`
- **Status:** `[ ] PASS` &nbsp; `[ ] FAIL`

---

#### Test Case ID: UAT-W3-04
- **Feature:** Project Detail — Progress Tracking Tab
- **Preconditions:** Client A is on `/app/projects/:id`.
- **Exact UI Navigation:**
  1. Click the **Progress Tracking** tab.
  2. Inspect the progress percentage and milestones list.
- **Expected Result:**
  - Overall progress percentage matches active site status (e.g., 45%).
  - Client-facing milestones are listed with target completion dates and status (e.g., Completed, In Progress).
  - Client cannot edit progress percentages or mark milestones complete (read-only presentation).
- **Actual Result:**  
  `[                                                                                        ]`
- **Status:** `[ ] PASS` &nbsp; `[ ] FAIL`

---

#### Test Case ID: UAT-W3-05
- **Feature:** Project Detail — Documents & Site Photos Tab (Authenticated Delivery)
- **Preconditions:** Client A is on `/app/projects/:id`. Both public and internal documents exist on Project A.
- **Exact UI Navigation:**
  1. Click the **Documents** tab.
  2. Inspect the documents list.
  3. Click the **Download** or **View** button on an agreement PDF or site photo.
- **Expected Result:**
  - Only client-approved documents (`is_internal=False`) are visible; internal documents are hidden.
  - The document opens or downloads cleanly in the browser.
  - The file URL uses Cloudinary authenticated expiring format (`private_download_url` with signature and timestamp).
- **Actual Result:**  
  `[                                                                                        ]`
- **Status:** `[ ] PASS` &nbsp; `[ ] FAIL`

---

#### Test Case ID: UAT-W3-06
- **Feature:** Project Detail — Queries Tab
- **Preconditions:** Client A is on `/app/projects/:id`.
- **Exact UI Navigation:**
  1. Click the **Queries** tab.
  2. Inspect the query list and the **Raise Query** action button.
- **Expected Result:**
  - Client sees existing queries raised for Project A.
  - Empty state or query cards render with subject, status badge, and creation timestamp.
  - "Raise Query" button is enabled.
- **Actual Result:**  
  `[                                                                                        ]`
- **Status:** `[ ] PASS` &nbsp; `[ ] FAIL`

---

### Workflow 4: Client Raises a Query & Founder/Admin Replies

#### Test Case ID: UAT-W4-01
- **Feature:** Client Submits New Project Query
- **Preconditions:** Client A is logged in and viewing the Queries tab (or `/client/queries`).
- **Exact UI Navigation:**
  1. Click the **Raise Query** (or **Raise New Query**) button.
  2. In the dialog, enter Subject: `"Switchboard positioning in Master Bedroom"`.
  3. Enter Description: `"Please confirm if switches can be moved 6 inches left of the wardrobe."`.
  4. Click the **Submit Query** button (`<Send />`).
- **Expected Result:**
  - Success notification appears: query submitted.
  - Dialog closes.
  - The query appears in the list with status badge **Open**, showing 0 replies, created by Client A.
- **Actual Result:**  
  `[                                                                                        ]`
- **Status:** `[ ] PASS` &nbsp; `[ ] FAIL`

---

#### Test Case ID: UAT-W4-02
- **Feature:** Studio Admin Replies to Client Query
- **Preconditions:** In a separate browser session (or standard window), Founder/Admin logs in.
- **Exact UI Navigation:**
  1. Navigate to `/client/queries` (or the project's Queries tab).
  2. Click on the query `"Switchboard positioning in Master Bedroom"`.
  3. In the query thread dialog, enter reply text: `"We have verified the MEP drawing. The adjustment is approved."`.
  4. Ensure visibility is set to **Client**.
  5. Click **Send Reply**.
- **Expected Result:**
  - Staff comment is posted and visible in the thread.
  - Comment displays author name (Staff Admin) and timestamp.
- **Actual Result:**  
  `[                                                                                        ]`
- **Status:** `[ ] PASS` &nbsp; `[ ] FAIL`

---

#### Test Case ID: UAT-W4-03
- **Feature:** Internal Staff Comments Filtered from Client
- **Preconditions:** Staff Admin is in the query thread dialog.
- **Exact UI Navigation:**
  1. Staff Admin posts a second comment: `"Internal note: Contractor notified, no cost variation."`.
  2. Select visibility as **Internal** (staff only) and click **Send Reply**.
  3. Switch back to Client A's browser window and refresh the query thread.
- **Expected Result:**
  - Client sees the first reply: `"We have verified the MEP drawing..."`.
  - Client DOES NOT see the second reply (`"Internal note: Contractor notified..."`).
  - Internal staff discussions remain completely confidential.
- **Actual Result:**  
  `[                                                                                        ]`
- **Status:** `[ ] PASS` &nbsp; `[ ] FAIL`

---

### Workflow 5: Client Cannot Access Another Client's Information

#### Test Case ID: UAT-W5-01
- **Feature:** Cross-Tenant Project IDOR via Direct URL
- **Preconditions:** Client A is logged in. Note the project ID of Client B's project (e.g., ID `2`).
- **Exact UI Navigation:**
  1. In the browser URL bar, type: `http://localhost:5173/app/projects/2` (Client B's project ID).
  2. Press Enter.
- **Expected Result:**
  - The page displays a "Project Not Found" or 404 error page.
  - No details, title, customer name, or metadata from Client B's project are rendered.
  - Browser does not crash or display an unhandled exception white screen.
- **Actual Result:**  
  `[                                                                                        ]`
- **Status:** `[ ] PASS` &nbsp; `[ ] FAIL`

---

#### Test Case ID: UAT-W5-02
- **Feature:** Cross-Tenant Documents List & Filter Bypass
- **Preconditions:** Client A is logged in.
- **Exact UI Navigation:**
  1. Click **Documents & Photos** (`/documents`) from the left sidebar.
  2. In the browser URL bar, append query filter: `/documents?client_id=2` (Client B's ID).
  3. Press Enter.
- **Expected Result:**
  - The document list ignores the foreign `client_id` query parameter.
  - Only Client A's documents are rendered.
  - Zero documents belonging to Client B appear in the list.
- **Actual Result:**  
  `[                                                                                        ]`
- **Status:** `[ ] PASS` &nbsp; `[ ] FAIL`

---

#### Test Case ID: UAT-W5-03
- **Feature:** Global Finance Page Tenant Scoping
- **Preconditions:** Client A is logged in.
- **Exact UI Navigation:**
  1. Click **Invoices & Payments** (`/finance`) from the left sidebar.
  2. Inspect the invoices table and payment history table.
- **Expected Result:**
  - All displayed invoices belong exclusively to Client A.
  - No invoices from Client B (or any other client) are visible.
  - Financial summary totals strictly reflect Client A's billing ledger.
- **Actual Result:**  
  `[                                                                                        ]`
- **Status:** `[ ] PASS` &nbsp; `[ ] FAIL`

---

### Workflow 6: Client Cannot Access Restricted Studio Features

#### Test Case ID: UAT-W6-01
- **Feature:** Direct URL Navigation to Restricted Studio Routes
- **Preconditions:** Client A is logged in.
- **Exact UI Navigation:**
  1. In the browser address bar, navigate to each of the following restricted paths:
     - `http://localhost:5173/boq`
     - `http://localhost:5173/quotations`
     - `http://localhost:5173/materials`
     - `http://localhost:5173/vendors`
     - `http://localhost:5173/team`
     - `http://localhost:5173/clients`
     - `http://localhost:5173/reports`
- **Expected Result:**
  - For every restricted URL attempt, React Router's `ProtectedRoute` intercepts the request.
  - The browser is immediately redirected back to `/dashboard`.
  - The user is never granted access to internal pricing, vendor contacts, employee lists, or BOQs.
- **Actual Result:**  
  `[                                                                                        ]`
- **Status:** `[ ] PASS` &nbsp; `[ ] FAIL`

---

#### Test Case ID: UAT-W6-02
- **Feature:** Project Detail Restricted Tab Fallback
- **Preconditions:** Client A is logged in.
- **Exact UI Navigation:**
  1. In the browser address bar, enter: `http://localhost:5173/app/projects/:id?tab=boq`
  2. Press Enter.
  3. Next, enter: `http://localhost:5173/app/projects/:id?tab=quotation`
  4. Press Enter.
- **Expected Result:**
  - In both instances, `ProjectDetailPage` detects that the requested tab is restricted for Client role.
  - The page automatically defaults to the **Overview** tab.
  - Internal BOQ items and quotation margins are not rendered.
- **Actual Result:**  
  `[                                                                                        ]`
- **Status:** `[ ] PASS` &nbsp; `[ ] FAIL`

---

#### Test Case ID: UAT-W6-03
- **Feature:** Client Read-Only Mutation Protection
- **Preconditions:** Client A is logged in.
- **Exact UI Navigation:**
  1. Inspect the Project Details page, Documents page, and Invoices page.
  2. Verify that buttons for **Delete Project**, **Archive Project**, **Edit Project Settings**, **Upload Document**, or **Create Invoice** are NOT present.
- **Expected Result:**
  - All mutating management controls are removed from the client UI.
  - Client interface is strictly read-only with the exception of submitting queries and replies.
- **Actual Result:**  
  `[                                                                                        ]`
- **Status:** `[ ] PASS` &nbsp; `[ ] FAIL`

---

### Workflow 7: Founder/Admin Deactivates Client Account

#### Test Case ID: UAT-W7-01
- **Feature:** Deactivate Client Portal Account from Client Detail
- **Preconditions:** Staff Admin is logged in. Client A has an active portal login account.
- **Exact UI Navigation:**
  1. As Admin, navigate to `/clients`.
  2. Click on "Alpha Enterprises" to open `/clients/:id`.
  3. Scroll down to the **Client Portal Access** card.
  4. Click the **Deactivate Account** button.
  5. In the confirmation dialog, read the warning:
     > *"Deactivating the login account for Alpha Enterprises will immediately revoke all active session tokens and block them from logging in to the Client Portal."*
  6. Click the **Deactivate Account** confirmation button (`data-testid="confirm-deactivate-btn"`).
- **Expected Result:**
  - Success toast appears: `"Client portal account for Alpha Enterprises deactivated successfully."`
  - The confirmation dialog closes.
  - The Client Portal Access card badge changes to **Inactive** (amber/gray badge).
  - An **Activate Account** button now appears in place of Deactivate.
- **Actual Result:**  
  `[                                                                                        ]`
- **Status:** `[ ] PASS` &nbsp; `[ ] FAIL`

---

#### Test Case ID: UAT-W7-02
- **Feature:** Reactivate Client Portal Account
- **Preconditions:** Client A's account was deactivated in `UAT-W7-01`.
- **Exact UI Navigation:**
  1. Click the **Activate Account** button on the Client Portal Access card.
  2. Observe the network request and toast notification.
- **Expected Result:**
  - Success toast appears: `"Client portal account for Alpha Enterprises activated successfully."`
  - Status badge returns to **Active** (green badge).
  - Account is immediately eligible for login again.
- **Actual Result:**  
  `[                                                                                        ]`
- **Status:** `[ ] PASS` &nbsp; `[ ] FAIL`

---

### Workflow 8: Previously Issued Token Is Rejected Post-Deactivation

#### Test Case ID: UAT-W8-01
- **Feature:** Existing Session Token Revocation
- **Preconditions:**
  1. In Window 1, Client A logs in and has an active session on `/dashboard`.
  2. In Window 2, Staff Admin deactivates Client A's account (as in `UAT-W7-01`).
- **Exact UI Navigation:**
  1. Switch to Window 1 (Client A's active browser window).
  2. Click on **My Projects** or refresh the page (`F5`).
- **Expected Result:**
  - The API returns HTTP 401 Unauthorized because the token was permanently purged from the database during deactivation.
  - The frontend `apiRequest` client catches the 401 error, automatically clears `localStorage` auth tokens, and redirects the browser to `/login`.
  - The client can no longer browse any protected client portal screens.
- **Actual Result:**  
  `[                                                                                        ]`
- **Status:** `[ ] PASS` &nbsp; `[ ] FAIL`

---

#### Test Case ID: UAT-W8-02
- **Feature:** Inactive Client Login Attempt Rejection
- **Preconditions:** Client A's account remains deactivated.
- **Exact UI Navigation:**
  1. On the `/login` page, enter Client A's email (`client_a@test.com`) and password (`ClientPass123!`).
  2. Click **Sign In**.
- **Expected Result:**
  - Authentication is rejected with HTTP 401.
  - Error message is displayed on screen: `"Invalid email or password."`
  - No new token is issued; client remains blocked from accessing the portal.
- **Actual Result:**  
  `[                                                                                        ]`
- **Status:** `[ ] PASS` &nbsp; `[ ] FAIL`

---

## 5. Tester Sign-Off Sheet

| Role | Name | Signature | Date | Final Status |
| :--- | :--- | :--- | :--- | :--- |
| **Lead QA Tester** | | | | `[ ] PASS` &nbsp; `[ ] FAIL` |
| **Product Owner** | | | | `[ ] ACCEPTED` &nbsp; `[ ] REJECTED` |
| **Lead Engineer** | | | | `[ ] APPROVED` &nbsp; `[ ] CHANGES REQ` |

---

## 6. UAT Incident & Defect Log

If any test case results in `FAIL`, record the issue details below for resolution:

| Defect ID | Test Case ID | Observed Behavior | Severity (Critical/High/Med/Low) | Assigned To | Resolution Status |
| :--- | :--- | :--- | :---: | :--- | :--- |
| *DEF-01* | | | | | |
| *DEF-02* | | | | | |
| *DEF-03* | | | | | |

