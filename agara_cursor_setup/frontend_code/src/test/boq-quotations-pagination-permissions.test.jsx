import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { clearAuth, setAuth } from "@/lib/auth/session";
import { CANONICAL_PERMISSION_KEYS } from "@/lib/auth/permissions";
import * as api from "@/lib/api";
import * as boqService from "@/services/boqService";
import * as quotationsService from "@/services/quotationsService";
import { generateQuotationFromBoq } from "@/lib/boq/generate-quotation-from-boq";
import { BoqHeaderActions } from "@/components/organisms/boq-header-actions";
import { BoqClientView } from "@/components/organisms/boq-client-view";
import { BoqDetailPage } from "@/pages/BoqDetailPage";
import { BoqNewPage } from "@/pages/BoqNewPage";
import { BoqQuantityTakeoffWizard } from "@/components/organisms/boq/boq-quantity-takeoff-wizard";
import { QuotationsHeaderActions } from "@/components/organisms/quotations-header-actions";
import { QuotationsClientView } from "@/components/organisms/quotations-client-view";
import { QuotationDetailActions } from "@/components/organisms/quotation-detail-actions";
import { QuotationDetailPage } from "@/pages/QuotationDetailPage";
import { ProjectDetailPage } from "@/pages/ProjectDetailPage";
import { ClientDetailPage } from "@/pages/ClientDetailPage";
import { ClientWorkspaceShell } from "@/components/organisms/client-workspace-shell";

function makeFounder(slot = 1) {
    return {
        id: slot,
        email: `founder${slot}@agara.test`,
        firstName: `Founder${slot}`,
        lastName: "User",
        name: `Founder ${slot}`,
        role: "founder",
        rawRole: "founder",
        founderSlot: slot,
        isActive: true,
        restrictions: {},
    };
}

function makeAdmin(restrictions = {}) {
    return {
        id: 20,
        email: "admin@agara.test",
        firstName: "Studio",
        lastName: "Admin",
        name: "Studio Admin",
        role: "admin",
        rawRole: "admin",
        founderSlot: null,
        isActive: true,
        restrictions,
    };
}

const FULL_ADMIN = makeAdmin(
    Object.fromEntries(CANONICAL_PERMISSION_KEYS.map((k) => [k, true]))
);

const CLIENT_USER = {
    id: 55,
    email: "client@agara.test",
    name: "Acme Client",
    role: "client",
    rawRole: "client",
    isActive: true,
    restrictions: Object.fromEntries(CANONICAL_PERMISSION_KEYS.map((k) => [k, true])),
};

const CO_FOUNDER_USER = {
    id: 77,
    email: "legacy@agara.test",
    name: "Legacy CoFounder",
    role: "co_founder",
    rawRole: "CO_FOUNDER",
    isActive: true,
    restrictions: Object.fromEntries(CANONICAL_PERMISSION_KEYS.map((k) => [k, true])),
};

function jsonResponse(body, status = 200) {
    return new Response(JSON.stringify(body), {
        status,
        headers: { "Content-Type": "application/json" },
    });
}

describe("F4-M3 BOQ & Quotations Pagination and Granular Permission Gating", () => {
    beforeEach(() => {
        clearAuth();
        vi.restoreAllMocks();
        setAuth({ token: "tok", user: makeFounder(1) });
    });

    describe("Scope A — Pagination, Deduplication, Loop Guards & Race Safety", () => {
        it("BOQ active & deleted lists paginate across multiple pages, deduplicate, and terminate cyclic links cleanly", async () => {
            const fetchMock = vi.fn(async (url) => {
                const u = String(url);
                if (u.endsWith("/api/boq/?client_id=14")) {
                    return jsonResponse({
                        success: true,
                        count: 2,
                        next: "http://localhost/api/boq/?client_id=14&page=2",
                        data: [
                            { id: 1, project: { id: 10, name: "Proj 1" }, total: "100", items: [] },
                            { id: 2, project: { id: 11, name: "Proj 2" }, total: "200", items: [] },
                        ],
                    });
                }
                if (u.includes("/api/boq/?client_id=14&page=2")) {
                    return jsonResponse({
                        success: true,
                        count: 3,
                        // Cyclic link back to page 1 must terminate cleanly without hanging
                        next: "http://localhost/api/boq/?client_id=14",
                        data: [
                            { id: 2, project: { id: 11, name: "Proj 2" }, total: "200", items: [] }, // duplicate across boundary
                            { id: 3, project: { id: 12, name: "Proj 3" }, total: "300", items: [] },
                        ],
                    });
                }
                if (u.endsWith("/api/boq/deleted/?client_id=14")) {
                    return jsonResponse({
                        success: true,
                        count: 2,
                        next: "/api/boq/deleted/?client_id=14&page=2",
                        data: [{ id: 101, project: { id: 10, name: "Del 1" }, total: "50", items: [] }],
                    });
                }
                if (u.includes("/api/boq/deleted/?client_id=14&page=2")) {
                    return jsonResponse({
                        success: true,
                        count: 2,
                        next: null,
                        data: [
                            { id: 101, project: { id: 10, name: "Del 1" }, total: "50", items: [] },
                            { id: 102, project: { id: 11, name: "Del 2" }, total: "75", items: [] },
                        ],
                    });
                }
                throw new Error(`Unexpected URL: ${u}`);
            });
            vi.stubGlobal("fetch", fetchMock);

            const activeBoqs = await api.getBoqs({ clientId: 14 });
            expect(activeBoqs.map((b) => b.id)).toEqual([1, 2, 3]);
            expect(fetchMock.mock.calls.filter(([u]) => String(u).includes("/api/boq/?"))).toHaveLength(2);

            const deletedBoqs = await api.getDeletedBoqs({ clientId: 14 });
            expect(deletedBoqs.items.map((b) => b.id)).toEqual([101, 102]);
        });

        it("Quotations active & deleted lists + getAllClients + getAllProjects paginate, deduplicate, and prevent infinite loops", async () => {
            const fetchMock = vi.fn(async (url) => {
                const u = String(url);
                if (u.endsWith("/api/quotations/?client_id=14")) {
                    return jsonResponse({
                        success: true,
                        count: 2,
                        next: "/api/quotations/?client_id=14&page=2",
                        data: [{ id: 11, title: "Q1", project: { id: 1, name: "P1" }, versions: [] }],
                    });
                }
                if (u.includes("/api/quotations/?client_id=14&page=2")) {
                    return jsonResponse({
                        success: true,
                        count: 2,
                        next: "/api/quotations/?client_id=14&page=2", // self-loop must terminate immediately
                        data: [
                            { id: 11, title: "Q1", project: { id: 1, name: "P1" }, versions: [] },
                            { id: 12, title: "Q2", project: { id: 2, name: "P2" }, versions: [] },
                        ],
                    });
                }
                if (u.endsWith("/api/quotations/deleted/?client_id=14")) {
                    return jsonResponse({
                        success: true,
                        count: 2,
                        next: "/api/quotations/deleted/?client_id=14&page=2",
                        data: [{ id: 21, title: "Del Q1", project: { id: 1, name: "P1" }, versions: [] }],
                    });
                }
                if (u.includes("/api/quotations/deleted/?client_id=14&page=2")) {
                    return jsonResponse({
                        success: true,
                        count: 2,
                        next: null,
                        data: [{ id: 22, title: "Del Q2", project: { id: 2, name: "P2" }, versions: [] }],
                    });
                }
                if (u.endsWith("/api/clients/")) {
                    return jsonResponse({
                        success: true,
                        count: 2,
                        next: "/api/clients/?page=2",
                        data: [{ id: 1, name: "Client One" }],
                    });
                }
                if (u.includes("/api/clients/?page=2")) {
                    return jsonResponse({
                        success: true,
                        count: 2,
                        next: null,
                        data: [
                            { id: 1, name: "Client One" },
                            { id: 2, name: "Client Two" },
                        ],
                    });
                }
                if (u.endsWith("/api/projects/")) {
                    return jsonResponse({
                        success: true,
                        count: 2,
                        next: "/api/projects/?page=2",
                        data: [{ id: 50, name: "Alpha" }],
                    });
                }
                if (u.includes("/api/projects/?page=2")) {
                    return jsonResponse({
                        success: true,
                        count: 2,
                        next: "/api/projects/",
                        data: [
                            { id: 50, name: "Alpha" },
                            { id: 51, name: "Beta" },
                        ],
                    });
                }
                throw new Error(`Unexpected URL: ${u}`);
            });
            vi.stubGlobal("fetch", fetchMock);

            const qRes = await api.getQuotations({ clientId: 14 });
            expect(qRes.items.map((q) => q.id)).toEqual([11, 12]);

            const delQRes = await api.getDeletedQuotations({ clientId: 14 });
            expect(delQRes.items.map((q) => q.id)).toEqual([21, 22]);

            const allClients = await api.getAllClients();
            expect(allClients.map((c) => c.id)).toEqual([1, 2]);

            const allProjects = await api.getAllProjects();
            expect(allProjects.map((p) => p.id)).toEqual([50, 51]);
        });

        it("BoqClientView & QuotationsClientView prevent stale responses across client switches and support Retry on page-2 failures", async () => {
            let resolveSlowBoq;
            vi.spyOn(boqService, "fetchBoqsForClient").mockImplementation((cid) => {
                if (String(cid) === "14") {
                    return new Promise((res) => {
                        resolveSlowBoq = res;
                    });
                }
                return Promise.resolve([{ id: 250, title: "Client 25 BOQ", projectName: "P25", total: 100, items: [] }]);
            });
            vi.spyOn(boqService, "fetchDeletedBoqs").mockResolvedValue([]);

            const { rerender } = render(
                <MemoryRouter>
                    <BoqClientView clientId="14" />
                </MemoryRouter>
            );

            // Switch immediately to client 25 before client 14 resolves
            rerender(
                <MemoryRouter>
                    <BoqClientView clientId="25" />
                </MemoryRouter>
            );

            await waitFor(() => {
                expect(screen.getByText("Client 25 BOQ")).toBeInTheDocument();
            });

            // Now resolve slow client 14 response -> must NOT overwrite client 25
            resolveSlowBoq([{ id: 140, title: "Stale Client 14 BOQ", projectName: "P14", total: 50, items: [] }]);
            await waitFor(() => {
                expect(screen.getByText("Client 25 BOQ")).toBeInTheDocument();
                expect(screen.queryByText("Stale Client 14 BOQ")).not.toBeInTheDocument();
            });

            // QuotationsClientView page-2 pagination failure -> Error + Retry recovers cleanly
            vi.stubGlobal(
                "fetch",
                vi.fn(async (url) => {
                    const u = String(url);
                    if (u.endsWith("/api/quotations/?client_id=14")) {
                        return jsonResponse({
                            success: true,
                            count: 2,
                            next: "/api/quotations/?client_id=14&page=2",
                            data: [{ id: 11, title: "Quote Page 1", project: { id: 1, name: "P1" }, versions: [] }],
                        });
                    }
                    if (u.includes("/api/quotations/?client_id=14&page=2")) {
                        return jsonResponse({ success: false, errors: { detail: "Page 2 failure" } }, 500);
                    }
                    return jsonResponse({ success: true, data: [] });
                })
            );

            render(
                <MemoryRouter>
                    <QuotationsClientView clientId="14" />
                </MemoryRouter>
            );

            await waitFor(() => {
                expect(screen.getByText(/Error loading quotations/i)).toBeInTheDocument();
            });
            expect(screen.queryByText("Quote Page 1")).not.toBeInTheDocument();

            // Retry recovers page 1 + 2
            vi.stubGlobal(
                "fetch",
                vi.fn(async (url) => {
                    const u = String(url);
                    if (u.endsWith("/api/quotations/?client_id=14")) {
                        return jsonResponse({
                            success: true,
                            count: 2,
                            next: "/api/quotations/?client_id=14&page=2",
                            data: [{ id: 11, title: "Quote Page 1", project: { id: 1, name: "P1" }, versions: [] }],
                        });
                    }
                    if (u.includes("/api/quotations/?client_id=14&page=2")) {
                        return jsonResponse({
                            success: true,
                            count: 2,
                            next: null,
                            data: [{ id: 12, title: "Quote Page 2", project: { id: 2, name: "P2" }, versions: [] }],
                        });
                    }
                    return jsonResponse({ success: true, data: [] });
                })
            );

            fireEvent.click(screen.getByRole("button", { name: "Retry" }));
            await waitFor(() => {
                expect(screen.getByText("Quote Page 1")).toBeInTheDocument();
                expect(screen.getByText("Quote Page 2")).toBeInTheDocument();
            });
        });

        it("ClientWorkspaceShell loads paginated clients and surfaces HTTP 500 with Retry instead of fake empty state", async () => {
            vi.stubGlobal(
                "fetch",
                vi.fn()
                    .mockResolvedValueOnce(jsonResponse({ success: false, message: "Clients outage" }, 500))
                    .mockResolvedValueOnce(
                        jsonResponse({
                            success: true,
                            count: 2,
                            next: "/api/clients/?page=2",
                            data: [{ id: 1, name: "Client Page 1" }],
                        })
                    )
                    .mockResolvedValueOnce(
                        jsonResponse({
                            success: true,
                            count: 2,
                            next: null,
                            data: [{ id: 2, name: "Client Page 2" }],
                        })
                    )
            );

            render(
                <MemoryRouter>
                    <ClientWorkspaceShell moduleTitle="BOQ Builder" moduleDescription="Desc" basePath="/boq">
                        {() => <div>Child</div>}
                    </ClientWorkspaceShell>
                </MemoryRouter>
            );

            await waitFor(() => {
                expect(screen.getByTestId("workspace-clients-error")).toBeInTheDocument();
            });

            fireEvent.click(screen.getByRole("button", { name: "Retry" }));
            await waitFor(() => {
                expect(screen.getByText("Client Page 1")).toBeInTheDocument();
                expect(screen.getByText("Client Page 2")).toBeInTheDocument();
            });
        });

        it("ClientWorkspaceShell refuses offline/seed fallback on network failure and recovers via Retry", async () => {
            vi.stubGlobal(
                "fetch",
                vi.fn()
                    .mockRejectedValueOnce(new TypeError("Failed to fetch"))
                    .mockResolvedValueOnce(
                        jsonResponse({
                            success: true,
                            count: 1,
                            next: null,
                            data: [{ id: 88, name: "Live Workspace Client" }],
                        })
                    )
            );

            render(
                <MemoryRouter>
                    <ClientWorkspaceShell moduleTitle="BOQ Builder" moduleDescription="Desc" basePath="/boq">
                        {() => <div>Child</div>}
                    </ClientWorkspaceShell>
                </MemoryRouter>
            );

            await waitFor(() => {
                expect(screen.getByTestId("workspace-clients-error")).toBeInTheDocument();
            });
            expect(screen.queryByText(/Sharma Residence|Vikram Mehta/i)).not.toBeInTheDocument();

            fireEvent.click(screen.getByRole("button", { name: "Retry" }));
            await waitFor(() => {
                expect(screen.getByText("Live Workspace Client")).toBeInTheDocument();
            });
        });

        it("ClientDetailPage prevents stale fetchQuotations responses from overwriting fresh data across Retry/route switches", async () => {
            let resolveClient14Slow;
            vi.stubGlobal(
                "fetch",
                vi.fn(async (url) => {
                    const u = String(url);
                    if (u.endsWith("/api/clients/14/")) {
                        return jsonResponse({ success: true, data: { id: 14, name: "Client 14", company: "Acme 14" } });
                    }
                    if (u.endsWith("/api/clients/15/")) {
                        return jsonResponse({ success: true, data: { id: 15, name: "Client 15", company: "Acme 15" } });
                    }
                    if (u.includes("/api/quotations/?client_id=14")) {
                        return await new Promise((resolve) => {
                            resolveClient14Slow = () =>
                                resolve(
                                    jsonResponse({
                                        success: true,
                                        count: 1,
                                        next: null,
                                        data: [{ id: 999, title: "Stale Client 14 Quote", amount: "100", status: "draft", versions: [] }],
                                    })
                                );
                        });
                    }
                    if (u.includes("/api/quotations/?client_id=15")) {
                        return jsonResponse({
                            success: true,
                            count: 1,
                            next: null,
                            data: [{ id: 101, title: "Fresh Client 15 Quote", amount: "2000", status: "draft", versions: [] }],
                        });
                    }
                    return jsonResponse({ success: true, data: [] });
                })
            );

            function RouteHarness() {
                return (
                    <Routes>
                        <Route path="/clients/:id" element={<ClientDetailPage />} />
                    </Routes>
                );
            }

            const { Link } = await import("react-router-dom");
            render(
                <MemoryRouter initialEntries={["/clients/14"]}>
                    <Link to="/clients/15">Go Client 15</Link>
                    <RouteHarness />
                </MemoryRouter>
            );

            await waitFor(() => {
                expect(resolveClient14Slow).toBeTypeOf("function");
            });

            fireEvent.click(screen.getByText("Go Client 15"));
            await waitFor(() => {
                expect(screen.getByText("Fresh Client 15 Quote")).toBeInTheDocument();
            });

            // Resolve stale Client 14 request after navigating to Client 15 -> must NOT overwrite Client 15 quotes
            resolveClient14Slow();
            await waitFor(() => {
                expect(screen.getByText("Fresh Client 15 Quote")).toBeInTheDocument();
            });
            expect(screen.queryByText("Stale Client 14 Quote")).not.toBeInTheDocument();
        });

        it("getBoqById fails closed on numeric 404s and safely paginates non-numeric slug lookups", async () => {
            const fetchMock = vi.fn(async (url) => {
                const u = String(url);
                if (u.endsWith("/api/boq/999/")) {
                    return jsonResponse({ success: false, message: "Not found" }, 404);
                }
                if (u === "/api/boq/" || u.endsWith("/api/boq/")) {
                    return jsonResponse({
                        success: true,
                        count: 2,
                        next: "/api/boq/?page=2",
                        data: [{ id: 1, project_id: 999, title: "", total: "500", items: [] }],
                    });
                }
                if (u.includes("/api/boq/?page=2")) {
                    return jsonResponse({
                        success: true,
                        count: 2,
                        next: null,
                        data: [{ id: 42, project: { id: 7, name: "Villa Aurora" }, title: "Villa Aurora", total: "2500", items: [] }],
                    });
                }
                return jsonResponse({ success: true, data: [] });
            });
            vi.stubGlobal("fetch", fetchMock);

            // Numeric 404 must fail closed without falling back to project_id=999 / empty-title BOQ
            await expect(api.getBoqById("999")).rejects.toThrow(/Not found|BOQ not found/i);
            expect(fetchMock.mock.calls.filter(([u]) => String(u) === "/api/boq/")).toHaveLength(0);

            // Non-numeric slug paginates to page 2
            const matched = await api.getBoqById("boq-villa-aurora");
            expect(matched?.id).toBe(42);
            expect(fetchMock.mock.calls.some(([u]) => String(u).includes("/api/boq/?page=2"))).toBe(true);

            // Unknown non-numeric slug does not match empty-title BOQ #1
            await expect(api.getBoqById("completely-missing-slug")).rejects.toThrow(/BOQ not found/i);
        });
    });

    describe("Scope B — Granular BOQ & Quotation Permission Gating", () => {
        it("denies BOQ & Quotation UI access cleanly with zero API requests for null, malformed, inactive, Client, and CO_FOUNDER actors", () => {
            const fetchMock = vi.fn();
            vi.stubGlobal("fetch", fetchMock);

            const deniedActors = [
                null,
                makeAdmin({}),
                makeAdmin({ "boq.view": "true", "quotations.view": 1 }),
                { ...makeAdmin({ "boq.view": true, "quotations.view": true }), isActive: false },
                CLIENT_USER,
                CO_FOUNDER_USER,
            ];

            for (const actor of deniedActors) {
                if (actor) setAuth({ token: "t", user: actor });
                else clearAuth();

                const u1 = render(<MemoryRouter><BoqClientView clientId="14" /></MemoryRouter>);
                expect(screen.getByTestId("boq-access-denied")).toBeInTheDocument();
                u1.unmount();

                const u2 = render(<MemoryRouter><BoqDetailPage /></MemoryRouter>);
                expect(screen.getByTestId("boq-detail-access-denied")).toBeInTheDocument();
                u2.unmount();

                const u3 = render(<MemoryRouter><BoqQuantityTakeoffWizard clientId="14" /></MemoryRouter>);
                expect(screen.getByTestId("boq-wizard-access-denied")).toBeInTheDocument();
                u3.unmount();

                const u4 = render(<MemoryRouter><QuotationsClientView clientId="14" /></MemoryRouter>);
                expect(screen.getByTestId("quotations-access-denied")).toBeInTheDocument();
                u4.unmount();

                const u5 = render(<MemoryRouter><QuotationDetailPage /></MemoryRouter>);
                expect(screen.getByTestId("quotation-access-denied")).toBeInTheDocument();
                u5.unmount();

                const u6 = render(
                    <MemoryRouter initialEntries={["/boq/new?project=7"]}>
                        <BoqNewPage />
                    </MemoryRouter>
                );
                expect(screen.getByTestId("boq-new-access-denied")).toBeInTheDocument();
                u6.unmount();

                const u7 = render(
                    <MemoryRouter>
                        <ClientWorkspaceShell moduleTitle="BOQ Builder" moduleDescription="Desc" basePath="/boq">
                            {() => <div>Child</div>}
                        </ClientWorkspaceShell>
                    </MemoryRouter>
                );
                expect(screen.getByTestId("workspace-access-denied")).toBeInTheDocument();
                u7.unmount();
            }

            // Missing clients.view or missing module view also blocks ClientWorkspaceShell before API fetch
            setAuth({ token: "boq-only", user: makeAdmin({ "boq.view": true }) });
            const uBoqOnly = render(
                <MemoryRouter>
                    <ClientWorkspaceShell moduleTitle="BOQ Builder" moduleDescription="Desc" basePath="/boq">
                        {() => <div>Child</div>}
                    </ClientWorkspaceShell>
                </MemoryRouter>
            );
            expect(screen.getByTestId("workspace-access-denied")).toBeInTheDocument();
            uBoqOnly.unmount();

            setAuth({ token: "clients-only", user: makeAdmin({ "clients.view": true }) });
            const uClientsOnly = render(
                <MemoryRouter>
                    <ClientWorkspaceShell moduleTitle="BOQ Builder" moduleDescription="Desc" basePath="/boq">
                        {() => <div>Child</div>}
                    </ClientWorkspaceShell>
                </MemoryRouter>
            );
            expect(screen.getByTestId("workspace-access-denied")).toBeInTheDocument();
            uClientsOnly.unmount();

            // Admin with boq.view ONLY (no boq.create) cannot trigger getProjectById in BoqNewPage
            setAuth({ token: "boq-view-new", user: makeAdmin({ "boq.view": true, "projects.view": true }) });
            const uBoqViewNew = render(
                <MemoryRouter initialEntries={["/boq/new?project=7"]}>
                    <BoqNewPage />
                </MemoryRouter>
            );
            expect(screen.getByTestId("boq-new-access-denied")).toBeInTheDocument();
            uBoqViewNew.unmount();

            expect(fetchMock).not.toHaveBeenCalled();
        });

        it("gates BOQ header, list/recycle bin, detail actions, wizard, and ProjectDetailPage tabs by exact boq.* permissions", async () => {
            const fetchMock = vi.fn(async (url) => {
                const u = String(url);
                if (u.includes("/api/boq/?client_id=14")) {
                    return jsonResponse({
                        success: true,
                        count: 1,
                        next: null,
                        data: [{ id: 50, project: { id: 7, name: "Villa" }, total: "1000", items: [] }],
                    });
                }
                if (u.endsWith("/api/boq/50/")) {
                    return jsonResponse({
                        success: true,
                        data: { id: 50, project: { id: 7, name: "Villa" }, total: "1000", items: [] },
                    });
                }
                if (u.endsWith("/api/projects/7/")) {
                    return jsonResponse({ success: true, data: { id: 7, name: "Villa" } });
                }
                if (u.includes("/api/designs/")) return jsonResponse({ success: true, data: [] });
                if (u.includes("/api/milestones/")) return jsonResponse({ success: true, data: [] });
                if (u.includes("/api/site-progress/")) return jsonResponse({ success: true, data: {} });
                return jsonResponse({ success: true, data: [] });
            });
            vi.stubGlobal("fetch", fetchMock);

            // Admin with boq.view ONLY (no create/update/delete/restore, no quotations.create/view)
            setAuth({ token: "boq-view-only", user: makeAdmin({ "boq.view": true, "projects.view": true }) });

            const h = render(<MemoryRouter><BoqHeaderActions clientId="14" /></MemoryRouter>);
            expect(screen.queryByTestId("new-boq-takeoff-btn")).not.toBeInTheDocument();
            h.unmount();

            const listRender = render(<MemoryRouter><BoqClientView clientId="14" /></MemoryRouter>);
            await waitFor(() => {
                expect(screen.getByTestId("boq-card-50")).toBeInTheDocument();
            });
            expect(screen.queryByTestId("tab-recycle-bin")).not.toBeInTheDocument();
            expect(screen.queryByTestId("delete-boq-btn-50")).not.toBeInTheDocument();
            expect(fetchMock.mock.calls.filter(([u]) => String(u).includes("/api/boq/deleted/"))).toHaveLength(0);
            listRender.unmount();

            const detailRender = render(
                <MemoryRouter initialEntries={["/boq/50"]}>
                    <Routes>
                        <Route path="/boq/:id" element={<BoqDetailPage />} />
                    </Routes>
                </MemoryRouter>
            );
            await waitFor(() => {
                expect(screen.getByText(/BOQ #50 — Villa/)).toBeInTheDocument();
            });
            expect(screen.queryByRole("button", { name: /Recalculate from Library/i })).not.toBeInTheDocument();
            expect(screen.queryByRole("button", { name: /Create Quotation/i })).not.toBeInTheDocument();
            expect(fetchMock.mock.calls.filter(([u]) => String(u).includes("/api/materials/"))).toHaveLength(0);
            detailRender.unmount();

            // ProjectDetailPage hides Quotation tab when quotations.view is absent while keeping BOQ tab
            const projRender = render(
                <MemoryRouter initialEntries={["/app/projects/7"]}>
                    <Routes>
                        <Route path="/app/projects/:id" element={<ProjectDetailPage />} />
                    </Routes>
                </MemoryRouter>
            );
            await waitFor(() => {
                expect(screen.getByText("Villa")).toBeInTheDocument();
            });
            expect(screen.getByRole("tab", { name: "BOQ" })).toBeInTheDocument();
            expect(screen.queryByRole("tab", { name: "Quotation" })).not.toBeInTheDocument();
            expect(fetchMock.mock.calls.filter(([u]) => String(u).includes("/api/quotations/"))).toHaveLength(0);
            projRender.unmount();
        });

        it("gates Quotation list, create dialog, client detail card, and detail actions by exact quotations.* permissions and enforces Founder-only permanent delete", async () => {
            const fetchMock = vi.fn(async (url) => {
                const u = String(url);
                if (u.includes("/api/quotations/?client_id=14")) {
                    return jsonResponse({
                        success: true,
                        count: 1,
                        next: null,
                        data: [{ id: 10, title: "Client Quote", project: { id: 7, name: "Villa" }, amount: "5000", status: "draft", versions: [] }],
                    });
                }
                if (u.includes("/api/quotations/deleted/")) {
                    return jsonResponse({
                        success: true,
                        count: 1,
                        next: null,
                        data: [{ id: 90, title: "Deleted Quote", project: { id: 7, name: "Villa" }, amount: "1000", status: "draft", versions: [] }],
                    });
                }
                if (u.includes("/api/boq/deleted/")) {
                    return jsonResponse({
                        success: true,
                        count: 1,
                        next: null,
                        data: [{ id: 91, project: { id: 7, name: "Villa" }, total: "1000", items: [] }],
                    });
                }
                if (u.endsWith("/api/quotations/10/")) {
                    return jsonResponse({
                        success: true,
                        data: {
                            id: 10,
                            title: "Client Quote",
                            project: { id: 7, name: "Villa", client_id: 14 },
                            status: "draft",
                            taxRate: "18.00",
                            validUntil: "2026-12-31",
                            amount: "1180.00",
                            versions: [{ version: 1, amount: 1180, changes: "Init", createdAt: "2026-10-01" }],
                            currentVersion: {
                                id: 101,
                                versionNumber: 1,
                                subtotal: "1000.00",
                                discount: "0.00",
                                taxAmount: "180.00",
                                grandTotal: "1180.00",
                                isCurrent: true,
                                isSuperseded: false,
                                isFrozen: true,
                                pdfSecureUrl: "https://cdn.example.com/quote-10.pdf",
                                lineItems: [{ id: 1, description: "Marble", quantity: 1, unit: "lot", rate: 1000, amount: 1000 }],
                            },
                        },
                    });
                }
                if (u.endsWith("/api/quotations/10/versions/")) {
                    return jsonResponse({ success: true, versions: [] });
                }
                if (u.endsWith("/api/clients/14/")) {
                    return jsonResponse({ success: true, data: { id: 14, name: "Acme", company: "Acme" } });
                }
                return jsonResponse({ success: true, data: [] });
            });
            vi.stubGlobal("fetch", fetchMock);

            // 1. ClientDetailPage with clients.view=true ONLY (quotations.view=false) hides Quotations card & fires 0 quotation calls
            setAuth({ token: "clients-only", user: makeAdmin({ "clients.view": true }) });
            const cRender = render(
                <MemoryRouter initialEntries={["/clients/14"]}>
                    <Routes>
                        <Route path="/clients/:id" element={<ClientDetailPage />} />
                    </Routes>
                </MemoryRouter>
            );
            await waitFor(() => {
                expect(screen.getByRole("heading", { name: "Acme" })).toBeInTheDocument();
            });
            expect(screen.queryByTestId("client-detail-quotations-card")).not.toBeInTheDocument();
            expect(fetchMock.mock.calls.filter(([u]) => String(u).includes("/api/quotations/"))).toHaveLength(0);
            cRender.unmount();

            // 2. quotations.view ONLY -> no New Quotation, no Delete, no Recycle Bin, read-only detail (except View PDF of existing URL)
            setAuth({ token: "q-view", user: makeAdmin({ "quotations.view": true }) });

            const hRender = render(<MemoryRouter><QuotationsHeaderActions clientId="14" /></MemoryRouter>);
            expect(screen.queryByTestId("new-quotation-btn")).not.toBeInTheDocument();
            hRender.unmount();

            const qClient = render(<MemoryRouter><QuotationsClientView clientId="14" /></MemoryRouter>);
            await waitFor(() => {
                expect(screen.getByText("Client Quote")).toBeInTheDocument();
            });
            expect(screen.queryByTestId("tab-recycle-bin")).not.toBeInTheDocument();
            expect(screen.queryByTestId("delete-quotation-btn-10")).not.toBeInTheDocument();
            expect(fetchMock.mock.calls.filter(([u]) => String(u).includes("/api/quotations/deleted/"))).toHaveLength(0);
            qClient.unmount();

            const qDetail = render(
                <MemoryRouter initialEntries={["/quotations/10"]}>
                    <Routes>
                        <Route path="/quotations/:id" element={<QuotationDetailPage />} />
                    </Routes>
                </MemoryRouter>
            );
            await waitFor(() => {
                expect(screen.getByText("Client Quote")).toBeInTheDocument();
            });
            expect(screen.queryByRole("button", { name: /New Revision/i })).not.toBeInTheDocument();
            expect(screen.queryByRole("button", { name: /Create Revision/i })).not.toBeInTheDocument();
            expect(screen.queryByRole("button", { name: /Send for Approval/i })).not.toBeInTheDocument();
            expect(screen.queryByRole("button", { name: /Save Changes/i })).not.toBeInTheDocument();
            expect(screen.queryByTestId("quotation-regenerate-pdf-btn")).not.toBeInTheDocument();
            expect(screen.getByTestId("quotation-view-pdf-btn")).toBeInTheDocument();
            qDetail.unmount();

            // 3. Full Admin (all 56 keys) CANNOT permanently delete BOQ or Quotation in UI (Founder-only!)
            setAuth({ token: "full-admin", user: FULL_ADMIN });
            const fullAdminQuo = render(<MemoryRouter><QuotationsClientView clientId="14" activeTab="recycle-bin" /></MemoryRouter>);
            await waitFor(() => {
                expect(screen.getByText("Deleted Quote")).toBeInTheDocument();
            });
            expect(screen.getByRole("button", { name: /Restore/i })).toBeInTheDocument();
            expect(screen.queryByRole("button", { name: /Permanent Delete/i })).not.toBeInTheDocument();
            fullAdminQuo.unmount();

            const fullAdminBoq = render(<MemoryRouter><BoqClientView clientId="14" activeTab="recycle-bin" /></MemoryRouter>);
            await waitFor(() => {
                expect(screen.getByTestId("deleted-boq-card-91")).toBeInTheDocument();
            });
            expect(screen.getByTestId("restore-boq-btn-91")).toBeInTheDocument();
            expect(screen.queryByTestId("permanent-delete-boq-btn-91")).not.toBeInTheDocument();
            fullAdminBoq.unmount();

            // 4. Freeze-first PDF requires BOTH quotations.generate_pdf AND quotations.freeze
            setAuth({
                token: "pdf-no-freeze",
                user: makeAdmin({ "quotations.view": true, "quotations.generate_pdf": true }),
            });
            const aRender = render(
                <QuotationDetailActions
                    quoteId={10}
                    status="draft"
                    currentVersion={{ id: 101, versionNumber: 1, isFrozen: false, isSuperseded: false, pdfSecureUrl: "" }}
                />
            );
            expect(screen.queryByRole("button", { name: /Freeze Version/i })).not.toBeInTheDocument();
            expect(screen.queryByTestId("quotation-generate-pdf-btn")).not.toBeInTheDocument();
            aRender.unmount();
        });

        it("enforces granular BOQ & Quotation service mutation guards with zero network requests when denied", async () => {
            const fetchMock = vi.fn();
            vi.stubGlobal("fetch", fetchMock);

            const viewOnly = makeAdmin({ "boq.view": true, "quotations.view": true });
            const deniedActors = [viewOnly, null, CLIENT_USER, CO_FOUNDER_USER];

            for (const actor of deniedActors) {
                await expect(boqService.createBoqRecord({}, { actor })).rejects.toThrow(/permission/i);
                await expect(boqService.updateBoqItemRecord(1, { rate: 10 }, { actor })).rejects.toThrow(/permission/i);
                await expect(boqService.deleteBoqRecord(1, { actor })).rejects.toThrow(/permission/i);
                await expect(boqService.restoreBoqRecord(1, { actor })).rejects.toThrow(/permission/i);
                await expect(boqService.permanentDeleteBoqRecord(1, { actor })).rejects.toThrow(/Founder/i);
                await expect(boqService.fetchDeletedBoqs({}, { actor })).rejects.toThrow(/permission/i);

                await expect(generateQuotationFromBoq({ id: 1, projectId: 7, items: [] }, "by_trade", { actor })).rejects.toThrow(/permission/i);

                await expect(quotationsService.createQuotationRecord({}, {}, { actor })).rejects.toThrow(/permission/i);
                await expect(quotationsService.updateQuotationRecord(1, { status: "sent" }, { actor })).rejects.toThrow(/permission/i);
                await expect(quotationsService.createQuotationVersionRecord(1, {}, { actor })).rejects.toThrow(/permission/i);
                await expect(quotationsService.freezeQuotationVersionRecord(1, { actor })).rejects.toThrow(/permission/i);
                await expect(quotationsService.addLineItemRecord(1, {}, { actor })).rejects.toThrow(/permission/i);
                await expect(quotationsService.updateLineItemRecord(1, 2, {}, { actor })).rejects.toThrow(/permission/i);
                await expect(quotationsService.deleteLineItemRecord(1, 2, { actor })).rejects.toThrow(/permission/i);
                await expect(quotationsService.deleteQuotationRecord(1, { actor })).rejects.toThrow(/permission/i);
                await expect(quotationsService.restoreQuotationRecord(1, { actor })).rejects.toThrow(/permission/i);
                await expect(quotationsService.permanentDeleteQuotationRecord(1, { actor })).rejects.toThrow(/Founder/i);
                await expect(quotationsService.fetchDeletedQuotations({}, { actor })).rejects.toThrow(/permission/i);
            }

            // Full Admin cannot permanently delete BOQ or Quotation at service layer either
            await expect(boqService.permanentDeleteBoqRecord(1, { actor: FULL_ADMIN })).rejects.toThrow(/Founder/i);
            await expect(quotationsService.permanentDeleteQuotationRecord(1, { actor: FULL_ADMIN })).rejects.toThrow(/Founder/i);

            // Admin with quotations.generate_pdf=true & quotations.freeze=false cannot freeze-first generate PDF
            await expect(
                quotationsService.generateQuotationPdfRecord(1, false, {
                    actor: makeAdmin({ "quotations.view": true, "quotations.generate_pdf": true }),
                })
            ).rejects.toThrow(/freeze/i);

            expect(fetchMock).not.toHaveBeenCalled();
        });
    });
});
