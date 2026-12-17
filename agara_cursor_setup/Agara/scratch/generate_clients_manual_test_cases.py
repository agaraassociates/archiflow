import os

output_path = r"C:\Users\Admin\Downloads\agara_main_setup\docs\manual-testing\CLIENTS_MANUAL_TEST_CASES.md"

content = """# ArchiFlow — Clients Module Manual Testing Test Suite

**Document Version:** 1.0.0  
**Status:** In Progress / Initial Manual Testing Suite  
**Created:** 2026-11-26  
**Scope:** Full Clients Module (Frontend UI, API Endpoints, Role Permissions, Lifecycle, Audit Logging, and Related Module Integrations)  
**Consolidated Status (48 Total Cases):** PASS: 0 | FAIL: 0 | PARTIAL: 0 | NOT TESTED: 48  
**Execution Note:** All tests initially marked as `NOT TESTED`. Destructive tests (permanent deletion, soft deletion) must only be performed on disposable test records or dedicated testing fixtures.

---

## Roles and Test Accounts Reference

| Role | Test Account Identifier | Permissions / Access Level |
|---|---|---|
| **Founder 1** | `founder1@agara.com` (ID: 4) | Full Superuser & Staff. All CRUD, permanent deletion, restoration, financials, audit trails. |
| **Founder 2** | `founder2@agara.com` (ID: 34) | Full Superuser & Staff. All CRUD, permanent deletion, restoration, financials, audit trails. |
| **Admin** | `admin@agara.com` (ID: 1, 2, 3, 11) | Staff. CRUD, soft delete, restore, permanent delete (if permitted), all tabs except restricted settings. |
| **Client** | `client1@agara.com` (ID: 37, 51, 52) | External Client. Strictly scoped to assigned active projects. Read-only on overview, payments, documents, queries. Blocked from `/clients` and `/api/clients/`. |
| **Unauthenticated** | *No session token* | Blocked from all `/api/clients/*` endpoints (HTTP 401) and redirected to login. |

---

## 1. Client Listing, Display & Sorting

### TC-CLIENT-001
- **Feature:** Active Clients List Initial Loading & Card Layout Render
- **User Role:** Founder 1 / Founder 2 / Admin
- **Preconditions:** User is logged in as studio staff. At least one active client exists in the database.
- **Test Steps:**
  1. Navigate to `/clients` in the web browser.
  2. Observe the page header, tabs, and Active Clients tab count badge.
  3. Verify the grid cards rendered for all active clients.
- **Expected Result:**
  - Page header displays title "Clients" and description "Client relationship management and contact directory".
  - "Active Clients" tab is selected by default; count badge matches active client count returned by `GET /api/clients/`.
  - Each card displays client name, avatar initials, company name (if set), type badge (Residential, Commercial, Industrial, Institutional), email, phone, city, active projects count, total spent/revenue, and last contact date.
  - "New Client" and "Add via Project" buttons are visible in the header actions area.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Initial preparation for manual testing execution.

---

### TC-CLIENT-002
- **Feature:** Client Sorting by Name (A–Z) and (Z–A)
- **User Role:** Founder / Admin
- **Preconditions:** Multiple active clients with varying names exist in the database.
- **Test Steps:**
  1. Navigate to `/clients`.
  2. Locate the "Sort by:" dropdown in the toolbar.
  3. Select "Name (A–Z)".
  4. Inspect the order of client cards rendered.
  5. Select "Name (Z–A)" from the dropdown.
  6. Inspect the updated order of client cards rendered.
- **Expected Result:**
  - Selecting "Name (A–Z)" sorts client cards alphabetically by name in ascending order (case-insensitive).
  - Selecting "Name (Z–A)" immediately re-sorts client cards in reverse alphabetical order.
  - Sorting occurs smoothly in the UI without unexpected page reloads or errors.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Verifies client-side memoized sorting functionality in `ClientsPage.jsx`.

---

### TC-CLIENT-003
- **Feature:** Client Sorting by Creation Date (Newest First and Oldest First)
- **User Role:** Founder / Admin
- **Preconditions:** Multiple active clients with distinct creation dates exist.
- **Test Steps:**
  1. Navigate to `/clients`.
  2. In the "Sort by:" dropdown, select "Newest First".
  3. Verify client cards are ordered by creation timestamp descending.
  4. In the "Sort by:" dropdown, select "Oldest First".
  5. Verify client cards are ordered by creation timestamp ascending.
- **Expected Result:**
  - "Newest First" places the most recently created clients at the top of the grid.
  - "Oldest First" places the earliest created clients at the top of the grid.
  - Secondary tie-breaking by client name and ID ensures consistent deterministic ordering.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Verifies date parsing and comparator logic for client records.

---

### TC-CLIENT-004
- **Feature:** Empty State Handling on Active Clients List
- **User Role:** Founder / Admin
- **Preconditions:** No active clients exist in the database (or zero records returned by API).
- **Test Steps:**
  1. Navigate to `/clients` when active clients list is empty.
  2. Observe the main content area of the Active Clients tab.
- **Expected Result:**
  - Page renders cleanly without JavaScript exceptions or layout collapse.
  - Tab count badge displays `0`.
  - Main area displays clear empty state message: "No clients found.".
  - Header actions ("New Client", "Add via Project") remain accessible.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Verifies empty state branch in `ClientsPage.jsx`.

---

### TC-CLIENT-005
- **Feature:** Header Navigation Actions ("New Client" & "Add via Project")
- **User Role:** Founder / Admin
- **Preconditions:** User is logged in as staff on `/clients`.
- **Test Steps:**
  1. Verify the "New Client" button is present and clickable.
  2. Click the "Add via Project" button.
  3. Verify browser navigation and target URL.
  4. Return to `/clients`.
- **Expected Result:**
  - Clicking "New Client" opens the `ClientFormDialog` modal.
  - Clicking "Add via Project" navigates to `/app/projects/new` (New Project wizard).
  - Both action buttons are clearly styled and accessible.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Verifies primary header call-to-action routing.

---

## 2. Client Creation & Form Validation

### TC-CLIENT-006
- **Feature:** Direct Client Creation Modal Trigger & Default Form State
- **User Role:** Founder / Admin
- **Preconditions:** User is on `/clients`.
- **Test Steps:**
  1. Click the "New Client" button in the page header.
  2. Verify dialog title and all input fields.
  3. Verify default values of dropdowns and checkboxes.
- **Expected Result:**
  - Dialog opens with title "New Client".
  - Fields present: Client Name, Company, Client Type dropdown (default: "Residential"), Email, Phone, City, GSTIN, Notes.
  - "Create Portal Account" checkbox is present and unchecked by default.
  - Portal Password and Portal Email fields are hidden when toggle is unchecked.
  - Action buttons "Cancel" and "Save Client" are present.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Inspects `ClientFormDialog.jsx` initial render in create mode.

---

### TC-CLIENT-007
- **Feature:** Required Field Validation on Client Creation (Name & Email Format)
- **User Role:** Founder / Admin
- **Preconditions:** Open "New Client" dialog on `/clients`.
- **Test Steps:**
  1. Leave the "Client Name" field completely blank.
  2. Click "Save Client".
  3. Observe field error message.
  4. Enter client name "Test Client".
  5. In Email field, enter an invalid email format (e.g., `notanemail@`, `plainaddress`, `test@domain`).
  6. Click "Save Client".
  7. Observe field error message.
- **Expected Result:**
  - Leaving name blank triggers frontend validation error: "Client name is required." below the Name input.
  - Entering invalid email triggers frontend validation error: "Please enter a valid email address." below the Email input.
  - Form submission is halted; no API call is dispatched while frontend validation errors exist.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Verifies client-side validation logic prior to API dispatch.

---

### TC-CLIENT-008
- **Feature:** Successful Direct Client Creation (Standard Client without Portal Account)
- **User Role:** Founder / Admin
- **Preconditions:** Open "New Client" dialog on `/clients`.
- **Test Steps:**
  1. Fill the form with valid details:
     - Name: `Apex Horizon Estates`
     - Company: `Apex Group India`
     - Type: `Commercial`
     - Email: `contact@apexhorizon.com`
     - Phone: `+91 98765 12345`
     - City: `Bengaluru`
     - GSTIN: `29AAAAA0000A1Z5`
     - Notes: `Commercial developer based in Whitefield.`
  2. Ensure "Create Portal Account" is unchecked.
  3. Click "Save Client".
  4. Observe network request and UI response.
- **Expected Result:**
  - Form sends `POST /api/clients/` with request body:
    ```json
    {
      "name": "Apex Horizon Estates",
      "company": "Apex Group India",
      "type": "Commercial",
      "email": "contact@apexhorizon.com",
      "phone": "+91 98765 12345",
      "city": "Bengaluru",
      "gstin": "29AAAAA0000A1Z5",
      "notes": "Commercial developer based in Whitefield.",
      "createAccount": false
    }
    ```
  - Backend responds with HTTP 201 Created and client payload.
  - Toast notification displays: `Client "Apex Horizon Estates" created successfully.`.
  - Modal closes, and the new client card appears immediately in the Active Clients grid.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Standard happy-path client creation workflow.

---

### TC-CLIENT-009
- **Feature:** Client Creation with Inline Client Portal Account Provisioning
- **User Role:** Founder / Admin
- **Preconditions:** Open "New Client" dialog on `/clients`.
- **Test Steps:**
  1. Fill client details:
     - Name: `Zenith Living Spaces`
     - Email: `zenith.client@example.com`
     - Type: `Residential`
     - City: `Hyderabad`
  2. Check the "Create Portal Account" checkbox.
  3. Verify Portal Email field auto-populates with `zenith.client@example.com`.
  4. Enter a password with fewer than 8 characters (e.g. `pass123`), click "Save Client", observe error.
  5. Enter a valid strong password: `SecurePortal2026!`.
  6. Click "Save Client".
  7. Observe API request, database state, and UI response.
- **Expected Result:**
  - Short password triggers validation error: "Password must be at least 8 characters.".
  - Submitting with valid password sends `POST /api/clients/` including `createAccount: true`, `password: "SecurePortal2026!"`, and `accountEmail: "zenith.client@example.com"`.
  - Backend atomically creates the Client record AND a linked User account (`role='client'`, `is_active=True`).
  - Response returns HTTP 201 Created with `hasAccount: true`, `isAccountActive: true`.
  - Toast confirms client creation; client card in listing displays "Portal" badge.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Verifies atomic client + user creation in `ClientCreateSerializer` and `create_client` service.

---

### TC-CLIENT-010
- **Feature:** Client Creation Duplicate Portal Email Validation Error
- **User Role:** Founder / Admin
- **Preconditions:** Open "New Client" dialog. A user with email `admin@agara.com` already exists.
- **Test Steps:**
  1. Enter Name: `Duplicate Email Test Client`.
  2. Enter Email: `duplicate.test@example.com`.
  3. Check "Create Portal Account".
  4. In Portal Email field, enter `admin@agara.com`.
  5. Enter Password: `ValidPassword123!`.
  6. Click "Save Client".
- **Expected Result:**
  - Backend returns HTTP 400 Bad Request with error:
    ```json
    {
      "success": false,
      "errors": {
        "account": {
          "email": ["A user with this email address already exists."]
        }
      }
    }
    ```
  - Dialog remains open; error banner displays: "A user with this email address already exists.".
  - Neither Client record nor User record is created in the database (transaction rollbacked).
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Tests atomic rollback and duplicate email validation guard.

---

### TC-CLIENT-011
- **Feature:** Inline Client Creation via New Project Wizard (Step 2 Integration)
- **User Role:** Founder / Admin
- **Preconditions:** User is logged in as staff.
- **Test Steps:**
  1. Navigate to `/app/projects/new`.
  2. Complete Step 1 (Project Info) with valid project title and type. Click "Next".
  3. On Step 2 (Client Selection), click the "Create New Client" button.
  4. In the opened modal, enter:
     - Name: `Cascade Developers`
     - Email: `info@cascadedevelopers.com`
     - City: `Chennai`
     - Type: `Commercial`
  5. Click "Save Client".
- **Expected Result:**
  - Client creation modal opens over the project wizard.
  - Submitting creates the client via `POST /api/clients/` (HTTP 201 Created).
  - Modal closes, toast confirms client creation.
  - `Cascade Developers` is automatically selected as the active client in Step 2 of the wizard.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Cross-module integration test between Projects and Clients.

---

### TC-CLIENT-012
- **Feature:** Client Form Cancel & State Reset
- **User Role:** Founder / Admin
- **Preconditions:** Open "New Client" dialog on `/clients`.
- **Test Steps:**
  1. Enter values into all fields (Name, Company, Email, Phone, City, GSTIN, Notes).
  2. Check "Create Portal Account" and enter password.
  3. Click the "Cancel" button or modal close icon ("X").
  4. Verify modal closes.
  5. Click "New Client" button again.
  6. Inspect all form fields.
- **Expected Result:**
  - Modal closes without saving any data or issuing network requests.
  - Upon re-opening, all input fields are completely cleared and reset to initial default state.
  - "Create Portal Account" toggle is reset to unchecked.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Verifies cleanup and state isolation on modal dismissal.

---

## 3. Client Portal Account Provisioning & Access Control

### TC-CLIENT-013
- **Feature:** Portal Access Card Initial State for Client Without Account
- **User Role:** Founder / Admin
- **Preconditions:** An active client exists without an associated portal user account (`hasAccount: false`).
- **Test Steps:**
  1. Navigate to `/clients/:id` for the target client.
  2. Locate the "Portal Access" card in the left sidebar.
  3. Inspect the status badge, descriptive text, and available actions.
- **Expected Result:**
  - Card title displays "Portal Access" with a key icon.
  - Header badge displays "No Account" with outline styling.
  - Body text reads: "This client does not have a Client Portal login account yet.".
  - Primary button "Create Client Login" with user-plus icon is displayed.
  - No deactivate/activate buttons are present.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Inspects `client-detail-page__account-card` empty state.

---

### TC-CLIENT-014
- **Feature:** Provisioning Portal Account from Client Detail Page (`CreateClientAccountDialog`)
- **User Role:** Founder / Admin
- **Preconditions:** On `/clients/:id` for a client without portal account.
- **Test Steps:**
  1. Click "Create Client Login" button.
  2. Verify `CreateClientAccountDialog` modal opens.
  3. Verify email defaults to client's registered email.
  4. Enter password `ClientPass2026!`.
  5. Click "Create Account".
- **Expected Result:**
  - Dialog dispatches `POST /api/clients/:id/account/` with body:
    ```json
    {
      "email": "client@example.com",
      "password": "ClientPass2026!"
    }
    ```
  - Backend validates password, creates `User` with `role='client'` linked to `client_id`, and returns HTTP 201 Created.
  - Toast notification: `Client login account created successfully.`.
  - Modal closes, client details reload, and Portal Access card updates to show:
    - Status badge: "Active" (default variant)
    - Login Email: `client@example.com`
    - Account Status: "Active · Can log in"
    - Action button: "Deactivate Account"
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Direct portal credential creation workflow.

---

### TC-CLIENT-015
- **Feature:** Deactivating Client Portal Account
- **User Role:** Founder / Admin
- **Preconditions:** Client has an active portal account (`hasAccount: true`, `isAccountActive: true`).
- **Test Steps:**
  1. On `/clients/:id`, locate the Portal Access card.
  2. Click the "Deactivate Account" button.
  3. Observe deactivation confirmation dialog (`deactivate-confirm-modal`).
  4. Confirm the warning message regarding revoked access.
  5. Click "Deactivate Account" in the modal.
- **Expected Result:**
  - Sends `POST /api/clients/:id/account/deactivate/`.
  - Backend sets `user.is_active = False`, revokes active auth tokens (`Token.objects.filter(user=client_user).delete()`), and returns HTTP 200 OK.
  - Toast notification: `Client portal account for "<Client Name>" deactivated.`.
  - Confirmation dialog closes.
  - Card updates:
    - Status badge: "Deactivated" (secondary variant)
    - Account Status: "Deactivated · Logins blocked"
    - Action button changes to: "Activate Account"
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Verifies access revocation and token purge in `deactivate_user_account`.

---

### TC-CLIENT-016
- **Feature:** Login Prevention for Deactivated Client Account
- **User Role:** Client User (Deactivated)
- **Preconditions:** Client portal account was deactivated in TC-CLIENT-015.
- **Test Steps:**
  1. In a private/incognito window, navigate to `/login`.
  2. Enter the credentials of the deactivated client account:
     - Email: `<deactivated_client_email>`
     - Password: `ClientPass2026!`
  3. Click "Sign In".
- **Expected Result:**
  - API call `POST /api/auth/login/` rejects login with HTTP 400 or HTTP 401.
  - Login page displays clear error message: "Account is disabled. Please contact your administrator." (or "Unable to log in with provided credentials.").
  - User is NOT redirected to `/dashboard` or granted a session token.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Verifies security enforcement on disabled client login.

---

### TC-CLIENT-017
- **Feature:** Re-activating Client Portal Account and Successful Authentication
- **User Role:** Founder / Admin (to activate) -> Client User (to verify login)
- **Preconditions:** Target client has a deactivated portal account.
- **Test Steps:**
  1. As staff on `/clients/:id`, locate the Portal Access card.
  2. Click the "Activate Account" button.
  3. Observe loading spinner and API response.
  4. In private window, navigate to `/login` and submit credentials for this client.
- **Expected Result:**
  - Staff UI sends `POST /api/clients/:id/account/activate/`.
  - Backend sets `user.is_active = True` and returns HTTP 200 OK.
  - Toast notification: `Client portal account for "<Client Name>" activated successfully.`.
  - Portal Access card updates to badge "Active" and "Active · Can log in".
  - Client user successfully authenticates on `/login`, receives auth token, and is redirected to `/dashboard`.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Verifies full account recovery and re-activation cycle.

---

## 4. Client Details & Related Data Navigation

### TC-CLIENT-018
- **Feature:** Client Detail Page Header and Contact Information Card Render
- **User Role:** Founder / Admin
- **Preconditions:** Target client exists with complete profile data (company, type, email, phone, city, GSTIN, notes).
- **Test Steps:**
  1. On `/clients`, click the client card for the target client.
  2. Verify route changes to `/clients/:id`.
  3. Verify top navigation back link ("Back to Clients").
  4. Inspect the PageHeader and the Profile Card in the left sidebar.
- **Expected Result:**
  - Back link "< Back to Clients" navigates back to `/clients`.
  - Header displays client name, company/type subtitle, Type badge, and "Edit Client" button.
  - Profile card displays:
    - Large avatar with initials
    - Full client name and company
    - Contact list with icons: Email (mailto link), Phone (tel link), City (map pin)
    - Financial & Project metrics: Projects count, Active count, Revenue formatted as currency
    - Notes section with full text content
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Comprehensive UI layout verification of `ClientDetailPage.jsx`.

---

### TC-CLIENT-019
- **Feature:** Associated Projects Section Rendering and Deep Navigation
- **User Role:** Founder / Admin
- **Preconditions:** Client has one or more associated projects in the database.
- **Test Steps:**
  1. On `/clients/:id`, locate the "Projects" card in the main column.
  2. Inspect the project rows rendered.
  3. Click on one of the project rows.
  4. Verify the target destination and route.
- **Expected Result:**
  - Projects card lists each linked project showing: Project Name, City, Progress percentage (`<progress>% complete`), and StatusChip.
  - Clicking a project row smoothly navigates to `/app/projects/:projectId`.
  - The project detail page loads correctly for the selected project.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Verifies relational data display and cross-module navigation.

---

### TC-CLIENT-020
- **Feature:** Associated Projects Empty State
- **User Role:** Founder / Admin
- **Preconditions:** Client has zero associated projects in the database.
- **Test Steps:**
  1. Navigate to `/clients/:id` for a newly created client without projects.
  2. Inspect the "Projects" card.
- **Expected Result:**
  - Projects card renders without error.
  - Displays empty state message: "No projects linked.".
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Verifies empty state branch for linked projects list.

---

### TC-CLIENT-021
- **Feature:** Associated Quotations Section Rendering and Deep Navigation
- **User Role:** Founder / Admin
- **Preconditions:** Client has one or more associated quotations.
- **Test Steps:**
  1. On `/clients/:id`, locate the "Quotations" card.
  2. Inspect the quotation items rendered.
  3. Verify display of quotation title, associated project name, formatted amount, and status chip.
  4. Click on a quotation item.
- **Expected Result:**
  - Quotations card renders quotation list with Title, Project subtitle, Currency amount, and StatusChip.
  - Clicking a quotation navigates to `/quotations/:quotationId?client=:clientId`.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Verifies quotation relationship display on client profile.

---

### TC-CLIENT-022
- **Feature:** Associated Quotations Empty State
- **User Role:** Founder / Admin
- **Preconditions:** Client has zero quotations.
- **Test Steps:**
  1. Navigate to `/clients/:id` for a client with no quotations.
  2. Inspect the "Quotations" card.
- **Expected Result:**
  - Quotations card renders cleanly.
  - Displays empty state text: "No quotations yet.".
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Verifies empty state branch for quotations list.

---

## 5. Client Update & Boundary Validation

### TC-CLIENT-023
- **Feature:** Triggering Client Edit Modal from Client Details Header
- **User Role:** Founder / Admin
- **Preconditions:** On `/clients/:id`.
- **Test Steps:**
  1. Click the "Edit Client" button in the PageHeader.
  2. Inspect the opened `ClientFormDialog`.
  3. Verify pre-populated values and modal title.
- **Expected Result:**
  - Dialog opens with title "Edit Client".
  - All input fields (Name, Company, Type, Email, Phone, City, GSTIN, Notes) are pre-filled with the current client's data.
  - Portal Account creation section is hidden (edit mode).
  - "Save Changes" and "Cancel" buttons are displayed.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Verifies edit mode instantiation in `ClientDetailPage.jsx`.

---

### TC-CLIENT-024
- **Feature:** Triggering Client Edit Modal from Clients List Card Action Menu
- **User Role:** Founder / Admin
- **Preconditions:** User is on `/clients` with at least one active client.
- **Test Steps:**
  1. On a client card, locate the edit pencil icon button.
  2. Click the edit button.
  3. Verify the modal opens without triggering card-level navigation to `/clients/:id`.
- **Expected Result:**
  - Clicking the edit button calls `e.preventDefault()` / `e.stopPropagation()`.
  - The page remains on `/clients` and does not navigate.
  - `ClientFormDialog` opens in edit mode pre-populated with that client's details.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Verifies event propagation prevention on card actions.

---

### TC-CLIENT-025
- **Feature:** Successful Client Information Update (`PATCH /api/clients/:id/`)
- **User Role:** Founder / Admin
- **Preconditions:** Open "Edit Client" modal for a target client.
- **Test Steps:**
  1. Modify fields:
     - Company: `Updated Enterprises Ltd`
     - City: `Pune`
     - Phone: `+91 91234 56789`
     - Notes: `Updated contact requirements and office location.`
  2. Click "Save Changes".
  3. Observe API request and UI updates.
- **Expected Result:**
  - Sends `PATCH /api/clients/:id/` with updated fields.
  - Backend returns HTTP 200 OK with refreshed client data.
  - Toast notification: `Client updated successfully.`.
  - Modal closes, and displayed company, city, phone, and notes update immediately.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Happy-path client update verification.

---

### TC-CLIENT-026
- **Feature:** Client Update Blank Name Validation
- **User Role:** Founder / Admin
- **Preconditions:** Open "Edit Client" modal.
- **Test Steps:**
  1. Clear the Client Name field completely (or enter whitespace only).
  2. Click "Save Changes".
- **Expected Result:**
  - Frontend validation catches the blank name and displays: "Client name is required.".
  - Form submission is blocked.
  - If bypassed directly via API `PATCH /api/clients/:id/` with `{"name": "   "}`, backend responds with HTTP 400 Bad Request:
    ```json
    {
      "success": false,
      "errors": {
        "name": ["Name cannot be blank."]
      }
    }
    ```
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Validates blank name rejection in `ClientUpdateSerializer`.

---

## 6. CRM Communication Logging & Activity Tracking

### TC-CLIENT-027
- **Feature:** Communications History Timeline Initial Render
- **User Role:** Founder / Admin
- **Preconditions:** Target client exists with existing communication log entries.
- **Test Steps:**
  1. Navigate to `/clients/:id`.
  2. Scroll to the "Communications" card.
  3. Inspect rendered communication items.
- **Expected Result:**
  - Displays communication history in reverse chronological order.
  - Each item displays:
    - Subject title
    - Type badge (e.g. `call`, `meeting`, `whatsapp`, `email`)
    - Summary text
    - Date formatted (`YYYY-MM-DD`)
    - Author attribution: `Logged by <Author Name>`
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Inspects `client-detail-page__comm-item` layout.

---

### TC-CLIENT-028
- **Feature:** "Log Interaction" Modal Trigger & Form Validation
- **User Role:** Founder / Admin
- **Preconditions:** On `/clients/:id` in Communications card.
- **Test Steps:**
  1. Click "Log Interaction" button in the Communications card header.
  2. Verify `LogCommunicationDialog` opens.
  3. Leave Subject and Summary blank.
  4. Click "Log Interaction" submit button.
- **Expected Result:**
  - Dialog opens with fields: Communication Type dropdown (Meeting, Call, WhatsApp, Email), Date, Subject, Summary.
  - Submitting with empty fields displays required validation errors:
    - "Subject is required."
    - "Summary is required."
  - Form submission is halted.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Verifies validation in `log-communication-dialog.jsx`.

---

### TC-CLIENT-029
- **Feature:** Successful CRM Interaction Logging (`POST /api/clients/:id/communications/`)
- **User Role:** Founder / Admin
- **Preconditions:** Open `LogCommunicationDialog` on `/clients/:id`.
- **Test Steps:**
  1. Fill the form:
     - Type: `Meeting`
     - Date: Current date
     - Subject: `Site Progress Review & Material Approvals`
     - Summary: `Reviewed ground floor structural milestones. Client approved Italian marble samples.`
  2. Click "Log Interaction".
  3. Observe network request and timeline updates.
- **Expected Result:**
  - Dispatches `POST /api/clients/:id/communications/` with body:
    ```json
    {
      "type": "meeting",
      "date": "2026-11-26",
      "subject": "Site Progress Review & Material Approvals",
      "summary": "Reviewed ground floor structural milestones. Client approved Italian marble samples."
    }
    ```
  - Backend creates `ClientCommunication` record with author derived strictly from authenticated user.
  - Response returns HTTP 201 Created.
  - Toast notification: `Communication logged successfully.`.
  - Dialog closes, and the new interaction appears immediately at the top of the Communications timeline.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Verifies CRM communication logging workflow and author binding.

---

### TC-CLIENT-030
- **Feature:** Communications History Empty State & Retry Handling
- **User Role:** Founder / Admin
- **Preconditions:** Target client has zero communication entries.
- **Test Steps:**
  1. Navigate to `/clients/:id` for a newly created client.
  2. Inspect the Communications card.
  3. Simulate API error or inspect error handling branch.
- **Expected Result:**
  - When no communications exist, displays message: "No communication log.".
  - If API fetch fails (network drop), displays error message with "Retry" button.
  - Clicking "Retry" re-triggers `fetchCommunications`.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Verifies resilience and empty states in communication panel.

---

## 7. Soft Deletion, Protection Guards & Recycle Bin

### TC-CLIENT-031
- **Feature:** Soft Deletion Blocked by Active Projects (Protection Guard)
- **User Role:** Founder / Admin
- **Preconditions:** An active client has at least one associated project (active or planning).
- **Test Steps:**
  1. On `/clients`, locate the client card with active projects.
  2. Click the trash icon ("Delete") on the card.
  3. In the confirmation dialog, observe the warning: "Note: A client cannot be deleted while any related projects exist.".
  4. Click "Move to Recycle Bin".
  5. Observe the error response.
- **Expected Result:**
  - Frontend dispatches `DELETE /api/clients/:id/`.
  - Backend service `client_has_any_projects(client)` evaluates to True.
  - Raises `ClientDeletionBlockedError` and returns HTTP 400 Bad Request:
    ```json
    {
      "success": false,
      "errors": {
        "non_field_errors": ["Client cannot be deleted while any project exists for this client."]
      }
    }
    ```
  - Confirmation dialog displays error alert banner with the exact rejection message.
  - Client remains active and is NOT moved to the Recycle Bin.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Critical data integrity protection guard verifying `client_has_any_projects`.

---

### TC-CLIENT-032
- **Feature:** Successful Soft Deletion of Client Without Active Projects
- **User Role:** Founder / Admin
- **Preconditions:** A standalone test client exists with ZERO associated projects.
- **Test Steps:**
  1. On `/clients`, click the trash icon on the test client card.
  2. In the "Move Client to Recycle Bin" dialog, click "Move to Recycle Bin".
  3. Observe network response and UI updates.
- **Expected Result:**
  - Dispatches `DELETE /api/clients/:id/`.
  - Backend sets `is_deleted = True`, `deleted_at = now()`, `deleted_by = request.user`.
  - Returns HTTP 200 OK `{"success": true}`.
  - Toast notification: `Client "<Name>" moved to Recycle Bin.`.
  - Client is immediately removed from the Active Clients tab.
  - "Active Clients" tab count decrements by 1; "Recycle Bin" tab count increments by 1.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Verifies soft delete transition and tab count updates.

---

### TC-CLIENT-033
- **Feature:** Automatic Deactivation of Linked Portal Account on Client Soft Deletion
- **User Role:** Founder / Admin
- **Preconditions:** Target client has an active portal user account and zero projects.
- **Test Steps:**
  1. Move the client to the Recycle Bin via `DELETE /api/clients/:id/`.
  2. Query the backend database for the linked user record:
     - Check `user.is_active`
     - Check `Token.objects.filter(user=user)`
  3. Check the audit log for `DEACTIVATE` action.
- **Expected Result:**
  - In an atomic transaction, `soft_delete_client` iterates through `client.users.all()`.
  - Sets `linked_user.is_active = False`.
  - Deletes all active DRF authentication tokens for the user.
  - Creates an audit log record for action `DEACTIVATE` on entity `User`.
  - The client user is immediately barred from any further API access.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Verifies security cascading on client soft deletion.

---

### TC-CLIENT-034
- **Feature:** Recycle Bin Tab Rendering & Deletion Metadata
- **User Role:** Founder / Admin
- **Preconditions:** At least one soft-deleted client exists in the Recycle Bin.
- **Test Steps:**
  1. On `/clients`, click the "Recycle Bin" tab.
  2. Inspect the rendered deleted client cards.
  3. Verify displayed metadata and action buttons.
- **Expected Result:**
  - Tab displays deleted clients retrieved from `GET /api/clients/deleted/` (or `?deleted=true`).
  - Card displays client name, company, type badge, contact info, and deletion meta:
    `Deleted <date> by <Staff Name>`.
  - Two action buttons are visible: "Restore" (with rotate icon) and "Delete Permanently" (with trash icon).
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Inspects `clients-page__recycle-card` in `ClientsPage.jsx`.

---

### TC-CLIENT-035
- **Feature:** Recycle Bin Empty State
- **User Role:** Founder / Admin
- **Preconditions:** Zero soft-deleted clients exist in the database.
- **Test Steps:**
  1. On `/clients`, click the "Recycle Bin" tab when no records are deleted.
  2. Inspect the content area.
- **Expected Result:**
  - Recycle Bin tab count badge displays `0`.
  - Main area displays empty state:
    - Heading: "Recycle Bin is empty"
    - Description: "No deleted clients found. When clients are deleted, they will appear here and can be restored."
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Verifies empty state branch for Recycle Bin tab.

---

## 8. Client Restoration & Data Integrity

### TC-CLIENT-036
- **Feature:** Restoring Client from Recycle Bin (`POST /api/clients/:id/restore/`)
- **User Role:** Founder / Admin
- **Preconditions:** Soft-deleted client exists in the Recycle Bin.
- **Test Steps:**
  1. On `/clients`, navigate to the "Recycle Bin" tab.
  2. Click the "Restore" button on the deleted client card.
  3. In the confirmation dialog, click "Restore Client".
  4. Observe network request and UI response.
- **Expected Result:**
  - Dispatches `POST /api/clients/:id/restore/`.
  - Backend sets `is_deleted = False`, `deleted_at = None`, `deleted_by = None`.
  - Returns HTTP 200 OK with restored client payload.
  - Toast notification: `Client "<Name>" restored successfully.`.
  - Dialog closes; client is removed from Recycle Bin list and added to Active Clients list.
  - Tab counts update accordingly.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Verifies client restoration workflow in `ClientsPage.jsx` and `restore_client` service.

---

### TC-CLIENT-037
- **Feature:** Data Integrity and Associations Post-Restoration
- **User Role:** Founder / Admin
- **Preconditions:** Client was restored in TC-CLIENT-036.
- **Test Steps:**
  1. Switch to "Active Clients" tab and open the restored client's detail page (`/clients/:id`).
  2. Inspect Contact info, Notes, Communications log, and Quotations.
- **Expected Result:**
  - All original client details (email, phone, company, GSTIN, notes) are fully preserved.
  - Past communication history remains intact with original authors and timestamps.
  - Associated quotations and references remain linked.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Verifies non-destructive nature of soft-delete and restore cycle.

---

### TC-CLIENT-038
- **Feature:** Restoration Error Handling for Already Active Client
- **User Role:** Founder / Admin
- **Preconditions:** Target client is currently active (`is_deleted = False`).
- **Test Steps:**
  1. Issue a direct API request `POST /api/clients/:id/restore/` targeting the active client ID.
  2. Inspect the HTTP status code and response payload.
- **Expected Result:**
  - Backend raises `ClientAlreadyActiveError`.
  - Returns HTTP 400 Bad Request:
    ```json
    {
      "success": false,
      "errors": {
        "non_field_errors": ["Client is already active."]
      }
    }
    ```
  - Database state remains unchanged.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Verifies state validation guard in `restore_client` service.

---

## 9. Permanent Deletion Guards & Database Purging

### TC-CLIENT-039
- **Feature:** Permanent Deletion Restricted to Superuser / Founders
- **User Role:** Standard Admin (Staff, non-founder)
- **Preconditions:** A soft-deleted client exists in the Recycle Bin.
- **Test Steps:**
  1. Log in or authenticate with token for standard Admin (`admin@agara.com`).
  2. Send `DELETE /api/clients/:id/permanent/`.
  3. Inspect HTTP status code and error response.
- **Expected Result:**
  - Permission class `CanPermanentlyDeleteRecords` intercepts the request.
  - Rejects request with HTTP 403 Forbidden:
    ```json
    {
      "detail": "You do not have permission to permanently delete records."
    }
    ```
  - Record is NOT deleted.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Enforces strict role restriction: permanent deletion is reserved for Founders/Superusers.

---

### TC-CLIENT-040
- **Feature:** Permanent Deletion Blocked by Existing Related Records (Projects / Documents / Users)
- **User Role:** Founder 1 / Founder 2 (Superuser)
- **Preconditions:** A soft-deleted client exists that still has associated child records (e.g. historical projects, documents, or linked user accounts).
- **Test Steps:**
  1. Authenticate as Founder (`founder1@agara.com`).
  2. On `/clients` -> Recycle Bin, click "Delete Permanently" on the client card.
  3. Confirm the permanent deletion dialog.
  4. Observe network response and modal feedback.
- **Expected Result:**
  - Dispatches `DELETE /api/clients/:id/permanent/`.
  - Backend checks related child records (`client_has_any_projects`, `client_has_any_documents`, `client.users.exists()`).
  - Raises `ClientPermanentDeleteBlockedError` and returns HTTP 400 Bad Request:
    ```json
    {
      "success": false,
      "errors": {
        "non_field_errors": ["Cannot permanently delete client. Related projects exist."]
      }
    }
    ```
  - Dialog displays error alert; client is NOT deleted from database.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Critical safety check preventing orphaned database records.

---

### TC-CLIENT-041
- **Feature:** Rejection of Permanent Deletion on Active (Non-Soft-Deleted) Client
- **User Role:** Founder 1 / Founder 2
- **Preconditions:** Target client is currently active (`is_deleted = False`).
- **Test Steps:**
  1. As Founder, issue direct API request `DELETE /api/clients/:id/permanent/` targeting an active client ID.
  2. Inspect HTTP status code and response payload.
- **Expected Result:**
  - Backend raises `ClientNotDeletedError`.
  - Returns HTTP 400 Bad Request:
    ```json
    {
      "success": false,
      "errors": {
        "non_field_errors": ["Cannot permanently delete an active client. Move it to the Recycle Bin first."]
      }
    }
    ```
  - Client remains active and intact in database.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Enforces two-step deletion lifecycle (Soft Delete -> Recycle Bin -> Permanent Delete).

---

### TC-CLIENT-042
- **Feature:** Successful Permanent Deletion of Eligible Client (Database Purge & Audit)
- **User Role:** Founder 1 / Founder 2
- **Preconditions:** A disposable, soft-deleted test client exists with ZERO associated projects, documents, quotations, or user accounts.
- **Test Steps:**
  1. As Founder on `/clients` -> Recycle Bin tab, click "Delete Permanently" on the disposable client.
  2. In dialog, observe high-severity warning: "This action cannot be undone. All data will be permanently erased.".
  3. Click "Permanently Delete".
  4. Verify database record in `clients_client`.
  5. Verify audit log entry.
- **Expected Result:**
  - Dispatches `DELETE /api/clients/:id/permanent/`.
  - Backend executes hard delete `client.delete()` within atomic transaction.
  - Creates audit record for action `DELETE` on `Client` with `permanent_deleted: true`.
  - Returns HTTP 200 OK `{"success": true}`.
  - Toast notification: `Client "<Name>" permanently deleted.`.
  - Client card disappears from Recycle Bin; record no longer exists in `Client.all_objects`.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Permanent purge verification with audit trail logging.

---

## 10. Role-Based Access Control, Security & Error Handling

### TC-CLIENT-043
- **Feature:** Client Role Navigation Block to Clients Module (Frontend Route Guard)
- **User Role:** Client User (`client1@agara.com`)
- **Preconditions:** User is logged in with Client role credentials.
- **Test Steps:**
  1. In browser address bar, enter URL `http://localhost:5173/clients`.
  2. Press Enter.
  3. Observe redirection and resulting page.
  4. Attempt direct navigation to `http://localhost:5173/clients/1`.
  5. Press Enter.
- **Expected Result:**
  - The `/clients` and `/clients/:id` routes are wrapped by `<ProtectedRoute requireStudioStaff />`.
  - The route guard evaluates user's role, identifies that client user does not have studio staff privileges.
  - Immediately redirects user to `/dashboard`.
  - Client user is never shown the Clients listing or client management UI.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Verifies frontend route-level authorization barriers in `router.jsx`.

---

### TC-CLIENT-044
- **Feature:** Client Role API Access Block on Clients Endpoints (HTTP 403 Forbidden)
- **User Role:** Client User (`client1@agara.com`)
- **Preconditions:** Client user possesses a valid authentication token.
- **Test Steps:**
  1. Send `GET /api/clients/` with header `Authorization: Token <client_token>`.
  2. Send `GET /api/clients/1/` with header `Authorization: Token <client_token>`.
  3. Send `POST /api/clients/` with client payload and client token.
  4. Send `POST /api/clients/1/communications/` with communication payload and client token.
- **Expected Result:**
  - `ClientListCreateView`, `ClientDetailView`, and `ClientCommunicationListCreateView` enforce `IsAdminUser` / `IsStudioStaff`.
  - Every request is rejected with HTTP 403 Forbidden:
    ```json
    {
      "detail": "You do not have permission to perform this action."
    }
    ```
  - No client records or communication data are leaked to the client account.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Verifies backend permission class enforcement for external client accounts.

---

### TC-CLIENT-045
- **Feature:** Unauthenticated API Access Block on Clients Endpoints (HTTP 401 Unauthorized)
- **User Role:** Unauthenticated User (No Token)
- **Preconditions:** No session token or `Authorization` header provided.
- **Test Steps:**
  1. Send `GET /api/clients/` without headers.
  2. Send `GET /api/clients/1/` without headers.
  3. Send `POST /api/clients/` without headers.
- **Expected Result:**
  - DRF `IsAuthenticated` permission class intercepts requests.
  - Backend responds with HTTP 401 Unauthorized:
    ```json
    {
      "detail": "Authentication credentials were not provided."
    }
    ```
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Standard unauthenticated security boundary test.

---

### TC-CLIENT-046
- **Feature:** Non-Existent Client ID Handling on Client Details Route (`/clients/999999`)
- **User Role:** Founder / Admin
- **Preconditions:** Client ID 999999 does not exist in the database.
- **Test Steps:**
  1. As staff, navigate to `/clients/999999` in browser.
  2. Observe network response for `GET /api/clients/999999/`.
  3. Observe frontend handling and page rendering.
- **Expected Result:**
  - API returns HTTP 404 Not Found:
    ```json
    {
      "success": false,
      "errors": {
        "non_field_errors": ["Client not found."]
      }
    }
    ```
  - Frontend catches 404, triggers `setNotFound(true)`, and redirects cleanly via `<Navigate to="/clients" replace />` without unhandled crashes or blank screens.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Verifies 404 not-found handling in `ClientDetailPage.jsx`.

---

### TC-CLIENT-047
- **Feature:** Malformed Payload and Type Validation on Client Creation API
- **User Role:** Founder / Admin
- **Preconditions:** User is authenticated as staff.
- **Test Steps:**
  1. Send `POST /api/clients/` with invalid types:
     ```json
     {
       "name": "",
       "email": "not-an-email"
     }
     ```
  2. Inspect HTTP status code and response body.
- **Expected Result:**
  - Backend returns HTTP 400 Bad Request.
  - Response contains structured field-level error messages:
    ```json
    {
      "success": false,
      "errors": {
        "name": ["Name is required."],
        "email": ["Enter a valid email address."]
      }
    }
    ```
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Verifies DRF serializer validation for malformed inputs.

---

### TC-CLIENT-048
- **Feature:** Network Offline / API Failure State and Retry on Clients Page
- **User Role:** Founder / Admin
- **Preconditions:** User is on `/clients`.
- **Test Steps:**
  1. In browser DevTools Network tab, set throttling to "Offline" (or simulate 500 error from `/api/clients/`).
  2. Refresh the page or trigger a data reload.
  3. Observe error state presentation.
- **Expected Result:**
  - Page does not crash into a white screen.
  - Renders a clean error state container with text: "Failed to load clients.".
  - Setting Network back to "Online" and refreshing recovers the page normally.
- **Actual Result:** 
- **Status:** NOT TESTED
- **Evidence / Notes:** Verifies frontend error boundary resilience.
"""

os.makedirs(os.path.dirname(output_path), exist_ok=True)
with open(output_path, "w", encoding="utf-8") as f:
    f.write(content)

print(f"Generated {output_path} successfully. Total characters: {len(content)}")
