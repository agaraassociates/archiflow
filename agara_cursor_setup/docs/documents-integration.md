# Documents Module Integration & Verification

## Overview

The Documents module integrates the ArchiFlow frontend prototype (`frontend_code/`) with the Agara Architect Django backend (`Agara/apps/documents/`).

- **Workspace Route:** `/documents` → `frontend_code/src/pages/DocumentsPage.jsx`
- **Project Tab:** Project Documents tab → `frontend_code/src/components/organisms/project-tab-panels.jsx`
- **Backend API:** `/api/documents/` (Django REST Framework, SQLite, Cloudinary)

---

## 1. Backend Serializer `fileUrl` Fix

### Problem
Previously, `DocumentSerializer` in `apps/documents/serializers.py` excluded `secure_url` to keep internal Cloudinary details unexposed, but did not provide a public URL field. As a result, the frontend could not open or download uploaded files.

### Solution
- Expose a read-only `fileUrl` field in `DocumentSerializer`:
  ```python
  fileUrl = serializers.CharField(source="secure_url", read_only=True)
  ```
- Included in serializer `fields` and `read_only_fields`.
- Mapped in frontend mapper (`frontend_code/src/lib/api/mappers/documents.js`):
  ```javascript
  const fileUrl = raw.fileUrl || raw.file_url || raw.secureUrl || raw.secure_url || "";
  ```
- Strictly preserves existing admin permissions (`IsAuthenticated`, `IsAdminUser`).

---

## 2. Document Open Action Integration

An accessible "Open" action button is integrated into each document card across:
1. **Portfolio Documents Page** (`DocumentsPage.jsx`)
2. **Project Documents Tab** (`project-tab-panels.jsx`)

### Behavior
- When `fileUrl` is available: Renders an accessible link opening the Cloudinary asset in a new tab:
  ```jsx
  <Button variant="outline" size="sm" className="documents-page__btn" asChild>
      <a
          href={doc.fileUrl}
          target="_blank"
          rel="noopener noreferrer"
          aria-label={`Download ${doc.name}`}
          title={`Open ${doc.name}`}
      >
          <ExternalLink size={13} aria-hidden="true" />
          <span>Open</span>
      </a>
  </Button>
  ```
- When `fileUrl` is empty or missing: Displays a disabled `"No file"` indicator.

---

## 3. Upload Document Dialog Integration

Modal component: `frontend_code/src/components/organisms/document-upload-dialog.jsx`.

### Key Features
- **Dialog Lifecycle:** Managed using Radix UI `Dialog` component. Opens from "Upload Document" button in `PageHeader` or empty state.
- **Dynamic API Options:**
  - Client options fetched dynamically from `GET /api/clients/` via `getClients()`.
  - Project options fetched dynamically from `GET /api/projects/` via `getProjects()`.
- **Client/Project Filtering:** Projects dropdown dynamically filters to projects belonging to the selected client:
  ```javascript
  const availableProjects = selectedClientId
      ? projects.filter((p) => String(p.clientId ?? p.client ?? "") === String(selectedClientId))
      : projects;
  ```
- **Bi-directional Client Synchronization:**
  - Selecting a project automatically selects its owning client (`handleProjectChange`).
  - Changing the client to one that does not own the selected project clears `selectedProjectId` (`handleClientChange`).
- **Client-Side File Validation:**
  - File required (`!file` halts submit).
  - Empty file (`selected.size === 0`) displays inline error `"Selected file is empty."` and disables the Submit button.
  - Oversized file (`selected.size > 500 * 1024 * 1024`) displays inline error `"File exceeds the maximum allowed size of 500 MB."` and disables the Submit button.
- **Multipart FormData Transmission:**
  - Uses `uploadDocument()` service → `createDocument()` in `lib/api/index.js`.
  - Sends multipart `FormData` without hardcoding `Content-Type: application/json`, allowing `fetch()` to automatically specify the boundary.
- **Duplicate Submission Guard:**
  - `isSubmitting` flag disables the Submit button, Cancel button, and all form inputs during the network request.
  - Button switches to a spinner: `<Loader2 className="animate-spin" /> Uploading...`.
- **Error Handling:**
  - API validation errors (e.g. 400 Bad Request) are extracted from `json.errors` and surfaced in both an in-dialog alert banner and a Sonner error toast.
  - Network disconnection displays `"Unable to reach the server. Please try again."`.
- **List Refresh:**
  - On successful upload, `onUploaded` callback invokes `loadDocuments()` on `DocumentsPage`, refreshing the grid.

---

## 4. Verification Evidence

| Verification Target | Command / Test | Result |
|---|---|---|
| Backend Test Suite | `manage.py test apps.documents.tests` | **27 / 27 PASSED** (47.6s) |
| Frontend Lint | `npm run lint` (`oxlint`) | **0 errors**, 89 pre-existing warnings |
| Production Build | `npm run build` (`vite build`) | **Successful** (exit code 0, 1m 18s) |
| Live E2E Upload | `POST /api/documents/` via Vite dev proxy | **HTTP 201 Created** (Document ID 10 created) |
| Cloudinary Storage | HTTP GET to `secure_url` / `fileUrl` | **HTTP 200 OK** (`application/pdf`, 316 bytes) |
| Error Validation | POST empty file / missing client / project mismatch | **HTTP 400 Bad Request** with expected error messages |
| Database Integrity | SQLite `Document.objects.all()` check | **All 8 original documents intact** after cleanup |

---

## 5. Verification Status

| Scope | Status | Notes |
|---|---|---|
| **Backend & Serializer Contract** | **PASS** | `fileUrl` exposed, Cloudinary upload & delete verified, 27 backend tests passing. |
| **Frontend Code & Build** | **PASS** | Component structure, mappers, lint (0 errors), and production build passing. |
| **Live API & Cloudinary Upload** | **PASS** | Verified end-to-end with live disposable PDF upload, list refresh, and cleanup. |
| **Browser Modal Interactions** | **MANUAL VERIFICATION PENDING** | Playwright automated browser interaction was unavailable due to upstream Azure Edge CDN 404 driver download failure. Human manual verification in a real browser is pending. |

---

## 6. Manual Verification Instructions (for Human Testing in Browser)

1. Open `http://localhost:5173/documents` in your browser.
2. Click **Upload Document** in the top right. Confirm the modal appears.
3. Verify client options load from the live database.
4. Select a project and verify its owning client is auto-selected.
5. Select a client and verify the project dropdown filters to only projects under that client.
6. Attempt to submit with an empty file or missing file to verify validation errors.
7. Upload a small valid file (< 500 MB); confirm loading spinner appears, dialog closes on success, toast notification fires, and the card appears in the list.
8. Click **Open** on the new card; confirm the Cloudinary file opens in a new tab.
