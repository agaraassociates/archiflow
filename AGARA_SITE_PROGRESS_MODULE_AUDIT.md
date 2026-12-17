# ArchiFlow — Complete Site Progress Module Audit Report

**Date:** November 20, 2026  
**Audit Scope:** Site Progress Module (`/site-progress`), Embedded Project Progress Tracking (`/app/projects/:id`), Backend Django APIs (`apps/projects/`, `apps/calendar/`, `apps/documents/`), and Active Database (`db.sqlite3`).  
**Audit Type:** STRICTLY READ-ONLY Architecture, Security, Data-Flow & Implementation Readiness Audit.

---

## Executive Summary

The **Site Progress** module in ArchiFlow is designed to be the central operational hub for construction execution tracking, site photo management, milestone achievement, daily logging, and issue resolution.

Our thorough investigation of the codebase and active SQLite database reveals a **hybrid state of implementation**:
1. **Milestones & Progress Tab:** **High Backend Readiness / Read-Only Frontend.** The backend features a production-grade relational model (`ProjectMilestone`), calculation engines (`progress_calculations.py`), project-scoped progress tracking (`progress_percent`), and RESTful endpoints (`/api/projects/<id>/progress/`, `/api/projects/<id>/milestones/`). The frontend accurately renders live data from these APIs, but currently lacks interactive creation, editing, and status transition dialogs on the `/site-progress` page.
2. **Site Photos Tab:** **Production-Ready Core / Minor UI Feature Gaps.** Fully integrated with Cloudinary authenticated media storage via the `Document` model (`document_type="site_photo"`). Supports file uploading (`DocumentUploadDialog`), authenticated expiring download URLs, and a responsive image preview dialog. Minor gap: UI currently lacks direct photo deletion and caption modification controls.
3. **Kanban Tab:** **Presentation-Only / No Backend Support.** The Kanban board component (`KanbanBoard.jsx`) renders 4 static columns (`To Do`, `In Progress`, `Inspection`, `Done`) using mock data from `projects_project.construction_metadata` or local store seeds. There are **no backend models, no database tables, and no REST API endpoints** for Kanban tasks. Drag-and-drop, task creation, assignee updates, and status mutations are completely missing.
4. **Daily Logs Tab:** **Presentation-Only / No Backend Support.** Displays static dates, worker counts, and work summaries sourced from JSON metadata or fallback mock arrays. No backend model or API exists. Labour attendance and material logs are not tracked.
5. **Issue Tracker Tab:** **Presentation-Only / No Backend Support.** Displays static issue cards with priority and status badges from JSON metadata or fallback mock arrays. While `ClientQuery` exists for client tickets, there is **no site-level construction defect/issue tracker model or API**.
6. **Summary Dashboard Cards:** The cards for **Labour Attendance** (`12/14 Present today`), **Material Consumption** (`₹1.2L This week`), **Inspection Reports** (`3 Pending review`), and the **HardHat Site Summary Callout** are **hardcoded static HTML/strings** with no underlying calculation services or database data.

---

## 1. Complete Architecture & Data-Flow Findings

```mermaid
flowchart TD
    subgraph Frontend ["Frontend (SiteProgressPage.jsx)"]
        PS["Project Selector / Context Hook"]
        
        subgraph RealTabs ["Real API Data Flow"]
            PhotosTab["Site Photos Tab"]
            MilestonesTab["Milestones & Progress Tab"]
        end
        
        subgraph MockTabs ["Static / Unpersisted Data Flow"]
            KanbanTab["Kanban Board Tab"]
            LogsTab["Daily Logs Tab"]
            IssuesTab["Issue Tracker Tab"]
            StatsGrid["Stats Cards: Labour / Materials / Inspections"]
        end
    end

    subgraph Backend ["Django REST Framework Backend"]
        DocAPI["/api/documents/?document_type=site_photo"]
        ProgressAPI["/api/projects/{id}/progress/"]
        MilestoneAPI["/api/projects/{id}/milestones/"]
        NoBackend["❌ NO BACKEND MODELS OR ENDPOINTS"]
    end

    subgraph Storage ["Persistence & Storage"]
        Cloudinary["Cloudinary Authenticated Media Storage"]
        DocTable[("documents_document (SQLite)")]
        ProjectTable[("projects_project (SQLite)")]
        MilestoneTable[("calendar_projectmilestone (SQLite)")]
    end

    PS -->|"Selects Project ID"| PhotosTab
    PS -->|"Selects Project ID"| MilestonesTab
    PS -.->|"Reads JSON Blob"| KanbanTab
    PS -.->|"Reads JSON Blob"| LogsTab
    PS -.->|"Reads JSON Blob"| IssuesTab

    PhotosTab -->|"getSitePhotos(id)"| DocAPI
    MilestonesTab -->|"getProjectProgress(id)"| ProgressAPI
    MilestonesTab -->|"getProjectMilestones(id)"| MilestoneAPI

    KanbanTab -.-> NoBackend
    LogsTab -.-> NoBackend
    IssuesTab -.-> NoBackend
    StatsGrid -.-> NoBackend

    DocAPI --> DocTable
    DocAPI --> Cloudinary
    ProgressAPI --> ProjectTable
    MilestoneAPI --> MilestoneTable
```

### 1.1 UI Structure and Routing
- **Standalone Route:** `/site-progress` mapped in `App.jsx` to `SiteProgressPage.jsx` within the authenticated application layout.
- **Project Detail Tab:** `/app/projects/:id?tab=progress-tracking` embeds `ProjectProgressTracking.jsx` inside `ProjectDetailPage.jsx`.
- **Role-Based Tab Visibility:**
  - **Founder / Admin / Co-founder / Staff:** All 5 tabs visible (`Kanban`, `Site Photos`, `Milestones & Progress`, `Daily Logs`, `Issue Tracker`) plus the bottom KPI stats grid (`Labour Attendance`, `Material Consumption`, `Inspection Reports`).
  - **Client Role (`isClientUser`):** Strictly restricted to 2 tabs: `Site Photos` and `Milestones & Progress`. All internal construction tabs, upload buttons, and stats cards are stripped from the DOM.

### 1.2 State Management and Context
- **Project Selection:** Synchronized via URL query parameters (`?projectId=<id>&tab=<tab>`).
- When the project changes via the dropdown in `SiteProgressPage`:
  - `loadPhotos(newId)` triggers `getSitePhotos(newId)`.
  - `loadMilestonesAndProgress(newId)` triggers `Promise.all([getProjectMilestones(newId), getProjectProgress(newId)])`.
  - Kanban, Daily Logs, and Issues derive their data in `useMemo` hooks from `currentProjectObj.construction_metadata`.

---

## 2. Feature-wise Implementation Status

### 2.1 Tab 1: Kanban Board
- **Component:** `KanbanBoard.jsx` (`frontend_code/src/components/organisms/kanban-board.jsx`, 48 lines).
- **Columns:** 4 hardcoded columns: `To Do` (`todo`), `In Progress` (`in_progress`), `Inspection` (`inspection`), `Done` (`done`).
- **Data Source:** In-memory memoized array from `currentProjectObj.construction_metadata.kanban_tasks` or fallback `storeKanbanTasks` (`project-store.js`).
- **Interactive Capabilities:** **None.**
  - No HTML5 / react-beautiful-dnd / dnd-kit drag-and-drop.
  - No task creation button or modal.
  - No task editing, deletion, or column transition API call.
  - Tasks cannot be assigned, reprioritized, or moved between columns.
- **Backend Status:** **0% implemented.** No Django model, no serializer, no views, no endpoints.

### 2.2 Tab 2: Site Photos
- **Component:** Embedded within `SiteProgressPage.jsx` (lines 398–543).
- **Data Source:** Real API via `getSitePhotos(projectId)` -> `GET /api/documents/?project_id=<id>&document_type=site_photo`.
- **Media Engine:** Cloudinary authenticated storage with signed, expiring download URLs (`delivery_type='authenticated'`).
- **Features Implemented:**
  - Responsive photo thumbnail grid with lazy loading.
  - Photo metadata display (caption/name, upload date, uploader identity).
  - High-resolution preview modal (`DialogContent` with max-height 65vh).
  - Staff upload dialog (`DocumentUploadDialog` with `lockType=true`, `defaultType="site_photo"`).
  - Project-aware loading, error (with Retry button), and empty states.
- **Gaps:**
  - No photo delete button on the card (backend already supports `DELETE /api/documents/<id>/`).
  - No photo rename / caption editing dialog (backend already supports `PATCH /api/documents/<id>/`).
  - Active SQLite database currently contains 0 records of `document_type='site_photo'` (previous test photos were stored in `construction_metadata.site_photos`).

### 2.3 Tab 3: Milestones & Progress
- **Component:** Embedded within `SiteProgressPage.jsx` (lines 545–657).
- **Data Source:** Real APIs:
  - `getProjectMilestones(projectId)` -> `GET /api/projects/<id>/milestones/`
  - `getProjectProgress(projectId)` -> `GET /api/projects/<id>/progress/`
- **Features Implemented:**
  - Authoritative Progress Card: Displays `projectProgressData.progressPercent` and project status badge.
  - Milestone KPI Summary: 5 cards (Total, Completed, In Progress, Upcoming, Delayed) computed by backend service `get_project_milestone_summary`.
  - Milestones List: Renders milestone cards with title, target date (`Calendar` icon), and color-coded status badges (`success`, `default`, `destructive`, `warning`).
- **Gaps on `/site-progress`:**
  - **100% Read-Only:** No "Add Milestone" button or dialog on this page.
  - No inline status transition dropdowns (e.g. marking "In Progress" as "Completed").
  - No target date editing or milestone deletion controls.
  - (Note: The embedded `ProjectProgressTracking.jsx` on `/app/projects/:id` allows editing overall progress percent via `PATCH /api/projects/<id>/progress/`, but not individual milestones).

### 2.4 Tab 4: Daily Logs
- **Component:** Embedded within `SiteProgressPage.jsx` (lines 660–688).
- **Data Source:** Read from `currentProjectObj.construction_metadata.daily_logs` (populated only for Project 11) or hardcoded module array `dailyLogs`.
- **Card Fields:** Date badge (Day and Month), worker headcount (`workers` on site), summary narrative.
- **Interactive Capabilities:** **None.**
  - No "Add Daily Log" button or form.
  - No editing or deletion of logs.
  - No attachment of daily site photos to logs.
  - No tracking of weather conditions, shifts, trade-specific headcount (e.g. masons, carpenters, electricians), or delays.
- **Backend Status:** **0% implemented.** No model, no endpoint.

### 2.5 Tab 5: Issue Tracker
- **Component:** Embedded within `SiteProgressPage.jsx` (lines 691–718).
- **Data Source:** Read from `currentProjectObj.construction_metadata.issues` (populated only for Project 11) or hardcoded module array `issues`.
- **Card Fields:** Issue title, priority badge (`high`, `medium`, `low`), status badge (`open`, `in_progress`, `resolved`).
- **Interactive Capabilities:** **None.**
  - No "Report Issue" or "New Defect" button.
  - No issue status progression (e.g., Open -> In Progress -> Resolved -> Closed).
  - No severity classification, root cause tracking, assignment to contractors/supervisors, or resolution notes.
- **Backend Status:** **0% implemented.** (Note: `ClientQuery` in `apps/projects/models.py` handles client communication tickets, but there is no engineering model for site construction issues/snags).

### 2.6 Summary Dashboard & KPI Cards
- Located at bottom of `SiteProgressPage.jsx` (lines 723–737) and top callout (lines 369–379):
  1. **Labour Attendance:** Card hardcoded with `<p>12/14</p><p>Present today</p>`.
  2. **Material Consumption:** Card hardcoded with `<p>₹1.2L</p><p>This week</p>`.
  3. **Inspection Reports:** Card hardcoded with `<p>3</p><p>Pending review</p>`.
  4. **Site Summary Callout:** Text is a static template string: *"Progress on track overall. Recurring issue: material delivery delays..."*
- **Status:** **100% Mock / Static HTML.** No calculation logic or backend integration.

---

## 3. Exact Frontend and Backend Files Inspected

### 3.1 Frontend Files
| File Path | Lines | Key Components / Logic |
| :--- | :--- | :--- |
| `frontend_code/src/pages/SiteProgressPage.jsx` | 790 | Main page, tab controls, state hooks, photo grid, milestone summary, static logs/issues/stats |
| `frontend_code/src/components/organisms/kanban-board.jsx` | 48 | Presentation-only 4-column Kanban board |
| `frontend_code/src/components/organisms/project-progress-tracking.jsx` | 446 | Embedded project progress tracking with 12 construction phases and checklist |
| `frontend_code/src/services/siteProgressService.js` | 88 | `fetchProjectProgress`, `updateProjectProgress`, offline fallback handling |
| `frontend_code/src/lib/api/index.js` | 1249–1330, 1985–2018 | `getProjectMilestones`, `getProjectProgress`, `updateProjectProgress`, `getSitePhotos` |
| `frontend_code/src/components/organisms/document-upload-dialog.jsx` | 430 | Cloudinary-backed document/photo upload modal |
| `frontend_code/src/lib/construction-phases.js` | 238 | 12 standardized architectural construction phases and task weighting (sum to 100) |
| `frontend_code/src/assets/styles/pages/SiteProgressPage.scss` | 250+ | SCSS styling, responsive breakpoints, empty/loading state layouts |

### 3.2 Backend Files
| File Path | Lines | Key Classes / Functions / Endpoints |
| :--- | :--- | :--- |
| `Agara/apps/projects/site_progress_views.py` | 265 | `ProjectProgressView`, `ProjectSiteMilestoneListCreateView`, `SiteMilestoneListCreateView`, `SiteMilestoneDetailView` |
| `Agara/apps/projects/selectors.py` | 1–110 | `get_project_site_progress`, `get_active_project` |
| `Agara/apps/projects/progress_calculations.py` | 1–95 | Computes `progress_percent`, `milestoneSummary` (total, completed, in_progress, upcoming, delayed) |
| `Agara/apps/projects/serializers.py` | 150+ | `ProjectProgressSerializer`, `ProjectProgressUpdateSerializer`, `ProjectScopedMilestoneCreateSerializer` |
| `Agara/apps/projects/models.py` | 287 | `Project` (`progress_percent`, `construction_metadata`), `ClientQuery`, `Invoice`, `Expense`, `Payment` |
| `Agara/apps/calendar/models.py` | 80 | `ProjectMilestone`, `CalendarEvent` |
| `Agara/apps/calendar/services.py` | 120+ | `create_project_milestone`, `update_project_milestone`, `soft_delete_project_milestone` |
| `Agara/apps/documents/models.py` | 75 | `Document` (`document_type='site_photo'`, `delivery_type='authenticated'`) |
| `Agara/apps/documents/views.py` | 150+ | `DocumentListView`, `DocumentUploadView`, `DocumentDetailView` |
| `Agara/apps/documents/services.py` | 200+ | Cloudinary authenticated direct upload, signed expiring download URLs, soft-delete, audit logging |
| `Agara/apps/core/permissions.py` | 50+ | `IsAdminUser`, `IsAdminOrClientReadOnly`, project isolation checks |

---

## 4. Actual Database Data Inventory (SQLite Baseline)

The active SQLite database (`Agara/db.sqlite3`) was audited. All baseline invariants are strictly preserved:

### 4.1 Projects Inventory (`projects_project`)
| ID | Name | Client ID | Status | Progress % | Construction Metadata Content |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **11** | Skyline Villa Luxury Residence | 8 (Rajesh) | `in_progress` | 45% | `kanban_tasks` (5), `site_photos` (3), `daily_logs` (3), `issues` (3) |
| **12** | Modern Minimalist Penthouse | 9 (Anita) | `in_progress` | 30% | `kanban_tasks` (5), `site_photos` (3) |
| **15** | Urban Green Office Park | 11 (Vikram) | `planning` | 0% | `{}` (Empty JSON object) |
| **18** | Lakeside Eco Retreat | 8 (Rajesh) | `in_progress` | 15% | `site_photos` (3) |
| **52** | Seaside Contemporary Villa | 8 (Rajesh) | `planning` | 0% | `{}` (Empty JSON object) |

### 4.2 Project Milestones Inventory (`calendar_projectmilestone`)
A total of **13 active milestones** exist in SQLite:
- **Project 11 (Skyline Villa):** 4 milestones:
  1. *Foundation Completed* (Status: `completed`, Date: 2026-03-15)
  2. *Structure Slab 1* (Status: `completed`, Date: 2026-04-20)
  3. *Brickwork & Plastering* (Status: `in_progress`, Date: 2026-06-10)
  4. *Interior Fitout* (Status: `upcoming`, Date: 2026-08-30)
- **Project 12 (Modern Penthouse):** 3 milestones:
  1. *Design Approval* (Status: `completed`, Date: 2026-02-10)
  2. *Civil Demolition & Framing* (Status: `completed`, Date: 2026-04-05)
  3. *MEP Rough-in* (Status: `in_progress`, Date: 2026-06-25)
- **Project 15 (Urban Green):** 2 milestones (*Masterplan Approval*, *Environmental Clearance*).
- **Project 18 (Lakeside Retreat):** 2 milestones (*Site Grading & Excavation*, *Foundation Piling*).
- **Project 52 (Seaside Villa):** 2 milestones (*Zoning Permit*, *Soil Testing*).

### 4.3 Documents Inventory (`documents_document`)
- Total documents: 6 (Agreements, Drawings, Reports).
- Records with `document_type='site_photo'`: **0**.
- *Explanation:* The photos seen during initial UI testing were read from the legacy `construction_metadata.site_photos` JSON array or local demo seeds. No binary photos had been committed to Cloudinary under `document_type='site_photo'` prior to this audit.

---

## 5. Mock / Static versus Real API Functionality

| UI Feature / Data Element | Current Data Source | Backend Endpoint / Model | Classification |
| :--- | :--- | :--- | :--- |
| **Project Switcher** | `getProjects()` | `GET /api/projects/` (`Project`) | **REAL API** |
| **Site Photos Fetch** | `getSitePhotos(id)` | `GET /api/documents/?document_type=site_photo` | **REAL API** |
| **Site Photo Upload** | `DocumentUploadDialog` | `POST /api/documents/` (Cloudinary signed) | **REAL API** |
| **Photo Full Preview** | Frontend React modal | Uses signed `fileUrl` from `Document` | **REAL API** |
| **Photo Edit / Delete** | Not implemented in UI | Backend supports `PATCH`/`DELETE /api/documents/<id>/` | **BACKEND READY, UI GAP** |
| **Authoritative Progress %** | `getProjectProgress(id)` | `GET /api/projects/<id>/progress/` | **REAL API** |
| **Milestone KPI Summary** | `getProjectProgress(id)` | Computed by `progress_calculations.py` | **REAL API** |
| **Milestone List Display** | `getProjectMilestones(id)` | `GET /api/projects/<id>/milestones/` | **REAL API** |
| **Milestone Create / Edit** | Not implemented on `/site-progress` | `POST /api/projects/<id>/milestones/`, `PATCH /api/milestones/<id>/` | **BACKEND READY, UI GAP** |
| **Kanban Board Tasks** | `project.construction_metadata.kanban_tasks` | None (No model, no endpoint) | **100% MOCK / JSON BLOB** |
| **Kanban Drag-and-Drop** | None | None | **NOT IMPLEMENTED** |
| **Daily Logs** | `project.construction_metadata.daily_logs` | None (No model, no endpoint) | **100% MOCK / JSON BLOB** |
| **Issue Tracker** | `project.construction_metadata.issues` | None (No model, no endpoint) | **100% MOCK / JSON BLOB** |
| **Labour Attendance Card** | Hardcoded HTML string (`12/14`) | None | **100% STATIC HTML** |
| **Material Consumption Card** | Hardcoded HTML string (`₹1.2L`) | None | **100% STATIC HTML** |
| **Inspection Reports Card** | Hardcoded HTML string (`3`) | None | **100% STATIC HTML** |
| **Site Summary Callout** | Hardcoded text string | None | **100% STATIC STRING** |
| **Phase Checklist (ProjectDetail)** | React state `taskState` in memory | None (Only overall % is patched) | **IN-MEMORY ONLY** |

---

## 6. Project Isolation and Security Findings

1. **Client Project Isolation:**
   - On the frontend, `isClientUser(authUser)` restricts client access. If an authenticated client attempts to load `/site-progress?projectId=11` when Project 11 belongs to another client, `SiteProgressPage.jsx` sanitizes the query parameter and clamps the view to the client's first authorized project.
   - On the backend, `IsAdminOrClientReadOnly` verifies `project.client_id == request.user.client_id`. If a client makes a direct API call to `/api/projects/11/progress/` or `/api/projects/11/milestones/` for an unauthorized project, the backend responds with `404 Not Found` or `403 Forbidden`.
2. **Role-Based Tab Cloaking:**
   - Clients only see `Site Photos` and `Milestones & Progress`.
   - `Kanban`, `Daily Logs`, `Issue Tracker`, the `Upload Photo` button, and the bottom KPI cards are stripped from the DOM for clients.
   - If a client attempts to navigate via URL parameter (e.g. `?tab=kanban`), an internal route guard (`useEffect`) intercepts the value and forces `setActiveTab("photos")`.
3. **Write Protection:**
   - Clients cannot create, update, or delete milestones (`POST`, `PATCH`, `DELETE` are protected by `IsAdminUser`).
   - Clients cannot update progress percentages (`PATCH /api/projects/<id>/progress/` requires `IsAdminUser`).
   - Clients cannot upload documents or site photos (`POST /api/documents/` requires staff/admin authentication).
4. **Audit Logging Integration:**
   - Existing endpoints (`ProjectProgressView`, `ProjectSiteMilestoneListCreateView`, `DocumentUploadView`) are integrated with `apps.audit.services.log_action`.
   - Every progress adjustment and milestone modification logs actor, IP address, user agent, action (`CREATE`, `UPDATE`, `SOFT_DELETE`), and JSON diffs to `audit_auditlog`.

---

## 7. Missing Functionality and Root Causes

### 7.1 Root Causes
1. **Evolutionary Architecture:** ArchiFlow originated as an architectural design, client portal, and financial billing platform. Construction site management was initially stubbed using lightweight JSON mock blobs (`construction_metadata`) in `projects_project`.
2. **Backend/Frontend Feature Asymmetry:** The milestone and document subsystems were upgraded with production-grade Django endpoints, but the corresponding frontend views on `/site-progress` were left as read-only viewports without action triggers.
3. **Absence of Domain Models for Site Operations:** No relational models were ever created for Kanban tasks, daily shift logs, contractor attendances, or site snags/issues.

### 7.2 Functional Deficits
- **Kanban:** Cannot create tasks, set deadlines, assign team members, change statuses, or visualize task progression.
- **Photos:** Cannot delete accidental uploads or update image captions from `/site-progress`.
- **Milestones:** Cannot create new milestones, reschedule dates, or mark milestones as completed directly from `/site-progress`.
- **Daily Logs:** Site engineers cannot submit daily progress reports, headcount, or site weather notes.
- **Issue Tracker:** Field supervisors cannot log on-site quality defects, material delays, or structural issues.
- **Dashboard:** Attendance, material spend, and inspection counts do not reflect project reality.

---

## 8. Implementation Readiness Matrix

| Feature / Component | Backend Model Status | API Endpoint Status | Frontend UI Status | Role Isolation | Audit Logging | Overall Readiness Level |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Project Switching** | Ready (`Project`) | Ready (`GET /api/projects/`) | Ready | Enforced | N/A | **100% — Production Ready** |
| **Site Photos: View** | Ready (`Document`) | Ready (`GET /api/documents/`) | Ready | Enforced | Ready | **100% — Production Ready** |
| **Site Photos: Upload** | Ready (`Document`) | Ready (`POST /api/documents/`) | Ready | Enforced | Ready | **100% — Production Ready** |
| **Site Photos: Edit/Delete** | Ready (`Document`) | Ready (`PATCH`, `DELETE`) | Missing UI | Enforced | Ready | **70% — Minor UI Work Required** |
| **Milestones: View** | Ready (`ProjectMilestone`) | Ready (`GET /milestones/`) | Ready | Enforced | Ready | **100% — Production Ready** |
| **Milestones: Create/Edit** | Ready (`ProjectMilestone`) | Ready (`POST`, `PATCH`, `DEL`) | Missing UI | Enforced | Ready | **65% — Frontend Dialogs Required** |
| **Progress % Calculation** | Ready (`progress_percent`) | Ready (`GET`, `PATCH`) | Ready (View-only) | Enforced | Ready | **90% — Frontend Slider/Edit Needed** |
| **Kanban Board** | Missing | Missing | Static (No Drag/CRUD) | Cloaked | Missing | **15% — Full Stack Implementation Required** |
| **Daily Logs** | Missing | Missing | Static Cards | Cloaked | Missing | **10% — Full Stack Implementation Required** |
| **Issue Tracker** | Missing | Missing | Static Cards | Cloaked | Missing | **10% — Full Stack Implementation Required** |
| **Labour Attendance** | Missing | Missing | Static HTML (`12/14`) | Cloaked | Missing | **5% — Full Stack Implementation Required** |
| **Material Consumption** | Missing | Missing | Static HTML (`₹1.2L`) | Cloaked | Missing | **5% — Full Stack Implementation Required** |
| **Inspection Reports** | Missing | Missing | Static HTML (`3`) | Cloaked | Missing | **5% — Full Stack Implementation Required** |

---

## 9. Recommended API and Database Changes & Implementation Proposal

To transition Site Progress into an enterprise-grade construction management module, we propose the following architectural design:

### 9.1 Data Model Architecture (Relational vs JSON)
We strongly recommend **Option A: Dedicated Relational Models** for operational entities (Kanban, Daily Logs, Issues, Attendance) rather than stuffing them into `construction_metadata`.
- *Why:* Relational models guarantee foreign key integrity to `Project` and `User`, support indexed querying, enable efficient pagination for hundreds of logs/photos, allow atomic status updates, and automatically inherit ArchiFlow's `SoftDeleteModel`, `TimeStampedModel`, and `audit_log` change tracking.

#### Recommended Models in `apps/projects/models.py` (or a dedicated `apps/site_progress/` app):

```python
# 1. Site Kanban Tasks
class SiteTask(TimeStampedModel, SoftDeleteModel):
    COLUMN_CHOICES = [
        ("todo", "To Do"),
        ("in_progress", "In Progress"),
        ("inspection", "Inspection"),
        ("done", "Done"),
    ]
    PRIORITY_CHOICES = [("low", "Low"), ("medium", "Medium"), ("high", "High"), ("urgent", "Urgent")]

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="site_tasks")
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    column = models.CharField(max_length=32, choices=COLUMN_CHOICES, default="todo", db_index=True)
    priority = models.CharField(max_length=16, choices=PRIORITY_CHOICES, default="medium")
    assignee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    due_date = models.DateField(null=True, blank=True)
    order = models.PositiveIntegerField(default=0)

# 2. Site Daily Logs
class SiteDailyLog(TimeStampedModel, SoftDeleteModel):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="daily_logs")
    log_date = models.DateField(db_index=True)
    summary = models.TextField()
    work_completed = models.TextField(blank=True, default="")
    weather = models.CharField(max_length=64, blank=True, default="Sunny")
    labour_count = models.PositiveIntegerField(default=0)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)

# 3. Site Issues / Snags
class SiteIssue(TimeStampedModel, SoftDeleteModel):
    STATUS_CHOICES = [("open", "Open"), ("in_progress", "In Progress"), ("resolved", "Resolved"), ("closed", "Closed")]
    PRIORITY_CHOICES = [("low", "Low"), ("medium", "Medium"), ("high", "High"), ("critical", "Critical")]

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="site_issues")
    title = models.CharField(max_length=255)
    description = models.TextField()
    status = models.CharField(max_length=32, choices=STATUS_CHOICES, default="open", db_index=True)
    priority = models.CharField(max_length=16, choices=PRIORITY_CHOICES, default="medium")
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    resolution_notes = models.TextField(blank=True, default="")
    resolved_at = models.DateTimeField(null=True, blank=True)
```

### 9.2 API Endpoint Contract Specification
All new endpoints must follow ArchiFlow's established pattern: project-scoped paths with `IsAdminUser` (write) and `IsAdminOrClientReadOnly` (read):

1. **Kanban Tasks:**
   - `GET /api/projects/<id>/tasks/` — List tasks filtered by column, priority, or assignee.
   - `POST /api/projects/<id>/tasks/` — Create task.
   - `PATCH /api/projects/<id>/tasks/<task_id>/` — Move column (`column="in_progress"`), update priority, reorder.
   - `DELETE /api/projects/<id>/tasks/<task_id>/` — Soft delete task.
2. **Daily Logs:**
   - `GET /api/projects/<id>/daily-logs/` — Paginated list of daily reports.
   - `POST /api/projects/<id>/daily-logs/` — Create daily log.
   - `PATCH /api/projects/<id>/daily-logs/<log_id>/` — Edit daily log.
3. **Site Issues:**
   - `GET /api/projects/<id>/site-issues/` — List open and resolved snags.
   - `POST /api/projects/<id>/site-issues/` — Log new defect.
   - `PATCH /api/projects/<id>/site-issues/<issue_id>/` — Transition status, add resolution notes.
4. **Site Operational Summary (Rollup KPI API):**
   - `GET /api/projects/<id>/site-summary/` — Dynamic calculation returning:
     - `present_labour`: Latest daily log worker count.
     - `weekly_material_cost`: Rollup from `Expense` where `project=id` and `category='materials'`.
     - `pending_inspections`: Count of `SiteTask` where `column='inspection'`.

### 9.3 Frontend Enhancements Required
1. **Milestones Tab:** Add "+ Add Milestone" button opening a modal with Title, Target Date, and Status fields; add inline status dropdown and Delete button on milestone cards.
2. **Photos Tab:** Add card action menu for "Edit Caption" and "Delete Photo".
3. **Kanban Tab:** Integrate lightweight drag-and-drop (`@hello-pangea/dnd` or HTML5 Drag & Drop) with debounced `PATCH` requests; add "+ Add Task" button to column headers.
4. **Daily Logs Tab:** Add "+ New Daily Log" dialog capturing date, workers present, weather, and work narrative.
5. **Issue Tracker Tab:** Add "+ Report Issue" dialog; add status dropdown to issue cards.
6. **Summary Cards:** Replace hardcoded numbers with live data from the `site-summary` rollup endpoint.

---

## 10. Prioritized Implementation Roadmap & Dependencies/Risks

```mermaid
flowchart LR
    P1["Phase 1: Quick Wins<br/>Wire Existing APIs<br/>(Milestones & Photos CRUD)"]
    P2["Phase 2: Core Execution<br/>Relational Kanban &<br/>Drag-and-Drop"]
    P3["Phase 3: Quality Control<br/>Site Issue & Defect<br/>Tracking System"]
    P4["Phase 4: Site Reporting<br/>Daily Logs, Labour &<br/>Material Rollups"]
    P5["Phase 5: Intelligence<br/>Automated Progress &<br/>Inspection Reports"]

    P1 --> P2
    P2 --> P3
    P3 --> P4
    P4 --> P5
```

### Phase 1: Quick Wins — Wire Existing Backend APIs (Zero DB Migrations)
- **Goal:** Enable full CRUD for Milestones and Site Photos using endpoints that already exist.
- **Frontend Changes:**
  - Add "Add Milestone" dialog on `SiteProgressPage.jsx` calling `POST /api/projects/<id>/milestones/`.
  - Add inline status change selector on milestone cards calling `PATCH /api/milestones/<id>/`.
  - Add milestone deletion action calling `DELETE /api/milestones/<id>/`.
  - Add photo deletion button on photo cards calling `DELETE /api/documents/<id>/`.
- **Dependencies & Risks:** Zero backend risk. All Django endpoints, serializers, permissions, and audit logs are already in place and tested.

### Phase 2: Relational Kanban Board & Task Execution
- **Goal:** Transform the presentation-only Kanban board into an interactive task tracker.
- **Backend Changes:** Create `SiteTask` model, migration, DRF serializers, viewsets, and audit logging.
- **Frontend Changes:** Replace static `KanbanBoard.jsx` with an interactive board supporting task creation, column dragging, and task editing.
- **Dependencies & Risks:** Low risk. Ensure database migrations run smoothly without altering existing project records.

### Phase 3: Site Issue & Defect Tracking
- **Goal:** Enable field teams to report snags, delays, and quality defects.
- **Backend Changes:** Create `SiteIssue` model, migration, and CRUD endpoints.
- **Frontend Changes:** Implement issue creation modal, priority filter, and status resolution workflows.
- **Dependencies & Risks:** Distinct from `ClientQuery` to prevent exposing internal contractor defects to clients.

### Phase 4: Daily Logs, Labour Attendance & Dynamic Dashboard Rollup
- **Goal:** Eliminate hardcoded summary cards and establish daily site logging.
- **Backend Changes:** Create `SiteDailyLog` model; implement `GET /api/projects/<id>/site-summary/` rollup endpoint.
- **Frontend Changes:** Add daily log creation modal; bind Labour Attendance, Material Spend, and Inspection KPI cards to the live rollup endpoint.
- **Dependencies & Risks:** Material spend calculation must pull from the verified `Expense` model (`apps/projects/models.py`).

### Phase 5: Client Progress Transparency & Inspection Workflows
- **Goal:** Granular client permissions for verified milestone photos and inspection approvals.
- **Changes:** Add "Client Visible" toggle on site photos and daily log summaries. Enable client sign-off on completed milestones.

---

## Conclusion

The ArchiFlow Site Progress module already possesses a **strong foundation in its backend milestone engine and Cloudinary photo management system**. The immediate priority is closing the UI gaps on existing endpoints (Phase 1), followed by introducing relational models and interactive controls for Kanban tasks, daily site logs, and issue tracking (Phases 2–4). This phased approach ensures zero regression to the existing approved database baseline while systematically upgrading Site Progress into a premier construction management tool.

