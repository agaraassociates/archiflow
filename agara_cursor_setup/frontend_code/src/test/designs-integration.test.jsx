import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { toast } from "sonner";
import { clearAuth, setAuth } from "@/lib/auth/session";
import { restoreDesign, updateDesign } from "@/lib/api";
import { downloadDocumentFile, resolveDownloadFilename } from "@/lib/download";
import { DesignStudioClientView } from "@/components/organisms/design-studio-client-view";
import { DesignFolderPage } from "@/pages/DesignFolderPage";
import { DesignLibraryPage } from "@/pages/DesignLibraryPage";
import { DrawingUploadDialog } from "@/components/organisms/drawing-upload-dialog";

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

const ADMIN_VIEW_ONLY = {
  id: 12,
  email: "designer.view@agara.test",
  firstName: "Riya",
  lastName: "Sen",
  name: "Riya Sen",
  role: "admin",
  rawRole: "admin",
  founderSlot: null,
  isActive: true,
  restrictions: {
    "projects.view": true,
    "designs.view": true,
    "designs.restore": false,
    "designs.delete": false,
  },
};

const ADMIN_RESTORE = {
  id: 13,
  email: "designer.restore@agara.test",
  firstName: "Karan",
  lastName: "Mehta",
  name: "Karan Mehta",
  role: "admin",
  rawRole: "admin",
  founderSlot: null,
  isActive: true,
  restrictions: {
    "projects.view": true,
    "designs.view": true,
    "designs.restore": true,
    "designs.delete": false,
  },
};

describe("F2-M1 Designs API Envelope, Safe Loading & Mock Cleanup", () => {
  beforeEach(() => {
    clearAuth();
    vi.restoreAllMocks();
  });

  it("restoreDesign() preserves fileAvailable: false, fileStatus, fileDetail, success, data, and design", async () => {
    setAuth({ token: "tok", user: FOUNDER_USER });
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            success: true,
            data: {
              id: 55,
              projectId: 7,
              name: "Electrical Plan Rev 2",
              type: "electrical_layout",
              status: "review",
              version: "v2.0",
              isDeleted: false,
            },
            design: {
              id: 55,
              projectId: 7,
              name: "Electrical Plan Rev 2",
              type: "electrical_layout",
              status: "review",
              version: "v2.0",
              isDeleted: false,
            },
            fileAvailable: false,
            fileStatus: "missing",
            fileDetail: "Remote Cloudinary asset no longer exists.",
          }),
          { status: 200 },
        ),
      ),
    );

    const res = await restoreDesign(55);

    expect(res.success).toBe(true);
    expect(res.fileAvailable).toBe(false);
    expect(res.fileStatus).toBe("missing");
    expect(res.fileDetail).toBe("Remote Cloudinary asset no longer exists.");
    expect(res.data).toMatchObject({
      id: 55,
      name: "Electrical Plan Rev 2",
      status: "review",
      isDeleted: false,
    });
    expect(res.design).toEqual(res.data);
  });

  it("surfaces missing-file restore warning and restored design in both DesignFolderPage and DesignStudioClientView", async () => {
    setAuth({ token: "tok", user: ADMIN_RESTORE });
    const warnSpy = vi.spyOn(toast, "warning").mockImplementation(() => {});

    vi.stubGlobal(
      "fetch",
      vi.fn((url, options = {}) => {
        const method = (options.method || "GET").toUpperCase();
        if (String(url).includes("/api/projects/7/")) {
          return Promise.resolve(
            new Response(JSON.stringify({ success: true, data: { id: 7, name: "Villa Seven" } }), { status: 200 }),
          );
        }
        if (String(url).includes("/api/designs/deleted/")) {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                success: true,
                data: [
                  {
                    id: 77,
                    projectId: 7,
                    name: "Restorable Site Section",
                    design_type: "section",
                    status: "review",
                    version_label: "v1.4",
                    is_deleted: true,
                  },
                ],
              }),
              { status: 200 },
            ),
          );
        }
        if (String(url).includes("/api/designs/77/restore/") && method === "POST") {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                success: true,
                data: {
                  id: 77,
                  projectId: 7,
                  name: "Restorable Site Section",
                  design_type: "section",
                  status: "approved",
                  version_label: "v1.4-restored",
                  is_deleted: false,
                },
                fileAvailable: false,
                fileStatus: "missing",
                fileDetail: "Cloudinary asset missing for this design.",
              }),
              { status: 200 },
            ),
          );
        }
        if (String(url).includes("/api/designs/")) {
          return Promise.resolve(new Response(JSON.stringify({ success: true, data: [] }), { status: 200 }));
        }
        return Promise.resolve(new Response(JSON.stringify({ success: true, data: [] }), { status: 200 }));
      }),
    );

    // 1. DesignStudioClientView
    const { unmount } = render(
      <MemoryRouter>
        <DesignStudioClientView clientId="5" />
      </MemoryRouter>,
    );

    fireEvent.click(await screen.findByTestId("tab-recycle-bin"));
    fireEvent.click(await screen.findByTestId("restore-btn-77"));
    fireEvent.click(await screen.findByTestId("confirm-restore-btn"));

    await waitFor(() => {
      expect(warnSpy).toHaveBeenCalledWith("Cloudinary asset missing for this design.");
    });
    fireEvent.click(screen.getByTestId("tab-active-drawings"));
    expect(await screen.findByText("Restorable Site Section")).toBeInTheDocument();
    expect(screen.getByText("v1.4-restored")).toBeInTheDocument();
    unmount();

    warnSpy.mockClear();

    // 2. DesignFolderPage
    render(
      <MemoryRouter initialEntries={["/app/projects/7/designs/section"]}>
        <Routes>
          <Route path="/app/projects/:projectId/designs/:folderId" element={<DesignFolderPage />} />
        </Routes>
      </MemoryRouter>,
    );

    const recycleTab = await screen.findByTestId("tab-mode-recycle-bin");
    fireEvent.mouseDown(recycleTab, { button: 0 });
    fireEvent.click(recycleTab);
    fireEvent.click(await screen.findByTestId("restore-btn-77"));
    fireEvent.click(await screen.findByTestId("confirm-restore-btn"));

    await waitFor(() => {
      expect(warnSpy).toHaveBeenCalledWith("Cloudinary asset missing for this design.");
    });
    const activeTab = screen.getByTestId("tab-mode-active");
    fireEvent.mouseDown(activeTab, { button: 0 });
    fireEvent.click(activeTab);
    expect(await screen.findByText("Restorable Site Section")).toBeInTheDocument();
  });

  it("allows view-only Admin (without designs.restore or designs.delete) to load active Designs without requesting deleted endpoint", async () => {
    setAuth({ token: "tok", user: ADMIN_VIEW_ONLY });
    const fetchMock = vi.fn((url) => {
      if (String(url).includes("/api/projects/9/")) {
        return Promise.resolve(
          new Response(JSON.stringify({ success: true, data: { id: 9, name: "Project Nine" } }), { status: 200 }),
        );
      }
      if (String(url).includes("/api/designs/deleted/")) {
        return Promise.resolve(new Response(JSON.stringify({ detail: "Forbidden" }), { status: 403 }));
      }
      if (String(url).includes("/api/designs/")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              success: true,
              data: [
                {
                  id: 301,
                  projectId: 9,
                  name: "Active Concept Elevation",
                  design_type: "elevation",
                  status: "draft",
                  version_label: "v1.0",
                },
              ],
            }),
            { status: 200 },
          ),
        );
      }
      return Promise.resolve(new Response(JSON.stringify({ success: true, data: [] }), { status: 200 }));
    });
    vi.stubGlobal("fetch", fetchMock);

    const { unmount } = render(
      <MemoryRouter>
        <DesignStudioClientView clientId="4" />
      </MemoryRouter>,
    );

    expect(await screen.findByText("Active Concept Elevation")).toBeInTheDocument();
    expect(screen.queryByTestId("tab-recycle-bin")).not.toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([u]) => String(u).includes("/api/designs/deleted/"))).toBe(false);
    unmount();

    render(
      <MemoryRouter initialEntries={["/app/projects/9/designs/elevation"]}>
        <Routes>
          <Route path="/app/projects/:projectId/designs/:folderId" element={<DesignFolderPage />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByText("Active Concept Elevation")).toBeInTheDocument();
    expect(screen.queryByTestId("tab-mode-recycle-bin")).not.toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([u]) => String(u).includes("/api/designs/deleted/"))).toBe(false);
  });

  it("does not break active Designs when /api/designs/deleted/ returns 403", async () => {
    setAuth({ token: "tok", user: ADMIN_RESTORE });
    vi.stubGlobal(
      "fetch",
      vi.fn((url) => {
        if (String(url).includes("/api/projects/9/")) {
          return Promise.resolve(
            new Response(JSON.stringify({ success: true, data: { id: 9, name: "Project Nine" } }), { status: 200 }),
          );
        }
        if (String(url).includes("/api/designs/deleted/")) {
          return Promise.resolve(new Response(JSON.stringify({ detail: "Permission denied." }), { status: 403 }));
        }
        if (String(url).includes("/api/designs/")) {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                success: true,
                data: [
                  {
                    id: 302,
                    projectId: 9,
                    name: "Surviving Floor Plan",
                    design_type: "floor_plan",
                    status: "approved",
                    version_label: "v2.0",
                  },
                ],
              }),
              { status: 200 },
            ),
          );
        }
        return Promise.resolve(new Response(JSON.stringify({ success: true, data: [] }), { status: 200 }));
      }),
    );

    const { unmount } = render(
      <MemoryRouter>
        <DesignStudioClientView clientId="5" />
      </MemoryRouter>,
    );

    expect(await screen.findByText("Surviving Floor Plan")).toBeInTheDocument();
    expect(screen.queryByTestId("designs-error-state")).not.toBeInTheDocument();
    unmount();

    render(
      <MemoryRouter initialEntries={["/app/projects/9/designs/floor_plan"]}>
        <Routes>
          <Route path="/app/projects/:projectId/designs/:folderId" element={<DesignFolderPage />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByText("Surviving Floor Plan")).toBeInTheDocument();
    expect(screen.queryByTestId("design-folder-error-state")).not.toBeInTheDocument();
  });

  it("does not fall back to mock drawings or mock projects when Designs or Projects API calls fail", async () => {
    setAuth({ token: "tok", user: FOUNDER_USER });
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: "Server error" }), { status: 500 })),
    );

    const { unmount } = render(
      <MemoryRouter>
        <DesignStudioClientView clientId="proj-skyline-villa" />
      </MemoryRouter>,
    );

    expect(await screen.findByTestId("designs-error-state")).toBeInTheDocument();
    expect(screen.queryByText("Ground Floor Plan")).not.toBeInTheDocument();
    unmount();

    render(<DrawingUploadDialog open={true} onOpenChange={vi.fn()} clientId="client-mehta" />);

    expect(await screen.findByTestId("drawing-upload-projects-error")).toBeInTheDocument();
    expect(screen.queryByRole("option", { name: "Skyline Villa" })).not.toBeInTheDocument();
  });

  it("surfaces download failures without silently opening failed or invalid URLs as successful downloads", async () => {
    const errorSpy = vi.spyOn(toast, "error").mockImplementation(() => {});
    const successSpy = vi.spyOn(toast, "success").mockImplementation(() => {});

    // 1. Invalid URL (javascript:)
    const invalidOk = await downloadDocumentFile(
      { name: "Bad Link", fileUrl: "javascript:alert(1)" },
      { fallbackName: "design" },
    );
    expect(invalidOk).toBe(false);
    expect(errorSpy).toHaveBeenCalledWith(expect.stringContaining("Invalid file URL"));
    expect(successSpy).not.toHaveBeenCalled();

    // 2. HTTP 404
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("Not found", { status: 404 })));
    const httpFailOk = await downloadDocumentFile(
      { name: "Missing CAD", fileUrl: "https://cdn.example.com/missing.dwg" },
      { fallbackName: "design" },
    );
    expect(httpFailOk).toBe(false);
    expect(errorSpy).toHaveBeenCalledWith(expect.stringContaining("404"));
    expect(successSpy).not.toHaveBeenCalled();

    // 3. Network error
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    const netFailOk = await downloadDocumentFile(
      { name: "Offline Plan", fileUrl: "https://cdn.example.com/plan.pdf" },
      { fallbackName: "design" },
    );
    expect(netFailOk).toBe(false);
    expect(errorSpy).toHaveBeenCalledWith(expect.stringContaining("Failed to fetch"));
    expect(successSpy).not.toHaveBeenCalled();

    // 4. DesignFolderPage & DesignStudioClientView download buttons reject bad URLs without opening success
    vi.stubGlobal(
      "fetch",
      vi.fn((url) => {
        if (String(url).includes("/api/projects/7/")) {
          return Promise.resolve(
            new Response(JSON.stringify({ success: true, data: { id: 7, name: "Villa Seven" } }), { status: 200 }),
          );
        }
        if (String(url).includes("/api/designs/deleted/")) {
          return Promise.resolve(new Response(JSON.stringify({ success: true, data: [] }), { status: 200 }));
        }
        if (String(url).includes("/api/designs/")) {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                success: true,
                data: [
                  {
                    id: 61,
                    projectId: 7,
                    name: "Broken CAD",
                    design_type: "floor_plan",
                    status: "draft",
                    secureUrl: "https://cdn.example.com/broken.dwg",
                  },
                ],
              }),
              { status: 200 },
            ),
          );
        }
        return Promise.resolve(new Response("Forbidden", { status: 403 }));
      }),
    );
    setAuth({ token: "tok", user: ADMIN_VIEW_ONLY });
    errorSpy.mockClear();
    successSpy.mockClear();

    const { unmount: unmountStudioDl } = render(
      <MemoryRouter>
        <DesignStudioClientView clientId="5" />
      </MemoryRouter>,
    );
    fireEvent.click(await screen.findByTestId("download-btn-61"));
    await waitFor(() => {
      expect(errorSpy).toHaveBeenCalledWith(expect.stringContaining("403"));
    });
    expect(successSpy).not.toHaveBeenCalled();
    unmountStudioDl();

    errorSpy.mockClear();
    render(
      <MemoryRouter initialEntries={["/app/projects/7/designs/floor_plan"]}>
        <Routes>
          <Route path="/app/projects/:projectId/designs/:folderId" element={<DesignFolderPage />} />
        </Routes>
      </MemoryRouter>,
    );
    fireEvent.click(await screen.findByTestId("download-btn-61"));
    await waitFor(() => {
      expect(errorSpy).toHaveBeenCalledWith(expect.stringContaining("403"));
    });
    expect(successSpy).not.toHaveBeenCalled();

    // 5. Successful filename + extension resolution
    expect(
      resolveDownloadFilename({ name: "Site Layout", originalFilename: "layout_final.dwg", fileUrl: "https://cdn.example.com/abc" }),
    ).toBe("Site Layout.dwg");
  });

  it("supports existing backend 'other' design type and 'review' status cleanly", async () => {
    setAuth({ token: "tok", user: FOUNDER_USER });
    vi.stubGlobal(
      "fetch",
      vi.fn((url) => {
        if (String(url).includes("/api/projects/7/")) {
          return Promise.resolve(
            new Response(JSON.stringify({ success: true, data: { id: 7, name: "Villa Seven" } }), { status: 200 }),
          );
        }
        if (String(url).includes("/api/projects/")) {
          return Promise.resolve(
            new Response(JSON.stringify({ success: true, data: [{ id: 7, name: "Villa Seven", clientId: 5 }] }), { status: 200 }),
          );
        }
        if (String(url).includes("/api/designs/deleted/")) {
          return Promise.resolve(new Response(JSON.stringify({ success: true, data: [] }), { status: 200 }));
        }
        if (String(url).includes("/api/designs/")) {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                success: true,
                data: [
                  {
                    id: 90,
                    projectId: 7,
                    name: "Bespoke Joinery Detail",
                    design_type: "other",
                    status: "review",
                    version_label: "v1.0",
                  },
                ],
              }),
              { status: 200 },
            ),
          );
        }
        return Promise.resolve(new Response(JSON.stringify({ success: true, data: [] }), { status: 200 }));
      }),
    );

    const { unmount } = render(
      <MemoryRouter>
        <DesignStudioClientView clientId="5" />
      </MemoryRouter>,
    );

    expect(await screen.findByText("Bespoke Joinery Detail")).toBeInTheDocument();
    expect(screen.getByText("Review")).toBeInTheDocument();

    fireEvent.click(screen.getByTestId("edit-btn-90"));
    const dialog = await screen.findByTestId("design-edit-dialog");
    expect(within(dialog).getByRole("option", { name: "Other" })).toBeInTheDocument();
    expect(within(dialog).getByRole("option", { name: "Review" })).toBeInTheDocument();
    unmount();

    const { unmount: unmountUpload } = render(
      <DrawingUploadDialog open={true} onOpenChange={vi.fn()} projectId="7" defaultType="other" />,
    );
    expect(await screen.findByRole("option", { name: "other" })).toBeInTheDocument();
    unmountUpload();

    render(
      <MemoryRouter initialEntries={["/app/projects/7/designs"]}>
        <Routes>
          <Route path="/app/projects/:projectId/designs" element={<DesignLibraryPage />} />
        </Routes>
      </MemoryRouter>,
    );
    expect(await screen.findByText("Other Designs")).toBeInTheDocument();
  });

  it("prevents custom folder IDs from being navigated into uploads or sent as backend design_type", async () => {
    setAuth({ token: "tok", user: FOUNDER_USER });
    const fetchMock = vi.fn((url) => {
      if (String(url).includes("/api/projects/7/")) {
        return Promise.resolve(
          new Response(JSON.stringify({ success: true, data: { id: 7, name: "Villa Seven" } }), { status: 200 }),
        );
      }
      if (String(url).includes("/api/projects/")) {
        return Promise.resolve(
          new Response(JSON.stringify({ success: true, data: [{ id: 7, name: "Villa Seven", clientId: 5 }] }), { status: 200 }),
        );
      }
      return Promise.resolve(new Response(JSON.stringify({ success: true, data: [] }), { status: 200 }));
    });
    vi.stubGlobal("fetch", fetchMock);
    const infoSpy = vi.spyOn(toast, "info").mockImplementation(() => {});

    // 1. DesignLibraryPage creates custom folder cleanly without upload link
    const { unmount } = render(
      <MemoryRouter initialEntries={["/app/projects/7/designs"]}>
        <Routes>
          <Route path="/app/projects/:projectId/designs" element={<DesignLibraryPage />} />
        </Routes>
      </MemoryRouter>,
    );

    fireEvent.click(await screen.findByRole("button", { name: /create folder/i }));
    fireEvent.change(screen.getByPlaceholderText(/Custom Designs/i), { target: { value: "My Temp Folder" } });
    const submitBtn = screen
      .getAllByRole("button", { name: /create folder/i })
      .find((btn) => btn.getAttribute("type") === "submit");
    fireEvent.click(submitBtn);

    expect(await screen.findByText("My Temp Folder")).toBeInTheDocument();
    expect(screen.getByText(/Session Only/i)).toBeInTheDocument();
    const customCard = screen.getByText("My Temp Folder").closest('[role="button"]');
    expect(customCard).not.toBeNull();
    fireEvent.click(customCard);
    expect(infoSpy).toHaveBeenCalledWith(expect.stringContaining("Session-only folders"));
    unmount();

    // 2. Direct navigation to /designs/custom-123 disables uploads
    const { unmount: unmountFolder } = render(
      <MemoryRouter initialEntries={["/app/projects/7/designs/custom-123"]}>
        <Routes>
          <Route path="/app/projects/:projectId/designs/:folderId" element={<DesignFolderPage />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByTestId("custom-folder-notice")).toBeInTheDocument();
    expect(screen.queryByTestId("upload-drawing-btn")).not.toBeInTheDocument();
    unmountFolder();

    // 3. DrawingUploadDialog sanitizes custom-* defaultType and never sends it
    render(<DrawingUploadDialog open={true} onOpenChange={vi.fn()} projectId="7" defaultType="custom-123" />);
    const typeSelect = (await screen.findAllByRole("combobox"))[1];
    expect(typeSelect.value).toBe("floor_plan");
  });

  it("preserves explicit empty-string version updates in updateDesign() and DesignStudioClientView without sending undefined fields", async () => {
    setAuth({ token: "tok", user: FOUNDER_USER });
    const fetchMock = vi.fn((url, options = {}) => {
      const method = (options.method || "GET").toUpperCase();
      if (method === "PATCH" && String(url).includes("/api/designs/")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              success: true,
              data: {
                id: 10,
                projectId: 7,
                name: "Updated Plan",
                design_type: "floor_plan",
                status: "draft",
                version_label: "",
              },
            }),
            { status: 200 },
          ),
        );
      }
      if (String(url).includes("/api/designs/deleted/")) {
        return Promise.resolve(new Response(JSON.stringify({ success: true, data: [] }), { status: 200 }));
      }
      if (String(url).includes("/api/designs/")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              success: true,
              data: [
                {
                  id: 10,
                  projectId: 7,
                  name: "Updated Plan",
                  design_type: "floor_plan",
                  status: "draft",
                  version_label: "v1.0",
                },
              ],
            }),
            { status: 200 },
          ),
        );
      }
      return Promise.resolve(new Response(JSON.stringify({ success: true, data: [] }), { status: 200 }));
    });
    vi.stubGlobal("fetch", fetchMock);

    // 1. Direct updateDesign call preserves empty version and omits undefined fields
    const updated = await updateDesign(10, { name: "Updated Plan", version: "", status: undefined });
    expect(updated.version).toBe("");

    const patchCall = fetchMock.mock.calls.find(
      ([u, opts]) => String(u).includes("/api/designs/10/") && (opts?.method || "").toUpperCase() === "PATCH",
    );
    expect(patchCall).toBeDefined();
    const sentBody = JSON.parse(patchCall[1].body);
    expect(sentBody).toEqual({ name: "Updated Plan", version_label: "" });
    expect("status" in sentBody).toBe(false);

    // 2. DesignStudioClientView Edit dialog preserves cleared empty version
    fetchMock.mockClear();
    render(
      <MemoryRouter>
        <DesignStudioClientView clientId="5" />
      </MemoryRouter>,
    );

    fireEvent.click(await screen.findByTestId("edit-btn-10"));
    const versionInput = await screen.findByTestId("edit-design-version-input");
    fireEvent.change(versionInput, { target: { value: "" } });
    fireEvent.click(screen.getByTestId("edit-design-submit-btn"));

    await waitFor(() => {
      const uiPatch = fetchMock.mock.calls.find(
        ([u, opts]) => String(u).includes("/api/designs/10/") && (opts?.method || "").toUpperCase() === "PATCH",
      );
      expect(uiPatch).toBeDefined();
      expect(JSON.parse(uiPatch[1].body)).toMatchObject({ version_label: "" });
    });
  });
});
