import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import * as teamService from "@/services/teamService";
import { TeamPage } from "@/pages/TeamPage";
import { CANONICAL_PERMISSION_KEYS, clearAuth, setAuth } from "@/lib/auth/session";

const FOUNDER_A = {
  id: 1,
  email: "founder1@agara.test",
  firstName: "Aarav",
  lastName: "Shah",
  name: "Aarav Shah",
  role: "founder",
  rawRole: "founder",
  founderSlot: 1,
  isActive: true,
  restrictions: {},
};

const FOUNDER_B = {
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

const ADMIN_VIEW_USER = {
  id: 3,
  email: "admin.viewer@agara.test",
  firstName: "Rohan",
  lastName: "Verma",
  name: "Rohan Verma",
  role: "admin",
  rawRole: "admin",
  founderSlot: null,
  isActive: true,
  restrictions: { "users.view": true, "projects.view": true },
};

const ADMIN_NO_USERS_VIEW = {
  id: 4,
  email: "admin.limited@agara.test",
  firstName: "Neha",
  lastName: "Kapoor",
  name: "Neha Kapoor",
  role: "admin",
  rawRole: "admin",
  founderSlot: null,
  isActive: true,
  restrictions: { "projects.view": true, "users.view": false },
};

function makeApiUserRecord(overrides = {}) {
  const first = overrides.firstName ?? overrides.first_name ?? "Kiran";
  const last = overrides.lastName ?? overrides.last_name ?? "Desai";
  return {
    id: 10,
    email: "admin10@agara.test",
    first_name: first,
    last_name: last,
    firstName: first,
    lastName: last,
    role: "admin",
    founderSlot: null,
    founder_slot: null,
    is_active: true,
    isActive: true,
    is_staff: true,
    isStaff: true,
    is_superuser: false,
    isSuperuser: false,
    date_joined: "2026-01-01T00:00:00Z",
    last_login: null,
    restrictions: {},
    client: null,
    ...overrides,
  };
}

function openRowActionMenu(userId) {
  const trigger = screen.getByTestId(`team-action-menu-${userId}`);
  trigger.focus();
  fireEvent.keyDown(trigger, { key: "ArrowDown", code: "ArrowDown", bubbles: true });
}

describe("F1-M3 Team Management & Canonical 56-Permission RBAC", () => {
  beforeEach(() => {
    clearAuth();
    vi.restoreAllMocks();
  });

  describe("Compatibility shim removal & teamService guards", () => {
    it("completely removes SUPPORTED_COFOUNDER_RESTRICTIONS from teamService", () => {
      expect(teamService.SUPPORTED_COFOUNDER_RESTRICTIONS).toBeUndefined();
      expect(teamService.CANONICAL_PERMISSION_KEYS).toHaveLength(56);
    });

    it("enforces Founder mutual protection symmetrically in teamService", async () => {
      expect(teamService.canActorManageTarget(FOUNDER_A, FOUNDER_B)).toBe(false);
      expect(teamService.canActorManageTarget(FOUNDER_B, FOUNDER_A)).toBe(false);
      expect(teamService.canActorToggleTargetStatus(FOUNDER_A, FOUNDER_B)).toBe(false);
      expect(teamService.canActorDeleteTarget(FOUNDER_B, FOUNDER_A)).toBe(false);

      await expect(
        teamService.updateTeamMember(FOUNDER_B.id, { firstName: "X" }, { actor: FOUNDER_A, targetUser: FOUNDER_B }),
      ).rejects.toMatchObject({ name: "ApiError", status: 403 });

      await expect(
        teamService.updateTeamMember(FOUNDER_A.id, { firstName: "X" }, { actor: FOUNDER_B, targetUser: FOUNDER_A }),
      ).rejects.toMatchObject({ name: "ApiError", status: 403 });

      await expect(
        teamService.deactivateTeamMember(FOUNDER_B.id, { actor: FOUNDER_A, targetUser: FOUNDER_B }),
      ).rejects.toMatchObject({ name: "ApiError", status: 403 });

      await expect(
        teamService.deleteTeamMember(FOUNDER_A.id, { actor: FOUNDER_B, targetUser: FOUNDER_A }),
      ).rejects.toMatchObject({ name: "ApiError", status: 403 });
    });

    it("blocks Admin user-management mutations and restricts self-edit to permitted profile fields", async () => {
      expect(teamService.canUserManageUsers(ADMIN_VIEW_USER)).toBe(false);
      expect(teamService.canConfigureRestrictions(ADMIN_VIEW_USER)).toBe(false);
      expect(teamService.canViewTeamDirectory(ADMIN_VIEW_USER)).toBe(true);
      expect(teamService.canViewTeamDirectory(ADMIN_NO_USERS_VIEW)).toBe(false);
      expect(teamService.canActorManageTarget(ADMIN_VIEW_USER, ADMIN_NO_USERS_VIEW)).toBe(false);
      expect(teamService.canActorEditOwnProfile(ADMIN_VIEW_USER, ADMIN_VIEW_USER)).toBe(true);

      await expect(
        teamService.fetchStudioTeam({}, { actor: ADMIN_NO_USERS_VIEW }),
      ).rejects.toMatchObject({ name: "ApiError", status: 403 });

      await expect(
        teamService.createTeamMember({ email: "new@agara.test", password: "Password123!" }, { actor: ADMIN_VIEW_USER }),
      ).rejects.toMatchObject({ name: "ApiError", status: 403 });

      await expect(
        teamService.updateTeamMember(ADMIN_NO_USERS_VIEW.id, { firstName: "Hack" }, { actor: ADMIN_VIEW_USER, targetUser: ADMIN_NO_USERS_VIEW }),
      ).rejects.toMatchObject({ name: "ApiError", status: 403 });

      await expect(
        teamService.deactivateTeamMember(ADMIN_NO_USERS_VIEW.id, { actor: ADMIN_VIEW_USER, targetUser: ADMIN_NO_USERS_VIEW }),
      ).rejects.toMatchObject({ name: "ApiError", status: 403 });

      await expect(
        teamService.deleteTeamMember(ADMIN_NO_USERS_VIEW.id, { actor: ADMIN_VIEW_USER, targetUser: ADMIN_NO_USERS_VIEW }),
      ).rejects.toMatchObject({ name: "ApiError", status: 403 });

      const fetchMock = vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            success: true,
            data: makeApiUserRecord({ id: ADMIN_VIEW_USER.id, first_name: "Updated", last_name: "Name" }),
          }),
          { status: 200 },
        ),
      );
      vi.stubGlobal("fetch", fetchMock);

      await teamService.updateTeamMember(
        ADMIN_VIEW_USER.id,
        {
          firstName: "Updated",
          lastName: "Name",
          role: "founder",
          restrictions: { "users.view": true },
          isActive: false,
          email: "hack@agara.test",
        },
        { actor: ADMIN_VIEW_USER, targetUser: ADMIN_VIEW_USER },
      );

      const [, reqOptions] = fetchMock.mock.calls[0];
      const sentBody = JSON.parse(reqOptions.body);
      expect(sentBody).toEqual({ first_name: "Updated", last_name: "Name" });
    });

    it("rejects deprecated CO_FOUNDER and client creation in teamService", async () => {
      for (const variant of ["CO_FOUNDER", "co_founder", "cofounder"]) {
        const legacyActor = { id: 88, role: variant, isActive: true, isStaff: true, restrictions: { "users.view": true } };
        expect(teamService.canViewTeamDirectory(legacyActor)).toBe(false);
        expect(teamService.canUserManageUsers(legacyActor)).toBe(false);
        await expect(teamService.fetchStudioTeam({}, { actor: legacyActor })).rejects.toMatchObject({ status: 403 });
        await expect(
          teamService.createTeamMember({ email: "a@b.com", password: "Password123!", role: variant }, { actor: FOUNDER_A }),
        ).rejects.toMatchObject({ status: 400 });
        await expect(
          teamService.updateTeamMember(10, { role: variant }, { actor: FOUNDER_A, targetUser: ADMIN_VIEW_USER }),
        ).rejects.toMatchObject({ status: 400 });
      }

      await expect(
        teamService.createTeamMember({ email: "c@b.com", password: "Password123!", role: "client" }, { actor: FOUNDER_A }),
      ).rejects.toMatchObject({ status: 400 });
    });
  });

  describe("TeamPage UI behavior", () => {
    it("allows Founder to view roster, create Admin with 56 canonical permissions, and blocks modifying peer Founder", async () => {
      setAuth({ token: "founder-token", user: FOUNDER_A });

      const rosterData = [
        makeApiUserRecord({
          id: FOUNDER_A.id,
          email: FOUNDER_A.email,
          first_name: "Aarav",
          last_name: "Shah",
          role: "founder",
          founder_slot: 1,
          founderSlot: 1,
        }),
        makeApiUserRecord({
          id: FOUNDER_B.id,
          email: FOUNDER_B.email,
          first_name: "Meera",
          last_name: "Nair",
          role: "founder",
          founder_slot: 2,
          founderSlot: 2,
        }),
        makeApiUserRecord({
          id: 10,
          email: "admin10@agara.test",
          first_name: "Kiran",
          last_name: "Desai",
          role: "admin",
          restrictions: { "projects.view": true, "boq.view": "true" },
        }),
        makeApiUserRecord({
          id: 99,
          email: "client99@acme.test",
          role: "client",
          client: { id: 99, name: "Acme Client" },
        }),
      ];

      const fetchMock = vi.fn((url, options = {}) => {
        if (String(url).startsWith("/api/users/") && (!options.method || options.method === "GET")) {
          return Promise.resolve(
            new Response(JSON.stringify({ success: true, count: 4, next: null, data: rosterData }), { status: 200 }),
          );
        }
        if (url === "/api/users/" && options.method === "POST") {
          const parsed = JSON.parse(options.body);
          return Promise.resolve(
            new Response(
              JSON.stringify({
                success: true,
                data: makeApiUserRecord({
                  id: 11,
                  email: parsed.email,
                  first_name: parsed.first_name,
                  last_name: parsed.last_name,
                  role: parsed.role,
                  restrictions: parsed.restrictions,
                }),
              }),
              { status: 201 },
            ),
          );
        }
        return Promise.resolve(new Response(JSON.stringify({ success: true }), { status: 200 }));
      });
      vi.stubGlobal("fetch", fetchMock);

      render(
        <MemoryRouter>
          <TeamPage view="team" />
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByTestId("team-member-row-1")).toBeInTheDocument();
        expect(screen.getByTestId("team-member-row-2")).toBeInTheDocument();
        expect(screen.getByTestId("team-member-row-10")).toBeInTheDocument();
      });

      // Client accounts must not appear in TeamPage Studio Staff roster
      expect(screen.queryByTestId("team-member-row-99")).not.toBeInTheDocument();
      expect(screen.getByText("Founder #1")).toBeInTheDocument();
      expect(screen.getByText("Founder #2")).toBeInTheDocument();

      // Mutual Founder protection in UI: Founder A cannot edit/deactivate/delete Founder B
      openRowActionMenu(FOUNDER_B.id);
      await waitFor(() => {
        expect(screen.getByTestId(`team-protected-founder-${FOUNDER_B.id}`)).toBeInTheDocument();
      });
      expect(screen.getByTestId(`team-protected-founder-${FOUNDER_B.id}`)).toHaveAttribute("aria-disabled", "true");
      expect(screen.queryByTestId(`team-edit-${FOUNDER_B.id}`)).not.toBeInTheDocument();
      expect(screen.queryByTestId(`team-deactivate-${FOUNDER_B.id}`)).not.toBeInTheDocument();
      expect(screen.queryByTestId(`team-delete-${FOUNDER_B.id}`)).not.toBeInTheDocument();

      // Close Founder B menu cleanly before opening Admin menu
      fireEvent.keyDown(document.activeElement || document.body, { key: "Escape", code: "Escape" });

      // Verify Admin malformed "boq.view": "true" is NOT treated as granted in edit modal
      openRowActionMenu(10);
      await waitFor(() => {
        expect(screen.getByTestId("team-edit-10")).toBeInTheDocument();
      });
      fireEvent.click(screen.getByTestId("team-edit-10"));
      const editModal = screen.getByTestId("edit-user-modal");
      expect(within(editModal).getByTestId("edit-permission-projects.view")).toBeChecked();
      expect(within(editModal).getByTestId("edit-permission-boq.view")).not.toBeChecked();
      fireEvent.click(within(editModal).getByRole("button", { name: /cancel/i }));

      // Open Create Admin modal and verify all 56 permission keys across 15 modules are present
      fireEvent.click(screen.getByTestId("add-team-member-btn"));
      const createModal = screen.getByTestId("create-user-modal");
      const roleSelect = within(createModal).getByTestId("create-user-role");
      expect(within(roleSelect).queryByRole("option", { name: /co-founder/i })).not.toBeInTheDocument();

      for (const key of CANONICAL_PERMISSION_KEYS) {
        expect(within(createModal).getByTestId(`create-permission-${key}`)).toBeInTheDocument();
      }

      fireEvent.change(within(createModal).getByTestId("create-user-email"), {
        target: { value: "new.admin@agara.test" },
      });
      fireEvent.change(within(createModal).getByTestId("create-user-password"), {
        target: { value: "StrongPass123!" },
      });
      fireEvent.click(within(createModal).getByTestId("create-permission-projects.view"));
      fireEvent.click(within(createModal).getByTestId("create-permission-quotations.freeze"));
      fireEvent.click(within(createModal).getByTestId("create-user-submit"));

      await waitFor(() => {
        const postCall = fetchMock.mock.calls.find((c) => c[1]?.method === "POST");
        expect(postCall).toBeDefined();
        const sent = JSON.parse(postCall[1].body);
        expect(sent.role).toBe("admin");
        expect(Object.keys(sent.restrictions)).toHaveLength(56);
        expect(sent.restrictions["projects.view"]).toBe(true);
        expect(sent.restrictions["quotations.freeze"]).toBe(true);
        expect(sent.restrictions["finance.delete"]).toBe(false);
      });
    });

    it("renders read-only directory for Admin with users.view=true and allows self-profile edit only", async () => {
      setAuth({ token: "admin-token", user: ADMIN_VIEW_USER });

      const fetchMock = vi.fn((url, options = {}) => {
        if (String(url).startsWith("/api/users/") && (!options.method || options.method === "GET")) {
          return Promise.resolve(
            new Response(
              JSON.stringify({
                success: true,
                count: 2,
                next: null,
                data: [
                  makeApiUserRecord({ id: ADMIN_VIEW_USER.id, email: ADMIN_VIEW_USER.email, first_name: "Rohan", last_name: "Verma", restrictions: { "users.view": true } }),
                  makeApiUserRecord({ id: 20, email: "other.admin@agara.test", first_name: "Sita", last_name: "Rao" }),
                ],
              }),
              { status: 200 },
            ),
          );
        }
        return Promise.resolve(
          new Response(
            JSON.stringify({
              success: true,
              data: makeApiUserRecord({ id: ADMIN_VIEW_USER.id, first_name: "Rohan Updated", last_name: "Verma" }),
            }),
            { status: 200 },
          ),
        );
      });
      vi.stubGlobal("fetch", fetchMock);

      render(
        <MemoryRouter>
          <TeamPage view="team" />
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByTestId(`team-member-row-${ADMIN_VIEW_USER.id}`)).toBeInTheDocument();
        expect(screen.getByTestId("team-member-row-20")).toBeInTheDocument();
      });

      expect(screen.getByTestId("team-readonly-badge")).toBeInTheDocument();
      expect(screen.queryByTestId("add-team-member-btn")).not.toBeInTheDocument();

      // Other Admin row: strictly read-only (only View Details, no edit/toggle/delete)
      openRowActionMenu(20);
      await waitFor(() => {
        expect(screen.getByTestId("team-view-details-20")).toBeInTheDocument();
      });
      expect(screen.queryByTestId("team-edit-20")).not.toBeInTheDocument();
      expect(screen.queryByTestId("team-deactivate-20")).not.toBeInTheDocument();
      expect(screen.queryByTestId("team-delete-20")).not.toBeInTheDocument();

      fireEvent.keyDown(document.activeElement || document.body, { key: "Escape", code: "Escape" });

      // Own row: Edit My Profile allowed (no restrictions editor, email disabled)
      openRowActionMenu(ADMIN_VIEW_USER.id);
      await waitFor(() => {
        expect(screen.getByTestId(`team-edit-${ADMIN_VIEW_USER.id}`)).toBeInTheDocument();
      });
      fireEvent.click(screen.getByTestId(`team-edit-${ADMIN_VIEW_USER.id}`));

      const editModal = screen.getByTestId("edit-user-modal");
      expect(within(editModal).getByTestId("edit-user-email")).toBeDisabled();
      expect(within(editModal).queryByTestId("edit-permissions-editor")).not.toBeInTheDocument();

      fireEvent.change(within(editModal).getByTestId("edit-user-first-name"), {
        target: { value: "Rohan Updated" },
      });
      fireEvent.click(within(editModal).getByTestId("edit-user-submit"));

      await waitFor(() => {
        const patchCall = fetchMock.mock.calls.find((c) => c[1]?.method === "PATCH");
        expect(patchCall).toBeDefined();
        expect(JSON.parse(patchCall[1].body)).toEqual({
          first_name: "Rohan Updated",
          last_name: "Verma",
        });
      });
    });

    it("denies directory access to Admin without users.view without calling /api/users/", () => {
      setAuth({ token: "admin-limited-token", user: ADMIN_NO_USERS_VIEW });
      const fetchMock = vi.fn();
      vi.stubGlobal("fetch", fetchMock);

      render(
        <MemoryRouter>
          <TeamPage view="team" />
        </MemoryRouter>,
      );

      expect(screen.getByTestId("team-access-denied")).toBeInTheDocument();
      expect(screen.queryByTestId("add-team-member-btn")).not.toBeInTheDocument();
      expect(fetchMock).not.toHaveBeenCalled();
    });

    it("displays more than 20 studio users across paginated API responses and shows error state on API failure", async () => {
      setAuth({ token: "founder-token", user: FOUNDER_B });

      const page1 = Array.from({ length: 20 }, (_, idx) =>
        makeApiUserRecord({
          id: idx + 1,
          email: `staff${idx + 1}@agara.test`,
          first_name: "Staff",
          last_name: `#${idx + 1}`,
          role: idx < 2 ? "founder" : "admin",
          founder_slot: idx < 2 ? idx + 1 : null,
        }),
      );
      const page2 = Array.from({ length: 4 }, (_, idx) =>
        makeApiUserRecord({
          id: 21 + idx,
          email: `staff${21 + idx}@agara.test`,
          first_name: "Staff",
          last_name: `#${21 + idx}`,
          role: "admin",
        }),
      );

      const fetchMock = vi
        .fn()
        .mockResolvedValueOnce(
          new Response(
            JSON.stringify({
              success: true,
              count: 24,
              next: "/api/users/?page=2",
              data: page1,
            }),
            { status: 200 },
          ),
        )
        .mockResolvedValueOnce(
          new Response(
            JSON.stringify({
              success: true,
              count: 24,
              next: null,
              data: page2,
            }),
            { status: 200 },
          ),
        );
      vi.stubGlobal("fetch", fetchMock);

      render(
        <MemoryRouter>
          <TeamPage view="team" />
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByTestId("team-member-row-24")).toBeInTheDocument();
      });
      expect(screen.getByText(/Studio Roster \(24\)/i)).toBeInTheDocument();

      // Trigger refresh with page-2 API failure and verify error state instead of partial success
      fetchMock
        .mockResolvedValueOnce(
          new Response(
            JSON.stringify({
              success: true,
              count: 24,
              next: "/api/users/?page=2",
              data: page1,
            }),
            { status: 200 },
          ),
        )
        .mockResolvedValueOnce(
          new Response(JSON.stringify({ detail: "Upstream timeout" }), { status: 500 }),
        );

      fireEvent.click(screen.getByTestId("team-refresh-btn"));

      await waitFor(() => {
        expect(screen.getByText(/Unable to load team roster/i)).toBeInTheDocument();
      });
    });

    it("blocks Founder B from modifying, deactivating, or deleting Founder A in TeamPage UI", async () => {
      setAuth({ token: "founder-b-token", user: FOUNDER_B });

      const fetchMock = vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            success: true,
            count: 2,
            next: null,
            data: [
              makeApiUserRecord({
                id: FOUNDER_A.id,
                email: FOUNDER_A.email,
                firstName: "Aarav",
                lastName: "Shah",
                role: "founder",
                founderSlot: 1,
                founder_slot: 1,
              }),
              makeApiUserRecord({
                id: FOUNDER_B.id,
                email: FOUNDER_B.email,
                firstName: "Meera",
                lastName: "Nair",
                role: "founder",
                founderSlot: 2,
                founder_slot: 2,
              }),
            ],
          }),
          { status: 200 },
        ),
      );
      vi.stubGlobal("fetch", fetchMock);

      render(
        <MemoryRouter>
          <TeamPage view="team" />
        </MemoryRouter>,
      );

      await waitFor(() => {
        expect(screen.getByTestId(`team-member-row-${FOUNDER_A.id}`)).toBeInTheDocument();
        expect(screen.getByTestId(`team-member-row-${FOUNDER_B.id}`)).toBeInTheDocument();
      });

      openRowActionMenu(FOUNDER_A.id);
      await waitFor(() => {
        expect(screen.getByTestId(`team-protected-founder-${FOUNDER_A.id}`)).toBeInTheDocument();
      });
      expect(screen.queryByTestId(`team-edit-${FOUNDER_A.id}`)).not.toBeInTheDocument();
      expect(screen.queryByTestId(`team-deactivate-${FOUNDER_A.id}`)).not.toBeInTheDocument();
      expect(screen.queryByTestId(`team-delete-${FOUNDER_A.id}`)).not.toBeInTheDocument();
    });
  });
});
