# ArchiFlow — Site Progress Phase 2: Kanban Backend Architecture Audit Report

**Audit Type:** Strictly Read-Only Architecture, Data Flow, and Backend Requirements Audit  
**Date:** 2026-11-20  
**Target Subsystems:** Site Progress (`SiteProgressPage.jsx`, `kanban-board.jsx`, `project-progress-tracking.jsx`, `construction-phases.js`), Backend Models (`Project`, `ProjectMilestone`), Progress Calculations (`progress_calculations.py`, `services.py`), Database Schema (`db.sqlite3`)  
**Audit Status:** **Complete (Read-Only Verified)**

---

## 1. Existing Implementation Findings

### 1.1 UI Component Architecture
The Kanban board is currently rendered by `<KanbanBoard />` ([frontend_code/src/components/organisms/kanban-board.jsx](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/components/organisms/kanban-board.jsx#L1-L48)), embedded inside the `"kanban"` tab of `<SiteProgressPage />` ([frontend_code/src/pages/SiteProgressPage.jsx](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/pages/SiteProgressPage.jsx#L597-L602)).

```
SiteProgressPage (Tab: "kanban")
  └── KanbanBoard ({ tasks: projectKanbanTasks })
        ├── Column: To Do ("todo")
        ├── Column: In Progress ("in_progress")
        ├── Column: Inspection ("inspection")
        └── Column: Done ("done")
```

### 1.2 Column Definitions & Data Schema
In `kanban-board.jsx` (lines 7–12), columns are statically defined:
1. `todo` — Title: **"To Do"**, CSS modifier: `kanban-board__column--todo`
2. `in_progress` — Title: **"In Progress"**, CSS modifier: `kanban-board__column--in-progress`
3. `inspection` — Title: **"Inspection"**, CSS modifier: `kanban-board__column--inspection`
4. `done` — Title: **"Done"**, CSS modifier: `kanban-board__column--done`

Each card renders:
- `task.title`
- `task.priority` (`"high"` [destructive badge], `"medium"` [warning badge], `"low"` [outline badge])
- `task.description`
- `task.assignee`

### 1.3 Card Workflow & Interaction State
- **Task Creation:** **Non-existent.** There is no "Add Task" button, floating action button, or creation modal.
- **Task Editing & Deletion:** **Non-existent.** Cards do not render edit icons, detail view dialogs, or delete buttons.
- **Task Movement / Status Transitions:** **Non-existent.** There is **no HTML5 drag-and-drop** (`draggable`, `onDragStart`, `onDrop`, `onDragOver`), no column drop targets, and no column-selection dropdowns.
- **Role Visibility:** The tab is restricted in `SiteProgressPage.jsx` (line 598) via `{!isClient && <TabsContent value="kanban">...}`. Client users cannot see the Kanban tab (`CLIENT_TABS` defaults to `photos`).

### 1.4 State Storage & In-Memory Isolation
- Tasks are sourced from in-memory mock state:
  ```javascript
  // SiteProgressPage.jsx:528-537
  const projectKanbanTasks = useMemo(() => {
    if (!selectedProjectId) return [];
    if (Array.isArray(currentProjectObj?.construction_metadata?.kanban_tasks) && currentProjectObj.construction_metadata.kanban_tasks.length > 0) {
      return currentProjectObj.construction_metadata.kanban_tasks;
    }
    const seedId = currentProjectObj?.construction_metadata?.seed_mock_id;
    const slug = currentProjectObj?.slug;
    return storeKanbanTasks.filter(
      (t) => String(t.projectId) === String(selectedProjectId) ||
             (seedId && String(t.projectId) === String(seedId)) ||
             (slug && String(t.projectId) === `proj-${slug}`)
    );
  }, [selectedProjectId, currentProjectObj, storeKanbanTasks]);
  ```
- `storeKanbanTasks` is imported from `frontend_code/src/lib/store/project-store.js` (line 28), initialized from `frontend_code/src/lib/mock/data-seed.js` (lines 91–105).
- **Persistence Assessment:**
  - **Does NOT survive page refresh:** Any in-memory mutations are lost on page reload.
  - **Real DB Projects are Empty:** Newly created projects in SQLite have no `construction_metadata.kanban_tasks` and match no seed IDs, leaving the Kanban board completely empty (`[]`).
  - **No Network Requests:** The Kanban tab dispatches zero HTTP requests to the Django backend.

---

## 2. Current Data Flow

```mermaid
flowchart TD
    subgraph Frontend["Frontend (SiteProgressPage.jsx)"]
        SP[User selects Project ID] --> Filter[Filter storeKanbanTasks by projectId / seedId]
        Filter --> KB[<KanbanBoard tasks=projectKanbanTasks />]
        KB --> Render[Render Read-Only Columns & Cards]
    end
    subgraph Mock["In-Memory Store (project-store.js)"]
        Seed[data-seed.js: seedKanbanTasks] --> Store[let kanbanTasks = ...seedKanbanTasks]
        Store --> Filter
    end
    subgraph Backend["Django Backend (Agara)"]
        DB[(db.sqlite3)]
        API["No Kanban Endpoints Exist"]
    end
```

### Contrast with Phases 1 & 1.1:
- **Milestones:** Driven by real Django endpoints `GET/POST /api/projects/<id>/milestones/` and `PATCH/DELETE /api/milestones/<id>/`, stored in `calendar_projectmilestone` in `db.sqlite3`.
- **Site Photos:** Driven by real Django endpoints `GET/POST /api/documents/`, stored in `documents_document` and Cloudinary cloud storage.
- **Kanban Board:** Purely local, in-memory mock data. Fully disconnected from the backend.

---

## 3. Existing Backend Reusable Components

The existing backend architecture contains robust infrastructure that can be directly leveraged for Phase 2:

1. **Base Model Infrastructure ([apps/core/models.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/models.py)):**
   - `TimeStampedModel`: Provides automatic `created_at` and `updated_at`.
   - `SoftDeleteModel`: Provides `is_deleted`, `deleted_at`, `deleted_by`.
2. **Permission & Ownership Framework ([apps/core/permissions.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/core/permissions.py)):**
   - `IsAdminUser`: Restricts write operations to authenticated staff (`is_staff=True`).
   - `IsAdminOrClientReadOnly`: Grants read-only access to client users on their own projects.
   - `scope_queryset_for_user`: Automatically scopes queries to `client_id == user.client_id` for multi-tenant isolation.
3. **Audit Logging Framework ([apps/audit/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/audit/services.py)):**
   - `log_create`, `log_update`, `log_delete`: Standard atomic audit loggers recording user ID, IP address, before/after JSON diffs in `AuditLog`.
4. **Project Scoping Selectors ([apps/projects/selectors.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/selectors.py)):**
   - `get_active_project(project_id, user=user)`: Validates that the target project is active and accessible by the current user.

---

## 4. Functional Gaps

| Capability | Current State | Required State for Phase 2 |
| :--- | :--- | :--- |
| **Backend Model** | None | Relational `ProjectTask` (or `KanbanTask`) model in `apps.projects` |
| **Database Table** | None | `projects_projecttask` table in SQLite with foreign keys & indexes |
| **CRUD APIs** | None | Project-scoped endpoints (`/api/projects/<id>/tasks/`, `/api/tasks/<id>/`) |
| **Task Creation UI** | None | "Add Task" button & dialog (Title, Description, Column, Priority, Assignee, Due Date) |
| **Task Movement UI** | Static display | Column-change dropdown or interactive drag-and-drop |
| **Task Editing & Deletion** | None | Edit dialog & soft-delete confirmation dialog with audit logging |
| **Persistence** | In-memory mock | Real database persistence surviving page refresh & project switching |
| **Client Portal Support** | Staff-only tab | Support safe, read-only viewing if business requires, or clean 403 rejection |

---

## 5. Construction Phase Relationship & Progress Calculations

### 5.1 Are Tasks and Milestones the Same Concept?
**NO. Tasks and Milestones represent fundamentally different concepts:**
- **Milestones (`ProjectMilestone`):** High-level contractual checkpoints with target dates (e.g., *"Foundation Complete"*, *"Working Drawings Approved"*, *"Final Handover"*). They are linked to calendar events, displayed to clients, and tracked in `milestoneSummary`.
- **Kanban Tasks (`KanbanBoard`):** Operational, granular work items managed by the on-site execution team (e.g., *"Marble flooring installation"*, *"Electrical rough-in"*, *"Kitchen cabinet fitting"*). They follow a workflow pipeline (`todo` $\rightarrow$ `in_progress` $\rightarrow$ `inspection` $\rightarrow$ `done`).
- **Conclusion:** Reusing `ProjectMilestone` to store Kanban cards would pollute milestone reporting, distort calendar timelines, and confuse high-level client governance with operational work-in-progress.

### 5.2 The 12 vs. 13 Construction Phases Discrepancy
- The prompt instructs: *"Preserve the existing 12 construction phases and their configured weights unless the audit proves a discrepancy."*
- **Audit Verification:** Inspecting [frontend_code/src/lib/construction-phases.js](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/frontend_code/src/lib/construction-phases.js#L5-L156) proves that `CONSTRUCTION_PHASES` actually contains **13 phases**, whose weights sum to **100**:
  1. `planning` (weight: 5)
  2. `site_preparation` (weight: 5)
  3. `foundation` (weight: 12)
  4. `columns_plinth` (weight: 10)
  5. `roof_slab` (weight: 10)
  6. `brick_work` (weight: 8)
  7. `plumbing_electrical` (weight: 8)
  8. `plastering` (weight: 7)
  9. `flooring` (weight: 8)
  10. `painting` (weight: 6)
  11. `doors_windows` (weight: 6)
  12. `fixtures_finishing` (weight: 8)
  13. `final_inspection` (weight: 7)
  $$\sum \text{weight} = 5 + 5 + 12 + 10 + 10 + 8 + 8 + 7 + 8 + 6 + 6 + 8 + 7 = 100$$
- **Finding:** There is 1 pre-construction phase (`planning`) and 12 on-site construction/handover phases (total 13 phase objects).
- **Kanban Phase Association:** In the mock seed data, tasks naturally describe activities belonging to these phases (e.g. `"Marble flooring installation"` belongs to `flooring`, `"Foundation excavation"` belongs to `foundation`). An optional `phase` attribute on Kanban tasks (stored as a choice string) provides valuable categorization without making phases a rigid barrier.

### 5.3 Should Kanban Task Completion Change Overall Project Progress?
**ABSOLUTELY NOT.**
1. **Authoritative Progress Architecture:** In ArchiFlow, `project.progress_percent` is explicitly designed and documented as a **manually managed, authoritative metric** ([apps/projects/services.py](file:///c:/Users/Admin/Downloads/agara_main_setup/agara_cursor_setup/Agara/apps/projects/services.py#L1043-L1070): *"Update a project's manually managed progress percentage"*).
2. **Existing Unit Test Invariance:** Backend test `test_progress_not_auto_calculated_from_milestones` in `apps/projects/test_site_progress.py` explicitly tests that milestone and task completion does NOT automatically mutate `project.progress_percent`.
3. **UI Separation in `ProjectProgressTracking.jsx`:** The UI explicitly presents:
   - **"Authoritative Site Progress"** (from `project.progress_percent`)
   - **"Checklist Progress"** (derived dynamically from the 56 checklist activities)
4. **Recommendation:** Kanban card status transitions must **never** auto-mutate `project.progress_percent`. Authoritative progress updates must remain an explicit administrative action via `PATCH /api/projects/<id>/progress/`.

---

## 6. Proposed Minimal Backend Architecture

To provide project-scoped, persistent Kanban functionality without overengineering or duplicate concepts, the following minimal design is proposed:

### 6.1 Data Model: `ProjectTask`
Location: `apps/projects/models.py`

```python
class TaskColumn(models.TextChoices):
    TODO = "todo", "To Do"
    IN_PROGRESS = "in_progress", "In Progress"
    INSPECTION = "inspection", "Inspection"
    DONE = "done", "Done"

class TaskPriority(models.TextChoices):
    LOW = "low", "Low"
    MEDIUM = "medium", "Medium"
    HIGH = "high", "High"

class ActiveProjectTaskManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False)

class ProjectTask(TimeStampedModel, SoftDeleteModel):
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.CASCADE,
        related_name="tasks",
    )
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default="")
    column = models.CharField(
        max_length=32,
        choices=TaskColumn.choices,
        default=TaskColumn.TODO,
    )
    priority = models.CharField(
        max_length=16,
        choices=TaskPriority.choices,
        default=TaskPriority.MEDIUM,
    )
    assignee = models.CharField(max_length=255, blank=True, default="")
    due_date = models.DateField(null=True, blank=True)
    phase = models.CharField(max_length=64, blank=True, default="")
    order = models.PositiveIntegerField(default=0)

    objects = ActiveProjectTaskManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ["order", "id"]
        indexes = [
            models.Index(fields=["project", "column", "is_deleted"]),
            models.Index(fields=["project", "is_deleted"]),
        ]
```

### 6.2 Key Architectural Attributes
- **Relational Integrity:** Cascades with `Project` deletion; protected by `SoftDeleteModel`.
- **Soft-Deletion:** Setting `is_deleted=True` populates `deleted_at` and `deleted_by`, automatically excluding cards from active queries.
- **Ordering:** The `order` integer enables card repositioning within a column.
- **Audit Logging:** Integrated with `log_create`, `log_update`, `log_delete` for full traceability.

---

## 7. Proposed API Contract

| Endpoint | Method | Permission | Purpose | Request Payload | Response Data |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `/api/projects/<id>/tasks/` | `GET` | `IsAuthenticated`, `IsAdminOrClientReadOnly` | List active tasks for project | None (supports `?column=`, `?phase=`) | `{"success": true, "data": [ProjectTaskSerializer]}` |
| `/api/projects/<id>/tasks/` | `POST` | `IsAuthenticated`, `IsAdminUser` | Create new Kanban card | `{ title, description?, column?, priority?, assignee?, due_date?, phase? }` | `{"success": true, "data": ProjectTaskSerializer}` |
| `/api/tasks/<id>/` | `GET` | `IsAuthenticated`, `IsAdminOrClientReadOnly` | Retrieve task details | None | `{"success": true, "data": ProjectTaskSerializer}` |
| `/api/tasks/<id>/` | `PATCH` | `IsAuthenticated`, `IsAdminUser` | Update card / move column | `{ column?, title?, description?, priority?, assignee?, due_date?, order? }` | `{"success": true, "data": ProjectTaskSerializer}` |
| `/api/tasks/<id>/` | `DELETE` | `IsAuthenticated`, `IsAdminUser` | Soft-delete card | None | `{"success": true}` |

### Exact Serializer Contract (`ProjectTaskSerializer`)
```json
{
  "id": 1,
  "projectId": 11,
  "projectName": "Skyline Villa",
  "title": "Marble flooring installation",
  "description": "Master bedroom Italian marble",
  "column": "in_progress",
  "priority": "high",
  "assignee": "Amit Joshi",
  "dueDate": "2026-12-15",
  "phase": "flooring",
  "order": 1,
  "createdAt": "2026-11-20T10:00:00Z",
  "updatedAt": "2026-11-20T10:00:00Z"
}
```

---

## 8. Permission and Security Rules

1. **Role-Based Access Control:**
   - **Founder, Admin, Co-Founder (`is_staff=True`):** Full permissions to create, update, move columns, and soft-delete tasks.
   - **Client (`role=UserRole.CLIENT`, `is_staff=False`):**
     - Mutating requests (`POST`, `PATCH`, `DELETE`) return **HTTP 403 Forbidden**.
     - Read requests (`GET`) are scoped to `project.client_id == user.client_id`. If client attempts to view tasks for an unowned project, returns **HTTP 404 Not Found**.
2. **Unauthenticated Access:**
   - All endpoints require authentication; missing or invalid tokens return **HTTP 401 Unauthorized**.
3. **Audit Trails:**
   - Column transitions (e.g. moving a task from `todo` to `in_progress` or `done`) generate an `AuditLog` entry capturing the old and new column values.

---

## 9. Comprehensive Test Plan

When implementing Phase 2, the following test cases must be developed:

1. **Model & Service Tests (`apps/projects/test_tasks.py`):**
   - Create task with valid project, column, and priority defaults.
   - Update task column, order, and details with atomic audit logging.
   - Soft-delete task: sets `is_deleted=True`, `deleted_at`, `deleted_by`; excluded from `objects.all()`.
   - Invariance test: verify task creation and completion do NOT change `project.progress_percent`.
2. **API Endpoint Tests:**
   - `test_admin_can_create_and_list_tasks`: verifies `POST` and `GET` on `/api/projects/<id>/tasks/`.
   - `test_admin_can_move_task_column`: verifies `PATCH` to update column.
   - `test_admin_can_soft_delete_task`: verifies `DELETE` on `/api/tasks/<id>/`.
   - `test_client_cannot_create_update_or_delete_task`: verifies `403 Forbidden` for all mutating calls.
   - `test_cross_client_task_isolation`: verifies Client A cannot view Client B's tasks (`404 Not Found`).
   - `test_unauthenticated_requests_return_401`.
3. **Frontend Integration Tests:**
   - Fetching real tasks on project select.
   - Adding task via UI dialog.
   - Moving card between columns with optimistic UI or mutation refetch.
   - Data persists across browser refresh.

---

## 10. Risks and Dependencies

1. **Dependency on Project Selection:** Kanban requires a selected active project. The global project switcher and dropdown integration verified in Phase 1 must feed `selectedProjectId`.
2. **Mock Data Collision Risk:** The existing frontend filters `storeKanbanTasks` using string IDs like `"proj-skyline-villa"` or `seedId`. The new implementation must exclusively use integer database primary keys (`project.id`).
3. **No Drag-and-Drop Library Installed:** The frontend does not currently use an external drag-and-drop library (like `dnd-kit` or `@hello-pangea/dnd`). Implementing drag-and-drop should either use native HTML5 drag-and-drop or column selection controls to avoid bloating dependencies.

---

## 11. Recommended Implementation Order

Should Phase 2 proceed? **YES.** The existing Kanban board is currently an in-memory mock facade that provides no persistence. Converting it into a project-scoped, persistent module will complete the site management operational workflow.

### Phased Implementation Roadmap:

1. **Step 1 — Backend Model & Migrations:**
   - Create `ProjectTask` model in `apps/projects/models.py`.
   - Add choices for columns (`todo`, `in_progress`, `inspection`, `done`) and priorities (`low`, `medium`, `high`).
   - Create and run migration `000X_project_task`.
2. **Step 2 — Services, Selectors, and Audit Logging:**
   - Implement `create_project_task`, `update_project_task`, `soft_delete_project_task` in `apps/projects/services.py` with `AuditLog` integration.
   - Implement `list_project_tasks`, `get_active_task` in `apps/projects/selectors.py` with client scoping.
3. **Step 3 — Serializers, Views, and URL Routing:**
   - Create `ProjectTaskSerializer`, `ProjectTaskCreateSerializer`, `ProjectTaskUpdateSerializer`.
   - Implement `ProjectTaskListCreateView` and `ProjectTaskDetailView` in `apps/projects/site_progress_views.py`.
   - Mount endpoints in `apps/projects/urls.py` and `config/api_urls.py`.
4. **Step 4 — Automated Backend Test Suite:**
   - Add unit and client isolation tests covering CRUD, column movement, audit logging, and progress invariance.
5. **Step 5 — Frontend API & Service Integration:**
   - Add `fetchProjectTasks`, `createProjectTask`, `updateProjectTask`, `deleteProjectTask` in `src/lib/api/index.js` and `src/services/siteProgressService.js`.
6. **Step 6 — UI Interactivity & Dialogs:**
   - Update `kanban-board.jsx` and `SiteProgressPage.jsx` with "Add Task" dialog, card actions (move column, edit, delete), and replace in-memory mock state with real API data.
