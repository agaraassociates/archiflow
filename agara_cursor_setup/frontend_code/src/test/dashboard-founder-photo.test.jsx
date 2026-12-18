import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { fetchDashboardData } from "@/services/dashboardService";
import { DashboardClient } from "@/components/features/dashboard/dashboard-client";
import { DashboardHero } from "@/components/organisms/dashboard-hero";
import { clearAuth, setAuth } from "@/lib/auth/session";

const MOCK_WEATHER = {
  icon: "sunny",
  temperature: 29,
  city: "Hyderabad",
  condition: "Clear",
};

function stubDashboardApi(meUserPayload) {
  const fetchMock = vi.fn((url) => {
    if (url === "/api/dashboard/") {
      return Promise.resolve(
        new Response(
          JSON.stringify({
            success: true,
            data: {
              kpis: { activeProjects: 4, pendingApprovals: 1, revenue: 500000, executionPercent: 72, approvalsPercent: 80 },
              approvalQueue: [],
              businessAlerts: [],
            },
          }),
          { status: 200 },
        ),
      );
    }
    if (url === "/api/settings/") {
      return Promise.resolve(
        new Response(
          JSON.stringify({ settings: { studioName: "Agara Studio" } }),
          { status: 200 },
        ),
      );
    }
    if (url === "/api/auth/me/") {
      return Promise.resolve(
        new Response(
          JSON.stringify({ success: true, user: meUserPayload }),
          { status: 200 },
        ),
      );
    }
    return Promise.resolve(new Response(JSON.stringify({}), { status: 404 }));
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

describe("Dashboard Founder Profile Photo (Option B)", () => {
  beforeEach(() => {
    clearAuth();
    vi.restoreAllMocks();
  });

  it("assigns /adarsh-profile.png to Founder #1 (founderSlot === 1) and propagates through DashboardClient to DashboardHero", async () => {
    const founder1 = {
      id: 1,
      email: "founder1@agara.test",
      first_name: "Adarsh",
      last_name: "P",
      firstName: "Adarsh",
      lastName: "P",
      name: "Adarsh P",
      role: "founder",
      rawRole: "founder",
      founder_slot: 1,
      founderSlot: 1,
      is_active: true,
      isActive: true,
    };
    setAuth({ token: "f1-token", user: founder1 });
    stubDashboardApi(founder1);

    const data = await fetchDashboardData();
    expect(data.userProfile.avatar).toBe("/adarsh-profile.png");
    expect(data.userProfile.role).toBe("Founder #1");

    render(
      <MemoryRouter>
        <DashboardClient
          data={{
            user: data.userProfile,
            studio: data.studioName,
            weather: data.weather,
            kpis: { runningProjects: 4, pendingApprovals: 1, revenue: 500000, executionPercent: 72, approvalsPercent: 80 },
            progressPlaceholders: data.progressPlaceholders,
            immediateActions: [],
          }}
        />
      </MemoryRouter>,
    );

    const img = screen.getByRole("img", { name: "Adarsh P" });
    expect(img).toHaveAttribute("src", "/adarsh-profile.png");
  });

  it("gives Founder #2 (founderSlot === 2) null avatar (no Founder #1 portrait)", async () => {
    const founder2 = {
      id: 2,
      email: "founder2@agara.test",
      first_name: "Meera",
      last_name: "Nair",
      firstName: "Meera",
      lastName: "Nair",
      name: "Meera Nair",
      role: "founder",
      rawRole: "founder",
      founder_slot: 2,
      founderSlot: 2,
      is_active: true,
      isActive: true,
    };
    setAuth({ token: "f2-token", user: founder2 });
    stubDashboardApi(founder2);

    const data = await fetchDashboardData();
    expect(data.userProfile.avatar).toBeNull();
    expect(data.userProfile.role).toBe("Founder #2");

    render(
      <DashboardHero
        userName={data.userProfile.name}
        studio="Agara Studio"
        userRole={data.userProfile.role}
        avatar={data.userProfile.avatar}
        weather={MOCK_WEATHER}
      />,
    );
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
    expect(screen.getByText("MN")).toBeInTheDocument();
  });

  it("gives Admin users null avatar even if a malformed founderSlot=1 is present", async () => {
    const adminUser = {
      id: 10,
      email: "admin@agara.test",
      first_name: "Vikram",
      last_name: "Patel",
      firstName: "Vikram",
      lastName: "Patel",
      name: "Vikram Patel",
      role: "admin",
      rawRole: "admin",
      founder_slot: 1,
      founderSlot: 1,
      is_active: true,
      isActive: true,
    };
    setAuth({ token: "admin-token", user: adminUser });
    stubDashboardApi(adminUser);

    const data = await fetchDashboardData();
    expect(data.userProfile.avatar).toBeNull();
  });

  it("gives Client users null avatar", async () => {
    const clientUser = {
      id: 20,
      email: "client@acme.test",
      first_name: "Acme",
      last_name: "Corp",
      firstName: "Acme",
      lastName: "Corp",
      name: "Acme Corp",
      role: "client",
      rawRole: "client",
      founder_slot: 1,
      founderSlot: 1,
      is_active: true,
      isActive: true,
      client: { id: 5, name: "Acme Corp", companyName: "Acme Holdings" },
    };
    setAuth({ token: "client-token", user: clientUser });
    stubDashboardApi(clientUser);

    const data = await fetchDashboardData();
    expect(data.userProfile.avatar).toBeNull();
  });

  it("fails safely to null avatar & initials for missing, inactive, or deprecated Founder identities", async () => {
    const inactiveFounder = {
      id: 1,
      email: "inactive@agara.test",
      first_name: "Inactive",
      last_name: "Founder",
      name: "Inactive Founder",
      role: "founder",
      rawRole: "founder",
      founder_slot: 1,
      founderSlot: 1,
      is_active: false,
      isActive: false,
    };
    setAuth({ token: "inactive-tok", user: inactiveFounder });
    stubDashboardApi(inactiveFounder);
    const inactiveData = await fetchDashboardData();
    expect(inactiveData.userProfile.avatar).toBeNull();

    const legacyCoFounder = {
      id: 99,
      email: "cf@agara.test",
      first_name: "Legacy",
      last_name: "CF",
      name: "Legacy CF",
      role: "co_founder",
      rawRole: "co_founder",
      founder_slot: 1,
      founderSlot: 1,
      is_active: true,
      isActive: true,
    };
    setAuth({ token: "cf-tok", user: legacyCoFounder });
    stubDashboardApi(legacyCoFounder);
    const legacyData = await fetchDashboardData();
    expect(legacyData.userProfile.avatar).toBeNull();

    // Missing slot on founder also yields null & initials in DashboardHero
    render(
      <DashboardHero
        userName=""
        studio="Agara Studio"
        userRole="Founder"
        avatar={null}
        weather={MOCK_WEATHER}
      />,
    );
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
    expect(screen.getByText("U")).toBeInTheDocument();
  });

  it("renders valid image URL and switches permanently to initials fallback on image load error", () => {
    const { rerender } = render(
      <DashboardHero
        userName="Adarsh P"
        studio="Agara Studio"
        userRole="Founder #1"
        avatar="/adarsh-profile.png"
        weather={MOCK_WEATHER}
      />,
    );

    const img = screen.getByRole("img", { name: "Adarsh P" });
    expect(img).toHaveAttribute("src", "/adarsh-profile.png");

    // Simulate failed image load -> falls back to initials and unmounts failed <img>
    fireEvent.error(img);
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
    expect(screen.getByText("AP")).toBeInTheDocument();

    // Same broken URL re-render remains failed (no repeat retry loop)
    rerender(
      <DashboardHero
        userName="Adarsh P"
        studio="Agara Studio"
        userRole="Founder #1"
        avatar="/adarsh-profile.png"
        weather={MOCK_WEATHER}
      />,
    );
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
    expect(screen.getByText("AP")).toBeInTheDocument();

    // New valid avatar URL resets error state and renders image again
    rerender(
      <DashboardHero
        userName="Adarsh P"
        studio="Agara Studio"
        userRole="Founder #1"
        avatar="/updated-portrait.png"
        weather={MOCK_WEATHER}
      />,
    );
    expect(screen.getByRole("img", { name: "Adarsh P" })).toHaveAttribute("src", "/updated-portrait.png");
  });
});
