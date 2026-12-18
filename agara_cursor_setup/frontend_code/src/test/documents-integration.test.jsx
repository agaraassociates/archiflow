import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router-dom";
import { toast } from "sonner";
import { clearAuth, setAuth } from "@/lib/auth/session";
import {
  createDocument,
  getDeletedDocuments,
  getDocumentById,
  getDocuments,
  getSitePhotos,
} from "@/lib/api";
import {
  fetchDeletedDocuments,
  fetchDocuments,
  fetchDocumentsForProject,
  fetchSitePhotos,
  uploadDocument,
} from "@/services/documentsService";
import { DocumentUploadDialog } from "@/components/organisms/document-upload-dialog";
import { ProjectDocumentsTab } from "@/components/organisms/project-tab-panels";
import { ProjectCreationWizard } from "@/components/organisms/project-creation-wizard";
import { ProjectDetailPage } from "@/pages/ProjectDetailPage";

const FOUNDER_USER = {
  id: 1,
  email: "founder@agara.test",
  firstName: "Adarsh",
  lastName: "P",
  name: "Adarsh P",
  role: "founder",
  rawRole: "founder",
  founderSlot: 1,
  isActive: true,
  restrictions: {},
};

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

function LocationProbe() {
  const loc = useLocation();
  return <div data-testid="location-probe">{loc.pathname}</div>;
}

function makeDocRecords(prefix, start, count, extra = {}) {
  return Array.from({ length: count }, (_, idx) => {
    const id = start + idx;
    return {
      id,
      projectId: extra.projectId ?? 7,
      projectName: "Villa Seven",
      clientId: extra.clientId ?? 5,
      name: `${prefix} ${id}`,
      type: extra.type ?? "general",
      status: "active",
      isInternal: extra.isInternal ?? true,
      updatedAt: "2026-10-01T10:00:00Z",
      fileUrl: `https://cdn.example.com/${prefix}-${id}.pdf`,
      fileAvailable: true,
    };
  });
}

describe("F2-M2 Documents Integration Remediation", () => {
  beforeEach(() => {
    clearAuth();
    vi.restoreAllMocks();
    setAuth({ token: "tok", user: FOUNDER_USER });
  });

  // ── 1–6: Upload reliability ─────────────────────────────────────────────
  it("uploadDocument() propagates network errors without document-store fallback or synthetic IDs", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    const validFile = new File(["pdf-bytes"], "contract.pdf", { type: "application/pdf" });

    await expect(
      uploadDocument({ name: "Contract", type: "contract", clientId: 5, file: validFile }),
    ).rejects.toThrow();

    await expect(fetchDocuments()).rejects.toThrow();
    await expect(fetchDeletedDocuments()).rejects.toThrow();
    await expect(fetchDocumentsForProject(7)).rejects.toThrow();
  });

  it("createDocument() rejects absent or invalid files locally with ApiError(400) and never uploads a dummy Blob", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    await expect(
      createDocument({ name: "No File Doc", type: "general", clientId: 5 }),
    ).rejects.toMatchObject({
      name: "ApiError",
      status: 400,
      message: "Please select a file to upload.",
    });

    const emptyFile = new File([], "empty.pdf", { type: "application/pdf" });
    await expect(
      createDocument({ name: "Empty File Doc", type: "general", clientId: 5, file: emptyFile }),
    ).rejects.toMatchObject({
      name: "ApiError",
      status: 400,
      message: "Please select a file to upload.",
    });

    const badFd = new FormData();
    badFd.append("name", "Form Without File");
    await expect(createDocument(badFd)).rejects.toMatchObject({
      name: "ApiError",
      status: 400,
      message: "Please select a file to upload.",
    });

    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("DocumentUploadDialog keeps modal open, preserves form inputs, and does not show success on failed upload", async () => {
    const onOpenChange = vi.fn();
    const onUploaded = vi.fn();
    const successSpy = vi.spyOn(toast, "success").mockImplementation(() => {});
    const errorSpy = vi.spyOn(toast, "error").mockImplementation(() => {});

    vi.stubGlobal(
      "fetch",
      vi.fn((url, options = {}) => {
        const method = (options.method || "GET").toUpperCase();
        if (String(url).includes("/api/clients/")) {
          return Promise.resolve(new Response(JSON.stringify({ success: true, data: [{ id: 5, name: "Acme Corp" }] }), { status: 200 }));
        }
        if (String(url).includes("/api/projects/")) {
          return Promise.resolve(new Response(JSON.stringify({ success: true, data: [{ id: 7, name: "Villa Seven", clientId: 5 }] }), { status: 200 }));
        }
        if (method === "POST" && String(url).includes("/api/documents/")) {
          return Promise.reject(new TypeError("Network offline"));
        }
        return Promise.resolve(new Response(JSON.stringify({ success: true, data: [] }), { status: 200 }));
      }),
    );

    render(<DocumentUploadDialog open={true} onOpenChange={onOpenChange} onUploaded={onUploaded} />);

    await waitFor(() => expect(screen.getByRole("option", { name: "Acme Corp" })).toBeInTheDocument());
    const clientSelect = screen.getByRole("option", { name: "Acme Corp" }).closest("select");
    fireEvent.change(clientSelect, { target: { value: "5" } });

    const fileInput = document.querySelector('input[type="file"]');
    const pdf = new File(["real-pdf"], "scope-packet.pdf", { type: "application/pdf" });
    fireEvent.change(fileInput, { target: { files: [pdf] } });

    const nameInput = screen.getByLabelText(/Document Name/i);
    fireEvent.change(nameInput, { target: { value: "Final Contract" } });

    fireEvent.submit(document.querySelector(".document-upload-dialog__form"));

    await waitFor(() => {
      expect(errorSpy).toHaveBeenCalled();
    });
    expect(await screen.findByRole("alert")).toHaveTextContent(/Unable to reach the server|Network offline|Failed/i);
    expect(successSpy).not.toHaveBeenCalled();
    expect(onUploaded).not.toHaveBeenCalled();
    expect(onOpenChange).not.toHaveBeenCalledWith(false);
    expect(nameInput.value).toBe("Final Contract");
  });

  // ── 7–10: Honest UI Error States & getDocumentById ───────────────────────
  it("ProjectDocumentsTab distinguishes API errors (with Retry) from legitimate empty responses", async () => {
    let shouldFail = true;
    const fetchMock = vi.fn(() => {
      if (shouldFail) {
        return Promise.resolve(new Response(JSON.stringify({ detail: "Backend unavailable" }), { status: 500 }));
      }
      return Promise.resolve(new Response(JSON.stringify({ success: true, count: 0, next: null, data: [] }), { status: 200 }));
    });
    vi.stubGlobal("fetch", fetchMock);

    render(
      <MemoryRouter>
        <ProjectDocumentsTab projectId={7} />
      </MemoryRouter>,
    );

    expect(await screen.findByTestId("project-documents-error")).toBeInTheDocument();
    expect(screen.queryByText(/No documents uploaded\./i)).not.toBeInTheDocument();

    shouldFail = false;
    fireEvent.click(screen.getByTestId("retry-project-documents-btn"));

    expect(await screen.findByText(/No documents uploaded\./i)).toBeInTheDocument();
    expect(screen.queryByTestId("project-documents-error")).not.toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("DocumentUploadDialog surfaces lookup errors and retries via real API calls", async () => {
    let failLookup = true;
    const fetchMock = vi.fn((url) => {
      if (failLookup) {
        return Promise.reject(new TypeError("Failed to fetch lookups"));
      }
      if (String(url).includes("/api/clients/")) {
        return Promise.resolve(new Response(JSON.stringify({ success: true, data: [{ id: 5, name: "Acme Corp" }] }), { status: 200 }));
      }
      return Promise.resolve(new Response(JSON.stringify({ success: true, data: [{ id: 7, name: "Villa Seven", clientId: 5 }] }), { status: 200 }));
    });
    vi.stubGlobal("fetch", fetchMock);

    render(<DocumentUploadDialog open={true} onOpenChange={vi.fn()} />);

    expect(await screen.findByTestId("document-upload-lookup-error")).toBeInTheDocument();
    failLookup = false;
    fireEvent.click(screen.getByTestId("retry-document-lookup-btn"));

    await waitFor(() => {
      expect(screen.queryByTestId("document-upload-lookup-error")).not.toBeInTheDocument();
    });
    expect(screen.getByRole("option", { name: "Acme Corp" })).toBeInTheDocument();
  });

  it("getDocumentById() propagates numeric 404 directly without fallback scan, and preserves errors on non-numeric lookup", async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: "Not found" }), { status: 404 }));
    vi.stubGlobal("fetch", fetchMock);

    await expect(getDocumentById(999)).rejects.toMatchObject({ status: 404 });
    expect(fetchMock).toHaveBeenCalledTimes(1);

    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Network error")));
    await expect(getDocumentById("slug-doc")).rejects.toMatchObject({
      name: "ApiError",
      message: expect.stringMatching(/Unable to reach the server/i),
    });
  });

  // ── 11–18: Construction Agreement upload sequence & validation ──────────
  async function fillWizardThroughStep3({ fileToUpload = null, useTemplate = false, agreementNum = "AGR-2026-01" } = {}) {
    fireEvent.change(screen.getByLabelText(/Project Name/i), { target: { value: "Skyline Heights" } });
    fireEvent.click(screen.getByRole("button", { name: /Add new client/i }));
    fireEvent.change(screen.getByPlaceholderText(/Client or company name/i), { target: { value: "Meera Holdings" } });
    fireEvent.change(screen.getByLabelText(/Site Address/i), { target: { value: "Road No 12, Hyderabad" } });
    fireEvent.click(screen.getByRole("button", { name: /Continue/i }));

    fireEvent.click(await screen.findByText("Construction"));
    fireEvent.click(screen.getByRole("button", { name: /Continue/i }));

    fireEvent.click(await screen.findByText("Basic"));
    if (agreementNum) {
      fireEvent.change(screen.getByLabelText(/Agreement Number/i), { target: { value: agreementNum } });
    }
    if (useTemplate) {
      fireEvent.click(screen.getByRole("button", { name: /Use Company Template/i }));
    }
    if (fileToUpload) {
      const input = screen.getByTestId("agreement-file-input");
      fireEvent.change(input, { target: { files: [fileToUpload] } });
    }
  }

  it("uploads construction agreement via POST /api/documents/ after POST /api/projects/ using new projectId and type 'agreement'", async () => {
    const callOrder = [];
    let capturedDocFormData = null;
    const successSpy = vi.spyOn(toast, "success").mockImplementation(() => {});

    vi.stubGlobal(
      "fetch",
      vi.fn((url, options = {}) => {
        const method = (options.method || "GET").toUpperCase();
        if (method === "POST" && String(url).includes("/api/projects/")) {
          callOrder.push("createProject");
          return Promise.resolve(
            new Response(JSON.stringify({ success: true, data: { id: 42, clientId: 19, name: "Skyline Heights" } }), { status: 201 }),
          );
        }
        if (method === "POST" && String(url).includes("/api/documents/")) {
          callOrder.push("uploadDocument");
          capturedDocFormData = options.body;
          return Promise.resolve(
            new Response(
              JSON.stringify({
                success: true,
                document: { id: 88, projectId: 42, clientId: 19, name: "agreement.pdf", type: "agreement", status: "active" },
              }),
              { status: 201 },
            ),
          );
        }
        return Promise.resolve(new Response(JSON.stringify({ success: true, data: [] }), { status: 200 }));
      }),
    );

    render(
      <MemoryRouter initialEntries={["/app/projects/new"]}>
        <Routes>
          <Route path="/app/projects/new" element={<ProjectCreationWizard />} />
          <Route path="/app/projects/:id" element={<LocationProbe />} />
        </Routes>
      </MemoryRouter>,
    );

    const agreementFile = new File(["signed-agreement-pdf"], "signed-agreement.pdf", { type: "application/pdf" });
    await fillWizardThroughStep3({ fileToUpload: agreementFile });
    fireEvent.click(screen.getByRole("button", { name: /Continue/i }));

    fireEvent.click(await screen.findByRole("checkbox"));
    fireEvent.click(screen.getByRole("button", { name: /Create Project/i }));

    await waitFor(() => {
      expect(screen.getByTestId("location-probe")).toHaveTextContent("/app/projects/42");
    });

    expect(callOrder).toEqual(["createProject", "uploadDocument"]);
    expect(capturedDocFormData).toBeInstanceOf(FormData);
    expect(capturedDocFormData.get("project_id")).toBe("42");
    expect(capturedDocFormData.get("client_id")).toBe("19");
    expect(capturedDocFormData.get("document_type")).toBe("agreement");
    expect(capturedDocFormData.get("file")).toBe(agreementFile);
    expect(successSpy).toHaveBeenCalledWith("Project created and construction agreement uploaded.");
  });

  it("does not upload an agreement document when company template is used without a file", async () => {
    const docPostSpy = vi.fn();
    vi.stubGlobal(
      "fetch",
      vi.fn((url, options = {}) => {
        const method = (options.method || "GET").toUpperCase();
        if (method === "POST" && String(url).includes("/api/projects/")) {
          return Promise.resolve(new Response(JSON.stringify({ success: true, data: { id: 43, clientId: 19 } }), { status: 201 }));
        }
        if (method === "POST" && String(url).includes("/api/documents/")) {
          docPostSpy();
        }
        return Promise.resolve(new Response(JSON.stringify({ success: true, data: [] }), { status: 200 }));
      }),
    );

    render(
      <MemoryRouter initialEntries={["/app/projects/new"]}>
        <Routes>
          <Route path="/app/projects/new" element={<ProjectCreationWizard />} />
          <Route path="/app/projects/:id" element={<LocationProbe />} />
        </Routes>
      </MemoryRouter>,
    );

    await fillWizardThroughStep3({ useTemplate: true });
    fireEvent.click(screen.getByRole("button", { name: /Continue/i }));
    fireEvent.click(await screen.findByRole("checkbox"));
    fireEvent.click(screen.getByRole("button", { name: /Create Project/i }));

    await waitFor(() => {
      expect(screen.getByTestId("location-probe")).toHaveTextContent("/app/projects/43");
    });
    expect(docPostSpy).not.toHaveBeenCalled();
  });

  it("prevents agreement upload and navigation when project creation fails", async () => {
    const docPostSpy = vi.fn();
    const errorSpy = vi.spyOn(toast, "error").mockImplementation(() => {});
    vi.stubGlobal(
      "fetch",
      vi.fn((url, options = {}) => {
        const method = (options.method || "GET").toUpperCase();
        if (method === "POST" && String(url).includes("/api/projects/")) {
          return Promise.resolve(new Response(JSON.stringify({ detail: "Project creation failed" }), { status: 400 }));
        }
        if (method === "POST" && String(url).includes("/api/documents/")) {
          docPostSpy();
        }
        return Promise.resolve(new Response(JSON.stringify({ success: true, data: [] }), { status: 200 }));
      }),
    );

    render(
      <MemoryRouter initialEntries={["/app/projects/new"]}>
        <Routes>
          <Route path="/app/projects/new" element={<><ProjectCreationWizard /><LocationProbe /></>} />
          <Route path="/app/projects/:id" element={<LocationProbe />} />
        </Routes>
      </MemoryRouter>,
    );

    const agreementFile = new File(["pdf"], "agreement.pdf", { type: "application/pdf" });
    await fillWizardThroughStep3({ fileToUpload: agreementFile });
    fireEvent.click(screen.getByRole("button", { name: /Continue/i }));
    fireEvent.click(await screen.findByRole("checkbox"));
    fireEvent.click(screen.getByRole("button", { name: /Create Project/i }));

    await waitFor(() => {
      expect(errorSpy).toHaveBeenCalled();
    });
    expect(docPostSpy).not.toHaveBeenCalled();
    expect(screen.getByTestId("location-probe")).toHaveTextContent("/app/projects/new");
  });

  it("handles two-step partial failure cleanly when project succeeds but agreement upload fails", async () => {
    let projectCreateCalls = 0;
    const warnSpy = vi.spyOn(toast, "warning").mockImplementation(() => {});
    const successSpy = vi.spyOn(toast, "success").mockImplementation(() => {});

    vi.stubGlobal(
      "fetch",
      vi.fn((url, options = {}) => {
        const method = (options.method || "GET").toUpperCase();
        if (method === "POST" && String(url).includes("/api/projects/")) {
          projectCreateCalls += 1;
          return Promise.resolve(new Response(JSON.stringify({ success: true, data: { id: 44, clientId: 19 } }), { status: 201 }));
        }
        if (method === "POST" && String(url).includes("/api/documents/")) {
          return Promise.resolve(new Response(JSON.stringify({ detail: "Cloudinary error" }), { status: 502 }));
        }
        return Promise.resolve(new Response(JSON.stringify({ success: true, data: [] }), { status: 200 }));
      }),
    );

    render(
      <MemoryRouter initialEntries={["/app/projects/new"]}>
        <Routes>
          <Route path="/app/projects/new" element={<ProjectCreationWizard />} />
          <Route path="/app/projects/:id" element={<LocationProbe />} />
        </Routes>
      </MemoryRouter>,
    );

    const agreementFile = new File(["pdf"], "agreement.pdf", { type: "application/pdf" });
    await fillWizardThroughStep3({ fileToUpload: agreementFile });
    fireEvent.click(screen.getByRole("button", { name: /Continue/i }));
    fireEvent.click(await screen.findByRole("checkbox"));
    fireEvent.click(screen.getByRole("button", { name: /Create Project/i }));

    await waitFor(() => {
      expect(screen.getByTestId("location-probe")).toHaveTextContent("/app/projects/44");
    });
    expect(projectCreateCalls).toBe(1);
    expect(warnSpy).toHaveBeenCalledWith(
      "Project created, but agreement upload failed. Please upload the agreement from the project's Documents tab.",
    );
    expect(successSpy).not.toHaveBeenCalled();
  });

  it("rejects invalid extension, empty file, and over-10-MB files in Step 3 agreement upload", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response(JSON.stringify({ success: true, data: [] }), { status: 200 })),
    );

    render(
      <MemoryRouter initialEntries={["/app/projects/new"]}>
        <Routes>
          <Route path="/app/projects/new" element={<ProjectCreationWizard />} />
        </Routes>
      </MemoryRouter>,
    );

    await fillWizardThroughStep3({});
    const input = screen.getByTestId("agreement-file-input");

    // 1. Invalid extension
    const exeFile = new File(["exe"], "malware.exe", { type: "application/octet-stream" });
    fireEvent.change(input, { target: { files: [exeFile] } });
    expect(await screen.findByTestId("agreement-file-error")).toHaveTextContent(/PDF, DOC, and DOCX/i);
    expect(screen.getByRole("button", { name: /Continue/i })).toBeDisabled();

    // 2. Empty file
    const zeroFile = new File([], "zero.pdf", { type: "application/pdf" });
    fireEvent.change(input, { target: { files: [zeroFile] } });
    expect(await screen.findByTestId("agreement-file-error")).toHaveTextContent(/empty/i);
    expect(screen.getByRole("button", { name: /Continue/i })).toBeDisabled();

    // 3. Over 10 MB
    const bigFile = new File(["x"], "huge.pdf", { type: "application/pdf" });
    Object.defineProperty(bigFile, "size", { value: 11 * 1024 * 1024 });
    fireEvent.change(input, { target: { files: [bigFile] } });
    expect(await screen.findByTestId("agreement-file-error")).toHaveTextContent(/10 MB/i);
    expect(screen.getByRole("button", { name: /Continue/i })).toBeDisabled();
  });

  // ── 19–21: Hardcoded Agreement display removal & real API derivation ────
  it("removes fake Agreement counts/timelines in ProjectDetailPage and derives agreement data from live Documents & project metadata", async () => {
    let documentsList = [];
    vi.stubGlobal(
      "fetch",
      vi.fn((url) => {
        if (String(url).includes("/api/projects/7/progress/")) {
          return Promise.resolve(new Response(JSON.stringify({ success: true, data: { progress: 40 } }), { status: 200 }));
        }
        if (String(url).includes("/api/projects/7/finance-summary/")) {
          return Promise.resolve(new Response(JSON.stringify({ success: true, data: {} }), { status: 200 }));
        }
        if (String(url).includes("/api/projects/7/")) {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                success: true,
                data: {
                  id: 7,
                  name: "Villa Seven",
                  clientId: 5,
                  clientName: "Acme Corp",
                  status: "planning",
                  type: "villa",
                  constructionDetails: {
                    agreementNumber: "AGR-777",
                    agreementDate: "2026-10-01",
                  },
                },
              }),
              { status: 200 },
            ),
          );
        }
        if (String(url).includes("/api/documents/")) {
          return Promise.resolve(new Response(JSON.stringify({ success: true, count: documentsList.length, next: null, data: documentsList }), { status: 200 }));
        }
        return Promise.resolve(new Response(JSON.stringify({ success: true, data: [] }), { status: 200 }));
      }),
    );

    const { unmount } = render(
      <MemoryRouter initialEntries={["/app/projects/7?tab=documents"]}>
        <Routes>
          <Route path="/app/projects/:id" element={<ProjectDetailPage />} />
        </Routes>
      </MemoryRouter>,
    );

    // No fake Agreement count = 1 when zero agreement docs exist
    expect(await screen.findByText("Construction Agreement (0)")).toBeInTheDocument();
    expect(screen.getByText(/AGR-777/)).toBeInTheDocument();
    expect(screen.queryByText(/Agreement Uploaded/i)).not.toBeInTheDocument();
    unmount();

    // With a live uploaded agreement document
    documentsList = makeDocRecords("SignedAgreement", 500, 1, { type: "agreement", isInternal: true });
    const { unmount: unmountWithDoc } = render(
      <MemoryRouter initialEntries={["/app/projects/7?tab=documents"]}>
        <Routes>
          <Route path="/app/projects/:id" element={<ProjectDetailPage />} />
        </Routes>
      </MemoryRouter>,
    );
    expect(await screen.findByText("Construction Agreement (1)")).toBeInTheDocument();
    expect(screen.getAllByText("SignedAgreement 500").length).toBeGreaterThan(0);
    unmountWithDoc();

    // Client view never leaks internal construction metadata
    setAuth({ token: "client-tok", user: CLIENT_USER });
    documentsList = [];
    render(
      <MemoryRouter>
        <ProjectDocumentsTab projectId={7} constructionDetails={{ agreementNumber: "SECRET-AG" }} />
      </MemoryRouter>,
    );
    expect(await screen.findByText(/No documents uploaded\./i)).toBeInTheDocument();
    expect(screen.queryByText(/SECRET-AG/)).not.toBeInTheDocument();
  });

  // ── 22–29: Pagination across active, deleted, project, site photos, dedupe & loop safety ─
  it("fetches all pages for active, deleted, project documents, and site photos, deduplicates IDs, and stops safely on repeated next URLs", async () => {
    const activePage1 = makeDocRecords("Doc", 1, 20);
    const activePage2 = [
      ...makeDocRecords("Doc", 20, 1), // duplicate ID 20 across pages
      ...makeDocRecords("Doc", 21, 5),
    ];

    const deletedPage1 = makeDocRecords("Del", 101, 20);
    const deletedPage2 = makeDocRecords("Del", 121, 3);

    const photoPage1 = makeDocRecords("Photo", 201, 20, { type: "site_photo" });
    const photoPage2 = makeDocRecords("Photo", 221, 2, { type: "site_photo" });

    const seenUrls = [];
    vi.stubGlobal(
      "fetch",
      vi.fn((url) => {
        const u = String(url);
        seenUrls.push(u);
        if (u.includes("/api/documents/deleted/")) {
          if (u.includes("page=2")) {
            return Promise.resolve(new Response(JSON.stringify({ success: true, count: 23, next: null, data: deletedPage2 }), { status: 200 }));
          }
          return Promise.resolve(
            new Response(
              JSON.stringify({ success: true, count: 23, next: "http://localhost:8000/api/documents/deleted/?project_id=7&page=2", data: deletedPage1 }),
              { status: 200 },
            ),
          );
        }
        if (u.includes("document_type=site_photo")) {
          if (u.includes("page=2")) {
            return Promise.resolve(new Response(JSON.stringify({ success: true, count: 22, next: null, data: photoPage2 }), { status: 200 }));
          }
          return Promise.resolve(
            new Response(
              JSON.stringify({
                success: true,
                count: 22,
                next: "http://localhost:8000/api/documents/?project_id=7&document_type=site_photo&page=2",
                data: photoPage1,
              }),
              { status: 200 },
            ),
          );
        }
        if (u.includes("/api/documents/")) {
          if (u.includes("page=2")) {
            return Promise.resolve(new Response(JSON.stringify({ success: true, count: 25, next: null, data: activePage2 }), { status: 200 }));
          }
          return Promise.resolve(
            new Response(
              JSON.stringify({
                success: true,
                count: 25,
                next: "http://localhost:8000/api/documents/?project_id=7&status=active&page=2",
                data: activePage1,
              }),
              { status: 200 },
            ),
          );
        }
        return Promise.resolve(new Response(JSON.stringify({ success: true, data: [] }), { status: 200 }));
      }),
    );

    // 22 + 24 + 26 + 29: Active & project-specific pagination + deduplication + filter preservation
    const activeDocs = await fetchDocumentsForProject(7, { status: "active" });
    expect(activeDocs).toHaveLength(25);
    expect(activeDocs[0].id).toBe(1);
    expect(activeDocs[24].id).toBe(25);
    expect(seenUrls.some((u) => u.includes("project_id=7") && u.includes("status=active") && u.includes("page=2"))).toBe(true);

    // 23: Deleted documents fetch all pages
    const deletedDocs = await fetchDeletedDocuments({ projectId: 7 });
    expect(deletedDocs).toHaveLength(23);

    // 25: Site photos fetch all pages
    const photos = await fetchSitePhotos(7);
    expect(photos).toHaveLength(22);

    // 28: Explicit page preserves single-page behavior
    seenUrls.length = 0;
    const singlePage = await getDocuments({ projectId: 7, page: 1 });
    expect(singlePage.items).toHaveLength(20);
    expect(singlePage.next).toContain("page=2");
    expect(seenUrls).toHaveLength(1);

    // 27: Repeated next URL terminates safely
    let loopHits = 0;
    vi.stubGlobal(
      "fetch",
      vi.fn(() => {
        loopHits += 1;
        return Promise.resolve(
          new Response(
            JSON.stringify({
              success: true,
              count: 40,
              next: "http://localhost:8000/api/documents/?page=2",
              data: makeDocRecords("Loop", 1, 2),
            }),
            { status: 200 },
          ),
        );
      }),
    );

    const safeLoopRes = await getDeletedDocuments();
    const safeActiveLoopRes = await getSitePhotos(7);
    expect(loopHits).toBeLessThanOrEqual(4);
    expect(safeLoopRes.items).toHaveLength(2);
    expect(safeActiveLoopRes).toHaveLength(2);
  });
});
