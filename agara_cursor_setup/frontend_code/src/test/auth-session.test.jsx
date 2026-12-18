import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes, RouterProvider, createMemoryRouter, useLocation } from "react-router-dom";
import { apiGet, apiRequest, ApiError, isNetworkError, login } from "@/lib/api";
import {
  AUTH_EXPIRED_EVENT,
  clearAuth,
  getApiToken,
  getAuthUser,
  sanitizeRedirectPath,
  setAuth,
} from "@/lib/auth/session";
import { LoginPage } from "@/pages/LoginPage";
import { router } from "@/routes/router";

function LocationProbe() {
  const location = useLocation();
  return <div data-testid="location-probe">{`${location.pathname}${location.search}`}</div>;
}

describe("F1-M1 Authentication & Session Hardening", () => {
  beforeEach(() => {
    clearAuth();
    vi.restoreAllMocks();
    vi.unstubAllEnvs();
  });

  it("does not attach an Authorization header when no session token exists", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ success: true, data: [] }), { status: 200 }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await apiGet("/api/projects/");

    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [, options] = fetchMock.mock.calls[0];
    expect(options.headers.Authorization).toBeUndefined();
  });

  it("ignores VITE_API_TOKEN fallback when no stored session token exists", async () => {
    vi.stubEnv("VITE_API_TOKEN", "hardcoded-env-token");
    vi.resetModules();

    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ success: true, data: [] }), { status: 200 }),
    );
    vi.stubGlobal("fetch", fetchMock);

    const { apiGet: freshApiGet } = await import("@/lib/api/client");
    await freshApiGet("/api/projects/");

    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [, options] = fetchMock.mock.calls[0];
    expect(options.headers.Authorization).toBeUndefined();
  });

  it("does not attach Authorization header for legacy dummy 'session-auth' token", async () => {
    setAuth({ token: "session-auth", user: { id: 1, role: "admin" } });
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ success: true, data: {} }), { status: 200 }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await apiGet("/api/auth/me/", { responseKey: "user" });

    const [, options] = fetchMock.mock.calls[0];
    expect(options.headers.Authorization).toBeUndefined();
  });

  it("attaches DRF Token Authorization header when a real stored token exists", async () => {
    setAuth({ token: "real-drf-token-123", user: { id: 2, role: "founder" } });
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ success: true, user: { id: 2, email: "f1@agara.test", role: "founder" } }), { status: 200 }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await apiGet("/api/auth/me/", { responseKey: "user" });

    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [, options] = fetchMock.mock.calls[0];
    expect(options.headers.Authorization).toBe("Token real-drf-token-123");
  });

  it("clears stored session and dispatches agara:auth-expired on authenticated 401", async () => {
    setAuth({ token: "expired-token", user: { id: 10, email: "admin@agara.test", role: "admin" } });
    const expiredHandler = vi.fn();
    window.addEventListener(AUTH_EXPIRED_EVENT, expiredHandler);

    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ detail: "Invalid token." }), { status: 401 }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(apiGet("/api/projects/")).rejects.toMatchObject({
      name: "ApiError",
      status: 401,
      message: "Invalid token.",
    });

    expect(getApiToken()).toBeNull();
    expect(getAuthUser()).toBeNull();
    expect(expiredHandler).toHaveBeenCalledTimes(1);
    window.removeEventListener(AUTH_EXPIRED_EVENT, expiredHandler);
  });

  it("does not clear session or emit agara:auth-expired when clearAuthOn401 is false", async () => {
    setAuth({ token: "active-token", user: { id: 10, role: "admin" } });
    const expiredHandler = vi.fn();
    window.addEventListener(AUTH_EXPIRED_EVENT, expiredHandler);

    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ detail: "Invalid credentials" }), { status: 401 }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(
      apiRequest("/api/auth/login/", { method: "POST", body: {}, includeAuth: false, clearAuthOn401: false }),
    ).rejects.toBeInstanceOf(ApiError);

    expect(getApiToken()).toBe("active-token");
    expect(expiredHandler).not.toHaveBeenCalled();
    window.removeEventListener(AUTH_EXPIRED_EVENT, expiredHandler);
  });

  it("preserves stored session on transient network failures", async () => {
    const savedUser = { id: 1, email: "founder@agara.test", role: "founder" };
    setAuth({ token: "valid-token-abc", user: savedUser });
    const expiredHandler = vi.fn();
    window.addEventListener(AUTH_EXPIRED_EVENT, expiredHandler);

    const fetchMock = vi.fn().mockRejectedValue(new TypeError("Failed to fetch"));
    vi.stubGlobal("fetch", fetchMock);

    let caughtError = null;
    try {
      await apiGet("/api/auth/me/", { responseKey: "user" });
    } catch (err) {
      caughtError = err;
    }

    expect(caughtError).toBeInstanceOf(ApiError);
    expect(caughtError.status).toBe(0);
    expect(isNetworkError(caughtError)).toBe(true);
    expect(getApiToken()).toBe("valid-token-abc");
    expect(getAuthUser()).toEqual(savedUser);
    expect(expiredHandler).not.toHaveBeenCalled();
    window.removeEventListener(AUTH_EXPIRED_EVENT, expiredHandler);
  });

  it("rejects login responses missing a real token instead of falling back to dummy token", async () => {
    const userPayload = { id: 1, email: "founder@agara.test", role: "founder" };

    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValueOnce(
        new Response(JSON.stringify({ success: true, user: userPayload }), { status: 200 }),
      ),
    );
    await expect(login("founder@agara.test", "secret123")).rejects.toMatchObject({
      name: "ApiError",
      status: 500,
    });

    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValueOnce(
        new Response(JSON.stringify({ success: true, token: "   ", user: userPayload }), { status: 200 }),
      ),
    );
    await expect(login("founder@agara.test", "secret123")).rejects.toMatchObject({
      name: "ApiError",
      status: 500,
    });
  });

  it("accepts login response with a real token and maps user", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            success: true,
            token: "drf-live-token-xyz",
            user: { id: 3, email: "admin@agara.test", first_name: "Asha", last_name: "Rao", role: "admin" },
          }),
          { status: 200 },
        ),
      ),
    );

    const result = await login("admin@agara.test", "secret123");
    expect(result.token).toBe("drf-live-token-xyz");
    expect(result.user.email).toBe("admin@agara.test");
    expect(result.user.rawRole).toBe("admin");
  });

  it("redirects /signup to /login while keeping /login and /reset-password active", async () => {
    const signupRouter = createMemoryRouter(router.routes, {
      initialEntries: ["/signup"],
    });

    const { unmount } = render(<RouterProvider router={signupRouter} />);

    await waitFor(() => {
      expect(signupRouter.state.location.pathname).toBe("/login");
    });
    expect(screen.getByRole("button", { name: /sign in/i })).toBeInTheDocument();
    unmount();

    const resetRouter = createMemoryRouter(router.routes, {
      initialEntries: ["/reset-password?uid=testuid&token=testtoken"],
    });

    render(<RouterProvider router={resetRouter} />);

    await waitFor(() => {
      expect(resetRouter.state.location.pathname).toBe("/reset-password");
    });
    expect(screen.getByText(/set new password/i)).toBeInTheDocument();
  });

  it("rejects unsafe redirect targets and allows safe same-origin relative paths", () => {
    expect(sanitizeRedirectPath(null)).toBe("/dashboard");
    expect(sanitizeRedirectPath("")).toBe("/dashboard");
    expect(sanitizeRedirectPath("//evil.com")).toBe("/dashboard");
    expect(sanitizeRedirectPath("///evil.com")).toBe("/dashboard");
    expect(sanitizeRedirectPath("https://evil.com/phish")).toBe("/dashboard");
    expect(sanitizeRedirectPath("http://localhost:3000/projects")).toBe("/dashboard");
    expect(sanitizeRedirectPath("javascript:alert(1)")).toBe("/dashboard");
    expect(sanitizeRedirectPath("/\\evil.com")).toBe("/dashboard");
    expect(sanitizeRedirectPath("/bad\npath")).toBe("/dashboard");
    expect(sanitizeRedirectPath("/app/projects/42?tab=boq#summary")).toBe("/app/projects/42?tab=boq#summary");
  });

  it("navigates to /dashboard after login when redirect query param is unsafe", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            success: true,
            token: "token-ok-1",
            user: { id: 1, email: "founder@agara.test", role: "founder" },
          }),
          { status: 200 },
        ),
      ),
    );

    render(
      <MemoryRouter initialEntries={["/login?redirect=https://evil.com"]}>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/dashboard" element={<LocationProbe />} />
        </Routes>
      </MemoryRouter>,
    );

    fireEvent.change(screen.getByLabelText(/email/i), { target: { value: "founder@agara.test" } });
    fireEvent.change(screen.getByLabelText(/password/i), { target: { value: "pass1234" } });
    fireEvent.click(screen.getByRole("button", { name: /sign in/i }));

    await waitFor(() => {
      expect(screen.getByTestId("location-probe")).toHaveTextContent("/dashboard");
    });
  });

  it("navigates to safe relative redirect target after login", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            success: true,
            token: "token-ok-2",
            user: { id: 1, email: "founder@agara.test", role: "founder" },
          }),
          { status: 200 },
        ),
      ),
    );

    render(
      <MemoryRouter initialEntries={["/login?redirect=%2Fapp%2Fprojects%2F9%3Ftab%3Dboq"]}>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/app/projects/:id" element={<LocationProbe />} />
        </Routes>
      </MemoryRouter>,
    );

    fireEvent.change(screen.getByLabelText(/email/i), { target: { value: "founder@agara.test" } });
    fireEvent.change(screen.getByLabelText(/password/i), { target: { value: "pass1234" } });
    fireEvent.click(screen.getByRole("button", { name: /sign in/i }));

    await waitFor(() => {
      expect(screen.getByTestId("location-probe")).toHaveTextContent("/app/projects/9?tab=boq");
    });
  });
});
