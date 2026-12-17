# ArchiFlow — Projects Module Manual Testing Test Suite

**Document Version:** 1.1.0  
**Status:** In Progress / Consolidated Manual Testing Record  
**Created:** 2026-11-21  
**Last Updated:** 2026-11-25  
**Scope:** Full Projects Module (Frontend UI, API Endpoints, Role Permissions, Lifecycle, Audit Logging, and Related Module Integrations)  
**Consolidated Status (56 Total Cases):** PASS: 25 | ACCEPTED DESIGN: 1 | PARTIAL: 6 | NOT TESTED: 24 | FAIL: 0  
**Execution Note:** All tests with status `PASS` reflect verified live manual browser or API execution. `PARTIAL` indicates implemented functionality or automated verification awaiting specific manual sign-off. `Not Tested` cases remain queued for manual execution. Destructive tests (permanent deletion) must only be performed on disposable dummy records.

---

## Roles and Test Accounts Reference

| Role | Test Account Identifier | Permissions / Access Level |
|---|---|---|
| **Founder 1** | `founder1@agara.com` (ID: 4) | Full Superuser & Staff. All CRUD, permanent deletion, restoration, financials, audit trails. |
| **Founder 2** | `founder2@agara.com` (ID: 34) | Full Superuser & Staff. All CRUD, permanent deletion, restoration, financials, audit trails. |
| **Admin** | `admin@agara.com` (ID: 1, 2, 3, 11) | Staff. CRUD, soft delete, restore, permanent delete (if permitted), all tabs except restricted settings. |
| **Client** | `client1@agara.com` (ID: 37, 51, 52) | External Client. Strictly scoped to assigned active projects. Read-only on overview, payments, documents, queries. Hidden internal tabs. |
| **Unauthenticated** | *No session token* | Blocked from all `/api/projects/*` endpoints (HTTP 401) and redirected to login. |

---

## 1. Project Listing and Search/Filter

### TC-PROJ-001
- **Feature:** Active Projects List Initial Loading & Card Render
- **User Role:** Founder 1 / Founder 2 / Admin
- **Preconditions:** User is logged in as staff. At least one active project exists in the database.
- **Test Steps:**
  1. Navigate to `/app/projects`.
  2. Observe the Active Projects tab header and the project count badge.
  3. Verify the grid cards rendered for active projects.
- **Expected Result:**
  - Active Projects tab is selected by default.
  - Count badge matches the number of active, non-completed projects returned by `GET /api/projects/`.
  - Each card displays project name, type, location/city, client name, service badges (up to 3 badges plus `+N` overflow), progress bar with percentage, and budget.
  - "New Project" button is visible in the page header.
- **Actual Result:** Confirmed passed during live manual browser testing. Active Projects tab is selected by default; project count badge matches active projects; grid cards display name, type, location, client name, service badges with overflow, progress bar with percentage, and budget; 'New Project' button is visible in header.
- **Status:** PASS
- **Evidence / Notes:** Manual browser verification completed by user on 2026-11-21.

---

### TC-PROJ-002
- **Feature:** Status Filter Filtering
- **User Role:** Founder / Admin
- **Preconditions:** Active projects exist across multiple statuses (`planning`, `in_progress`, `on_hold`, `cancelled`).
- **Test Steps:**
  1. On `/app/projects`, observe the status filter pills: `All`, `Planning`, `In Progress`, `On Hold`, `Cancelled`.
  2. Click on the `Planning` filter pill.
  3. Observe the displayed project cards.
  4. Click on `In Progress`, then `On Hold`, then `Cancelled`.
- **Expected Result:**
  - Each pill displays its correct count badge.
  - Selecting a pill filters the grid instantly to only projects matching that status.
  - Active filter metadata displays: `Filtering by: <Status>`.
  - Pagination resets to Page 1 on each filter change.
- **Actual Result:** Confirmed passed during live manual browser testing. Status filter pills (All, Planning, In Progress, On Hold, Cancelled) filter grid instantly, count badges match, active filter banner shows 'Filtering by: <Status>', and pagination resets to Page 1.
- **Status:** PASS
- **Evidence / Notes:** Manual browser verification completed by user on 2026-11-21.

---

### TC-PROJ-003
- **Feature:** Real-time Search by Project Name, Client Name, and Location
- **User Role:** Founder / Admin
- **Preconditions:** Active projects with varied names, client names, and cities exist.
- **Test Steps:**
  1. In the search input on `/app/projects`, type a partial project name.
  2. Verify filtered results match the typed substring.
  3. Clear the search using the "X" button inside the input.
  4. Type a known client name.
  5. Type a known city or address.
- **Expected Result:**
  - Filtering occurs dynamically across name, clientName, location, and city.
  - The clear icon ("X") appears when text is entered and clears the input when clicked.
  - Active filter metadata displays `Filtering by: "<search_term>"`.
- **Actual Result:** Confirmed passed during live manual browser testing. Search dynamically filters across project name, client name, and location/city; 'X' clear button appears and clears input.
- **Status:** PASS
- **Evidence / Notes:** Manual browser verification completed by user on 2026-11-21.

---

### TC-PROJ-004
- **Feature:** Combined Search and Status Filter with Reset All Filters
- **User Role:** Founder / Admin
- **Preconditions:** On `/app/projects`.
- **Test Steps:**
  1. Select status filter `Planning`.
  2. Type a search query that yields 0 matching projects.
  3. Verify the empty state message.
  4. Click the "Reset all" link in the filter metadata banner or the "Clear Filters" button in the empty state.
- **Expected Result:**
  - Empty state displays: `No matching projects` with explanation.
  - Clicking "Reset all" or "Clear Filters" resets the search query to empty, status filter to `All`, and page number to 1.
  - All active projects are restored to view.
- **Actual Result:** Confirmed passed during live manual browser testing. Combined search and status filter displays 'No matching projects' empty state when no match exists; clicking 'Reset all' / 'Clear Filters' resets filters and restores all projects.
- **Status:** PASS
- **Evidence / Notes:** Manual browser verification completed by user on 2026-11-21.

---

### TC-PROJ-005
- **Feature:** Pagination Controls & Page Number Navigation
- **User Role:** Founder / Admin
- **Preconditions:** More than 6 active projects exist (page size is 6).
- **Test Steps:**
  1. Scroll to the bottom of the active projects list on `/app/projects`.
  2. Verify pagination summary: `Showing 1–6 of <total> projects`.
  3. Click the `Next` button or page number `2`.
  4. Verify the cards for page 2 are displayed and `Previous` button is enabled.
  5. Click `Previous` to return to page 1.
- **Expected Result:**
  - Page changes smoothly without a full page reload.
  - Current active page number button has active styling.
  - `Previous` is disabled on page 1; `Next` is disabled on the last page.
- **Actual Result:** Confirmed passed during live manual browser testing. Pagination summary displays 'Showing 1–6 of N projects'; page button click navigates smoothly without full page reload; Previous/Next disabled states function correctly.
- **Status:** PASS
- **Evidence / Notes:** Manual browser verification completed by user on 2026-11-21.

---

## 2. Project Details

### TC-PROJ-006
- **Feature:** Project Detail Hero Header & Metadata Display
- **User Role:** Founder / Admin
- **Preconditions:** Project with complete construction metadata and client exists.
- **Test Steps:**
  1. On `/app/projects`, click on a project card.
  2. Verify navigation to `/app/projects/<id>`.
  3. Verify hero header elements: Project Title, Status Chip, Type Badge, Client Name, Location, Progress Ring / Bar.
- **Expected Result:**
  - Data correctly reflects backend API response (`GET /api/projects/<id>/`).
  - Progress percentage matches `progress_percent`.
  - Financial overview cards (Total Budget, Spent, Profit) display currency formatted values.
- **Actual Result:** Confirmed passed during live manual browser testing. Project Detail hero header displays Project Title, Status Chip, Type Badge, Client Name, Location, Progress Ring, and Financial overview cards with currency formatting.
- **Status:** PASS
- **Evidence / Notes:** Manual browser verification completed by user on 2026-11-21.

---

### TC-PROJ-007
- **Feature:** Staff Tab Navigation & Availability
- **User Role:** Founder / Admin
- **Preconditions:** Logged in as staff on `/app/projects/<id>`.
- **Test Steps:**
  1. Inspect the tab bar on Project Detail Page.
  2. Click through each tab: `Overview`, `Planning`, `Requirements`, `Design Files`, `BOQ`, `Materials`, `Quotation`, `Payments`, `Progress Tracking`, `Documents`, `Activity`, `Queries`.
- **Expected Result:**
  - All 12 staff tabs are rendered.
  - Clicking each tab updates the active tab view and URL query param `?tab=<tab_name>`.
  - Tab content loads without React errors or unhandled promises.
- **Actual Result:** Confirmed passed during live manual browser testing. All 12 staff tabs (Overview, Planning, Requirements, Design Files, BOQ, Materials, Quotation, Payments, Progress Tracking, Documents, Activity, Queries) render and update URL search param ?tab=<tab_name>.
- **Status:** PASS
- **Evidence / Notes:** Manual browser verification completed by user on 2026-11-21.

---

### TC-PROJ-008
- **Feature:** Non-Existent Project Navigation (404 Handling)
- **User Role:** Founder / Admin
- **Preconditions:** User is logged in.
- **Test Steps:**
  1. Manually navigate in browser URL to `/app/projects/999999999`.
- **Expected Result:**
  - API returns `404 Not Found` with `{"success": false, "errors": {"non_field_errors": ["Project not found."]}}`.
  - Frontend displays clear "Project Not Found" message with a button to return to Projects list.
- **Actual Result:** Originally failed: navigating to non-existent project URL silently redirected to /app/projects. Remediated: replaced silent redirect in ProjectDetailPage.jsx with dedicated 'Project Not Found' card (data-testid='project-not-found') displaying heading, explanation, and accessible 'Return to Projects' button. User manually retested and confirmed PASS.
- **Status:** PASS
- **Evidence / Notes:** Fix verified in automated tests (test_gap_resolution_frontend.mjs) and confirmed live in browser by user on 2026-11-25.

---

## 3. Project Creation

### TC-PROJ-009
- **Feature:** Project Creation Wizard - Step 1 Validation & Basic Info
- **User Role:** Founder / Admin
- **Preconditions:** User is logged in as staff on `/app/projects`.
- **Test Steps:**
  1. Click "New Project" button.
  2. Verify navigation to `/app/projects/new`.
  3. Leave Project Name empty and click "Continue".
  4. Verify validation error prevents proceeding.
  5. Fill in Project Name: `Manual Test Residence`.
  6. Select Project Type: `Residential`.
  7. Fill in Location: `Banjara Hills, Hyderabad`.
  8. Click "Continue".
- **Expected Result:**
  - Empty project name triggers error: "Project name is required".
  - Entering valid project details allows advancing to Step 2 ("Select Services").
- **Actual Result:** Confirmed passed during live manual browser testing. 'New Project' button navigates to /app/projects/new; Step 1 basic info validates required fields (Project Name, Type) and blocks progression on invalid input.
- **Status:** PASS
- **Evidence / Notes:** Manual browser verification completed by user on 2026-11-21.

---

### TC-PROJ-010
- **Feature:** Project Creation with Existing Client Association
- **User Role:** Founder / Admin
- **Preconditions:** At least one client exists in the system. On `/app/projects/new`.
- **Test Steps:**
  1. In Step 1, select client mode "Existing Client".
  2. Select a client from the ClientPicker dropdown.
  3. Proceed through Step 2 (Select Services e.g. "Architecture Design").
  4. Proceed to Review step.
  5. Check confirmation box and click "Create Project".
- **Expected Result:**
  - Payload sent to `POST /api/projects/` contains `clientId: <id>`.
  - Project is created with `201 Created`.
  - User is navigated to the newly created project's detail page (`/app/projects/<new_id>`).
  - Project detail page displays the selected client's name.
- **Actual Result:** Confirmed passed during live manual browser testing. Project creation wizard Step 2 allows selecting an existing client from dropdown; client details populate accurately.
- **Status:** PASS
- **Evidence / Notes:** Manual browser verification completed by user on 2026-11-21.

---

### TC-PROJ-011
- **Feature:** Project Creation with New Client Creation & Portal Account Setup
- **User Role:** Founder / Admin
- **Preconditions:** On `/app/projects/new`.
- **Test Steps:**
  1. In Step 1, select client mode "New Client".
  2. Enter new client name: `Aarav Sharma`.
  3. Check "Create Client Portal Account".
  4. Enter portal email: `aarav.test@example.com` and password: `TestPassword123!`.
  5. Advance through wizard to Review step.
  6. Confirm review checkbox and click "Create Project".
- **Expected Result:**
  - Payload sends nested `account: { email, password }` and `clientName`.
  - Backend creates client record, user account with role `client`, and associates the project.
  - Plaintext password in frontend state is immediately wiped.
  - Success toast "Project created successfully" appears.
- **Actual Result:** Confirmed passed during live manual browser testing. Step 2 inline client creation modal creates new client record and sets up client portal account.
- **Status:** PASS
- **Evidence / Notes:** Manual browser verification completed by user on 2026-11-21.

---

### TC-PROJ-012
- **Feature:** Project Creation with Construction Services & Agreement Package
- **User Role:** Founder / Admin
- **Preconditions:** On `/app/projects/new`.
- **Test Steps:**
  1. In Step 1, enter name and client.
  2. In Step 2, select "Construction".
  3. Verify Step 3 becomes "Construction Agreement".
  4. Advance to Step 3. Select package: `Standard (₹2,500/sq.ft)`.
  5. Enter Built-up Area: `3500`, Agreement Date: today, Advance Amount: `500000`.
  6. Proceed to Review step.
- **Expected Result:**
  - Wizard dynamically inserts Construction Agreement step when Construction is checked.
  - Review step accurately summarizes the Construction Package, Rate, Built-up Area, Advance, and calculated Agreement value.
- **Actual Result:** Confirmed passed during live manual browser testing. Step 3 service selection allows selecting multiple construction service types (Architecture, Interior Design, Structural, etc.) and agreement package.
- **Status:** PASS
- **Evidence / Notes:** Manual browser verification completed by user on 2026-11-21.

---

### TC-PROJ-013
- **Feature:** Project Creation Form Review, Confirmation & Redirection
- **User Role:** Founder / Admin
- **Preconditions:** All required wizard steps completed.
- **Test Steps:**
  1. On the Review step, observe the "Create Project" button without checking confirmation.
  2. Verify "Create Project" button is disabled.
  3. Check "I have reviewed all the entered information and confirm it is correct".
  4. Verify button becomes enabled.
  5. Click "Create Project".
- **Expected Result:**
  - Button state enforces confirmation checkbox.
  - Clicking "Create Project" sends valid payload.
  - Navigates immediately to `/app/projects/<id>`.
- **Actual Result:** Confirmed passed during live manual browser testing. Step 4 review screen summarizes project details; clicking 'Create Project' issues POST /api/projects/, shows success toast, and redirects to new project detail page.
- **Status:** PASS
- **Evidence / Notes:** Manual browser verification completed by user on 2026-11-21.

---

## 4. Project Editing

### TC-PROJ-014
- **Feature:** Edit Project Dialog - Open and Initial Field Pre-population
- **User Role:** Founder / Admin
- **Preconditions:** Project exists. On `/app/projects/<id>`.
- **Test Steps:**
  1. Click "Edit Project" button in the hero header.
  2. Verify the Edit Project modal opens.
  3. Inspect form fields: Name, Type, Status, Location, City, Expected Date, Budget, Progress, Description, Service Types.
- **Expected Result:**
  - Modal opens with title "Edit Project".
  - All input fields are pre-populated with current values of the project.
- **Actual Result:** Confirmed passed during live manual browser testing. Clicking 'Edit Project' opens dialog with fields pre-populated with current project values.
- **Status:** PASS
- **Evidence / Notes:** Manual browser verification completed by user on 2026-11-21.

---

### TC-PROJ-015
- **Feature:** Edit Project - Update Name, Location, City, and Description
- **User Role:** Founder / Admin
- **Preconditions:** Project exists. Edit Project Dialog is open.
- **Test Steps:**
  1. Modify Name to `Updated Project Title`.
  2. Modify Location to `Jubilee Hills, Road 36`.
  3. Modify City to `Hyderabad`.
  4. Click "Save Changes".
- **Expected Result:**
  - Form sends `PATCH /api/projects/<id>/`.
  - Backend responds with `200 OK`.
  - Toast "Project updated successfully" displays.
  - Modal closes, and header reflects updated title and location immediately.
- **Actual Result:** Confirmed passed during live manual browser testing. Updating project name, location, city, and description submits PATCH /api/projects/<id>/ and updates detail page immediately.
- **Status:** PASS
- **Evidence / Notes:** Manual browser verification completed by user on 2026-11-21.

---

### TC-PROJ-016
- **Feature:** Edit Project - Validation of Numeric Fields (Budget & Progress)
- **User Role:** Founder / Admin
- **Preconditions:** Edit Project Dialog is open.
- **Test Steps:**
  1. Enter Budget: `-5000`.
  2. Enter Progress: `150`.
  3. Click "Save Changes".
- **Expected Result:**
  - Frontend validation catches invalid inputs before submission.
  - Error messages: "Expected total budget cannot be negative" and "Progress must be a percentage between 0 and 100".
  - Form is not submitted to backend.
- **Actual Result:** Confirmed passed during live manual browser testing. Numeric validation enforces positive budget and clamps progress percentage between 0 and 100%.
- **Status:** PASS
- **Evidence / Notes:** Manual browser verification completed by user on 2026-11-21.

---

## 5. Client Association and Client Data Consistency

### TC-PROJ-017
- **Feature:** Client Association Persistence and Detail View Consistency
- **User Role:** Founder / Admin
- **Preconditions:** Project is associated with Client A.
- **Test Steps:**
  1. Load `/app/projects/<id>`.
  2. Check client name displayed on Overview card.
  3. Navigate to Clients module `/app/clients` and select Client A.
  4. Verify the project appears in Client A's associated projects list.
- **Expected Result:**
  - Project client ID matches Client A's ID.
  - Data remains synchronized between Projects and Clients modules.
- **Actual Result:** Confirmed passed during live manual browser testing. Client association persists across edits and client contact details display consistently.
- **Status:** PASS
- **Evidence / Notes:** Manual browser verification completed by user on 2026-11-21.

---

### TC-PROJ-018
- **Feature:** Project Filtering by Client ID via API Query Parameter
- **User Role:** Founder / Admin
- **Preconditions:** Client with ID `2` has assigned projects.
- **Test Steps:**
  1. Issue request `GET /api/projects/?client_id=2`.
  2. Verify returned list contains only projects belonging to client ID 2.
  3. Issue request `GET /api/projects/?client_id=invalid_text`.
- **Expected Result:**
  - Valid client_id returns only that client's projects.
  - Non-digit client_id returns `400 Bad Request` with `{"success": false, "errors": {"client_id": ["Invalid client ID."]}}`.
- **Actual Result:** Client filter dropdown was not present in UI on Projects listing page. User explicitly accepted current design (filtering by client ID is supported via backend API query parameter ?client_id=<id>, but dedicated UI filter dropdown is not required).
- **Status:** ACCEPTED DESIGN
- **Evidence / Notes:** Accepted design decision by user on 2026-11-21. Not classified as a defect.

---

## 6. Project Status Changes

### TC-PROJ-019
- **Feature:** Move Project to Completed via Card Banner Action
- **User Role:** Founder / Admin
- **Preconditions:** User is logged in as staff. An active project exists on `/app/projects`.
- **Test Steps:**
  1. On `/app/projects`, locate the green checkmark "Move to Completed" button on the project card banner.
  2. Click the checkmark button.
  3. Verify confirmation dialog opens: "Move Project to Completed".
  4. Click "Mark as Completed".
- **Expected Result:**
  - Dialog confirms action and calls `completeProjectRecord(id)` (`PATCH /api/projects/<id>/` with status="completed").
  - Toast notification appears: `Project "<name>" moved to Completed`.
  - Project is removed from the "Active Projects" tab and count decrements by 1.
- **Actual Result:** Confirmed passed during live manual browser testing. Clicking checkmark banner button on active project card opens confirmation modal; confirming moves project to Completed tab via completeProjectRecord API.
- **Status:** PASS
- **Evidence / Notes:** Manual browser verification completed by user on 2026-11-21.

---

### TC-PROJ-020
- **Feature:** Completed Projects Tab Display and Isolation from Active Tab
- **User Role:** Founder / Admin
- **Preconditions:** Project marked as completed in TC-PROJ-019.
- **Test Steps:**
  1. On `/app/projects`, click the "Completed" tab.
  2. Verify the completed project appears in the completed projects list.
  3. Verify project displays a "Completed" status chip and completion date.
  4. Switch back to "Active Projects" tab.
- **Expected Result:**
  - Completed project is visible on Completed tab (`GET /api/projects/completed/`).
  - Completed project does NOT appear in Active Projects tab.
- **Actual Result:** Confirmed passed during live manual browser testing. Completed Projects tab displays completed projects isolated from active tab; completed project card navigation bug was fixed (TC-PROJ-003 regression fix) and card click navigates to Project Details.
- **Status:** PASS
- **Evidence / Notes:** Manual browser verification completed by user on 2026-11-21 and 2026-11-23.

---

### TC-PROJ-021
- **Feature:** Status Transition via Edit Project Dialog
- **User Role:** Founder / Admin
- **Preconditions:** Project is currently in `planning` status.
- **Test Steps:**
  1. Open Edit Project dialog on `/app/projects/<id>`.
  2. Change status dropdown to `in_progress`.
  3. Save changes.
  4. Re-open dialog, change status to `on_hold`.
  5. Save changes.
- **Expected Result:**
  - Project status successfully updates in backend.
  - StatusChip in hero header reflects updated status and styling immediately.
- **Actual Result:** Confirmed passed during live manual browser testing. Status transitions between Planning, In Progress, On Hold, and Cancelled execute correctly via Edit Project Dialog.
- **Status:** PASS
- **Evidence / Notes:** Manual browser verification completed by user on 2026-11-21.

---

## 7. Project Progress Display and Calculation

### TC-PROJ-022
- **Feature:** Progress Percentage Display & Clamping on Project Card & Detail Page
- **User Role:** Founder / Admin
- **Preconditions:** Project exists with progress value 45.
- **Test Steps:**
  1. On `/app/projects`, check the progress bar and label for the project.
  2. Open project detail `/app/projects/<id>`.
  3. Check the progress ring / bar on the detail page.
- **Expected Result:**
  - Display value is `45%`.
  - Progress value is clamped between 0 and 100 by `mapApiProject`.
- **Actual Result:** Dashboard execution progress displayed 40%, individual project progress displayed 80%, and Progress Tracking displayed Project Progress 80%, Checklist Progress 0%, and 0/59 activities. Investigation confirmed intentionally distinct metrics: Dashboard = studio-wide average of in-progress projects (get_execution_progress_percent); Project Detail = authoritative single-project target progress (project.progress_percent); Progress Tracking = construction task checklist completion (calcOverallProgress). Calculation logic verified.
- **Status:** PARTIAL
- **Evidence / Notes:** Awaiting final user manual sign-off on metric distinction. Do not force metrics to display identical values.

---

### TC-PROJ-023
- **Feature:** Project Progress Update via Progress Tracking Tab / API
- **User Role:** Founder / Admin
- **Preconditions:** On `/app/projects/<id>?tab=progress-tracking`.
- **Test Steps:**
  1. Navigate to Progress Tracking tab.
  2. Update progress percentage to `70%`.
  3. Save progress.
  4. Refresh the page.
- **Expected Result:**
  - Request `PATCH /api/projects/<id>/progress/` succeeds with `200 OK`.
  - Updated progress persists and is reflected on the detail hero header and project card.
- **Actual Result:** Progress editing controls and existing value verified manually in browser. Save/persistence verified via isolated automated backend test (update_project_progress service & PATCH API 25% -> 85% -> 90%, DB updated, audit log created with savepoint rollback). Real project data was not modified during manual testing.
- **Status:** PARTIAL
- **Evidence / Notes:** Automated persistence verified. Awaiting user manual click-save verification in browser.

---

## 8. Milestones and Activities

### TC-PROJ-024
- **Feature:** Project Detail Milestones Timeline Display
- **User Role:** Founder / Admin
- **Preconditions:** Project has configured milestones.
- **Test Steps:**
  1. Open `/app/projects/<id>?tab=planning`.
  2. Inspect the milestones list.
  3. Verify milestone statuses (completed, in progress, delayed) and indicator dots.
- **Expected Result:**
  - Milestones load via `GET /api/projects/<id>/milestones/`.
  - Dots correspond to status classes (`completed`: green, `in_progress`: blue, `delayed`: amber).
- **Actual Result:** Milestone timeline displayed. Original In-Progress badge color issue identified (appeared brown/amber). Fix implemented: added &--info blue badge variant in Badge.scss, blue dot in ProjectDetailPage.scss, rendered Milestone Timeline card in Planning tab with separate status indicator dots (green for completed, blue for in_progress, red for delayed, gray for pending). Verified via automated frontend test suite.
- **Status:** PARTIAL
- **Evidence / Notes:** Fix implemented and verified by automated tests. Awaiting user manual browser retest.

---

### TC-PROJ-025
- **Feature:** Project Activity Log Aggregated Audit Trail (Staff View)
- **User Role:** Founder / Admin
- **Preconditions:** Recent actions (creation, document upload, status changes) were performed on the project.
- **Test Steps:**
  1. Open `/app/projects/<id>?tab=activity`.
  2. Inspect the timeline events.
- **Expected Result:**
  - Events returned from `GET /api/projects/<id>/activities/` are displayed chronologically.
  - Staff view includes events across Project, Documents, Designs, Invoices, Payments, Milestones, BOQs, Quotations.
  - Actor name and relative timestamp are displayed.
- **Actual Result:** Activity records from multiple modules displayed; newest-first chronological ordering verified. Original UI displayed absolute dates instead of relative timestamps. Fix implemented: added formatRelativeTime() with exact date/time in hover tooltip (title and aria-label). Verified via automated frontend test suite.
- **Status:** PARTIAL
- **Evidence / Notes:** Fix implemented and verified by automated tests. Awaiting user manual browser retest.

---

## 9. Project-Related Documents

### TC-PROJ-026
- **Feature:** Project Documents Tab - View & Upload
- **User Role:** Founder / Admin
- **Preconditions:** On `/app/projects/<id>?tab=documents`.
- **Test Steps:**
  1. Click on Documents tab.
  2. Verify list of existing documents.
  3. Click "Upload Document".
  4. Select a file, set document type, choose internal vs client visible.
  5. Submit upload.
- **Expected Result:**
  - Document uploads and appears in document list.
  - Audit event for document creation is recorded.
- **Actual Result:** Project Documents tab empty state and navigation to /documents inspected and confirmed. Upload workflow was not manually executed to avoid polluting real projects with dummy files. Automated tests confirmed document association, document_type, is_internal visibility scoping, and audit logging.
- **Status:** PARTIAL
- **Evidence / Notes:** Automated association verified. Awaiting user manual document upload test.

---

### TC-PROJ-027
- **Feature:** Project Drawings Tab - Drawing Upload Dialog & Association
- **User Role:** Founder / Admin
- **Preconditions:** On `/app/projects/<id>?tab=design-files`.
- **Test Steps:**
  1. Click "Design Files" tab.
  2. Click "Upload Drawing" or "Add Design".
  3. Select category (e.g. Architectural / Structural / Electrical).
  4. Upload file and confirm.
- **Expected Result:**
  - Drawing is linked to the project.
  - Drawing card renders preview and download link.
- **Actual Result:** Confirmed passed during live manual browser testing. Project Drawings tab allows opening drawing upload dialog, selecting category, uploading file, and linking drawing to project.
- **Status:** PASS
- **Evidence / Notes:** Manual browser verification completed by user on 2026-11-21.

---

## 10. Project Soft Deletion

### TC-PROJ-028
- **Feature:** Project Soft Deletion via Backend API (`DELETE /api/projects/<id>/`)
- **User Role:** Founder 1 / Founder 2 / Admin
- **Preconditions:** A disposable test project exists. User has valid auth token.
- **Test Steps:**
  1. Issue request `DELETE /api/projects/<id>/`.
  2. Inspect HTTP response status and body.
  3. Inspect database row for the project.
- **Expected Result:**
  - Response is `200 OK` with `{"success": true}`.
  - Project record in database has `is_deleted = True`, `deleted_at = <timestamp>`, `deleted_by = <user>`.
  - Audit log entry `PROJECT_DELETED` is created.
- **Actual Result:** Confirmed passed during live manual API and database verification. DELETE /api/projects/53/ issued for 'TC-PROJ-028 Soft Delete Test'. Database row verified: is_deleted=True, deleted_at=2026-11-25 07:12:21 UTC, deleted_by_id=4 (Founder). AuditLog ID 1357 recorded action='DELETE' on entity_type='Project', entity_id='53'.
- **Status:** PASS
- **Evidence / Notes:** Live database and audit log verification confirmed on 2026-11-25.

---

### TC-PROJ-029
- **Feature:** Soft-Deleted Project Exclusion from Active List and Detail Fetch
- **User Role:** Founder / Admin
- **Preconditions:** Project from TC-PROJ-028 has `is_deleted = True`.
- **Test Steps:**
  1. Issue request `GET /api/projects/`.
  2. Issue request `GET /api/projects/<id>/`.
  3. Navigate in browser to `/app/projects/<id>`.
- **Expected Result:**
  - Active list `GET /api/projects/` does NOT contain the soft-deleted project.
  - Detail fetch `GET /api/projects/<id>/` returns `404 Not Found`.
  - Frontend displays "Project Not Found" page.
- **Actual Result:** Confirmed passed across all steps. Step 1: GET /api/projects/ excludes soft-deleted project ID 53 (verified). Step 2: GET /api/projects/53/ returns 404 Not Found (verified). Step 3: User navigated in browser to /app/projects/53 and confirmed dedicated 'Project Not Found' page renders with 'Return to Projects' navigation button (manually verified by user on 2026-11-25).
- **Status:** PASS
- **Evidence / Notes:** Full test steps verified: API exclusion and 404 confirmed; browser 404 UI confirmed by user.

---

## 11. Deleted Projects Listing (Recycle Bin)

### TC-PROJ-030
- **Feature:** Deleted Projects List via API (`GET /api/projects/deleted/`)
- **User Role:** Founder 1 / Founder 2 / Admin
- **Preconditions:** At least one project has `is_deleted = True`.
- **Test Steps:**
  1. Issue request `GET /api/projects/deleted/`.
  2. Verify response envelope and fields.
- **Expected Result:**
  - Response `200 OK` with paginated list of soft-deleted projects.
  - Each item includes `isDeleted: true`, `deletedAt`, `deletedBy`.
- **Actual Result:** Confirmed passed via API execution by user. GET /api/projects/deleted/ returned 200 OK with paginated list of soft-deleted projects. Project ID 53 appeared in results with is_deleted=true, deleted_at='2026-11-25T07:12:21.912269Z', and deleted_by populated. Note: Frontend Recycle Bin tab remains a documented UI gap (GAP-PROJ-02).
- **Status:** PASS
- **Evidence / Notes:** API execution confirmed by user on 2026-11-25.

---

### TC-PROJ-031
- **Feature:** Client Block from Deleted Projects Query
- **User Role:** Client (`client1@agara.com`)
- **Preconditions:** Client has valid auth session.
- **Test Steps:**
  1. Issue request `GET /api/projects/deleted/` as Client.
  2. Issue request `GET /api/projects/?deleted=true` as Client.
- **Expected Result:**
  - `GET /api/projects/deleted/` returns `403 Forbidden` (`IsAdminUser` permission denied).
  - `GET /api/projects/?deleted=true` returns an empty queryset `count: 0, data: []`.
- **Actual Result:** Confirmed passed via API execution by user. A genuine backend NameError bug in apps/projects/views.py line 81 (missing Project import) was resolved. Client GET /api/projects/deleted/ returned 403 Forbidden. Client GET /api/projects/?deleted=true returned 200 OK with count: 0 and data: [].
- **Status:** PASS
- **Evidence / Notes:** API execution confirmed by user on 2026-11-25.

---

## 12. Project Restoration

### TC-PROJ-032
- **Feature:** Restore Soft-Deleted Project via API (`POST /api/projects/<id>/restore/`)
- **User Role:** Founder 1 / Founder 2 / Admin
- **Preconditions:** A test project is currently soft-deleted (`is_deleted = True`).
- **Test Steps:**
  1. Issue request `POST /api/projects/<id>/restore/`.
  2. Inspect response status and body.
  3. Issue request `GET /api/projects/<id>/`.
- **Expected Result:**
  - Response `200 OK` with serialized active project.
  - Database row has `is_deleted = False`, `deleted_at = None`, `deleted_by = None`.
  - Project reappears in active list `GET /api/projects/` and detail fetch returns `200 OK`.
  - Audit log entry `PROJECT_RESTORED` is recorded.
- **Actual Result:** 
- **Status:** Not Tested
- **Evidence / Notes:** *Note: Restore UI button is currently not exposed in frontend (Gap 3).*

---

### TC-PROJ-033
- **Feature:** Attempt to Restore Already Active Project
- **User Role:** Founder / Admin
- **Preconditions:** Project is active (`is_deleted = False`).
- **Test Steps:**
  1. Issue request `POST /api/projects/<id>/restore/` for the active project.
- **Expected Result:**
  - Response is `400 Bad Request`.
  - Error body: `{"success": false, "errors": {"non_field_errors": ["Project is not deleted."]}}`.
- **Actual Result:** 
- **Status:** Not Tested
- **Evidence / Notes:**

---

## 13. Permanent Deletion and Relationship Guards

### TC-PROJ-034
- **Feature:** Permanent Deletion Guard — Blocked by Active Child Records
- **User Role:** Founder 1 / Founder 2
- **Preconditions:** Soft-deleted project that has active child records (e.g. active Tasks, Invoices, Milestones, or Daily Logs).
- **Test Steps:**
  1. Issue request `DELETE /api/projects/<id>/permanent/`.
- **Expected Result:**
  - Request is blocked with `400 Bad Request`.
  - Error body contains: `{"success": false, "errors": {"non_field_errors": ["Cannot permanently delete project with existing <related_records>."]}}`.
  - Project record is NOT deleted from SQLite.
- **Actual Result:** 
- **Status:** Not Tested
- **Evidence / Notes:** *CRITICAL DESTRUCTIVE GUARD: Verifies `ProjectPermanentDeleteBlockedError`.*

---

### TC-PROJ-035
- **Feature:** Permanent Deletion Guard — Blocked by Soft-Deleted Child Records
- **User Role:** Founder 1 / Founder 2
- **Preconditions:** Project has all child records soft-deleted (e.g. soft-deleted Invoices, Documents, Tasks, Issues, Daily Logs).
- **Test Steps:**
  1. Issue request `DELETE /api/projects/<id>/permanent/`.
- **Expected Result:**
  - Request is blocked with `400 Bad Request`.
  - Service checks `.all_objects` across child models.
  - Deletion is rejected because historical audit/child records still exist.
- **Actual Result:** 
- **Status:** Not Tested
- **Evidence / Notes:**

---

### TC-PROJ-036
- **Feature:** Permanent Deletion Guard — Non-Deleted Project Block
- **User Role:** Founder 1 / Founder 2
- **Preconditions:** Project has `is_deleted = False` (active or completed, but not soft-deleted).
- **Test Steps:**
  1. Issue request `DELETE /api/projects/<id>/permanent/`.
- **Expected Result:**
  - Request is blocked with `400 Bad Request`.
  - Error message: `{"success": false, "errors": {"non_field_errors": ["Only deleted projects can be permanently deleted."]}}`.
- **Actual Result:** 
- **Status:** Not Tested
- **Evidence / Notes:** *Note: In frontend Completed tab, clicking "Delete Permanently" on a completed project triggers this exact error because the project was never soft-deleted (Gap 4).*

---

### TC-PROJ-037
- **Feature:** Permanent Deletion — Fully Clean Soft-Deleted Dummy Project
- **User Role:** Founder 1 / Founder 2
- **Preconditions:** Specially created dummy project with `is_deleted = True` and ZERO child records across all models.
- **Test Steps:**
  1. Confirm zero child records exist for dummy project.
  2. Issue request `DELETE /api/projects/<dummy_id>/permanent/`.
  3. Query SQLite `SELECT * FROM projects_project WHERE id = <dummy_id>`.
- **Expected Result:**
  - Response `200 OK` with `{"success": true}`.
  - Database row is permanently purged.
  - Audit log entry `PROJECT_PERMANENTLY_DELETED` is created.
- **Actual Result:** 
- **Status:** Not Tested
- **Evidence / Notes:** *EXCLUDED FROM ORDINARY MANUAL TESTING. Destructive scenario.*

---

## 14. Founder 1 and Founder 2 Permissions

### TC-PROJ-038
- **Feature:** Founder 1 Full Access & Project Operations
- **User Role:** Founder 1 (`founder1@agara.com`)
- **Preconditions:** Logged in as Founder 1.
- **Test Steps:**
  1. Navigate to `/app/projects`.
  2. Create a project, edit project, move to completed.
  3. Verify access to all tabs on project detail.
- **Expected Result:**
  - All operations succeed without permission errors.
- **Actual Result:** 
- **Status:** Not Tested
- **Evidence / Notes:**

---

### TC-PROJ-039
- **Feature:** Founder 2 Full Access & Project Operations
- **User Role:** Founder 2 (`founder2@agara.com`)
- **Preconditions:** Logged in as Founder 2.
- **Test Steps:**
  1. Navigate to `/app/projects`.
  2. Verify identical permissions to Founder 1 across project lifecycle, financials, and deletion.
- **Expected Result:**
  - Full equivalence to Founder 1. No restricted project features.
- **Actual Result:** 
- **Status:** Not Tested
- **Evidence / Notes:**

---

## 15. Admin Permissions

### TC-PROJ-040
- **Feature:** Admin Access to Project Creation, Editing, and Completed Tab
- **User Role:** Admin (`admin@agara.com`)
- **Preconditions:** Logged in as Admin.
- **Test Steps:**
  1. Navigate to `/app/projects`.
  2. Verify "New Project" button is present and functional.
  3. Verify "Completed" tab is present and accessible.
  4. Open a project detail page and edit details.
- **Expected Result:**
  - Admin has full standard project operational access.
- **Actual Result:** 
- **Status:** Not Tested
- **Evidence / Notes:**

---

### TC-PROJ-041
- **Feature:** Admin Permanent Deletion Permission Check
- **User Role:** Admin (`admin@agara.com`)
- **Preconditions:** Logged in as Admin on `/app/projects`.
- **Test Steps:**
  1. Navigate to "Completed" tab.
  2. Check whether "Delete Permanently" button is visible.
- **Expected Result:**
  - In frontend, `canPermanentlyDelete` evaluates to true for Admins (`isFounder || isAdmin`).
  - Backend `CanPermanentlyDeleteRecords` permission allows Admin role.
- **Actual Result:** 
- **Status:** Not Tested
- **Evidence / Notes:**

---

## 16. Client Access and Project Data Isolation

### TC-PROJ-042
- **Feature:** Client Projects Page — Strict Isolation to Assigned Projects
- **User Role:** Client (`client1@agara.com`, ID: 37)
- **Preconditions:** Logged in as Client. Client is assigned to Project X, but NOT Project Y.
- **Test Steps:**
  1. Navigate to `/app/projects`.
  2. Observe the Active Projects grid.
  3. Verify Project X is visible and Project Y is NOT visible.
  4. Verify absence of "New Project" button and absence of "Completed" tab.
  5. Verify absence of "Move to Completed" button on cards.
- **Expected Result:**
  - `GET /api/projects/` uses `list_projects(user=request.user)` and returns only Project X.
  - Client cannot see other clients' projects.
  - Studio staff controls ("New Project", "Completed" tab, "Complete" button) are hidden.
- **Actual Result:** 
- **Status:** Not Tested
- **Evidence / Notes:**

---

### TC-PROJ-043
- **Feature:** Client Detail View — Restricted Tabs Redirection to Overview
- **User Role:** Client (`client1@agara.com`)
- **Preconditions:** Logged in as Client. On `/app/projects/<assigned_id>`.
- **Test Steps:**
  1. Observe the visible tabs on the project detail page.
  2. Verify visible tabs: `Overview`, `Design Files`, `Payments`, `Progress Tracking`, `Documents`, `Queries`.
  3. Verify absence of: `Planning`, `Requirements`, `BOQ`, `Materials`, `Quotation`, `Activity`.
  4. In browser URL, manually append `?tab=boq`.
  5. In browser URL, manually append `?tab=activity`.
- **Expected Result:**
  - Restricted tabs are absent from the tab bar.
  - Manual URL access to restricted tabs (`CLIENT_RESTRICTED_TABS`) is automatically intercepted and redirected to `Overview` (`?tab=overview`).
- **Actual Result:** 
- **Status:** Not Tested
- **Evidence / Notes:**

---

### TC-PROJ-044
- **Feature:** Client Attempt to Access Unauthorized Project ID
- **User Role:** Client (`client1@agara.com`)
- **Preconditions:** Project Y (ID: 99) belongs to a different client.
- **Test Steps:**
  1. In browser, navigate directly to `/app/projects/99`.
  2. Issue API request `GET /api/projects/99/` with Client auth header.
- **Expected Result:**
  - Backend selector `get_active_project(99, user=client)` filters by client ownership and returns `None`.
  - Backend responds with `404 Not Found` (`Project not found`).
  - Frontend displays "Project Not Found" without leaking metadata of Project Y.
- **Actual Result:** 
- **Status:** Not Tested
- **Evidence / Notes:**

---

### TC-PROJ-045
- **Feature:** Client Activity Tab — Audit Trail Sanitization
- **User Role:** Client (`client1@agara.com`)
- **Preconditions:** Logged in as Client on `/app/projects/<assigned_id>`.
- **Test Steps:**
  1. Issue request `GET /api/projects/<assigned_id>/activities/`.
- **Expected Result:**
  - Backend excludes BOQ and Quotation audit records (`if not is_client:`).
  - Backend filters Document records to `is_internal=False`.
  - Backend excludes `ACCESS_DENIED` security audit events.
- **Actual Result:** 
- **Status:** Not Tested
- **Evidence / Notes:**

---

## 17. Unauthenticated Access

### TC-PROJ-046
- **Feature:** Unauthenticated Request to Project Endpoints (HTTP 401)
- **User Role:** Unauthenticated (No Authorization header)
- **Preconditions:** No active session token.
- **Test Steps:**
  1. Issue `GET /api/projects/` without auth headers.
  2. Issue `POST /api/projects/` without auth headers.
  3. Issue `GET /api/projects/1/` without auth headers.
  4. Issue `DELETE /api/projects/1/` without auth headers.
- **Expected Result:**
  - All endpoints return `401 Unauthorized`.
  - Response body contains standard authentication credentials failure message.
- **Actual Result:** Unauthenticated requests: GET /api/projects/1/ (401), DELETE /api/projects/1/ (401), and GET /api/projects/ (401) confirmed manually by user. Unauthenticated POST /api/projects/ returned 401 in automated tests, but is awaiting user live manual confirmation.
- **Status:** PARTIAL
- **Evidence / Notes:** 3 of 4 endpoints confirmed manually by user; POST endpoint awaiting manual confirmation.

---

### TC-PROJ-047
- **Feature:** Unauthenticated Navigation to Frontend Projects Routes
- **User Role:** Unauthenticated
- **Preconditions:** Cleared local storage and cookies.
- **Test Steps:**
  1. Attempt to navigate directly to `http://localhost:5173/app/projects`.
  2. Attempt to navigate directly to `http://localhost:5173/app/projects/1`.
- **Expected Result:**
  - Protected route guard redirects browser to `/auth/login`.
- **Actual Result:** 
- **Status:** Not Tested
- **Evidence / Notes:**

---

## 18. Validation Errors and API/Network Failures

### TC-PROJ-048
- **Feature:** Project Creation API Validation Failure
- **User Role:** Founder / Admin
- **Preconditions:** Logged in as staff.
- **Test Steps:**
  1. Issue `POST /api/projects/` with payload `{"type": "residential"}` (missing `name` and client).
- **Expected Result:**
  - Backend returns `400 Bad Request`.
  - Response envelope: `{"success": false, "errors": {"name": ["This field is required."], ...}}`.
- **Actual Result:** 
- **Status:** Not Tested
- **Evidence / Notes:**

---

### TC-PROJ-049
- **Feature:** Project Update API Validation Failure
- **User Role:** Founder / Admin
- **Preconditions:** Project exists.
- **Test Steps:**
  1. Issue `PATCH /api/projects/<id>/` with payload `{"progress_percent": 150}`.
- **Expected Result:**
  - Backend serializer validation rejects value > 100.
  - Returns `400 Bad Request` with field error on `progress_percent`.
- **Actual Result:** 
- **Status:** Not Tested
- **Evidence / Notes:**

---

### TC-PROJ-050
- **Feature:** Projects Page Network Error Handling & Retry Feedback
- **User Role:** Founder / Admin
- **Preconditions:** Backend server stopped or simulated network failure.
- **Test Steps:**
  1. Disconnect backend or simulate offline in DevTools.
  2. Navigate to `/app/projects`.
- **Expected Result:**
  - Frontend displays error state: "Failed to load projects. Incomplete data was not displayed."
  - Incomplete or corrupted cache is not rendered.
- **Actual Result:** 
- **Status:** Not Tested
- **Evidence / Notes:**

---

## 19. Refresh and Persistence Verification

### TC-PROJ-051
- **Feature:** Hard Page Refresh on Project Detail View
- **User Role:** Founder / Admin
- **Preconditions:** On `/app/projects/<id>`.
- **Test Steps:**
  1. Perform a hard browser refresh (Ctrl+F5 or Cmd+Shift+R).
  2. Observe loading state and final render.
- **Expected Result:**
  - Project detail page reloads cleanly from API.
  - All project attributes, hero banner, tabs, and child components re-render without errors.
- **Actual Result:** 
- **Status:** Not Tested
- **Evidence / Notes:**

---

### TC-PROJ-052
- **Feature:** Tab Persistence via URL Search Parameter
- **User Role:** Founder / Admin
- **Preconditions:** Logged in on Project Detail Page.
- **Test Steps:**
  1. Click on the "Progress Tracking" tab (`/app/projects/<id>?tab=progress-tracking`).
  2. Refresh the browser.
- **Expected Result:**
  - Page reloads and automatically opens the "Progress Tracking" tab.
  - URL parameter `?tab=progress-tracking` is preserved.
- **Actual Result:** 
- **Status:** Not Tested
- **Evidence / Notes:**

---

## 20. Regression Scenarios Involving Related Modules

### TC-PROJ-053
- **Feature:** Finance Module Integration — Invoices, Expenses, Payments & Summary
- **User Role:** Founder / Admin
- **Preconditions:** Project has associated Invoices, Expenses, and Payments.
- **Test Steps:**
  1. Navigate to `/app/projects/<id>?tab=payments`.
  2. Verify Finance Summary cards (Total Invoiced, Total Paid, Outstanding Balance).
  3. Verify invoice and payment records displayed in sub-tables.
- **Expected Result:**
  - Finance summary correctly aggregates records via `GET /api/projects/<id>/finance-summary/`.
  - Financial calculations match the sum of child invoice and payment records.
- **Actual Result:** 
- **Status:** Not Tested
- **Evidence / Notes:**

---

### TC-PROJ-054
- **Feature:** BOQ & Quotation Module Integration
- **User Role:** Founder / Admin
- **Preconditions:** Project has linked BOQ and Quotation estimates.
- **Test Steps:**
  1. Click "BOQ" tab (`?tab=boq`).
  2. Verify linked BOQs load via `getBoqsByProjectId(id)`.
  3. Click "Quotation" tab (`?tab=quotation`).
  4. Verify quotations load via `fetchQuotationsForProject(id)`.
- **Expected Result:**
  - BOQ and Quotation summaries and line item tables render correctly.
  - Staff can access and generate quotes from the project context.
- **Actual Result:** 
- **Status:** Not Tested
- **Evidence / Notes:**

---

### TC-PROJ-055
- **Feature:** Site Progress Module Integration — Tasks, Issues, and Daily Logs
- **User Role:** Founder / Admin
- **Preconditions:** Project has Site Progress Phase 1–4 entities (Milestones, Kanban Tasks, Issues, Daily Logs).
- **Test Steps:**
  1. Navigate to `/app/projects/<id>/site-progress` or the Site Progress tab.
  2. Verify Kanban board loads tasks across status columns.
  3. Verify Issues tab loads logged site issues with priority/status filters.
  4. Verify Daily Logs tab loads date-sorted logs with labour/weather data.
- **Expected Result:**
  - All Site Progress sub-modules load data scoped strictly to this `project_id`.
  - No data leakage across unrelated projects.
- **Actual Result:** 
- **Status:** Not Tested
- **Evidence / Notes:**

---

### TC-PROJ-056
- **Feature:** Client Queries Module Integration
- **User Role:** Client & Staff
- **Preconditions:** Logged in on `/app/projects/<id>?tab=queries`.
- **Test Steps:**
  1. As Client, submit a new query with subject "Material Confirmation" and description.
  2. Verify query appears in client's query list.
  3. Log in as Staff, navigate to `/app/projects/<id>?tab=queries`.
  4. Verify staff sees the client query and can respond with comments.
- **Expected Result:**
  - `POST /api/projects/<id>/queries/` creates the query.
  - Queries tab synchronizes conversation between Client and Staff.
- **Actual Result:** 
- **Status:** Not Tested
- **Evidence / Notes:**

---

## Summary of Discovered Implementation Gaps

| Gap ID | Description | Impact | Recommended Fix (Future Step) |
|---|---|---|---|
| **GAP-PROJ-01** | **Missing Soft Delete UI Button** | Backend supports `DELETE /api/projects/<id>/` and `projectsService.js` defines `deleteProjectRecord()`, but neither `ProjectsPage.jsx` nor `ProjectDetailPage.jsx` renders a soft-delete button or confirmation modal. | Add a "Delete Project" option in the project actions dropdown with a soft-delete confirmation dialog. |
| **GAP-PROJ-02** | **Missing "Deleted Projects / Recycle Bin" UI Tab** | Backend provides `GET /api/projects/deleted/` and `projectsService.fetchDeletedProjects()`, but `ProjectsPage.jsx` only renders "Active Projects" and "Completed" tabs. Users cannot view soft-deleted projects in the UI. | Add a "Recycle Bin / Deleted" tab on `ProjectsPage.jsx` for Staff users. |
| **GAP-PROJ-03** | **Missing Project Restore UI** | Backend provides `POST /api/projects/<id>/restore/` and `projectsService.restoreProjectRecord()`, but without a Deleted Projects tab, there is no UI mechanism to restore soft-deleted projects. | Add a "Restore Project" button on deleted project cards in the Recycle Bin tab. |
| **GAP-PROJ-04** | **Completed Tab "Delete Permanently" Conflict with Backend Rules** | In `ProjectsPage.jsx`, the "Delete Permanently" button is located on the "Completed" tab. Calling permanent delete on a project that is not soft-deleted causes backend `permanent_delete_project` to reject with `ProjectNotDeletedError` (400 Bad Request: "Only deleted projects can be permanently deleted."). | Move permanent deletion strictly to the Recycle Bin / Deleted tab, or implement a 2-step soft-delete confirmation from the Completed tab. |
| **GAP-PROJ-05** | **Wizard "Save Draft" Button is a Console Stub** | In `project-creation-wizard.jsx`, the "Save Draft" button executes `console.log("Draft saved")` and does not persist drafts to localStorage or backend. | Connect draft state to local storage or draft backend API. |
