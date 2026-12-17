# ArchiFlow — Projects Module Validated Manual Test Suite

**Document Version:** 1.1.0-VALIDATED  
**Audit Date:** 2026-11-21  
**Audit Scope:** Codebase Verification of TC-PROJ-001 through TC-PROJ-056 against actual frontend and backend implementation.  
**Execution Note:** Strict read-only audit. All test cases retain `Execution Status: Not Tested` and blank `Actual Result`. No tests are marked as `PASS`.

---

## Validation Status Legend

- **VERIFIED**: Assertions, routes, UI elements, API contracts, serializers, and permissions are 100% corroborated by actual source code.
- **PARTIALLY VERIFIED**: Backend API or frontend assertions verified, but corresponding UI controls or features are missing or incomplete.
- **INCORRECT**: Assertions in the original draft contradicted source code; corrected herein with implementation evidence.
- **NOT VERIFIED**: Insufficient evidence to corroborate without runtime state.
- **MANUAL ONLY**: Requires interactive live browser or real-time network execution.

---

## 1. Project Listing and Search/Filter

### TC-PROJ-001
- **Feature:** Active Projects List Initial Loading & Card Render
- **User Role:** Founder 1 / Founder 2 / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Frontend: `frontend_code/src/pages/ProjectsPage.jsx` lines 106–181 (`loadAllProjects`), lines 337–348 (`TabsList`), lines 450–543 (`projects-page__grid`).
  - Backend: `Agara/apps/projects/views.py` lines 60–106 (`ProjectListCreateView.get`), `ProjectSerializer`.
- **Preconditions:** User is logged in as staff. At least one active project exists in SQLite database.
- **Test Steps:**
  1. Navigate to `/app/projects`.
  2. Observe the Active Projects tab header and the project count badge.
  3. Verify the grid cards rendered for active projects.
- **Expected Result:**
  - Active Projects tab is selected by default.
  - Count badge matches the number of active, non-completed projects returned by `GET /api/projects/`.
  - Each card displays project name, type, location/city, client name, service badges (up to 3 badges plus `+N` overflow), progress bar with percentage, and budget.
  - "New Project" button is visible in the page header.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Frontend client-side deduplication and mismatch warnings (`apiMeta.countMismatch`) verified.

---

### TC-PROJ-002
- **Feature:** Status Filter Filtering
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Frontend: `frontend_code/src/pages/ProjectsPage.jsx` lines 37–43 (`STATUS_FILTERS`: `all`, `planning`, `in_progress`, `on_hold`, `cancelled`), lines 212–220 (`statusCounts`), lines 376–399.
- **Preconditions:** Active projects exist across multiple statuses (`planning`, `in_progress`, `on_hold`, `cancelled`).
- **Test Steps:**
  1. On `/app/projects`, observe the status filter pills: `All`, `Planning`, `In Progress`, `On Hold`, `Cancelled`.
  2. Click on the `Planning` filter pill.
  3. Observe the displayed project cards.
  4. Click on `In Progress`, then `On Hold`, then `Cancelled`.
- **Expected Result:**
  - Each pill displays its correct count badge calculated from active projects.
  - Selecting a pill filters the grid instantly to only projects matching that status.
  - Active filter metadata displays: `Filtering by: <Status>`.
  - Pagination resets to Page 1 on each filter change (`setCurrentPage(1)`).
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified. Status filtering occurs in-memory across the loaded active project set.

---

### TC-PROJ-003
- **Feature:** Real-time Search by Project Name, Client Name, and Location
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Frontend: `frontend_code/src/pages/ProjectsPage.jsx` lines 223–244 (`filteredProjects`), lines 352–374 (`projects-page__search-wrap`).
- **Preconditions:** Active projects with varied names, client names, and cities exist.
- **Test Steps:**
  1. In the search input on `/app/projects`, type a partial project name.
  2. Verify filtered results match the typed substring.
  3. Clear the search using the "X" button inside the input.
  4. Type a known client name.
  5. Type a known city or location.
- **Expected Result:**
  - Filtering matches case-insensitively across `name`, `clientName`, `location`, and `city`.
  - The clear icon ("X") appears when search text is non-empty and resets the query when clicked.
  - Active filter metadata displays `Filtering by: "<search_term>"`.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

### TC-PROJ-004
- **Feature:** Combined Search and Status Filter with Reset All Filters
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Frontend: `frontend_code/src/pages/ProjectsPage.jsx` lines 273–277 (`handleResetAllFilters`), lines 402–422 (`projects-page__active-filter-meta`), lines 436–448 (`projects-page__empty-wrap`).
- **Preconditions:** On `/app/projects`.
- **Test Steps:**
  1. Select status filter `Planning`.
  2. Type a search query that yields 0 matching projects.
  3. Verify the empty state message.
  4. Click the "Reset all" link in the filter metadata banner or the "Clear Filters" button in the empty state.
- **Expected Result:**
  - Empty state displays: `No matching projects` with clear explanatory text.
  - Clicking "Reset all" or "Clear Filters" resets the search query to empty, status filter to `All`, and page number to 1.
  - All active projects are restored to the grid.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

### TC-PROJ-005
- **Feature:** Pagination Controls & Page Number Navigation
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Frontend: `frontend_code/src/pages/ProjectsPage.jsx` line 45 (`PAGE_SIZE = 6`), lines 246–256, lines 546–603.
- **Preconditions:** More than 6 active projects exist.
- **Test Steps:**
  1. Scroll to the bottom of the active projects list on `/app/projects`.
  2. Verify pagination summary: `Showing 1–6 of <total> projects`.
  3. Click the `Next` button or page number `2`.
  4. Verify the cards for page 2 are displayed and `Previous` button is enabled.
  5. Click `Previous` to return to page 1.
- **Expected Result:**
  - Client-side pagination slices `filteredProjects` in chunks of 6.
  - Current active page number button receives `projects-page__page-num-btn--active`.
  - `Previous` is disabled on page 1; `Next` is disabled on the last page.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

## 2. Project Details

### TC-PROJ-006
- **Feature:** Project Detail Hero Header & Metadata Display
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Frontend: `frontend_code/src/pages/ProjectDetailPage.jsx` lines 245–278, `mapApiProject` in `frontend_code/src/lib/api/mappers/projects.js`.
  - Backend: `Agara/apps/projects/views.py` lines 149–178 (`ProjectDetailView.get`), `ProjectSerializer`.
- **Preconditions:** Active project exists with complete construction metadata and linked client.
- **Test Steps:**
  1. On `/app/projects`, click on a project card.
  2. Verify navigation to `/app/projects/<id>`.
  3. Verify hero header elements: Project Title, Status Chip, Type Badge, Client Name, Location, Progress Ring / Bar.
- **Expected Result:**
  - Data correctly reflects backend API response (`GET /api/projects/<id>/`).
  - Progress percentage matches `progress_percent` clamped between 0 and 100.
  - Financial overview cards display currency formatted values (`formatCurrency`).
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

### TC-PROJ-007
- **Feature:** Staff Tab Navigation & Availability
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Frontend: `frontend_code/src/pages/ProjectDetailPage.jsx` lines 54–57 (`STAFF_TAB_ITEMS`: Overview, Planning, Requirements, Design Files, BOQ, Materials, Quotation, Payments, Progress Tracking, Documents, Activity, Queries), lines 98–100 (`getTabValue`).
- **Preconditions:** Logged in as staff on `/app/projects/<id>`.
- **Test Steps:**
  1. Inspect the tab bar on Project Detail Page.
  2. Click through each tab: `Overview`, `Planning`, `Requirements`, `Design Files`, `BOQ`, `Materials`, `Quotation`, `Payments`, `Progress Tracking`, `Documents`, `Activity`, `Queries`.
- **Expected Result:**
  - All 12 staff tabs are rendered.
  - Clicking each tab updates the active tab view and updates the URL query parameter `?tab=<tab_name>`.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

### TC-PROJ-008
- **Feature:** Non-Existent Project Navigation (404 Handling)
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Frontend: `frontend_code/src/pages/ProjectDetailPage.jsx` lines 267–272 (`setNotFound(true)`), lines 570–590 (404 UI render).
  - Backend: `Agara/apps/projects/views.py` lines 162–169 (`HTTP_404_NOT_FOUND`).
- **Preconditions:** User is logged in.
- **Test Steps:**
  1. Manually navigate in browser URL to `/app/projects/999999999`.
- **Expected Result:**
  - API returns `404 Not Found` with `{"success": false, "errors": {"non_field_errors": ["Project not found."]}}`.
  - Frontend catches 404 and displays dedicated "Project Not Found" message with navigation button back to Projects list.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

## 3. Project Creation

### TC-PROJ-009
- **Feature:** Project Creation Wizard - Step 1 Validation & Basic Info
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Frontend: `frontend_code/src/components/organisms/project-creation-wizard.jsx` lines 23–24, lines 500–507 (`isCurrentStepValid`), lines 516–520 (`handleNext`).
- **Preconditions:** User is logged in as staff on `/app/projects`.
- **Test Steps:**
  1. Click "New Project" button.
  2. Verify navigation to `/app/projects/new`.
  3. Leave Project Name empty and click "Continue".
  4. Verify validation prevents proceeding.
  5. Fill in Project Name: `Manual Test Residence`.
  6. Select Project Type: `Residential`.
  7. Fill in Location: `Banjara Hills, Hyderabad`.
  8. Click "Continue".
- **Expected Result:**
  - Empty project name disables Continue or prevents advancing to Step 2.
  - Valid name, type, and location allow advancing to Step 2 ("Select Services").
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

### TC-PROJ-010
- **Feature:** Project Creation with Existing Client Association
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Frontend: `frontend_code/src/components/organisms/project-creation-wizard.jsx` lines 533–535 (`clientId: Number(clientId)`), `ClientPicker` in `frontend_code/src/components/molecules/client-picker.jsx`.
  - Backend: `Agara/apps/projects/serializers.py` lines 356–360, lines 387–389 (`to_internal_value` maps `clientId -> client_id`).
- **Preconditions:** At least one client exists in the system. On `/app/projects/new`.
- **Test Steps:**
  1. In Step 1, select client mode "Existing Client".
  2. Select a client from the ClientPicker dropdown.
  3. Proceed through Step 2 (Select Services e.g. "Architecture Design").
  4. Proceed to Review step.
  5. Check confirmation box and click "Create Project".
- **Expected Result:**
  - Payload sent to `POST /api/projects/` contains `clientId: <id>`.
  - Backend deserializes and links project to existing client (`201 Created`).
  - User is navigated to the newly created project's detail page (`/app/projects/<new_id>`).
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

### TC-PROJ-011
- **Feature:** Project Creation with New Client Creation & Portal Account Setup
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Frontend: `frontend_code/src/components/organisms/project-creation-wizard.jsx` lines 535 (`clientName: newClientName.trim()`), lines 542–549 (`account: { password, email }`), lines 562–565, 575–577 (password state wiped immediately).
  - Backend: `Agara/apps/projects/serializers.py` lines 361–364 (`account = serializers.DictField(...)`), `Agara/apps/projects/services.py` lines 70–120 (`create_project` client linking & user creation).
- **Preconditions:** On `/app/projects/new`.
- **Test Steps:**
  1. In Step 1, select client mode "New Client".
  2. Enter new client name: `Aarav Sharma`.
  3. Check "Create Client Portal Account".
  4. Enter portal email: `aarav.test@example.com` and password.
  5. Advance through wizard to Review step.
  6. Confirm review checkbox and click "Create Project".
- **Expected Result:**
  - Payload sends nested `account: { email, password }` and `clientName`.
  - Backend creates client record, provisions user account with role `client`, and associates the project.
  - Plaintext password in frontend state is immediately wiped on both success and error.
  - Success toast "Project created successfully" appears.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified. Credentials must never be logged or stored in plain text.

---

### TC-PROJ-012
- **Feature:** Project Creation with Construction Services & Agreement Package
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Frontend: `frontend_code/src/components/organisms/project-creation-wizard.jsx` lines 24 (`CONSTRUCTION_STEPS`), lines 94–122 (`PACKAGES`: Basic ₹2,100, Standard ₹2,500, Premium ₹3,000), lines 550–559 (`constructionDetails`).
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
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

### TC-PROJ-013
- **Feature:** Project Creation Form Review, Confirmation & Redirection
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Frontend: `frontend_code/src/components/organisms/project-creation-wizard.jsx` lines 504–506 (`confirmReview`), lines 1513–1528, lines 1560–1566 (`disabled={!isCurrentStepValid()}`).
- **Preconditions:** All required wizard steps completed.
- **Test Steps:**
  1. On the Review step, observe the "Create Project" button without checking confirmation.
  2. Verify "Create Project" button is disabled.
  3. Check "I have reviewed all the entered information and confirm it is correct".
  4. Verify button becomes enabled.
  5. Click "Create Project".
- **Expected Result:**
  - Button state enforces confirmation checkbox.
  - Clicking "Create Project" sends valid payload to `POST /api/projects/`.
  - Navigates immediately to `/app/projects/<id>`.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

## 4. Project Editing

### TC-PROJ-014
- **Feature:** Edit Project Dialog - Open and Initial Field Pre-population
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Frontend: `frontend_code/src/components/organisms/edit-project-dialog.jsx` lines 59–80 (`useEffect` pre-population), `ProjectDetailPage.jsx` line 227 (`editDialogOpen`).
- **Preconditions:** Project exists. On `/app/projects/<id>`.
- **Test Steps:**
  1. Click "Edit Project" button in the hero header.
  2. Verify the Edit Project modal opens.
  3. Inspect form fields: Name, Type, Status, Location, City, Expected Date, Budget, Progress, Description, Service Types.
- **Expected Result:**
  - Modal opens with title "Edit Project".
  - All input fields are pre-populated with current values of the project.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

### TC-PROJ-015
- **Feature:** Edit Project - Update Name, Location, City, and Description
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Frontend: `frontend_code/src/components/organisms/edit-project-dialog.jsx` lines 126–146 (`updateProject(project.id, payload)`).
  - Backend: `Agara/apps/projects/views.py` lines 180–230 (`ProjectDetailView.patch`), `ProjectUpdateSerializer`.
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
  - Modal closes, and header reflects updated title and location immediately via `onProjectUpdated` callback.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

### TC-PROJ-016
- **Feature:** Edit Project - Validation of Numeric Fields (Budget & Progress)
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Frontend: `frontend_code/src/components/organisms/edit-project-dialog.jsx` lines 94–108 (`validateForm`).
  - Backend: `Agara/apps/projects/serializers.py` lines 430–450 (`ProjectUpdateSerializer` progress_percent 0–100 validator).
- **Preconditions:** Edit Project Dialog is open.
- **Test Steps:**
  1. Enter Budget: `-5000`.
  2. Enter Progress: `150`.
  3. Click "Save Changes".
- **Expected Result:**
  - Frontend validation catches invalid inputs before submission.
  - Error messages: "Expected total budget cannot be negative" and "Progress must be a percentage between 0 and 100".
  - Form is not submitted to backend.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

## 5. Client Association and Client Data Consistency

### TC-PROJ-017
- **Feature:** Client Association Persistence and Detail View Consistency
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Backend: `Project.client` foreign key in `Agara/apps/projects/models.py`, `ProjectSerializer.clientId` and `clientName`.
  - Frontend: `ProjectDetailPage.jsx` lines 501–506.
- **Preconditions:** Project is associated with Client A.
- **Test Steps:**
  1. Load `/app/projects/<id>`.
  2. Check client name displayed on Overview card.
  3. Navigate to Clients module `/app/clients` and select Client A.
  4. Verify the project appears in Client A's associated projects list.
- **Expected Result:**
  - Project client ID matches Client A's ID.
  - Data remains synchronized between Projects and Clients modules.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

### TC-PROJ-018
- **Feature:** Project Filtering by Client ID via API Query Parameter
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Backend: `Agara/apps/projects/views.py` lines 69–74:
    ```python
    client_id = request.query_params.get("client_id") or request.query_params.get("clientId")
    if client_id is not None and not str(client_id).isdigit():
        return Response({"success": False, "errors": {"client_id": ["Invalid client ID."]}}, status=status.HTTP_400_BAD_REQUEST)
    ```
- **Preconditions:** Client with ID `2` has assigned projects.
- **Test Steps:**
  1. Issue request `GET /api/projects/?client_id=2`.
  2. Verify returned list contains only projects belonging to client ID 2.
  3. Issue request `GET /api/projects/?client_id=invalid_text`.
- **Expected Result:**
  - Valid client_id returns only that client's projects.
  - Non-digit client_id returns `400 Bad Request` with `{"success": false, "errors": {"client_id": ["Invalid client ID."]}}`.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

## 6. Project Status Changes

### TC-PROJ-019
- **Feature:** Move Project to Completed via Card Banner Action
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Frontend: `frontend_code/src/pages/ProjectsPage.jsx` lines 465–481 (`projects-page__complete-btn`), lines 279–304 (`handleConfirmComplete`), lines 718–750 (`completeConfirmOpen` Dialog).
  - Backend: `Agara/apps/projects/views.py` lines 180–230 (`ProjectDetailView.patch` updating status to `completed`).
- **Preconditions:** User is logged in as staff. An active project exists on `/app/projects`.
- **Test Steps:**
  1. On `/app/projects`, locate the checkmark "Move to Completed" button on the project card banner.
  2. Click the checkmark button.
  3. Verify confirmation dialog opens: "Move Project to Completed".
  4. Click "Mark as Completed".
- **Expected Result:**
  - Dialog confirms action and calls `completeProjectRecord(id)` (`PATCH /api/projects/<id>/` with status="completed").
  - Toast notification appears: `Project "<name>" moved to Completed`.
  - Project is removed from the "Active Projects" tab and count decrements by 1.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

### TC-PROJ-020
- **Feature:** Completed Projects Tab Display and Isolation from Active Tab
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Frontend: `frontend_code/src/pages/ProjectsPage.jsx` lines 183–197 (`loadCompletedProjects`), lines 207–209 (`activeProjects = projects.filter(p => p.status !== "completed")`), lines 609–714 (`TabsContent value="completed"`).
  - Backend: `Agara/apps/projects/views.py` lines 436–460 (`ProjectCompletedListView`), `list_completed_projects()` in `selectors.py`.
- **Preconditions:** Project marked as completed in TC-PROJ-019.
- **Test Steps:**
  1. On `/app/projects`, click the "Completed" tab.
  2. Verify the completed project appears in the completed projects list.
  3. Verify project displays a "Completed" status chip and completion date.
  4. Switch back to "Active Projects" tab.
- **Expected Result:**
  - Completed project is visible on Completed tab (`GET /api/projects/completed/`).
  - Completed project does NOT appear in Active Projects tab.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

### TC-PROJ-021
- **Feature:** Status Transition via Edit Project Dialog
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Frontend: `frontend_code/src/components/organisms/edit-project-dialog.jsx` lines 25–31 (`PROJECT_STATUS_OPTIONS`: `planning`, `in_progress`, `on_hold`, `completed`, `cancelled`).
  - Backend: `Agara/apps/projects/models.py` `ProjectStatus` choices.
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
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

## 7. Project Progress Display and Calculation

### TC-PROJ-022
- **Feature:** Progress Percentage Display & Clamping on Project Card & Detail Page
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Frontend: `frontend_code/src/lib/api/mappers/projects.js` line 48 (`progress: Math.min(100, Math.max(0, Number(apiData.progress ?? apiData.progress_percent ?? 0)))`), `ProjectsPage.jsx` lines 521–527.
- **Preconditions:** Project exists with progress value 45.
- **Test Steps:**
  1. On `/app/projects`, check the progress bar and label for the project.
  2. Open project detail `/app/projects/<id>`.
  3. Check the progress ring / bar on the detail page.
- **Expected Result:**
  - Display value is `45%`.
  - Progress value is clamped between 0 and 100 by `mapApiProject`.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

### TC-PROJ-023
- **Feature:** Project Progress Update via Progress Tracking Tab / API
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Frontend: `frontend_code/src/services/siteProgressService.js` lines 50–52 (`updateProjectProgress`), `ProjectProgressTracking` in `frontend_code/src/components/organisms/project-progress-tracking.jsx`.
  - Backend: `Agara/apps/projects/site_progress_views.py` lines 90–127 (`ProjectProgressView.patch`), `update_project_progress()` in `services.py`.
- **Preconditions:** On `/app/projects/<id>?tab=progress-tracking`.
- **Test Steps:**
  1. Navigate to Progress Tracking tab.
  2. Update progress percentage to `70%`.
  3. Save progress.
  4. Refresh the page.
- **Expected Result:**
  - Request `PATCH /api/projects/<id>/progress/` succeeds with `200 OK`.
  - Updated progress persists and is reflected on the detail hero header and project card.
  - Note: Site Progress Kanban tasks and Daily Logs do not automatically alter `project.progress_percent`; it is explicitly set via this endpoint.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified. Decoupling between Site Progress sub-modules and `progress_percent` confirmed.

---

## 8. Milestones and Activities

### TC-PROJ-024
- **Feature:** Project Detail Milestones Timeline Display
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Frontend: `frontend_code/src/pages/ProjectDetailPage.jsx` lines 74–78 (`MILESTONE_DOT_CLASS`), lines 280–302 (`getProjectMilestones`).
  - Backend: `Agara/apps/projects/site_progress_views.py` lines 130–160 (`ProjectSiteMilestoneListCreateView`).
- **Preconditions:** Project has configured milestones.
- **Test Steps:**
  1. Open `/app/projects/<id>?tab=planning`.
  2. Inspect the milestones list.
  3. Verify milestone statuses (completed, in progress, delayed) and indicator dots.
- **Expected Result:**
  - Milestones load via `GET /api/projects/<id>/milestones/`.
  - Dots correspond to status classes (`completed`: green, `in_progress`: blue, `delayed`: amber).
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

### TC-PROJ-025
- **Feature:** Project Activity Log Aggregated Audit Trail (Staff View)
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Backend: `Agara/apps/projects/views.py` lines 250–352 (`ProjectActivityListView.get`), serializers in `serializers.py` lines 500–550.
  - Frontend: `frontend_code/src/components/organisms/project-tab-panels.jsx` (`ProjectActivityTab`).
- **Preconditions:** Recent actions (creation, document upload, status changes) were performed on the project.
- **Test Steps:**
  1. Open `/app/projects/<id>?tab=activity`.
  2. Inspect the timeline events.
- **Expected Result:**
  - Events returned from `GET /api/projects/<id>/activities/` are displayed chronologically.
  - Staff view aggregates events across: Project, Documents, Designs, Invoices, Payments, Milestones, ClientQueries, and for staff only: BOQs and Quotations.
  - Actor name and relative timestamp are displayed.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified. Site Progress Kanban Tasks and Daily Logs are not aggregated in this specific endpoint.

---

## 9. Project-Related Documents

### TC-PROJ-026
- **Feature:** Project Documents Tab - View & Upload
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Frontend: `frontend_code/src/components/organisms/project-tab-panels.jsx` (`ProjectDocumentsTab`), `DocumentUploadDialog` in `document-upload-dialog.jsx`.
  - Backend: `Agara/apps/documents/views.py` (`DocumentListCreateView`).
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
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

### TC-PROJ-027
- **Feature:** Project Drawings Tab - Drawing Upload Dialog & Association
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Frontend: `frontend_code/src/pages/ProjectDetailPage.jsx` lines 235–237, lines 102–110 (`getDesignAssetUrl`), `DrawingUploadDialog` in `drawing-upload-dialog.jsx`.
  - Backend: `Agara/apps/designs/views.py` (`DesignListCreateView`).
- **Preconditions:** On `/app/projects/<id>?tab=design-files`.
- **Test Steps:**
  1. Click "Design Files" tab.
  2. Click "Upload Drawing" or "Add Design".
  3. Select category (e.g. Architectural / Structural / Electrical).
  4. Upload file and confirm.
- **Expected Result:**
  - Drawing is linked to the project.
  - Drawing card renders preview and download link.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

## 10. Project Soft Deletion

### TC-PROJ-028
- **Feature:** Project Soft Deletion via Backend API (`DELETE /api/projects/<id>/`)
- **User Role:** Founder 1 / Founder 2 / Admin
- **Validation Status:** PARTIALLY VERIFIED
- **Implementation Evidence:**
  - Backend: `Agara/apps/projects/views.py` lines 235–248 (`ProjectDetailView.delete`), `soft_delete_project()` in `services.py` lines 140–175.
  - Frontend: `frontend_code/src/services/projectsService.js` line 99 (`deleteProjectRecord(id)`).
  - UI Gap: No button or dialog exists in `ProjectsPage.jsx` or `ProjectDetailPage.jsx` to trigger soft deletion (GAP-PROJ-01).
- **Preconditions:** A disposable test project exists. User has valid auth token.
- **Test Steps:**
  1. Issue request `DELETE /api/projects/<id>/`.
  2. Inspect HTTP response status and body.
  3. Inspect database row for the project.
- **Expected Result:**
  - Response is `200 OK` with `{"success": true}`.
  - Database row has `is_deleted = True`, `deleted_at = <timestamp>`, `deleted_by = <user>`.
  - Audit log entry `PROJECT_DELETED` is created.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Backend fully verified. Frontend trigger is currently absent from UI (GAP-PROJ-01).

---

### TC-PROJ-029
- **Feature:** Soft-Deleted Project Exclusion from Active List and Detail Fetch
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Backend: `Agara/apps/projects/selectors.py` line 20 (`list_projects` filters `is_deleted=False`), line 35 (`get_active_project` filters `is_deleted=False`).
- **Preconditions:** Project from TC-PROJ-028 has `is_deleted = True`.
- **Test Steps:**
  1. Issue request `GET /api/projects/`.
  2. Issue request `GET /api/projects/<id>/`.
  3. Navigate in browser to `/app/projects/<id>`.
- **Expected Result:**
  - Active list `GET /api/projects/` does NOT contain the soft-deleted project.
  - Detail fetch `GET /api/projects/<id>/` returns `404 Not Found`.
  - Frontend displays "Project Not Found" page.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

## 11. Deleted Projects Listing (Recycle Bin)

### TC-PROJ-030
- **Feature:** Deleted Projects List via API (`GET /api/projects/deleted/`)
- **User Role:** Founder 1 / Founder 2 / Admin
- **Validation Status:** PARTIALLY VERIFIED
- **Implementation Evidence:**
  - Backend: `Agara/apps/projects/views.py` lines 415–434 (`ProjectDeletedListView`), `list_deleted_projects()` in `selectors.py`.
  - Frontend: `frontend_code/src/services/projectsService.js` line 47 (`fetchDeletedProjects()`).
  - UI Gap: No tab exists on `ProjectsPage.jsx` to display deleted projects (GAP-PROJ-02).
- **Preconditions:** At least one project has `is_deleted = True`.
- **Test Steps:**
  1. Issue request `GET /api/projects/deleted/`.
  2. Verify response envelope and fields.
- **Expected Result:**
  - Response `200 OK` with paginated list of soft-deleted projects.
  - Each item includes `isDeleted: true`, `deletedAt`, `deletedBy`.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Backend API verified. Frontend Recycle Bin tab is missing (GAP-PROJ-02).

---

### TC-PROJ-031
- **Feature:** Client Block from Deleted Projects Query
- **User Role:** Client (`client1@agara.com`)
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Backend: `Agara/apps/projects/views.py` line 416 (`permission_classes = [IsAuthenticated, IsAdminUser]`), lines 80–82:
    ```python
    if is_deleted_query:
        if request.user.role == UserRole.CLIENT:
            queryset = Project.objects.none()
    ```
- **Preconditions:** Client has valid auth session.
- **Test Steps:**
  1. Issue request `GET /api/projects/deleted/` as Client.
  2. Issue request `GET /api/projects/?deleted=true` as Client.
- **Expected Result:**
  - `GET /api/projects/deleted/` returns `403 Forbidden` (`IsAdminUser` permission denied).
  - `GET /api/projects/?deleted=true` returns an empty queryset `count: 0, data: []`.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

## 12. Project Restoration

### TC-PROJ-032
- **Feature:** Restore Soft-Deleted Project via API (`POST /api/projects/<id>/restore/`)
- **User Role:** Founder 1 / Founder 2 / Admin
- **Validation Status:** PARTIALLY VERIFIED
- **Implementation Evidence:**
  - Backend: `Agara/apps/projects/views.py` lines 355–413 (`ProjectRestoreView`), `restore_project()` in `services.py` lines 177–195.
  - Frontend: `frontend_code/src/services/projectsService.js` line 109 (`restoreProjectRecord(id)`).
  - UI Gap: No button exists in the frontend UI to invoke restoration (GAP-PROJ-03).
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
- **Execution Status:** Not Tested
- **Evidence / Notes:** Backend API verified. Frontend button missing (GAP-PROJ-03).

---

### TC-PROJ-033
- **Feature:** Attempt to Restore Already Active Project
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Backend: `Agara/apps/projects/services.py` line 185:
    ```python
    if not project.is_deleted:
        raise ProjectAlreadyActiveError()
    ```
  - Views: `Agara/apps/projects/views.py` lines 380–386 (`HTTP_400_BAD_REQUEST`).
- **Preconditions:** Project is active (`is_deleted = False`).
- **Test Steps:**
  1. Issue request `POST /api/projects/<id>/restore/` for the active project.
- **Expected Result:**
  - Response is `400 Bad Request`.
  - Error body: `{"success": false, "errors": {"non_field_errors": ["Project is not deleted."]}}`.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

## 13. Permanent Deletion and Relationship Guards

### TC-PROJ-034
- **Feature:** Permanent Deletion Guard — Blocked by Active Child Records
- **User Role:** Founder 1 / Founder 2
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Backend: `Agara/apps/projects/services.py` lines 227–246:
    ```python
    related_checks = [
        ("invoice", Invoice.all_objects.filter(project=project).exists()),
        ("expense", Expense.all_objects.filter(project=project).exists()),
        ("payment", Payment.all_objects.filter(project=project).exists()),
        ("document", Document.all_objects.filter(project=project).exists()),
        ("design", Design.all_objects.filter(project=project).exists()),
        ("calendar event", CalendarEvent.objects.filter(project=project).exists()),
        ("project milestone", ProjectMilestone.objects.filter(project=project).exists()),
        ("project task", ProjectTask.all_objects.filter(project=project).exists()),
        ("site issue", SiteIssue.all_objects.filter(project=project).exists()),
        ("daily log", DailyLog.all_objects.filter(project=project).exists()),
        ("BOQ", BOQ.all_objects.filter(project=project).exists()),
        ("quotation", Quotation.all_objects.filter(project=project).exists()),
    ]
    ```
- **Preconditions:** Soft-deleted or completed project that has active child records.
- **Test Steps:**
  1. Issue request `DELETE /api/projects/<id>/permanent/`.
- **Expected Result:**
  - Request is blocked with `400 Bad Request`.
  - Error body contains: `{"success": false, "errors": {"non_field_errors": ["Cannot permanently delete project. Related <related_records> records exist."]}}`.
  - Project record is NOT deleted from SQLite.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

### TC-PROJ-035
- **Feature:** Permanent Deletion Guard — Soft-Deleted Child Records Differential Behavior
- **User Role:** Founder 1 / Founder 2
- **Validation Status:** PARTIALLY VERIFIED (Assertion Refined)
- **Implementation Evidence:**
  - Backend: `Agara/apps/projects/services.py` lines 228–240 and lines 251–260.
  - Differential Model Behavior:
    1. For `Invoice`, `Expense`, `Payment`, `Document`, `Design`, `ProjectTask`, `SiteIssue`, `DailyLog`, `BOQ`, `Quotation`: Checked via `.all_objects.filter().exists()`. Soft-deleted records of these types **BLOCK** permanent deletion!
    2. For `ProjectMilestone` and `CalendarEvent`: Checked via `.objects.filter().exists()`. Active milestones/events **BLOCK** deletion, but soft-deleted milestones and calendar events **DO NOT BLOCK** deletion. Instead, inside `transaction.atomic()`, lines 253–259 explicitly call `permanent_delete_project_milestone()` and `permanent_delete_calendar_event()` to clean them up automatically before `project.delete()`.
- **Preconditions:** Project has all child records soft-deleted.
- **Test Steps:**
  1. Issue request `DELETE /api/projects/<id>/permanent/`.
- **Expected Result:**
  - If soft-deleted tasks, issues, daily logs, finance records, documents, or BOQs exist, deletion is blocked with `400 Bad Request`.
  - If only soft-deleted milestones or calendar events exist (and no other child records), permanent deletion succeeds because soft-deleted milestones/events are cascaded during atomic cleanup.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Corrected from original draft, which incorrectly assumed all child models blocked equally on soft-deleted state.

---

### TC-PROJ-036
- **Feature:** Permanent Deletion Guard — Active Project Block
- **User Role:** Founder 1 / Founder 2
- **Validation Status:** INCORRECT (Original Draft Contradicted Code; Corrected Herein)
- **Implementation Evidence:**
  - Backend: `Agara/apps/projects/services.py` lines 213–214:
    ```python
    if not (project.is_deleted or project.status == ProjectStatus.COMPLETED):
        raise ProjectNotDeletedError()
    ```
  - Backend error class: `Agara/apps/projects/services.py` lines 30–35:
    ```python
    class ProjectNotDeletedError(Exception):
        def __init__(self, message="Cannot permanently delete an active project. Move it to Completed first."): ...
    ```
- **Correction Made:**
  - Original draft incorrectly stated that Completed projects are blocked and that the error message was "Only deleted projects can be permanently deleted."
  - Verified truth: Completed projects (`status == "completed"`) are explicitly permitted to be permanently deleted (subject to child relationship guards). Only non-completed active projects (`is_deleted == False` and `status != "completed"`) are blocked.
  - The actual error message is: `"Cannot permanently delete an active project. Move it to Completed first."`.
- **Preconditions:** Project has `is_deleted = False` and status is `planning`, `in_progress`, or `on_hold`.
- **Test Steps:**
  1. Issue request `DELETE /api/projects/<active_id>/permanent/`.
- **Expected Result:**
  - Request is blocked with `400 Bad Request`.
  - Error message: `{"success": false, "errors": {"non_field_errors": ["Cannot permanently delete an active project. Move it to Completed first."]}}`.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Corrected.

---

### TC-PROJ-037
- **Feature:** Permanent Deletion — Fully Clean Soft-Deleted or Completed Dummy Project
- **User Role:** Founder 1 / Founder 2
- **Validation Status:** VERIFIED (Destructive Test)
- **Implementation Evidence:**
  - Backend: `Agara/apps/projects/services.py` lines 251–265 (`project.delete()`, `log_delete(entity_type="Project")`).
- **Preconditions:** Specially created disposable dummy project with `is_deleted = True` OR `status = "completed"`, and ZERO child records across all models.
- **Test Steps:**
  1. Confirm zero child records exist for dummy project.
  2. Issue request `DELETE /api/projects/<dummy_id>/permanent/`.
  3. Query SQLite `SELECT * FROM projects_project WHERE id = <dummy_id>`.
- **Expected Result:**
  - Response `200 OK` with `{"success": true}`.
  - Database row is permanently purged from SQLite.
  - Audit log entry `PROJECT_PERMANENTLY_DELETED` is created.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** EXCLUDED FROM ORDINARY MANUAL TESTING. Irreversible destructive operation.

---

## 14. Founder 1 and Founder 2 Permissions

### TC-PROJ-038
- **Feature:** Founder 1 Full Access & Project Operations
- **User Role:** Founder 1 (`founder1@agara.com`)
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Backend: `Agara/apps/accounts/models.py` (`UserRole.FOUNDER`), `apps/core/permissions.py` (`IsAdminUser`, `CanDeleteProjects`, `CanPermanentlyDeleteRecords`, `CanRestoreProjects`).
  - Frontend: `ProjectsPage.jsx` lines 62, 73 (`isFounder`).
- **Preconditions:** Logged in as Founder 1.
- **Test Steps:**
  1. Navigate to `/app/projects`.
  2. Create a project, edit project, move to completed.
  3. Verify access to all tabs on project detail.
- **Expected Result:**
  - All operations succeed without permission errors.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

### TC-PROJ-039
- **Feature:** Founder 2 Full Access & Project Operations
- **User Role:** Founder 2 (`founder2@agara.com`)
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Backend: User 34 has `role = "founder"`, `is_staff = True`, `is_superuser = True`. Identical permission resolution to Founder 1.
- **Preconditions:** Logged in as Founder 2.
- **Test Steps:**
  1. Navigate to `/app/projects`.
  2. Verify identical permissions to Founder 1 across project lifecycle, financials, and deletion.
- **Expected Result:**
  - Full equivalence to Founder 1. No restricted project features.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

## 15. Admin Permissions

### TC-PROJ-040
- **Feature:** Admin Access to Project Creation, Editing, and Completed Tab
- **User Role:** Admin (`admin@agara.com`)
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Backend: `apps/core/permissions.py` line 20 (`IsAdminUser` checks `role in [UserRole.FOUNDER, UserRole.ADMIN]`).
  - Frontend: `ProjectsPage.jsx` line 63 (`isAdmin`).
- **Preconditions:** Logged in as Admin.
- **Test Steps:**
  1. Navigate to `/app/projects`.
  2. Verify "New Project" button is present and functional.
  3. Verify "Completed" tab is present and accessible.
  4. Open a project detail page and edit details.
- **Expected Result:**
  - Admin has full standard project operational access.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

### TC-PROJ-041
- **Feature:** Admin Permanent Deletion Permission Check
- **User Role:** Admin (`admin@agara.com`)
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Backend: `CanPermanentlyDeleteRecords.has_permission` returns True for `role == UserRole.ADMIN`.
  - Frontend: `ProjectsPage.jsx` line 73 (`if (isFounder || isAdmin) return true;`).
- **Preconditions:** Logged in as Admin on `/app/projects`.
- **Test Steps:**
  1. Navigate to "Completed" tab.
  2. Check whether "Delete Permanently" button is visible.
- **Expected Result:**
  - In frontend, `canPermanentlyDelete` evaluates to true for Admins.
  - Backend `CanPermanentlyDeleteRecords` permission authorizes Admin role.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

## 16. Client Access and Project Data Isolation

### TC-PROJ-042
- **Feature:** Client Projects Page — Strict Isolation to Assigned Projects
- **User Role:** Client (`client1@agara.com`, ID: 37)
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Backend: `Agara/apps/projects/views.py` lines 85–86:
    ```python
    if request.user.role == UserRole.CLIENT:
        queryset = list_projects(user=request.user)
    ```
  - Frontend: `ProjectsPage.jsx` lines 327–333 (New Project button hidden), lines 342–347 (Completed tab hidden), lines 465–480 (Complete button hidden).
- **Preconditions:** Logged in as Client. Client is assigned to Project X, but NOT Project Y.
- **Test Steps:**
  1. Navigate to `/app/projects`.
  2. Observe the Active Projects grid.
  3. Verify Project X is visible and Project Y is NOT visible.
  4. Verify absence of "New Project" button and absence of "Completed" tab.
  5. Verify absence of "Move to Completed" button on cards.
- **Expected Result:**
  - Client cannot see projects assigned to other clients.
  - Studio staff controls ("New Project", "Completed" tab, "Complete" button) are hidden.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

### TC-PROJ-043
- **Feature:** Client Detail View — Restricted Tabs Redirection to Overview
- **User Role:** Client (`client1@agara.com`)
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Frontend: `frontend_code/src/pages/ProjectDetailPage.jsx` lines 59–70, lines 200–206:
    ```javascript
    if (isClient && CLIENT_RESTRICTED_TABS.has(targetTab)) {
      setActiveTab("overview");
      setSearchParams((prev) => {
        const next = new URLSearchParams(prev);
        next.set("tab", "overview");
        return next;
      }, { replace: true });
    }
    ```
- **Preconditions:** Logged in as Client. On `/app/projects/<assigned_id>`.
- **Test Steps:**
  1. Observe the visible tabs on the project detail page.
  2. Verify visible tabs: `Overview`, `Design Files`, `Payments`, `Progress Tracking`, `Documents`, `Queries`.
  3. Verify absence of: `Planning`, `Requirements`, `BOQ`, `Materials`, `Quotation`, `Activity`.
  4. In browser URL, manually append `?tab=boq`.
  5. In browser URL, manually append `?tab=activity`.
- **Expected Result:**
  - Restricted tabs are absent from the tab bar.
  - Manual URL access to restricted tabs is automatically intercepted and redirected to `Overview` (`?tab=overview`).
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

### TC-PROJ-044
- **Feature:** Client Attempt to Access Unauthorized Project ID
- **User Role:** Client (`client1@agara.com`)
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Backend: `Agara/apps/projects/selectors.py` lines 36–42 (`get_active_project(project_id, user=user)` filters `client__user=user` when user is client).
  - Views: `Agara/apps/projects/views.py` line 168 (`HTTP_404_NOT_FOUND`).
- **Preconditions:** Project Y (ID: 99) belongs to a different client.
- **Test Steps:**
  1. In browser, navigate directly to `/app/projects/99`.
  2. Issue API request `GET /api/projects/99/` with Client auth header.
- **Expected Result:**
  - Backend selector returns `None`.
  - Backend responds with `404 Not Found` (`Project not found`).
  - Frontend displays "Project Not Found" without leaking metadata of Project Y.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

### TC-PROJ-045
- **Feature:** Client Activity Tab — Audit Trail Sanitization
- **User Role:** Client (`client1@agara.com`)
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Backend: `Agara/apps/projects/views.py` lines 288–290 (`if is_client: Document.objects.filter(..., is_internal=False)`), lines 316–324 (BOQ and Quotations excluded), lines 333–334 (`activity_qs.exclude(action=AuditAction.ACCESS_DENIED)`).
- **Preconditions:** Logged in as Client on `/app/projects/<assigned_id>`.
- **Test Steps:**
  1. Issue request `GET /api/projects/<assigned_id>/activities/`.
- **Expected Result:**
  - Backend excludes BOQ and Quotation audit records.
  - Backend filters Document records to `is_internal=False`.
  - Backend excludes `ACCESS_DENIED` security audit events.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

## 17. Unauthenticated Access

### TC-PROJ-046
- **Feature:** Unauthenticated Request to Project Endpoints (HTTP 401)
- **User Role:** Unauthenticated (No Authorization header)
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Backend: `permission_classes = [IsAuthenticated, ...]` on all project views in `Agara/apps/projects/views.py`.
- **Preconditions:** No active session token.
- **Test Steps:**
  1. Issue `GET /api/projects/` without auth headers.
  2. Issue `POST /api/projects/` without auth headers.
  3. Issue `GET /api/projects/1/` without auth headers.
  4. Issue `DELETE /api/projects/1/` without auth headers.
- **Expected Result:**
  - All endpoints return `401 Unauthorized`.
  - Response body contains standard authentication credentials failure message.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

### TC-PROJ-047
- **Feature:** Unauthenticated Navigation to Frontend Projects Routes
- **User Role:** Unauthenticated
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Frontend: `frontend_code/src/routes/` protected route wraps `/app/*` with auth session check, redirecting unauthenticated users to `/auth/login`.
- **Preconditions:** Cleared local storage and cookies.
- **Test Steps:**
  1. Attempt to navigate directly to `http://localhost:5173/app/projects`.
  2. Attempt to navigate directly to `http://localhost:5173/app/projects/1`.
- **Expected Result:**
  - Protected route guard redirects browser to `/auth/login`.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

## 18. Validation Errors and API/Network Failures

### TC-PROJ-048
- **Feature:** Project Creation API Validation Failure
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Backend: `ProjectCreateSerializer` in `Agara/apps/projects/serializers.py` requires `name`.
- **Preconditions:** Logged in as staff.
- **Test Steps:**
  1. Issue `POST /api/projects/` with payload `{"type": "residential"}` (missing `name`).
- **Expected Result:**
  - Backend returns `400 Bad Request`.
  - Response envelope: `{"success": false, "errors": {"name": ["This field is required."]}}`.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

### TC-PROJ-049
- **Feature:** Project Update API Validation Failure
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Backend: `Agara/apps/projects/serializers.py` validator on `progress_percent` rejects values < 0 or > 100.
- **Preconditions:** Project exists.
- **Test Steps:**
  1. Issue `PATCH /api/projects/<id>/` with payload `{"progress_percent": 150}`.
- **Expected Result:**
  - Backend serializer validation rejects value > 100.
  - Returns `400 Bad Request` with field error on `progress_percent`.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

### TC-PROJ-050
- **Feature:** Projects Page Network Error Handling & Retry Feedback
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Frontend: `ProjectsPage.jsx` lines 177–180 (`setError(err?.message || "Failed to load projects. Incomplete data was not displayed.")`), lines 428–431.
- **Preconditions:** Backend server stopped or simulated network failure.
- **Test Steps:**
  1. Disconnect backend or simulate offline in DevTools.
  2. Navigate to `/app/projects`.
- **Expected Result:**
  - Frontend displays error state: "Failed to load projects. Incomplete data was not displayed."
  - Incomplete or corrupted cache is not rendered.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

## 19. Refresh and Persistence Verification

### TC-PROJ-051
- **Feature:** Hard Page Refresh on Project Detail View
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Frontend: `ProjectDetailPage.jsx` lines 245–278 (`getProjectById` invoked in `useEffect` upon component mount).
- **Preconditions:** On `/app/projects/<id>`.
- **Test Steps:**
  1. Perform a hard browser refresh (Ctrl+F5 or Cmd+Shift+R).
  2. Observe loading state and final render.
- **Expected Result:**
  - Project detail page reloads cleanly from API.
  - All project attributes, hero banner, tabs, and child components re-render without errors.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

### TC-PROJ-052
- **Feature:** Tab Persistence via URL Search Parameter
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Frontend: `ProjectDetailPage.jsx` lines 207–220 (`useSearchParams` sync).
- **Preconditions:** Logged in on Project Detail Page.
- **Test Steps:**
  1. Click on the "Progress Tracking" tab (`/app/projects/<id>?tab=progress-tracking`).
  2. Refresh the browser.
- **Expected Result:**
  - Page reloads and automatically opens the "Progress Tracking" tab.
  - URL parameter `?tab=progress-tracking` is preserved.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

## 20. Regression Scenarios Involving Related Modules

### TC-PROJ-053
- **Feature:** Finance Module Integration — Invoices, Expenses, Payments & Summary
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Backend: `Agara/apps/projects/finance_views.py` (`ProjectFinanceSummaryView`), `get_finance_summary_for_project()` in `selectors.py`.
  - Frontend: `frontend_code/src/components/organisms/project-tab-panels.jsx` (`ProjectPaymentsTab`).
- **Preconditions:** Project has associated Invoices, Expenses, and Payments.
- **Test Steps:**
  1. Navigate to `/app/projects/<id>?tab=payments`.
  2. Verify Finance Summary cards (Total Invoiced, Total Paid, Outstanding Balance).
  3. Verify invoice and payment records displayed in sub-tables.
- **Expected Result:**
  - Finance summary correctly aggregates records via `GET /api/projects/<id>/finance-summary/`.
  - Financial calculations match the sum of child invoice and payment records.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

### TC-PROJ-054
- **Feature:** BOQ & Quotation Module Integration
- **User Role:** Founder / Admin
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Frontend: `ProjectDetailPage.jsx` lines 337–350 (`getBoqsByProjectId`), `fetchQuotationsForProject` in `services/quotationsService.js`.
  - Backend: `Agara/apps/boq/views.py`, `Agara/apps/quotations/views.py`.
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
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

### TC-PROJ-055
- **Feature:** Site Progress Module Integration — Tasks, Issues, and Daily Logs
- **User Role:** Founder / Admin
- **Validation Status:** INCORRECT (Original Draft Contradicted Code; Corrected Herein)
- **Implementation Evidence:**
  - Backend: `Agara/apps/projects/models.py` `DailyLog` fields: `date`, `workers` (PositiveIntegerField), `summary` (TextField), `created_by` (ForeignKey). Weather field DOES NOT EXIST on DailyLog.
  - Frontend: `frontend_code/src/pages/SiteProgressPage.jsx` lines 867–930.
- **Correction Made:**
  - Original draft stated: "Verify Daily Logs tab loads date-sorted logs with labour/weather data."
  - Verified truth: The established DailyLog model contains `date`, `workers` headcount, `summary`, and `created_by`. Weather is not an implemented field in current source code. Step 4 has been corrected below to remove weather.
- **Preconditions:** Project has Site Progress Phase 1–4 entities (Milestones, Kanban Tasks, Issues, Daily Logs).
- **Test Steps:**
  1. Navigate to `/app/projects/<id>/site-progress` or the Site Progress tab.
  2. Verify Kanban board loads tasks across status columns.
  3. Verify Issues tab loads logged site issues with priority/status filters.
  4. Verify Daily Logs tab loads date-sorted logs with worker headcount, work summary, and creator information.
- **Expected Result:**
  - All Site Progress sub-modules load data scoped strictly to this `project_id`.
  - Daily Logs render date, worker headcount, summary text, and author without referencing weather.
  - No data leakage across unrelated projects.
- **Actual Result:** 
- **Execution Status:** Not Tested
- **Evidence / Notes:** Corrected.

---

### TC-PROJ-056
- **Feature:** Client Queries Module Integration
- **User Role:** Client & Staff
- **Validation Status:** VERIFIED
- **Implementation Evidence:**
  - Backend: `Agara/apps/projects/query_views.py` lines 46–100 (`ProjectQueryListCreateView`), `list_project_queries()` in `selectors.py`.
  - Frontend: `frontend_code/src/components/organisms/project-queries-tab.jsx`.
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
- **Execution Status:** Not Tested
- **Evidence / Notes:** Verified.

---

## 21. Summary of Discovered Implementation Gaps

| Gap ID | Description | Component / Endpoint | Evidence & Finding | Category | Recommended Fix |
|---|---|---|---|---|---|
| **GAP-PROJ-01** | **Missing Soft Delete UI Button** | `ProjectsPage.jsx`, `ProjectDetailPage.jsx` vs. `DELETE /api/projects/<id>/` | `deleteProjectRecord(id)` is exported by `projectsService.js:99` but never imported or invoked in any `.jsx` component. Users have no UI mechanism to soft-delete an active project. | Confirmed Gap | Add a "Delete Project" action in project cards/detail menu with confirmation dialog calling `deleteProjectRecord(id)`. |
| **GAP-PROJ-02** | **Missing "Deleted Projects / Recycle Bin" UI Tab** | `ProjectsPage.jsx` vs. `GET /api/projects/deleted/` | `ProjectsPage.jsx:337-348` renders only `active` and `completed` tabs. `ProjectDeletedListView` is fully operational in backend, but frontend provides no tab to view soft-deleted projects. | Confirmed Gap | Add a "Recycle Bin" tab on `ProjectsPage.jsx` for Staff users rendering soft-deleted projects. |
| **GAP-PROJ-03** | **Missing Project Restore UI** | `ProjectsPage.jsx` vs. `POST /api/projects/<id>/restore/` | `restoreProjectRecord(id)` is defined in `projectsService.js:109` but no UI button or trigger exists because the Recycle Bin tab is missing. | Confirmed Gap | Add a "Restore Project" button on deleted project cards in the Recycle Bin tab. |
| **GAP-PROJ-04** | **Permanent Deletion for Completed Projects Permitted in Backend** | `ProjectsPage.jsx` vs. `Agara/apps/projects/services.py:213` | Initial audit draft suspected Completed tab permanent deletion was rejected. Source inspection confirms `services.py:213` explicitly permits permanent deletion if `project.is_deleted OR project.status == COMPLETED`. Active non-completed projects are blocked. | Refuted Gap / Assumption Corrected | No backend change needed. Ensure UI informs users that child records (tasks, logs, etc.) must be absent. |
| **GAP-PROJ-05** | **Wizard "Save Draft" Button is a Console Stub** | `project-creation-wizard.jsx:523-526` | `handleSaveDraft` contains only `console.log("Draft saved", ...)` and does not persist form state to localStorage or backend. | Confirmed Gap | Implement localStorage persistence or a backend draft endpoint for wizard form recovery. |
