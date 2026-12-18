import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { CANONICAL_PERMISSION_KEYS, clearAuth, setAuth } from "@/lib/auth/session";
import { ApiError } from "@/lib/api";
import { permanentDeleteDocumentRecord } from "@/services/documentsService";
import { DesignFolderPage } from "@/pages/DesignFolderPage";
import { DesignStudioClientView } from "@/components/organisms/design-studio-client-view";
import { DrawingUploadDialog } from "@/components/organisms/drawing-upload-dialog";
import { ProjectDetailPage } from "@/pages/ProjectDetailPage";
import { DocumentsPage } from "@/pages/DocumentsPage";
import { DocumentUploadDialog } from "@/components/organisms/document-upload-dialog";
import { ProjectDocumentsTab } from "@/components/organisms/project-tab-panels";
import { SiteProgressPage } from "@/pages/SiteProgressPage";

function makeFounder(slot = 1) {
  return {
    id: slot,
    email: `founder${slot}@agara.test`,
    firstName: slot === 1 ? "Adarsh" : "CoOwner",
    lastName: "Studio",
    name: slot === 1 ? "Adarsh Studio" : "CoOwner Studio",
    role: "founder",
    rawRole: "founder",
    founderSlot: slot,
    isActive: true,
    restrictions: {},
  };
}

function makeAdmin(restrictions = {}) {
  return {
    id: 42,
    email: "admin@agara.test",
    firstName: "Asha",
    lastName: "Verma",
    name: "Asha Verma",
    role: "admin",
    rawRole: "admin",
    founderSlot: null,
    isActive: true,
    restrictions,
  };
}

function makeAllAdminRestrictions(overrides = {}) {
  const base = {};
  for (const key of CANONICAL_PERMISSION_KEYS) {
    base[key] = true;
  }
  return { ...base, ...overrides };
}

const CLIENT_USER = {
  id: 20,
  email: "client@acme.test",
  firstName: "Acme",
  lastName: "Corp",
  name: "Acme Corp",
  role: "client",
  rawRole: "client",
  isActive: true,
  client: { id: 5, name: "Acme Corp" },
};

const DEPRECATED_CO_FOUNDER = {
  id: 99,
  email: "legacy@agara.test",
  firstName: "Legacy",
  lastName: "User",
  name: "Legacy User",
  role: "co_founder",
  rawRole: "co_founder",
  founderSlot: null,
  isActive: true,
  restrictions: makeAllAdminRestrictions(),
};

function makeJsonResponse(body, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function createFetchRouter({
  designs = [],
  deletedDesigns = [],
  documents = [],
  deletedDocuments = [],
  sitePhotos = [],
  projects = [{ id: 7, name: "Villa Seven", client: 5, clientId: 5, status: "active" }],
  clients = [{ id: 5, name: "Acme Corp" }],
} = {}) {
  return vi.fn(async (url, init = {}) => {
    const method = (init.method || "GET").toUpperCase();
    const u = String(url);

    if (u.includes("/designs/deleted/")) {
      return makeJsonResponse({ success: true, data: deletedDesigns, count: deletedDesigns.length });
    }
    if (u.match(/\/designs\/\d+\/permanent\//) && method === "DELETE") {
      return makeJsonResponse({ success: true });
    }
    if (u.includes("/designs/")) {
      return makeJsonResponse({ success: true, data: designs, count: designs.length });
    }
    if (u.includes("/documents/deleted/")) {
      return makeJsonResponse({ success: true, data: deletedDocuments, count: deletedDocuments.length });
    }
    if (u.match(/\/documents\/\d+\/permanent\//) && method === "DELETE") {
      return makeJsonResponse({ success: true });
    }
    if (u.includes("/documents/") && u.includes("document_type=site_photo")) {
      return makeJsonResponse({ success: true, data: sitePhotos, count: sitePhotos.length });
    }
    if (u.includes("/documents/")) {
      return makeJsonResponse({ success: true, data: documents, count: documents.length });
    }
    if (u.match(/\/projects\/\d+\/?(\?.*)?$/) && method === "GET") {
      return makeJsonResponse({ success: true, data: projects[0] });
    }
    if (u.includes("/projects/") && method === "GET") {
      return makeJsonResponse({ success: true, data: projects, count: projects.length });
    }
    if (u.includes("/clients/") && method === "GET") {
      return makeJsonResponse({ success: true, data: clients, count: clients.length });
    }
    if (u.includes("/milestones/") || u.includes("/finance/") || u.includes("/tasks/") || u.includes("/issues/") || u.includes("/daily-logs/") || u.includes("/boq/") || u.includes("/quotations/") || u.includes("/materials/") || u.includes("/activity/") || u.includes("/queries/")) {
      return makeJsonResponse({ success: true, count: 0, results: [], data: [] });
    }
    return makeJsonResponse({ success: true });
  });
}

const SAMPLE_DESIGNS = [
  {
    id: 101,
    project: 7,
    projectId: 7,
    project_name: "Villa Seven",
    name: "Ground Floor Plan",
    design_type: "floor_plan",
    type: "floor_plan",
    status: "review",
    version_label: "v1.0",
    version: "v1.0",
    file_url: "https://cdn.example.com/floor-101.pdf",
    fileAvailable: true,
    updated_at: "2026-10-01T10:00:00Z",
  },
];

const SAMPLE_DELETED_DESIGNS = [
  {
    id: 102,
    project: 7,
    projectId: 7,
    project_name: "Villa Seven",
    name: "Old Floor Plan",
    design_type: "floor_plan",
    type: "floor_plan",
    status: "draft",
    version_label: "v0.9",
    version: "v0.9",
    is_deleted: true,
    isDeleted: true,
    deleted_at: "2026-10-02",
    fileAvailable: true,
  },
];

const SAMPLE_DOCUMENTS = [
  {
    id: 201,
    project: 7,
    projectId: 7,
    project_name: "Villa Seven",
    client: 5,
    clientId: 5,
    name: "Master Agreement",
    document_type: "agreement",
    type: "agreement",
    status: "active",
    is_internal: false,
    updated_at: "2026-10-01",
    file_url: "https://cdn.example.com/agreement-201.pdf",
    file_available: true,
  },
  {
    id: 202,
    project: 7,
    projectId: 7,
    project_name: "Villa Seven",
    client: 5,
    clientId: 5,
    name: "Q3 Financial Report",
    document_type: "report",
    type: "report",
    status: "active",
    is_internal: true,
    updated_at: "2026-10-02",
    file_url: "https://cdn.example.com/report-202.pdf",
    file_available: true,
  },
];

const SAMPLE_DELETED_DOCUMENTS = [
  {
    id: 203,
    project: 7,
    projectId: 7,
    project_name: "Villa Seven",
    client: 5,
    clientId: 5,
    name: "Deleted Contract",
    document_type: "contract",
    type: "contract",
    status: "active",
    is_internal: true,
    is_deleted: true,
    deleted_at: "2026-10-03",
    file_available: true,
  },
  {
    id: 204,
    project: 7,
    projectId: 7,
    project_name: "Villa Seven",
    client: 5,
    clientId: 5,
    name: "Deleted P&L Report",
    document_type: "report",
    type: "report",
    status: "active",
    is_internal: true,
    is_deleted: true,
    deleted_at: "2026-10-03",
    file_available: true,
  },
];

const SAMPLE_PHOTOS = [
  {
    id: 301,
    project: 7,
    projectId: 7,
    name: "Slab Pouring Day 1",
    caption: "Slab Pouring Day 1",
    document_type: "site_photo",
    type: "site_photo",
    file_url: "https://cdn.example.com/photo-301.jpg",
    created_at: "2026-10-05",
  },
];

describe("F2-M3 Granular Designs & Documents Permission Gating", () => {
  beforeEach(() => {
    clearAuth();
    vi.restoreAllMocks();
  });

  // ── 1. Designs Granular Permissions (F2-M3-01) ──────────────────────────
  describe("Designs granular permissions (F2-M3-01)", () => {
    it("DesignFolderPage: designs.view-only Admin views active drawings without Upload, Delete, or Recycle Bin", async () => {
      setAuth({ token: "tok", user: makeAdmin({ "designs.view": true }) });
      const fetchMock = createFetchRouter({
        designs: SAMPLE_DESIGNS,
        deletedDesigns: SAMPLE_DELETED_DESIGNS,
      });
      vi.stubGlobal("fetch", fetchMock);

      render(
        <MemoryRouter initialEntries={["/app/projects/7/designs/floor_plan"]}>
          <Routes>
            <Route path="/app/projects/:projectId/designs/:folderId" element={<DesignFolderPage />} />
          </Routes>
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByText("Ground Floor Plan")).toBeInTheDocument();
      });

      expect(screen.queryByTestId("upload-drawing-btn")).toBeNull();
      expect(screen.queryByTestId("delete-btn-101")).toBeNull();
      expect(screen.queryByTestId("tab-mode-recycle-bin")).toBeNull();
      expect(fetchMock.mock.calls.some(([u]) => String(u).includes("/designs/deleted/"))).toBe(false);
    });

    it("DesignFolderPage: designs.restore without designs.view fetches deleted list, shows Recycle Bin & Restore, and hides active upload/delete/permanent-delete", async () => {
      setAuth({
        token: "tok",
        user: makeAdmin({ "designs.view": false, "designs.restore": true, "designs.delete": false }),
      });
      const fetchMock = createFetchRouter({
        designs: SAMPLE_DESIGNS,
        deletedDesigns: SAMPLE_DELETED_DESIGNS,
      });
      vi.stubGlobal("fetch", fetchMock);

      render(
        <MemoryRouter initialEntries={["/app/projects/7/designs/floor_plan"]}>
          <Routes>
            <Route path="/app/projects/:projectId/designs/:folderId" element={<DesignFolderPage />} />
          </Routes>
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByTestId("tab-mode-recycle-bin")).toBeInTheDocument();
      });

      expect(screen.getByTestId("designs-view-restricted")).toBeInTheDocument();
      expect(screen.queryByTestId("upload-drawing-btn")).toBeNull();
      // Active designs endpoint must NOT be called when designs.view is false
      expect(
        fetchMock.mock.calls.some(
          ([u]) => String(u).includes("/designs/") && !String(u).includes("/designs/deleted/"),
        ),
      ).toBe(false);

      fireEvent.mouseDown(screen.getByTestId("tab-mode-recycle-bin"));
      fireEvent.click(screen.getByTestId("tab-mode-recycle-bin"));

      await waitFor(() => {
        expect(screen.getByText("Old Floor Plan")).toBeInTheDocument();
      });
      expect(screen.getByTestId("restore-btn-102")).toBeInTheDocument();
      expect(screen.queryByTestId("permanent-delete-btn-102")).toBeNull();
    });

    it("DesignFolderPage: Admin with zero designs permissions renders restricted state with zero design fetches", async () => {
      setAuth({ token: "tok", user: makeAdmin({}) });
      const fetchMock = createFetchRouter();
      vi.stubGlobal("fetch", fetchMock);

      render(
        <MemoryRouter initialEntries={["/app/projects/7/designs/floor_plan"]}>
          <Routes>
            <Route path="/app/projects/:projectId/designs/:folderId" element={<DesignFolderPage />} />
          </Routes>
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByTestId("designs-restricted-state")).toBeInTheDocument();
      });
      expect(fetchMock).not.toHaveBeenCalled();
    });

    it("DesignStudioClientView: gates upload, update, delete, and restore separately", async () => {
      // Update only + View
      setAuth({
        token: "tok",
        user: makeAdmin({ "designs.view": true, "designs.update": true }),
      });
      vi.stubGlobal(
        "fetch",
        createFetchRouter({ designs: SAMPLE_DESIGNS, deletedDesigns: SAMPLE_DELETED_DESIGNS }),
      );

      const { unmount } = render(
        <MemoryRouter>
          <DesignStudioClientView clientId={5} />
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByText("Ground Floor Plan")).toBeInTheDocument();
      });

      expect(screen.getByTestId("edit-btn-101")).toBeInTheDocument();
      expect(screen.queryByTestId("upload-drawing-btn")).toBeNull();
      expect(screen.queryByTestId("delete-btn-101")).toBeNull();
      expect(screen.queryByTestId("tab-recycle-bin")).toBeNull();
      unmount();

      // Delete only + View -> sees Delete & Recycle Bin, NOT Edit / Restore / Upload
      setAuth({
        token: "tok",
        user: makeAdmin({ "designs.view": true, "designs.delete": true }),
      });
      render(
        <MemoryRouter>
          <DesignStudioClientView clientId={5} />
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByText("Ground Floor Plan")).toBeInTheDocument();
      });

      expect(screen.getByTestId("delete-btn-101")).toBeInTheDocument();
      expect(screen.queryByTestId("edit-btn-101")).toBeNull();
      expect(screen.queryByTestId("upload-drawing-btn")).toBeNull();

      fireEvent.click(screen.getByTestId("tab-recycle-bin"));
      await waitFor(() => {
        expect(screen.getByText("Old Floor Plan")).toBeInTheDocument();
      });
      expect(screen.queryByTestId("restore-btn-102")).toBeNull();
      expect(screen.queryByTestId("permanent-delete-btn-102")).toBeNull();
    });

    it("DrawingUploadDialog: blocks direct submission when Admin lacks designs.upload", async () => {
      setAuth({ token: "tok", user: makeAdmin({ "designs.view": true }) });
      const fetchMock = createFetchRouter();
      vi.stubGlobal("fetch", fetchMock);

      render(
        <MemoryRouter>
          <DrawingUploadDialog open={true} onOpenChange={vi.fn()} projectId={7} />
        </MemoryRouter>,
      );

      const form = document.querySelector("form");
      fireEvent.submit(form);

      expect(fetchMock).not.toHaveBeenCalled();
    });

    it("ProjectDetailPage Design Files tab: gates designs.view and designs.upload cleanly", async () => {
      // Admin without designs.view
      setAuth({ token: "tok", user: makeAdmin({ "projects.view": true }) });
      const fetchMock = createFetchRouter({ designs: SAMPLE_DESIGNS });
      vi.stubGlobal("fetch", fetchMock);

      const { unmount } = render(
        <MemoryRouter initialEntries={["/app/projects/7?tab=design-files"]}>
          <Routes>
            <Route path="/app/projects/:id" element={<ProjectDetailPage />} />
          </Routes>
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByTestId("project-designs-restricted")).toBeInTheDocument();
      });
      expect(screen.queryByTestId("project-upload-drawing-btn")).toBeNull();
      expect(fetchMock.mock.calls.some(([u]) => String(u).includes("/designs/"))).toBe(false);
      unmount();

      // Client user still has read-only access
      setAuth({ token: "tok", user: CLIENT_USER });
      vi.stubGlobal("fetch", createFetchRouter({ designs: SAMPLE_DESIGNS }));
      render(
        <MemoryRouter initialEntries={["/app/projects/7?tab=design-files"]}>
          <Routes>
            <Route path="/app/projects/:id" element={<ProjectDetailPage />} />
          </Routes>
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByText("Ground Floor Plan")).toBeInTheDocument();
      });
      expect(screen.queryByTestId("project-upload-drawing-btn")).toBeNull();
    });
  });

  // ── 2. Documents Granular Permissions (F2-M3-02) ────────────────────────
  describe("Documents granular permissions (F2-M3-02)", () => {
    it("DocumentsPage: documents.view-only Admin sees non-report docs without Upload, Share/Private, Delete, or Recycle Bin", async () => {
      setAuth({ token: "tok", user: makeAdmin({ "documents.view": true }) });
      const fetchMock = createFetchRouter({
        documents: SAMPLE_DOCUMENTS,
        deletedDocuments: SAMPLE_DELETED_DOCUMENTS,
      });
      vi.stubGlobal("fetch", fetchMock);

      render(
        <MemoryRouter>
          <DocumentsPage />
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByText("Master Agreement")).toBeInTheDocument();
      });

      expect(screen.queryByText("Upload Document")).toBeNull();
      expect(screen.queryByText("Make Private")).toBeNull();
      expect(screen.queryByTestId("delete-doc-201")).toBeNull();
      expect(screen.queryByTestId("tab-recycle-bin")).toBeNull();
      expect(fetchMock.mock.calls.some(([u]) => String(u).includes("/documents/deleted/"))).toBe(false);
    });

    it("DocumentsPage: documents.update-only (+view) reveals Share/Make Private without Delete or Upload", async () => {
      setAuth({
        token: "tok",
        user: makeAdmin({ "documents.view": true, "documents.update": true }),
      });
      vi.stubGlobal("fetch", createFetchRouter({ documents: SAMPLE_DOCUMENTS }));

      render(
        <MemoryRouter>
          <DocumentsPage />
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByText("Master Agreement")).toBeInTheDocument();
      });
      expect(screen.getByText("Make Private")).toBeInTheDocument();
      expect(screen.queryByText("Upload Document")).toBeNull();
      expect(screen.queryByTestId("delete-doc-201")).toBeNull();
    });

    it("DocumentsPage: documents.restore without documents.view renders Recycle Bin & Restore without fetching active documents", async () => {
      setAuth({
        token: "tok",
        user: makeAdmin({ "documents.restore": true }),
      });
      const fetchMock = createFetchRouter({
        documents: SAMPLE_DOCUMENTS,
        deletedDocuments: SAMPLE_DELETED_DOCUMENTS,
      });
      vi.stubGlobal("fetch", fetchMock);

      render(
        <MemoryRouter>
          <DocumentsPage />
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByTestId("tab-recycle-bin")).toBeInTheDocument();
      });

      expect(screen.getByTestId("documents-view-restricted")).toBeInTheDocument();
      expect(
        fetchMock.mock.calls.some(
          ([u]) => String(u).includes("/documents/") && !String(u).includes("/documents/deleted/"),
        ),
      ).toBe(false);

      fireEvent.mouseDown(screen.getByTestId("tab-recycle-bin"));
      fireEvent.click(screen.getByTestId("tab-recycle-bin"));

      await waitFor(() => {
        expect(screen.getByText("Deleted Contract")).toBeInTheDocument();
      });
      expect(screen.getByTestId("restore-doc-203")).toBeInTheDocument();
      expect(screen.queryByTestId("permanent-delete-doc-203")).toBeNull();
    });

    it("DocumentsPage & ProjectDocumentsTab: zero Documents permissions blocks all document fetches", async () => {
      setAuth({ token: "tok", user: makeAdmin({}) });
      const fetchMock = createFetchRouter({ documents: SAMPLE_DOCUMENTS });
      vi.stubGlobal("fetch", fetchMock);

      const { unmount } = render(
        <MemoryRouter>
          <DocumentsPage />
        </MemoryRouter>,
      );
      expect(screen.getByTestId("documents-restricted-state")).toBeInTheDocument();
      expect(fetchMock).not.toHaveBeenCalled();
      unmount();

      render(
        <MemoryRouter>
          <ProjectDocumentsTab projectId={7} />
        </MemoryRouter>,
      );
      expect(screen.getByTestId("project-documents-restricted")).toBeInTheDocument();
      expect(fetchMock).not.toHaveBeenCalled();
    });

    it("SiteProgressPage: gates photo view, upload, caption edit, and delete on documents.* permissions while preserving Client read-only photos", async () => {
      // Admin with site_progress.view=true ONLY (documents.* false) -> no getSitePhotos call
      setAuth({
        token: "tok",
        user: makeAdmin({ "projects.view": true, "site_progress.view": true }),
      });
      const fetchNoDoc = createFetchRouter({ sitePhotos: SAMPLE_PHOTOS });
      vi.stubGlobal("fetch", fetchNoDoc);

      const { unmount } = render(
        <MemoryRouter initialEntries={["/app/site-progress?projectId=7&tab=photos"]}>
          <SiteProgressPage />
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByTestId("site-photos-restricted")).toBeInTheDocument();
      });
      expect(screen.queryByText("Upload Photo")).toBeNull();
      expect(fetchNoDoc.mock.calls.some(([u]) => String(u).includes("/documents/"))).toBe(false);
      unmount();

      // Admin with documents.view=true only -> sees photos, no upload/edit/delete photo controls
      setAuth({
        token: "tok",
        user: makeAdmin({ "projects.view": true, "documents.view": true }),
      });
      vi.stubGlobal("fetch", createFetchRouter({ sitePhotos: SAMPLE_PHOTOS }));

      const { unmount: unmountView } = render(
        <MemoryRouter initialEntries={["/app/site-progress?projectId=7&tab=photos"]}>
          <SiteProgressPage />
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByText("Slab Pouring Day 1")).toBeInTheDocument();
      });
      expect(screen.queryByText("Upload Photo")).toBeNull();
      expect(screen.queryByTestId("edit-photo-301-btn")).toBeNull();
      expect(screen.queryByTestId("delete-photo-301-btn")).toBeNull();
      unmountView();

      // Admin with documents.view + upload + update + delete -> sees Upload Photo, Edit Caption, and Delete Photo
      setAuth({
        token: "tok",
        user: makeAdmin({
          "projects.view": true,
          "documents.view": true,
          "documents.upload": true,
          "documents.update": true,
          "documents.delete": true,
        }),
      });
      vi.stubGlobal("fetch", createFetchRouter({ sitePhotos: SAMPLE_PHOTOS }));

      const { unmount: unmountManage } = render(
        <MemoryRouter initialEntries={["/app/site-progress?projectId=7&tab=photos"]}>
          <SiteProgressPage />
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByText("Slab Pouring Day 1")).toBeInTheDocument();
      });
      expect(screen.getByText("Upload Photo")).toBeInTheDocument();
      expect(screen.getByTestId("edit-photo-301-btn")).toBeInTheDocument();
      expect(screen.getByTestId("delete-photo-301-btn")).toBeInTheDocument();
      unmountManage();

      // Client keeps read-only photo view
      setAuth({ token: "tok", user: CLIENT_USER });
      vi.stubGlobal("fetch", createFetchRouter({ sitePhotos: SAMPLE_PHOTOS }));
      render(
        <MemoryRouter initialEntries={["/app/site-progress?projectId=7&tab=photos"]}>
          <SiteProgressPage />
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByText("Slab Pouring Day 1")).toBeInTheDocument();
      });
      expect(screen.queryByText("Upload Photo")).toBeNull();
      expect(screen.queryByTestId("edit-photo-301-btn")).toBeNull();
      expect(screen.queryByTestId("delete-photo-301-btn")).toBeNull();
    });

    it("DocumentUploadDialog: blocks direct submission and lookup fetch when documents.upload is false", () => {
      setAuth({ token: "tok", user: makeAdmin({ "documents.view": true }) });
      const fetchMock = createFetchRouter();
      vi.stubGlobal("fetch", fetchMock);

      render(
        <MemoryRouter>
          <DocumentUploadDialog open={true} onOpenChange={vi.fn()} projectId={7} />
        </MemoryRouter>,
      );

      const form = document.querySelector(".document-upload-dialog__form");
      fireEvent.submit(form);

      expect(fetchMock).not.toHaveBeenCalled();
    });
  });

  // ── 3. Finance Report Visibility & Upload Rules (F2-M3-03) ──────────────
  describe("Finance report document rules (F2-M3-03)", () => {
    it("hides report documents in DocumentsPage and ProjectDocumentsTab when finance.view=false while preserving non-report docs", async () => {
      setAuth({
        token: "tok",
        user: makeAdmin(makeAllAdminRestrictions({ "finance.view": false })),
      });
      vi.stubGlobal(
        "fetch",
        createFetchRouter({
          documents: SAMPLE_DOCUMENTS,
          deletedDocuments: SAMPLE_DELETED_DOCUMENTS,
        }),
      );

      const { unmount } = render(
        <MemoryRouter>
          <DocumentsPage />
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByText("Master Agreement")).toBeInTheDocument();
      });
      expect(screen.queryByText("Q3 Financial Report")).toBeNull();

      fireEvent.mouseDown(screen.getByTestId("tab-recycle-bin"));
      fireEvent.click(screen.getByTestId("tab-recycle-bin"));
      await waitFor(() => {
        expect(screen.getByText("Deleted Contract")).toBeInTheDocument();
      });
      expect(screen.queryByText("Deleted P&L Report")).toBeNull();
      unmount();

      render(
        <MemoryRouter>
          <ProjectDocumentsTab projectId={7} />
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByText("Master Agreement")).toBeInTheDocument();
      });
      expect(screen.queryByText("Q3 Financial Report")).toBeNull();
    });

    it("shows report documents and Report upload option only when finance.view=true (or Founder)", async () => {
      // Admin without finance.view cannot see "Report" option in DocumentUploadDialog
      setAuth({
        token: "tok",
        user: makeAdmin({ "documents.view": true, "documents.upload": true, "finance.view": false }),
      });
      vi.stubGlobal("fetch", createFetchRouter());

      const { unmount } = render(
        <MemoryRouter>
          <DocumentUploadDialog open={true} onOpenChange={vi.fn()} projectId={7} defaultType="report" />
        </MemoryRouter>,
      );

      expect(screen.queryByRole("option", { name: "Report" })).toBeNull();
      unmount();

      // Admin WITH finance.view + documents.view + documents.upload sees Report doc and Report option
      setAuth({
        token: "tok",
        user: makeAdmin({ "documents.view": true, "documents.upload": true, "finance.view": true }),
      });
      vi.stubGlobal("fetch", createFetchRouter({ documents: SAMPLE_DOCUMENTS }));

      const { unmount: unmountDocs } = render(
        <MemoryRouter>
          <DocumentsPage />
        </MemoryRouter>,
      );
      await waitFor(() => {
        expect(screen.getByText("Q3 Financial Report")).toBeInTheDocument();
      });
      unmountDocs();

      render(
        <MemoryRouter>
          <DocumentUploadDialog open={true} onOpenChange={vi.fn()} projectId={7} />
        </MemoryRouter>,
      );
      expect(screen.getByRole("option", { name: "Report" })).toBeInTheDocument();
    });
  });

  // ── 4. Permanent Delete Actor Guard Parity (F2-M3-04) ───────────────────
  describe("Permanent delete Founder-only parity (F2-M3-04)", () => {
    it("permanentDeleteDocumentRecord enforces Founder-only at service layer with zero fetch on denial", async () => {
      const fetchMock = createFetchRouter();
      vi.stubGlobal("fetch", fetchMock);

      // Founder #1 succeeds
      await expect(
        permanentDeleteDocumentRecord(203, { actor: makeFounder(1) }),
      ).resolves.toBeTruthy();

      // Founder #2 succeeds
      await expect(
        permanentDeleteDocumentRecord(203, { actor: makeFounder(2) }),
      ).resolves.toBeTruthy();

      expect(fetchMock).toHaveBeenCalledTimes(2);
      fetchMock.mockClear();

      // Admin (even with all 56 permissions), Client, deprecated CO_FOUNDER, and null fail with ApiError 403
      for (const actor of [
        makeAdmin(makeAllAdminRestrictions()),
        CLIENT_USER,
        DEPRECATED_CO_FOUNDER,
        null,
      ]) {
        await expect(permanentDeleteDocumentRecord(203, { actor })).rejects.toMatchObject({
          name: "ApiError",
          status: 403,
          message: "Only Founder accounts can permanently delete documents.",
        });
      }
      expect(fetchMock).not.toHaveBeenCalled();

      // Missing actor falls back to getAuthUser(); Admin session fails closed
      setAuth({ token: "tok", user: makeAdmin(makeAllAdminRestrictions()) });
      await expect(permanentDeleteDocumentRecord(203)).rejects.toBeInstanceOf(ApiError);
      expect(fetchMock).not.toHaveBeenCalled();
    });

    it("DocumentsPage & DesignFolderPage: Founder triggers permanent delete while full Admin has no permanent-delete UI", async () => {
      // Full Admin -> zero permanent delete controls
      setAuth({ token: "tok", user: makeAdmin(makeAllAdminRestrictions()) });
      vi.stubGlobal(
        "fetch",
        createFetchRouter({
          designs: SAMPLE_DESIGNS,
          deletedDesigns: SAMPLE_DELETED_DESIGNS,
          documents: SAMPLE_DOCUMENTS,
          deletedDocuments: SAMPLE_DELETED_DOCUMENTS,
        }),
      );

      const { unmount: unmountAdminDocs } = render(
        <MemoryRouter>
          <DocumentsPage />
        </MemoryRouter>,
      );
      await waitFor(() => expect(screen.getByTestId("tab-recycle-bin")).toBeInTheDocument());
      fireEvent.mouseDown(screen.getByTestId("tab-recycle-bin"));
      fireEvent.click(screen.getByTestId("tab-recycle-bin"));
      await waitFor(() => expect(screen.getByText("Deleted Contract")).toBeInTheDocument());
      expect(screen.queryByTestId("permanent-delete-doc-203")).toBeNull();
      unmountAdminDocs();

      // Founder -> permanent delete flow succeeds on DocumentsPage and DesignFolderPage
      setAuth({ token: "tok", user: makeFounder(1) });
      const fetchFounder = createFetchRouter({
        designs: SAMPLE_DESIGNS,
        deletedDesigns: SAMPLE_DELETED_DESIGNS,
        documents: SAMPLE_DOCUMENTS,
        deletedDocuments: SAMPLE_DELETED_DOCUMENTS,
      });
      vi.stubGlobal("fetch", fetchFounder);

      const { unmount: unmountFounderDocs } = render(
        <MemoryRouter>
          <DocumentsPage />
        </MemoryRouter>,
      );
      await waitFor(() => expect(screen.getByTestId("tab-recycle-bin")).toBeInTheDocument());
      fireEvent.mouseDown(screen.getByTestId("tab-recycle-bin"));
      fireEvent.click(screen.getByTestId("tab-recycle-bin"));
      await waitFor(() => expect(screen.getByTestId("permanent-delete-doc-203")).toBeInTheDocument());
      fireEvent.click(screen.getByTestId("permanent-delete-doc-203"));
      await waitFor(() => expect(screen.getByTestId("confirm-permanent-delete-btn")).toBeInTheDocument());
      fireEvent.click(screen.getByTestId("confirm-permanent-delete-btn"));
      await waitFor(() => {
        expect(
          fetchFounder.mock.calls.some(
            ([u, opts]) => String(u).includes("/documents/203/permanent/") && opts?.method === "DELETE",
          ),
        ).toBe(true);
      });
      unmountFounderDocs();

      render(
        <MemoryRouter initialEntries={["/app/projects/7/designs/floor_plan"]}>
          <Routes>
            <Route path="/app/projects/:projectId/designs/:folderId" element={<DesignFolderPage />} />
          </Routes>
        </MemoryRouter>,
      );
      await waitFor(() => expect(screen.getByTestId("tab-mode-recycle-bin")).toBeInTheDocument());
      fireEvent.mouseDown(screen.getByTestId("tab-mode-recycle-bin"));
      fireEvent.click(screen.getByTestId("tab-mode-recycle-bin"));
      await waitFor(() => expect(screen.getByTestId("permanent-delete-btn-102")).toBeInTheDocument());
      fireEvent.click(screen.getByTestId("permanent-delete-btn-102"));
      await waitFor(() => expect(screen.getByTestId("confirm-permanent-delete-btn")).toBeInTheDocument());
      fireEvent.click(screen.getByTestId("confirm-permanent-delete-btn"));
      await waitFor(() => {
        expect(
          fetchFounder.mock.calls.some(
            ([u, opts]) => String(u).includes("/designs/102/permanent/") && opts?.method === "DELETE",
          ),
        ).toBe(true);
      });
    });
  });
});
