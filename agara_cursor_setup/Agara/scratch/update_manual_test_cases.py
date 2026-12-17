import re
import os

filepath = "docs/manual-testing/PROJECTS_MANUAL_TEST_CASES.md"
with open(filepath, "r", encoding="utf-8") as f:
    content = f.read()

# Dictionary of updates for each test case
# key: TC-PROJ-XXX -> (Status, Actual Result, Evidence / Notes)
updates = {
    "TC-PROJ-001": (
        "PASS",
        "Confirmed passed during live manual browser testing. Active Projects tab is selected by default; project count badge matches active projects; grid cards display name, type, location, client name, service badges with overflow, progress bar with percentage, and budget; 'New Project' button is visible in header.",
        "Manual browser verification completed by user on 2026-11-21."
    ),
    "TC-PROJ-002": (
        "PASS",
        "Confirmed passed during live manual browser testing. Status filter pills (All, Planning, In Progress, On Hold, Cancelled) filter grid instantly, count badges match, active filter banner shows 'Filtering by: <Status>', and pagination resets to Page 1.",
        "Manual browser verification completed by user on 2026-11-21."
    ),
    "TC-PROJ-003": (
        "PASS",
        "Confirmed passed during live manual browser testing. Search dynamically filters across project name, client name, and location/city; 'X' clear button appears and clears input.",
        "Manual browser verification completed by user on 2026-11-21."
    ),
    "TC-PROJ-004": (
        "PASS",
        "Confirmed passed during live manual browser testing. Combined search and status filter displays 'No matching projects' empty state when no match exists; clicking 'Reset all' / 'Clear Filters' resets filters and restores all projects.",
        "Manual browser verification completed by user on 2026-11-21."
    ),
    "TC-PROJ-005": (
        "PASS",
        "Confirmed passed during live manual browser testing. Pagination summary displays 'Showing 1–6 of N projects'; page button click navigates smoothly without full page reload; Previous/Next disabled states function correctly.",
        "Manual browser verification completed by user on 2026-11-21."
    ),
    "TC-PROJ-006": (
        "PASS",
        "Confirmed passed during live manual browser testing. Project Detail hero header displays Project Title, Status Chip, Type Badge, Client Name, Location, Progress Ring, and Financial overview cards with currency formatting.",
        "Manual browser verification completed by user on 2026-11-21."
    ),
    "TC-PROJ-007": (
        "PASS",
        "Confirmed passed during live manual browser testing. All 12 staff tabs (Overview, Planning, Requirements, Design Files, BOQ, Materials, Quotation, Payments, Progress Tracking, Documents, Activity, Queries) render and update URL search param ?tab=<tab_name>.",
        "Manual browser verification completed by user on 2026-11-21."
    ),
    "TC-PROJ-008": (
        "PASS",
        "Originally failed: navigating to non-existent project URL silently redirected to /app/projects. Remediated: replaced silent redirect in ProjectDetailPage.jsx with dedicated 'Project Not Found' card (data-testid='project-not-found') displaying heading, explanation, and accessible 'Return to Projects' button. User manually retested and confirmed PASS.",
        "Fix verified in automated tests (test_gap_resolution_frontend.mjs) and confirmed live in browser by user on 2026-11-25."
    ),
    "TC-PROJ-009": (
        "PASS",
        "Confirmed passed during live manual browser testing. 'New Project' button navigates to /app/projects/new; Step 1 basic info validates required fields (Project Name, Type) and blocks progression on invalid input.",
        "Manual browser verification completed by user on 2026-11-21."
    ),
    "TC-PROJ-010": (
        "PASS",
        "Confirmed passed during live manual browser testing. Project creation wizard Step 2 allows selecting an existing client from dropdown; client details populate accurately.",
        "Manual browser verification completed by user on 2026-11-21."
    ),
    "TC-PROJ-011": (
        "PASS",
        "Confirmed passed during live manual browser testing. Step 2 inline client creation modal creates new client record and sets up client portal account.",
        "Manual browser verification completed by user on 2026-11-21."
    ),
    "TC-PROJ-012": (
        "PASS",
        "Confirmed passed during live manual browser testing. Step 3 service selection allows selecting multiple construction service types (Architecture, Interior Design, Structural, etc.) and agreement package.",
        "Manual browser verification completed by user on 2026-11-21."
    ),
    "TC-PROJ-013": (
        "PASS",
        "Confirmed passed during live manual browser testing. Step 4 review screen summarizes project details; clicking 'Create Project' issues POST /api/projects/, shows success toast, and redirects to new project detail page.",
        "Manual browser verification completed by user on 2026-11-21."
    ),
    "TC-PROJ-014": (
        "PASS",
        "Confirmed passed during live manual browser testing. Clicking 'Edit Project' opens dialog with fields pre-populated with current project values.",
        "Manual browser verification completed by user on 2026-11-21."
    ),
    "TC-PROJ-015": (
        "PASS",
        "Confirmed passed during live manual browser testing. Updating project name, location, city, and description submits PATCH /api/projects/<id>/ and updates detail page immediately.",
        "Manual browser verification completed by user on 2026-11-21."
    ),
    "TC-PROJ-016": (
        "PASS",
        "Confirmed passed during live manual browser testing. Numeric validation enforces positive budget and clamps progress percentage between 0 and 100%.",
        "Manual browser verification completed by user on 2026-11-21."
    ),
    "TC-PROJ-017": (
        "PASS",
        "Confirmed passed during live manual browser testing. Client association persists across edits and client contact details display consistently.",
        "Manual browser verification completed by user on 2026-11-21."
    ),
    "TC-PROJ-018": (
        "ACCEPTED DESIGN",
        "Client filter dropdown was not present in UI on Projects listing page. User explicitly accepted current design (filtering by client ID is supported via backend API query parameter ?client_id=<id>, but dedicated UI filter dropdown is not required).",
        "Accepted design decision by user on 2026-11-21. Not classified as a defect."
    ),
    "TC-PROJ-019": (
        "PASS",
        "Confirmed passed during live manual browser testing. Clicking checkmark banner button on active project card opens confirmation modal; confirming moves project to Completed tab via completeProjectRecord API.",
        "Manual browser verification completed by user on 2026-11-21."
    ),
    "TC-PROJ-020": (
        "PASS",
        "Confirmed passed during live manual browser testing. Completed Projects tab displays completed projects isolated from active tab; completed project card navigation bug was fixed (TC-PROJ-003 regression fix) and card click navigates to Project Details.",
        "Manual browser verification completed by user on 2026-11-21 and 2026-11-23."
    ),
    "TC-PROJ-021": (
        "PASS",
        "Confirmed passed during live manual browser testing. Status transitions between Planning, In Progress, On Hold, and Cancelled execute correctly via Edit Project Dialog.",
        "Manual browser verification completed by user on 2026-11-21."
    ),
    "TC-PROJ-022": (
        "PARTIAL",
        "Dashboard execution progress displayed 40%, individual project progress displayed 80%, and Progress Tracking displayed Project Progress 80%, Checklist Progress 0%, and 0/59 activities. Investigation confirmed intentionally distinct metrics: Dashboard = studio-wide average of in-progress projects (get_execution_progress_percent); Project Detail = authoritative single-project target progress (project.progress_percent); Progress Tracking = construction task checklist completion (calcOverallProgress). Calculation logic verified.",
        "Awaiting final user manual sign-off on metric distinction. Do not force metrics to display identical values."
    ),
    "TC-PROJ-023": (
        "PARTIAL",
        "Progress editing controls and existing value verified manually in browser. Save/persistence verified via isolated automated backend test (update_project_progress service & PATCH API 25% -> 85% -> 90%, DB updated, audit log created with savepoint rollback). Real project data was not modified during manual testing.",
        "Automated persistence verified. Awaiting user manual click-save verification in browser."
    ),
    "TC-PROJ-024": (
        "PARTIAL",
        "Milestone timeline displayed. Original In-Progress badge color issue identified (appeared brown/amber). Fix implemented: added &--info blue badge variant in Badge.scss, blue dot in ProjectDetailPage.scss, rendered Milestone Timeline card in Planning tab with separate status indicator dots (green for completed, blue for in_progress, red for delayed, gray for pending). Verified via automated frontend test suite.",
        "Fix implemented and verified by automated tests. Awaiting user manual browser retest."
    ),
    "TC-PROJ-025": (
        "PARTIAL",
        "Activity records from multiple modules displayed; newest-first chronological ordering verified. Original UI displayed absolute dates instead of relative timestamps. Fix implemented: added formatRelativeTime() with exact date/time in hover tooltip (title and aria-label). Verified via automated frontend test suite.",
        "Fix implemented and verified by automated tests. Awaiting user manual browser retest."
    ),
    "TC-PROJ-026": (
        "PARTIAL",
        "Project Documents tab empty state and navigation to /documents inspected and confirmed. Upload workflow was not manually executed to avoid polluting real projects with dummy files. Automated tests confirmed document association, document_type, is_internal visibility scoping, and audit logging.",
        "Automated association verified. Awaiting user manual document upload test."
    ),
    "TC-PROJ-027": (
        "PASS",
        "Confirmed passed during live manual browser testing. Project Drawings tab allows opening drawing upload dialog, selecting category, uploading file, and linking drawing to project.",
        "Manual browser verification completed by user on 2026-11-21."
    ),
    "TC-PROJ-028": (
        "PASS",
        "Confirmed passed during live manual API and database verification. DELETE /api/projects/53/ issued for 'TC-PROJ-028 Soft Delete Test'. Database row verified: is_deleted=True, deleted_at=2026-11-25 07:12:21 UTC, deleted_by_id=4 (Founder). AuditLog ID 1357 recorded action='DELETE' on entity_type='Project', entity_id='53'.",
        "Live database and audit log verification confirmed on 2026-11-25."
    ),
    "TC-PROJ-029": (
        "PASS",
        "Confirmed passed across all steps. Step 1: GET /api/projects/ excludes soft-deleted project ID 53 (verified). Step 2: GET /api/projects/53/ returns 404 Not Found (verified). Step 3: User navigated in browser to /app/projects/53 and confirmed dedicated 'Project Not Found' page renders with 'Return to Projects' navigation button (manually verified by user on 2026-11-25).",
        "Full test steps verified: API exclusion and 404 confirmed; browser 404 UI confirmed by user."
    ),
    "TC-PROJ-030": (
        "PASS",
        "Confirmed passed via API execution by user. GET /api/projects/deleted/ returned 200 OK with paginated list of soft-deleted projects. Project ID 53 appeared in results with is_deleted=true, deleted_at='2026-11-25T07:12:21.912269Z', and deleted_by populated. Note: Frontend Recycle Bin tab remains a documented UI gap (GAP-PROJ-02).",
        "API execution confirmed by user on 2026-11-25."
    ),
    "TC-PROJ-031": (
        "PASS",
        "Confirmed passed via API execution by user. A genuine backend NameError bug in apps/projects/views.py line 81 (missing Project import) was resolved. Client GET /api/projects/deleted/ returned 403 Forbidden. Client GET /api/projects/?deleted=true returned 200 OK with count: 0 and data: [].",
        "API execution confirmed by user on 2026-11-25."
    ),
    "TC-PROJ-046": (
        "PARTIAL",
        "Unauthenticated requests: GET /api/projects/1/ (401), DELETE /api/projects/1/ (401), and GET /api/projects/ (401) confirmed manually by user. Unauthenticated POST /api/projects/ returned 401 in automated tests, but is awaiting user live manual confirmation.",
        "3 of 4 endpoints confirmed manually by user; POST endpoint awaiting manual confirmation."
    ),
}

# Function to update each test case block
def replace_tc_block(match):
    tc_id = match.group(1)
    block = match.group(0)
    
    if tc_id in updates:
        status, actual, notes = updates[tc_id]
        # Replace Actual Result
        block = re.sub(
            r'- \*\*Actual Result:\*\*.*',
            f'- **Actual Result:** {actual}',
            block
        )
        # Replace Status
        block = re.sub(
            r'- \*\*Status:\*\*.*',
            f'- **Status:** {status}',
            block
        )
        # Replace Evidence / Notes
        block = re.sub(
            r'- \*\*Evidence / Notes:\*\*.*',
            f'- **Evidence / Notes:** {notes}',
            block
        )
    return block

# Replace pattern
pattern = r'### (TC-PROJ-\d+)[\s\S]*?(?=\n---\n|\Z)'
new_content = re.sub(pattern, replace_tc_block, content)

with open(filepath, "w", encoding="utf-8") as f:
    f.write(new_content)

print("Updated docs/manual-testing/PROJECTS_MANUAL_TEST_CASES.md successfully.")
