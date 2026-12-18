import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor, act } from "@testing-library/react";
import { MemoryRouter, Route, Routes, RouterProvider, createMemoryRouter, useLocation } from "react-router-dom";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { Sidebar } from "@/components/organisms/sidebar";
import { DashboardLayout } from "@/components/templates/dashboard-layout";
import { CommandPalette } from "@/components/organisms/command-palette";
import { AppHeader } from "@/components/organisms/app-header";
import { SettingsPage } from "@/pages/SettingsPage";
import { ProjectsPage } from "@/pages/ProjectsPage";
import { DesignStudioClientView } from "@/components/organisms/design-studio-client-view";
import { router } from "@/routes/router";
import { permanentDeleteProjectRecord } from "@/services/projectsService";
import { permanentDeleteDesignRecord } from "@/services/designsService";
import {
  permanentDeleteClient,
  permanentDeleteInvoice,
} from "@/lib/api";
import {
  AUTH_EXPIRED_EVENT,
  CANONICAL_PERMISSION_KEYS,
  clearAuth,
  getApiToken,
  setAuth,
} from "@/lib/auth/session";
import { getAuthorizedNavItems } from "@/lib/constants";

const FOUNDER_2 = {
  id: 2,
  email: "founder2@agara.test",
  firstName: "Meera",
  lastName: "Nair",
  name: "Meera Nair",
  role: "founder",
  rawRole: "founder",
  founderSlot: 2,
  isActive: true,
  restrictions: {},
};

const ALL_CANONICAL_TRUE = Object.fromEntries(CANONICAL_PERMISSION_KEYS.map((k) => [k, true]));

const ADMIN_FULL = {
  id: 10,
  email: "admin.full@agara.test",
  firstName: "Vikram",
  lastName: "Patel",
  name: "Vikram Patel",
  role: "admin",
  rawRole: "admin",
  founderSlot: null,
  isActive: true,
  restrictions: ALL_CANONICAL_TRUE,
};

const ADMIN_PARTIAL = {
  id: 11,
  email: "admin.partial@agara.test",
  firstName: "Neha",
  lastName: "Kapoor",
  name: "Neha Kapoor",
  role: "admin",
  rawRole: "admin",
  founderSlot: null,
  isActive: true,
  restrictions: { "projects.view": true, "boq.view": true },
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

const LEGACY_COFOUNDER = {
  id: 99,
  email: "legacy@agara.test",
  name: "Legacy CoFounder",
  role: "co_founder",
  rawRole: "co_founder",
  isActive: true,
  isStaff: true,
  restrictions: ALL_CANONICAL_TRUE,
};

function LocationProbe() {
  const loc = useLocation();
  return <div data-testid="location-probe">{`${loc.pathname}${loc.search}`}</div>;
}

describe("F1-M4 Global Access Control & UI Cleanup", () => {
  beforeEach(() => {
    clearAuth();
    vi.restoreAllMocks();
  });

  describe("ProtectedRoute & Authentication Expiry", () => {
    it("redirects unauthenticated users to /login preserving safe internal redirect path", async () => {
      render(
        <MemoryRouter initialEntries={["/finance?tab=invoices"]}>
          <Routes>
            <Route element={<ProtectedRoute requiredPermissions={["finance.view"]} />}>
              <Route path="/finance" element={<div data-testid="secret-finance">Finance</div>} />
            </Route>
            <Route path="/login" element={<LocationProbe />} />
          </Routes>
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByTestId("location-probe")).toHaveTextContent(
          "/login?redirect=%2Ffinance%3Ftab%3Dinvoices",
        );
      });
      expect(screen.queryByTestId("secret-finance")).not.toBeInTheDocument();
    });

    it("redirects active session to /login when agara:auth-expired fires mid-session", async () => {
      setAuth({ token: "valid-token", user: FOUNDER_2 });
      vi.stubGlobal(
        "fetch",
        vi.fn().mockResolvedValue(
          new Response(
            JSON.stringify({
              success: true,
              user: { id: 2, email: "founder2@agara.test", first_name: "Meera", last_name: "Nair", role: "founder", founder_slot: 2, is_active: true },
            }),
            { status: 200 },
          ),
        ),
      );

      render(
        <MemoryRouter initialEntries={["/finance"]}>
          <Routes>
            <Route element={<ProtectedRoute requiredPermissions={["finance.view"]} />}>
              <Route path="/finance" element={<div data-testid="finance-content">Finance</div>} />
            </Route>
            <Route path="/login" element={<LocationProbe />} />
          </Routes>
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByTestId("finance-content")).toBeInTheDocument();
      });

      act(() => {
        clearAuth();
        window.dispatchEvent(new CustomEvent(AUTH_EXPIRED_EVENT));
      });

      await waitFor(() => {
        expect(screen.getByTestId("location-probe")).toHaveTextContent("/login?redirect=%2Ffinance");
      });
    });

    it("preserves stored session during transient network errors on /api/auth/me/", async () => {
      setAuth({ token: "keep-my-token", user: FOUNDER_2 });
      vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));

      render(
        <MemoryRouter initialEntries={["/dashboard"]}>
          <Routes>
            <Route element={<ProtectedRoute />}>
              <Route path="/dashboard" element={<div data-testid="dashboard-ok">Dashboard</div>} />
            </Route>
            <Route path="/login" element={<LocationProbe />} />
          </Routes>
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByTestId("dashboard-ok")).toBeInTheDocument();
      });
      expect(getApiToken()).toBe("keep-my-token");
      expect(screen.queryByTestId("location-probe")).not.toBeInTheDocument();
    });

    it("blocks inactive, malformed, or deprecated CO_FOUNDER users and denies Admins lacking route permission", async () => {
      // Deprecated CO_FOUNDER even with all restrictions true
      setAuth({ token: "legacy-token", user: LEGACY_COFOUNDER });
      vi.stubGlobal(
        "fetch",
        vi.fn().mockResolvedValue(
          new Response(JSON.stringify({ success: true, user: { ...LEGACY_COFOUNDER, is_active: true } }), { status: 200 }),
        ),
      );

      const { unmount } = render(
        <MemoryRouter initialEntries={["/dashboard"]}>
          <Routes>
            <Route element={<ProtectedRoute />}>
              <Route path="/dashboard" element={<div data-testid="dash">Dashboard</div>} />
            </Route>
            <Route path="/login" element={<LocationProbe />} />
          </Routes>
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByTestId("location-probe")).toHaveTextContent("/login");
      });
      expect(screen.queryByTestId("dash")).not.toBeInTheDocument();
      unmount();

      // Active Admin without settings.view attempting /settings directly
      setAuth({ token: "admin-token", user: ADMIN_PARTIAL });
      vi.stubGlobal(
        "fetch",
        vi.fn().mockResolvedValue(
          new Response(
            JSON.stringify({
              success: true,
              user: { ...ADMIN_PARTIAL, is_active: true },
            }),
            { status: 200 },
          ),
        ),
      );

      render(
        <MemoryRouter initialEntries={["/settings"]}>
          <Routes>
            <Route element={<ProtectedRoute requiredPermissions={["settings.view"]} />}>
              <Route path="/settings" element={<div data-testid="settings-secret">Settings</div>} />
            </Route>
          </Routes>
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByTestId("route-access-denied")).toBeInTheDocument();
      });
      expect(screen.queryByTestId("settings-secret")).not.toBeInTheDocument();
    });

    it("keeps login & reset-password public and redirects /signup to /login", async () => {
      const r = createMemoryRouter(router.routes, { initialEntries: ["/signup"] });
      render(<RouterProvider router={r} />);
      await waitFor(() => {
        expect(r.state.location.pathname).toBe("/login");
      });
    });
  });

  describe("Navigation, DashboardLayout & CommandPalette Filtering", () => {
    it("filters Sidebar, Mobile Drawer, and CommandPalette strictly by canonical role & permissions", async () => {
      // 1. Founder sees full Studio NAV_ITEMS
      expect(getAuthorizedNavItems(FOUNDER_2).map((i) => i.href)).toContain("/settings");
      expect(getAuthorizedNavItems(FOUNDER_2).map((i) => i.href)).toContain("/clients");

      // 2. Partial Admin sees only Dashboard, Projects, BOQ
      setAuth({ token: "admin-partial", user: ADMIN_PARTIAL });
      const { unmount: unmountAdmin } = render(
        <MemoryRouter>
          <Sidebar />
        </MemoryRouter>,
      );
      expect(screen.getByText("Dashboard")).toBeInTheDocument();
      expect(screen.getByText("Projects")).toBeInTheDocument();
      expect(screen.getByText("BOQ")).toBeInTheDocument();
      expect(screen.queryByText("Clients")).not.toBeInTheDocument();
      expect(screen.queryByText("Quotations")).not.toBeInTheDocument();
      expect(screen.queryByText("Settings")).not.toBeInTheDocument();
      unmountAdmin();

      // 3. Client sees CLIENT_NAV_ITEMS only (no Studio items in Sidebar or CommandPalette)
      setAuth({ token: "client-tok", user: CLIENT_USER });
      vi.stubGlobal(
        "fetch",
        vi.fn().mockResolvedValue(new Response(JSON.stringify({ success: true, data: [] }), { status: 200 })),
      );
      const { unmount: unmountClient } = render(
        <MemoryRouter>
          <DashboardLayout />
          <CommandPalette open onOpenChange={vi.fn()} />
        </MemoryRouter>,
      );
      expect(screen.getAllByText("My Projects").length).toBeGreaterThan(0);
      expect(screen.queryByText("Material Library")).not.toBeInTheDocument();
      expect(screen.queryByText("Clients")).not.toBeInTheDocument();
      expect(screen.queryByText("Quotations")).not.toBeInTheDocument();
      unmountClient();

      // 4. Deprecated CO_FOUNDER gets 0 nav items or commands
      expect(getAuthorizedNavItems(LEGACY_COFOUNDER)).toEqual([]);
      setAuth({ token: "legacy-tok", user: LEGACY_COFOUNDER });
      render(
        <MemoryRouter>
          <CommandPalette open onOpenChange={vi.fn()} />
        </MemoryRouter>,
      );
      expect(screen.queryByText("Dashboard")).not.toBeInTheDocument();
      expect(screen.queryByText("Settings")).not.toBeInTheDocument();
    });
  });

  describe("Settings Permission Gating", () => {
    it("denies Settings access to Admin without settings.view", () => {
      setAuth({ token: "admin-tok", user: ADMIN_PARTIAL });
      render(
        <MemoryRouter initialEntries={["/settings"]}>
          <SettingsPage />
        </MemoryRouter>,
      );
      expect(screen.getByTestId("settings-access-denied")).toBeInTheDocument();
      expect(screen.queryByTestId("tab-settings-general")).not.toBeInTheDocument();
    });

    it("gates Settings tabs and edit controls for read-only settings.view Admin vs settings.update Admin", async () => {
      vi.stubGlobal(
        "fetch",
        vi.fn((url, options = {}) => {
          if (url === "/api/settings/") {
            return Promise.resolve(
              new Response(JSON.stringify({ settings: { studioName: "Agara Studio", email: "hi@agara.test", phone: "9999999999" } }), { status: 200 }),
            );
          }
          const isRw = String(options?.headers?.Authorization || "").includes("admin-rw");
          return Promise.resolve(
            new Response(
              JSON.stringify({
                success: true,
                user: {
                  id: isRw ? 13 : 12,
                  email: isRw ? "rw.admin@agara.test" : "ro.admin@agara.test",
                  first_name: isRw ? "Sita" : "Kiran",
                  last_name: isRw ? "Rao" : "Desai",
                  role: "admin",
                  is_active: true,
                  restrictions: isRw
                    ? { "settings.view": true, "settings.update": true }
                    : { "settings.view": true },
                },
              }),
              { status: 200 },
            ),
          );
        }),
      );

      // Admin with settings.view ONLY (no settings.update, no users.view, no reports.view)
      setAuth({
        token: "admin-ro",
        user: {
          id: 12,
          email: "ro.admin@agara.test",
          name: "Kiran Desai",
          role: "admin",
          rawRole: "admin",
          isActive: true,
          restrictions: { "settings.view": true },
        },
      });

      const { unmount } = render(
        <MemoryRouter initialEntries={["/settings?tab=team"]}>
          <SettingsPage />
        </MemoryRouter>,
      );

      expect(screen.getByTestId("tab-settings-general")).toBeInTheDocument();
      expect(screen.queryByTestId("tab-settings-team")).not.toBeInTheDocument();
      expect(screen.queryByTestId("tab-settings-reports")).not.toBeInTheDocument();
      expect(screen.getByTestId("settings-readonly-notice")).toBeInTheDocument();
      expect(screen.queryByTestId("settings-save-btn")).not.toBeInTheDocument();

      await waitFor(() => {
        expect(screen.getByTestId("settings-studio-name-input")).toBeDisabled();
      });
      unmount();

      // Admin with settings.view + settings.update sees Save Changes button enabled once loaded
      setAuth({
        token: "admin-rw",
        user: {
          id: 13,
          email: "rw.admin@agara.test",
          name: "Sita Rao",
          role: "admin",
          rawRole: "admin",
          isActive: true,
          restrictions: { "settings.view": true, "settings.update": true },
        },
      });

      render(
        <MemoryRouter initialEntries={["/settings"]}>
          <SettingsPage />
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByTestId("settings-save-btn")).not.toBeDisabled();
      });
    });
  });

  describe("Header & Hardcoded Identity Cleanup", () => {
    it("displays actual authenticated user info and never shows hardcoded CURRENT_USER identity", async () => {
      setAuth({ token: "founder-tok", user: FOUNDER_2 });
      vi.stubGlobal(
        "fetch",
        vi.fn().mockResolvedValue(new Response(JSON.stringify({ success: true, data: [] }), { status: 200 })),
      );

      const { unmount } = render(
        <MemoryRouter>
          <AppHeader onMenuClick={vi.fn()} />
        </MemoryRouter>,
      );

      const menuBtn = screen.getByTestId("header-user-menu-trigger");
      menuBtn.focus();
      fireEvent.keyDown(menuBtn, { key: "ArrowDown", code: "ArrowDown", bubbles: true });

      await waitFor(() => {
        expect(screen.getByTestId("header-user-name")).toHaveTextContent("Meera Nair");
        expect(screen.getByTestId("header-user-email")).toHaveTextContent("founder2@agara.test");
        expect(screen.getByTestId("header-user-role")).toHaveTextContent("Founder #2");
      });
      expect(screen.queryByText(/Adarsh P/i)).not.toBeInTheDocument();
      expect(screen.queryByText(/Principal Architect/i)).not.toBeInTheDocument();
      unmount();

      // Missing name safely falls back to email without fabricated Adarsh identity
      setAuth({ token: "minimal-tok", user: { id: 30, email: "noname@agara.test", role: "admin", rawRole: "admin", isActive: true, restrictions: {} } });
      render(
        <MemoryRouter>
          <AppHeader onMenuClick={vi.fn()} />
        </MemoryRouter>,
      );
      expect(screen.queryByTestId("header-calendar-link")).not.toBeInTheDocument();
      expect(screen.queryByTestId("header-site-progress-link")).not.toBeInTheDocument();
      expect(screen.queryByText(/Adarsh/i)).not.toBeInTheDocument();
    });
  });

  describe("Founder-Only Permanent Delete UI Gating & Service Guards", () => {
    it("rejects direct permanent-delete service invocations by Admin, Client, and deprecated CO_FOUNDER", async () => {
      const fetchMock = vi.fn();
      vi.stubGlobal("fetch", fetchMock);

      for (const actor of [ADMIN_FULL, CLIENT_USER, LEGACY_COFOUNDER, null]) {
        await expect(permanentDeleteProjectRecord(1, { actor })).rejects.toMatchObject({ name: "ApiError", status: 403 });
        await expect(permanentDeleteDesignRecord(1, { actor })).rejects.toMatchObject({ name: "ApiError", status: 403 });
        await expect(permanentDeleteClient(1, { actor })).rejects.toMatchObject({ name: "ApiError", status: 403 });
        await expect(permanentDeleteInvoice(1, { actor })).rejects.toMatchObject({ name: "ApiError", status: 403 });
      }
      expect(fetchMock).not.toHaveBeenCalled();

      fetchMock.mockResolvedValue(new Response(JSON.stringify({ success: true }), { status: 200 }));
      await permanentDeleteProjectRecord(1, { actor: FOUNDER_2 });
      expect(fetchMock).toHaveBeenCalledWith(
        "/api/projects/1/permanent/",
        expect.objectContaining({ method: "DELETE" }),
      );
    });

    it("shows permanent delete controls only to Founder in ProjectsPage and DesignStudioClientView", async () => {
      vi.stubGlobal(
        "fetch",
        vi.fn((url) => {
          if (String(url).includes("/api/projects/completed/")) {
            return Promise.resolve(
              new Response(
                JSON.stringify({
                  success: true,
                  count: 1,
                  next: null,
                  data: [{ id: 101, name: "Villa Completed", status: "completed", location: "Hyderabad", budget: 100000 }],
                }),
                { status: 200 },
              ),
            );
          }
          if (String(url).includes("/api/projects/")) {
            return Promise.resolve(
              new Response(JSON.stringify({ success: true, count: 0, next: null, data: [] }), { status: 200 }),
            );
          }
          if (String(url).includes("/api/designs/deleted/")) {
            return Promise.resolve(
              new Response(
                JSON.stringify({
                  success: true,
                  data: [{ id: 202, name: "Archived Plan", design_type: "floor_plan", status: "draft", is_deleted: true }],
                }),
                { status: 200 },
              ),
            );
          }
          return Promise.resolve(new Response(JSON.stringify({ success: true, data: [] }), { status: 200 }));
        }),
      );

      // Admin with all 56 permissions still CANNOT see permanent delete in ProjectsPage or DesignStudioClientView
      setAuth({ token: "admin-tok", user: ADMIN_FULL });
      const { unmount: unmountAdminProj } = render(
        <MemoryRouter>
          <ProjectsPage />
        </MemoryRouter>,
      );

      const completedTab = await screen.findByTestId("tab-completed-projects");
      fireEvent.mouseDown(completedTab, { button: 0 });
      fireEvent.click(completedTab);

      await waitFor(() => {
        expect(screen.getByText("Villa Completed")).toBeInTheDocument();
      });
      expect(screen.queryByTestId("permanent-delete-project-btn-101")).not.toBeInTheDocument();
      unmountAdminProj();

      const { unmount: unmountAdminDesign } = render(
        <MemoryRouter>
          <DesignStudioClientView clientId="5" />
        </MemoryRouter>,
      );
      const recycleBtn = screen.getByTestId("tab-recycle-bin");
      fireEvent.click(recycleBtn);
      await waitFor(() => {
        expect(screen.getByTestId("restore-btn-202")).toBeInTheDocument();
      });
      expect(screen.queryByTestId("permanent-delete-btn-202")).not.toBeInTheDocument();
      unmountAdminDesign();

      // Client also CANNOT see permanent delete in ProjectsPage
      setAuth({ token: "client-tok", user: CLIENT_USER });
      const { unmount: unmountClientProj } = render(
        <MemoryRouter>
          <ProjectsPage />
        </MemoryRouter>,
      );
      expect(screen.queryByTestId("permanent-delete-project-btn-101")).not.toBeInTheDocument();
      unmountClientProj();

      // Founder DOES see and invoke permanent delete in ProjectsPage and DesignStudioClientView
      setAuth({ token: "founder-tok", user: FOUNDER_2 });
      const { unmount: unmountFounderProj } = render(
        <MemoryRouter>
          <ProjectsPage />
        </MemoryRouter>,
      );
      const founderCompletedTab = await screen.findByTestId("tab-completed-projects");
      fireEvent.mouseDown(founderCompletedTab, { button: 0 });
      fireEvent.click(founderCompletedTab);
      await waitFor(() => {
        expect(screen.getByTestId("permanent-delete-project-btn-101")).toBeInTheDocument();
      });
      fireEvent.click(screen.getByTestId("permanent-delete-project-btn-101"));
      fireEvent.click(await screen.findByTestId("confirm-permanent-delete-btn"));
      await waitFor(() => {
        expect(vi.mocked(fetch)).toHaveBeenCalledWith(
          "/api/projects/101/permanent/",
          expect.objectContaining({ method: "DELETE" }),
        );
      });
      unmountFounderProj();

      render(
        <MemoryRouter>
          <DesignStudioClientView clientId="5" />
        </MemoryRouter>,
      );
      fireEvent.click(screen.getByTestId("tab-recycle-bin"));
      await waitFor(() => {
        expect(screen.getByTestId("permanent-delete-btn-202")).toBeInTheDocument();
      });
    });
  });
});
