import { describe, it, expect, vi, beforeEach } from "vitest";
import {
  CANONICAL_PERMISSION_GROUPS,
  CANONICAL_PERMISSION_KEYS,
  CANONICAL_PERMISSION_SET,
  isCanonicalPermissionKey,
  normalizeUserRole,
  isUserActive,
  isDeprecatedCoFounder,
  isFounder,
  isAdmin,
  isClientUser,
  isStudioStaff,
  normalizeRestrictions,
  hasPermission,
  hasAnyPermission,
  hasAllPermissions,
} from "@/lib/auth/permissions";
import { mapApiUser as mapAuthUser } from "@/lib/api/mappers/auth";
import {
  mapApiUser as mapStudioUser,
  mapApiUsers,
  filterStudioTeamMembers,
  formatUserRole,
} from "@/lib/api/mappers/users";
import { getUsers } from "@/lib/api";

const EXPECTED_CANONICAL_56 = [
  // 1. Projects (5)
  "projects.view",
  "projects.create",
  "projects.update",
  "projects.delete",
  "projects.restore",
  // 2. Client Queries (2)
  "queries.view",
  "queries.manage",
  // 3. Site Progress (2)
  "site_progress.view",
  "site_progress.manage",
  // 4. Clients & Portal (6)
  "clients.view",
  "clients.create",
  "clients.update",
  "clients.delete",
  "clients.restore",
  "clients.manage_portal",
  // 5. Client Communications (2)
  "communications.view",
  "communications.create",
  // 6. Finance (5)
  "finance.view",
  "finance.create",
  "finance.update",
  "finance.delete",
  "finance.restore",
  // 7. BOQ (5)
  "boq.view",
  "boq.create",
  "boq.update",
  "boq.delete",
  "boq.restore",
  // 8. Quotations (7)
  "quotations.view",
  "quotations.create",
  "quotations.update",
  "quotations.delete",
  "quotations.restore",
  "quotations.freeze",
  "quotations.generate_pdf",
  // 9. Materials (5)
  "materials.view",
  "materials.create",
  "materials.update",
  "materials.delete",
  "materials.restore",
  // 10. Designs (5)
  "designs.view",
  "designs.upload",
  "designs.update",
  "designs.delete",
  "designs.restore",
  // 11. Documents (5)
  "documents.view",
  "documents.upload",
  "documents.update",
  "documents.delete",
  "documents.restore",
  // 12. Calendar (2)
  "calendar.view",
  "calendar.manage",
  // 13. Reports & Dashboard (2)
  "reports.view",
  "reports.export",
  // 14. Settings (2)
  "settings.view",
  "settings.update",
  // 15. User Directory (1)
  "users.view",
];

describe("F1-M2 Canonical Permission Catalog, Role Helpers & User Mappers", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();
  });

  describe("Canonical 56-permission catalog", () => {
    it("contains 15 modules and all 56 unique canonical permission keys", () => {
      expect(CANONICAL_PERMISSION_GROUPS).toHaveLength(15);
      expect(CANONICAL_PERMISSION_KEYS).toHaveLength(56);
      expect(CANONICAL_PERMISSION_SET.size).toBe(56);
      expect(new Set(CANONICAL_PERMISSION_KEYS)).toEqual(new Set(EXPECTED_CANONICAL_56));
    });

    it("rejects legacy or unknown keys in isCanonicalPermissionKey", () => {
      expect(isCanonicalPermissionKey("projects.view")).toBe(true);
      expect(isCanonicalPermissionKey("can_manage_users")).toBe(false);
      expect(isCanonicalPermissionKey("can_permanently_delete_records")).toBe(false);
      expect(isCanonicalPermissionKey("")).toBe(false);
      expect(isCanonicalPermissionKey(null)).toBe(false);
    });
  });

  describe("Role helpers & deprecated CO_FOUNDER rejection", () => {
    it("identifies active Founder and Admin roles accurately", () => {
      const founder = { id: 1, role: "founder", isActive: true, founderSlot: 1 };
      const admin = { id: 2, role: "admin", isActive: true, restrictions: {} };
      const client = { id: 3, role: "client", isActive: true };

      expect(isFounder(founder)).toBe(true);
      expect(isAdmin(founder)).toBe(false);
      expect(isStudioStaff(founder)).toBe(true);

      expect(isAdmin(admin)).toBe(true);
      expect(isFounder(admin)).toBe(false);
      expect(isStudioStaff(admin)).toBe(true);

      expect(isClientUser(client)).toBe(true);
      expect(isFounder(client)).toBe(false);
      expect(isAdmin(client)).toBe(false);
      expect(isStudioStaff(client)).toBe(false);
    });

    it("does not grant Founder or Staff privileges to deprecated CO_FOUNDER variants even with isStaff=true", () => {
      for (const variant of ["CO_FOUNDER", "co_founder", "cofounder", "Co-Founder"]) {
        const legacyUser = {
          id: 99,
          role: variant,
          isActive: true,
          isStaff: true,
          isSuperuser: true,
          restrictions: { "projects.view": true, "users.view": true },
        };
        expect(isDeprecatedCoFounder(legacyUser)).toBe(true);
        expect(isFounder(legacyUser)).toBe(false);
        expect(isAdmin(legacyUser)).toBe(false);
        expect(isStudioStaff(legacyUser)).toBe(false);
        expect(hasPermission(legacyUser, "projects.view")).toBe(false);
        expect(hasAnyPermission(legacyUser, ["projects.view"])).toBe(false);
        expect(hasAllPermissions(legacyUser, ["projects.view"])).toBe(false);
      }
    });

    it("fails closed for inactive, null, malformed, or name-based accounts", () => {
      expect(isFounder({ id: 1, name: "Founder One", role: "admin", isActive: true })).toBe(false);
      expect(isFounder({ id: 1, role: "founder", isActive: false })).toBe(false);
      expect(isAdmin({ id: 2, role: "admin", isActive: false, restrictions: { "projects.view": true } })).toBe(false);
      expect(isStudioStaff({ id: 4, role: "unknown", isStaff: true, isActive: true })).toBe(false);
      expect(isStudioStaff(null)).toBe(false);
      expect(isUserActive({ isActive: "true" })).toBe(false);
      expect(normalizeUserRole({ role: "Founder" })).toBe("founder");
    });
  });

  describe("Strict boolean permission evaluation", () => {
    it("grants Admin access only when restrictions[key] === true strictly", () => {
      const admin = {
        id: 5,
        role: "admin",
        isActive: true,
        restrictions: {
          "projects.view": true,
          "projects.create": false,
          "finance.view": "true",
          "boq.view": 1,
          "clients.view": {},
          "reports.view": null,
          "can_manage_users": true,
        },
      };

      expect(hasPermission(admin, "projects.view")).toBe(true);
      expect(hasPermission(admin, "projects.create")).toBe(false);
      expect(hasPermission(admin, "finance.view")).toBe(false);
      expect(hasPermission(admin, "boq.view")).toBe(false);
      expect(hasPermission(admin, "clients.view")).toBe(false);
      expect(hasPermission(admin, "reports.view")).toBe(false);
      expect(hasPermission(admin, "users.view")).toBe(false);
      expect(hasPermission(admin, "can_manage_users")).toBe(false);
      expect(hasPermission(admin, "nonexistent.perm")).toBe(false);

      expect(hasAnyPermission(admin, ["finance.view", "projects.view"])).toBe(true);
      expect(hasAnyPermission(admin, ["finance.view", "boq.view"])).toBe(false);
      expect(hasAllPermissions(admin, ["projects.view", "finance.view"])).toBe(false);
      expect(hasAllPermissions(admin, ["projects.view"])).toBe(true);
      expect(hasAnyPermission(admin, [])).toBe(false);
      expect(hasAllPermissions(admin, [])).toBe(false);
    });

    it("grants Founder authority for all 56 canonical keys while failing closed on unknown keys", () => {
      const founder = { id: 1, role: "founder", isActive: true, founderSlot: 2, restrictions: {} };
      for (const key of CANONICAL_PERMISSION_KEYS) {
        expect(hasPermission(founder, key)).toBe(true);
      }
      expect(hasPermission(founder, "unknown.key")).toBe(false);
      expect(hasPermission({ ...founder, isActive: false }, "projects.view")).toBe(false);
    });

    it("normalizes restrictions safely without coercing non-boolean or unknown values", () => {
      expect(
        normalizeRestrictions({
          "projects.view": true,
          "projects.create": false,
          "finance.view": "true",
          "boq.view": 1,
          "unknown.key": true,
        }),
      ).toEqual({
        "projects.view": true,
        "projects.create": false,
      });

      expect(normalizeRestrictions(null)).toEqual({});
      expect(normalizeRestrictions(["projects.view"])).toEqual({});
    });
  });

  describe("User mappers", () => {
    it("preserves founderSlot, dateJoined, lastLogin, and normalized restrictions across both mappers", () => {
      const rawUser = {
        id: 1,
        email: "founder2@agara.test",
        first_name: "Meera",
        last_name: "Nair",
        role: "founder",
        founder_slot: 2,
        is_staff: true,
        is_superuser: false,
        is_active: true,
        date_joined: "2026-01-10T08:00:00Z",
        last_login: "2026-12-15T12:30:00Z",
        restrictions: { "projects.view": true, "bad_key": true, "boq.view": "true" },
        client: null,
      };

      const authMapped = mapAuthUser(rawUser);
      expect(authMapped).toMatchObject({
        id: 1,
        email: "founder2@agara.test",
        name: "Meera Nair",
        firstName: "Meera",
        lastName: "Nair",
        rawRole: "founder",
        founderSlot: 2,
        isActive: true,
        isStaff: true,
        isSuperuser: false,
        dateJoined: "2026-01-10T08:00:00Z",
        lastLogin: "2026-12-15T12:30:00Z",
        restrictions: { "projects.view": true },
        client: null,
      });

      const studioMapped = mapStudioUser(rawUser);
      expect(studioMapped).toMatchObject({
        id: 1,
        email: "founder2@agara.test",
        name: "Meera Nair",
        role: "Founder",
        rawRole: "founder",
        founderSlot: 2,
        active: true,
        isActive: true,
        dateJoined: "2026-01-10T08:00:00Z",
        lastLogin: "2026-12-15T12:30:00Z",
        restrictions: { "projects.view": true },
        client: null,
      });
    });

    it("handles null and missing optional fields safely without fabricating values", () => {
      expect(mapAuthUser(null)).toBeNull();
      expect(mapStudioUser(null)).toBeNull();
      expect(mapAuthUser([])).toBeNull();

      const partialAuth = mapAuthUser({ id: 7, email: "x@agara.test", role: "admin" });
      expect(partialAuth.founderSlot).toBeNull();
      expect(partialAuth.dateJoined).toBeNull();
      expect(partialAuth.lastLogin).toBeNull();
      expect(partialAuth.isActive).toBe(false);
      expect(partialAuth.restrictions).toEqual({});

      const partialStudio = mapStudioUser({ id: 7, name: "Founder Fake", role: "admin" });
      expect(partialStudio.founderSlot).toBeNull();
      expect(isFounder(partialStudio)).toBe(false);

      expect(formatUserRole("co_founder")).toBe("Co-Founder (Deprecated)");
    });

    it("filters studio roster strictly to founder and admin roles", () => {
      const mapped = mapApiUsers(
        [
          { id: 1, email: "f1@agara.test", role: "founder", is_active: true },
          { id: 2, email: "a1@agara.test", role: "admin", is_active: true },
          { id: 3, email: "cf@agara.test", role: "co_founder", is_active: true },
          { id: 4, email: "c1@agara.test", role: "client", is_active: true, client: { id: 10, name: "Acme" } },
        ],
        { studioOnly: true },
      );

      expect(mapped.map((u) => u.id)).toEqual([1, 2]);
      expect(filterStudioTeamMembers(null)).toEqual([]);
    });
  });

  describe("getUsers pagination handling", () => {
    it("fetches all pages beyond the first 20 records and deduplicates overlapping users", async () => {
      const page1Users = Array.from({ length: 20 }, (_, i) => ({
        id: i + 1,
        email: `user${i + 1}@agara.test`,
        role: i < 2 ? "founder" : "admin",
        founderSlot: i < 2 ? i + 1 : null,
        isActive: true,
        dateJoined: "2026-01-01T00:00:00Z",
        lastLogin: null,
        restrictions: {},
      }));

      const page2Users = [
        // Overlapping ID 20 to verify deduplication
        page1Users[19],
        {
          id: 21,
          email: "user21@agara.test",
          role: "admin",
          isActive: true,
          restrictions: { "projects.view": true },
        },
        {
          id: 22,
          email: "client22@agara.test",
          role: "client",
          isActive: true,
          client: { id: 50, name: "Client Co" },
        },
      ];

      const fetchMock = vi
        .fn()
        .mockResolvedValueOnce(
          new Response(
            JSON.stringify({
              success: true,
              count: 22,
              next: "http://localhost:8000/api/users/?page=2",
              previous: null,
              data: page1Users,
            }),
            { status: 200 },
          ),
        )
        .mockResolvedValueOnce(
          new Response(
            JSON.stringify({
              success: true,
              count: 22,
              next: null,
              previous: "http://localhost:8000/api/users/?page=1",
              data: page2Users,
            }),
            { status: 200 },
          ),
        );

      vi.stubGlobal("fetch", fetchMock);

      const studioUsers = await getUsers({ studioOnly: true });
      expect(fetchMock).toHaveBeenCalledTimes(2);
      expect(fetchMock.mock.calls[0][0]).toBe("/api/users/");
      expect(fetchMock.mock.calls[1][0]).toBe("/api/users/?page=2");
      expect(studioUsers).toHaveLength(21);
      expect(studioUsers.map((u) => u.id)).toContain(21);
      expect(studioUsers.find((u) => u.id === 1)?.founderSlot).toBe(1);
    });

    it("propagates pagination errors rather than returning partial page-1 results", async () => {
      const fetchMock = vi
        .fn()
        .mockResolvedValueOnce(
          new Response(
            JSON.stringify({
              success: true,
              count: 25,
              next: "/api/users/?page=2",
              data: [{ id: 1, email: "f1@agara.test", role: "founder", isActive: true }],
            }),
            { status: 200 },
          ),
        )
        .mockResolvedValueOnce(
          new Response(JSON.stringify({ detail: "Server error" }), { status: 500 }),
        );

      vi.stubGlobal("fetch", fetchMock);

      await expect(getUsers()).rejects.toMatchObject({
        name: "ApiError",
        status: 500,
      });
    });

    it("rejects circular pagination links cleanly", async () => {
      const fetchMock = vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            success: true,
            count: 25,
            next: "/api/users/",
            data: [{ id: 1, email: "f1@agara.test", role: "founder", isActive: true }],
          }),
          { status: 200 },
        ),
      );

      vi.stubGlobal("fetch", fetchMock);

      await expect(getUsers()).rejects.toMatchObject({
        name: "ApiError",
        status: 500,
      });
    });
  });
});
