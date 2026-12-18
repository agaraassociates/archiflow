import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { clearAuth, setAuth } from "@/lib/auth/session";
import * as api from "@/lib/api";
import { mapQuotationToApi, mapApiQuotation } from "@/lib/api/mappers/quotations";
import { fetchQuotationsForClient } from "@/services/quotationsService";
import { QuotationDetailActions } from "@/components/organisms/quotation-detail-actions";
import { QuotationCreateDialog } from "@/components/organisms/quotation-create-dialog";
import { QuotationsClientView } from "@/components/organisms/quotations-client-view";
import { QuotationDetailPage } from "@/pages/QuotationDetailPage";
import { ClientDetailPage } from "@/pages/ClientDetailPage";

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

function jsonResponse(body, status = 200) {
    return new Response(JSON.stringify(body), {
        status,
        headers: { "Content-Type": "application/json" },
    });
}

function makeQuotationApiPayload(overrides = {}) {
    return {
        id: 10,
        project: { id: 77, name: "Villa Aurora", client_id: 14, clientName: "Acme Builders" },
        projectId: 77,
        projectName: "Villa Aurora",
        clientId: 14,
        clientName: "Acme Builders",
        title: "Interior Fitout Quote",
        status: "draft",
        validUntil: "2026-12-31",
        taxRate: "18.00",
        amount: "11800.00",
        versions: [
            { version: 1, amount: 5000, changes: "Initial draft", createdAt: "2026-10-01" },
            { version: 2, amount: 11800, changes: "Added marble", createdAt: "2026-10-05" },
        ],
        currentVersion: {
            id: 202,
            quotation: 10,
            versionNumber: 2,
            revisionNotes: "Added marble",
            discount: "0.00",
            subtotal: "10000.00",
            taxAmount: "1800.00",
            grandTotal: "11800.00",
            isCurrent: true,
            isSuperseded: false,
            isFrozen: false,
            pdfSecureUrl: "",
            lineItems: [
                {
                    id: 501,
                    source: "manual",
                    description: "Italian Marble",
                    quantity: 10,
                    unit: "sqft",
                    rate: 1000,
                    amount: 10000,
                },
            ],
        },
        ...overrides,
    };
}

describe("F4-M2 Quotations Data Integrity & Dialog Safety", () => {
    beforeEach(() => {
        clearAuth();
        vi.restoreAllMocks();
        setAuth({ token: "test-token", user: FOUNDER_USER });
    });

    it("QUO-02: prevents Freeze Version & freeze-first Generate PDF on unfrozen sent/approved quotations with revision guidance", () => {
        const freezeSpy = vi.spyOn(api, "freezeQuotationVersion").mockResolvedValue({});

        const { rerender } = render(
            <QuotationDetailActions
                quoteId={10}
                status="sent"
                currentVersion={{
                    id: 202,
                    versionNumber: 2,
                    isFrozen: false,
                    isSuperseded: false,
                    pdfSecureUrl: "",
                }}
                onCreateRevision={vi.fn()}
            />
        );

        expect(screen.queryByRole("button", { name: /Freeze Version/i })).not.toBeInTheDocument();
        expect(screen.queryByTestId("quotation-generate-pdf-btn")).not.toBeInTheDocument();
        expect(screen.getByTestId("quotation-freeze-locked-guidance")).toHaveTextContent(
            /new revision/i
        );
        expect(freezeSpy).not.toHaveBeenCalled();

        // Already-frozen approved version still allows generating official PDF
        rerender(
            <QuotationDetailActions
                quoteId={10}
                status="approved"
                currentVersion={{
                    id: 202,
                    versionNumber: 2,
                    isFrozen: true,
                    isSuperseded: false,
                    pdfSecureUrl: "",
                }}
                onCreateRevision={vi.fn()}
            />
        );
        expect(screen.getByTestId("quotation-generate-pdf-btn")).toBeInTheDocument();

        // Draft unfrozen version preserves freeze-first PDF behavior
        rerender(
            <QuotationDetailActions
                quoteId={10}
                status="draft"
                currentVersion={{
                    id: 202,
                    versionNumber: 2,
                    isFrozen: false,
                    isSuperseded: false,
                    pdfSecureUrl: "",
                }}
                onCreateRevision={vi.fn()}
            />
        );
        expect(screen.getByRole("button", { name: /Freeze Version/i })).toBeInTheDocument();
        expect(screen.getByTestId("quotation-generate-pdf-btn")).toBeInTheDocument();
    });

    it("QUO-04: QuotationCreateDialog paginates projects, enforces strict client/active isolation, and blocks submission when no project exists", async () => {
        const fetchMock = vi.fn(async (url) => {
            const u = String(url);
            if (u.includes("/api/projects/") && !u.includes("page=2")) {
                return jsonResponse({
                    success: true,
                    count: 3,
                    next: "/api/projects/?client_id=14&page=2",
                    data: [
                        { id: 77, name: "Acme Active One", client_id: 14, is_deleted: false },
                        { id: 99, name: "Other Client Project", client_id: 999, is_deleted: false },
                    ],
                });
            }
            if (u.includes("page=2")) {
                return jsonResponse({
                    success: true,
                    count: 3,
                    next: null,
                    data: [
                        { id: 78, name: "Acme Deleted", client_id: 14, is_deleted: true },
                        { id: 79, name: "Acme Active Two", client_id: 14, is_deleted: false },
                    ],
                });
            }
            return jsonResponse({ success: true, data: [] });
        });
        vi.stubGlobal("fetch", fetchMock);

        const { rerender } = render(
            <MemoryRouter>
                <QuotationCreateDialog open={true} onOpenChange={vi.fn()} clientId="14" />
            </MemoryRouter>
        );

        await waitFor(() => {
            expect(screen.getByRole("option", { name: "Acme Active One" })).toBeInTheDocument();
            expect(screen.getByRole("option", { name: "Acme Active Two" })).toBeInTheDocument();
        });
        expect(screen.queryByRole("option", { name: "Other Client Project" })).not.toBeInTheDocument();
        expect(screen.queryByRole("option", { name: "Acme Deleted" })).not.toBeInTheDocument();

        // Client with zero active projects (only another client's project returned) -> fail closed & block submit
        vi.stubGlobal(
            "fetch",
            vi.fn().mockResolvedValue(
                jsonResponse({
                    success: true,
                    count: 1,
                    next: null,
                    data: [{ id: 99, name: "Other Client Only", client_id: 999, is_deleted: false }],
                })
            )
        );
        const createSpy = vi.spyOn(api, "createQuotation");

        rerender(
            <MemoryRouter>
                <QuotationCreateDialog open={true} onOpenChange={vi.fn()} clientId="25" />
            </MemoryRouter>
        );

        await waitFor(() => {
            expect(screen.getByTestId("quotation-create-no-projects")).toBeInTheDocument();
        });
        expect(screen.getByRole("button", { name: "Create Draft" })).toBeDisabled();
        expect(createSpy).not.toHaveBeenCalled();

        // Project fetch error -> displays Retry and recovers cleanly
        vi.stubGlobal(
            "fetch",
            vi.fn()
                .mockRejectedValueOnce(new TypeError("Network failure"))
                .mockResolvedValue(
                    jsonResponse({
                        success: true,
                        count: 1,
                        next: null,
                        data: [{ id: 88, name: "Recovered Project", client_id: 30, is_deleted: false }],
                    })
                )
        );
        rerender(
            <MemoryRouter>
                <QuotationCreateDialog open={true} onOpenChange={vi.fn()} clientId="30" />
            </MemoryRouter>
        );
        await waitFor(() => {
            expect(screen.getByTestId("quotation-create-projects-error")).toBeInTheDocument();
        });
        fireEvent.click(screen.getByTestId("quotation-create-projects-retry"));
        await waitFor(() => {
            expect(screen.getByRole("option", { name: "Recovered Project" })).toBeInTheDocument();
        });
    });

    it("QUO-05: getQuotations and getDeletedQuotations fail closed on unresolvable non-numeric IDs and fetchQuotationsForClient surfaces network errors", async () => {
        const fetchMock = vi.fn(async (url) => {
            const u = String(url);
            if (u.includes("/api/clients/")) {
                return jsonResponse({
                    success: true,
                    data: [{ id: 14, name: "Acme Builders", company: "Acme Corp" }],
                });
            }
            if (u.includes("/api/projects/")) {
                return jsonResponse({
                    success: true,
                    data: [{ id: 77, name: "Villa Aurora", client_id: 14 }],
                });
            }
            if (u.includes("/api/quotations/?client_id=14")) {
                return jsonResponse({
                    success: true,
                    data: [makeQuotationApiPayload()],
                });
            }
            throw new Error(`Unexpected URL called: ${u}`);
        });
        vi.stubGlobal("fetch", fetchMock);

        const resolved = await api.getQuotations({ clientId: "acme" });
        expect(resolved.items).toHaveLength(1);
        expect(fetchMock).toHaveBeenCalledWith(
            expect.stringContaining("/api/quotations/?client_id=14"),
            expect.anything()
        );

        fetchMock.mockClear();
        const emptyClientRes = await api.getQuotations({ clientId: "nonexistent-client" });
        expect(emptyClientRes.items).toEqual([]);
        expect(
            fetchMock.mock.calls.filter(([u]) => String(u).includes("/api/quotations/"))
        ).toHaveLength(0);

        fetchMock.mockClear();
        const emptyProjRes = await api.getQuotations({ projectId: "nonexistent-proj" });
        expect(emptyProjRes.items).toEqual([]);
        expect(
            fetchMock.mock.calls.filter(([u]) => String(u).includes("/api/quotations/"))
        ).toHaveLength(0);

        fetchMock.mockClear();
        const emptyDeletedClient = await api.getDeletedQuotations({ clientId: "nonexistent-client" });
        expect(emptyDeletedClient.items).toEqual([]);
        const emptyDeletedProj = await api.getDeletedQuotations({ projectId: "nonexistent-proj" });
        expect(emptyDeletedProj.items).toEqual([]);
        expect(
            fetchMock.mock.calls.filter(([u]) => String(u).includes("/api/quotations/deleted/"))
        ).toHaveLength(0);

        // Network failure in QuotationsClientView shows Retry rather than empty mock state
        vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
        await expect(fetchQuotationsForClient(14)).rejects.toThrow();

        render(
            <MemoryRouter>
                <QuotationsClientView clientId="14" />
            </MemoryRouter>
        );
        await waitFor(() => {
            expect(screen.getByText(/Error loading quotations/i)).toBeInTheDocument();
        });
        expect(screen.getByRole("button", { name: "Retry" })).toBeInTheDocument();
    });

    it("QUO-08: resets selectedVersionNum on route change, avoids fabricating failed version details, and provides Retry on detail and client detail", async () => {
        const quote10 = mapApiQuotation(makeQuotationApiPayload({ id: 10, title: "Quote Ten" }));
        const quote20 = mapApiQuotation(
            makeQuotationApiPayload({
                id: 20,
                title: "Quote Twenty",
                versions: [
                    { version: 1, amount: 4000, changes: "V1", createdAt: "2026-10-01" },
                    { version: 2, amount: 9000, changes: "V2", createdAt: "2026-10-05" },
                    { version: 3, amount: 15000, changes: "V3 Current", createdAt: "2026-10-10" },
                ],
                currentVersion: {
                    id: 303,
                    quotation: 20,
                    versionNumber: 3,
                    revisionNotes: "V3 Current",
                    discount: "0.00",
                    subtotal: "15000.00",
                    taxAmount: "0.00",
                    grandTotal: "15000.00",
                    isCurrent: true,
                    isSuperseded: false,
                    isFrozen: false,
                    lineItems: [],
                },
            })
        );

        vi.spyOn(api, "getQuotationById").mockImplementation(async (qid) => {
            if (String(qid) === "10") return quote10;
            if (String(qid) === "20") return quote20;
            return null;
        });

        // Initial getQuotationById failure triggers quotation-detail-error + Retry cleanly
        const getByIdSpy = vi.spyOn(api, "getQuotationById")
            .mockRejectedValueOnce(new Error("Quotation fetch 503"))
            .mockImplementation(async (qid) => {
                if (String(qid) === "10") return quote10;
                if (String(qid) === "20") return quote20;
                return null;
            });

        // Fail version details initially on Quote 10, then recover on Retry
        const versionsSpy = vi
            .spyOn(api, "getQuotationVersions")
            .mockRejectedValueOnce(new Error("Versions endpoint timeout"))
            .mockResolvedValue([
                {
                    id: 101,
                    version: 1,
                    versionNumber: 1,
                    subtotal: 6000,
                    discount: 1000,
                    taxAmount: 900,
                    grandTotal: 5900,
                    isCurrent: false,
                    isSuperseded: true,
                    isFrozen: true,
                    lineItems: [{ id: 1, description: "V1 Historical Item", quantity: 1, unit: "lot", rate: 6000, amount: 6000 }],
                },
                {
                    id: 202,
                    version: 2,
                    versionNumber: 2,
                    subtotal: 10000,
                    discount: 0,
                    taxAmount: 1800,
                    grandTotal: 11800,
                    isCurrent: true,
                    isSuperseded: false,
                    isFrozen: false,
                    lineItems: [],
                },
            ]);

        function RouteHarness() {
            const navigate = useNavigate();
            return (
                <>
                    <button type="button" onClick={() => navigate("/quotations/20")}>
                        Go To Quote 20
                    </button>
                    <Routes>
                        <Route path="/quotations/:id" element={<QuotationDetailPage />} />
                    </Routes>
                </>
            );
        }

        render(
            <MemoryRouter initialEntries={["/quotations/10"]}>
                <RouteHarness />
            </MemoryRouter>
        );

        await waitFor(() => {
            expect(screen.getByTestId("quotation-detail-error")).toBeInTheDocument();
        });
        fireEvent.click(screen.getByRole("button", { name: "Retry" }));
        expect(getByIdSpy).toHaveBeenCalledTimes(2);

        await waitFor(() => {
            expect(screen.getByText("Quote Ten")).toBeInTheDocument();
            expect(screen.getByTestId("quotation-versions-error")).toBeInTheDocument();
        });

        // Select historical Version 1 while versions failed -> must NOT fabricate discount 0 / tax 0 / frozen false
        fireEvent.click(screen.getByText("Version 1").closest("[role='button']"));
        await waitFor(() => {
            expect(screen.getByTestId("quotation-version-unavailable")).toBeInTheDocument();
        });
        expect(screen.getAllByText("Unavailable").length).toBeGreaterThanOrEqual(3);

        // Click Retry -> recovers authentic historical V1 data
        fireEvent.click(screen.getByTestId("quotation-versions-retry"));
        await waitFor(() => {
            expect(versionsSpy).toHaveBeenCalledTimes(2);
            expect(screen.getByText("V1 Historical Item")).toBeInTheDocument();
        });

        // Navigate to Quote 20 -> selectedVersionNum must reset to V3 Current (not remain stuck on Version 1)
        versionsSpy.mockResolvedValue([
            { id: 301, version: 1, versionNumber: 1, isCurrent: false, isSuperseded: true, isFrozen: true, lineItems: [] },
            { id: 303, version: 3, versionNumber: 3, isCurrent: true, isSuperseded: false, isFrozen: false, lineItems: [] },
        ]);
        fireEvent.click(screen.getByRole("button", { name: "Go To Quote 20" }));

        await waitFor(() => {
            expect(screen.getByText("Quote Twenty")).toBeInTheDocument();
        });
        expect(screen.queryByTestId("quotation-version-unavailable")).not.toBeInTheDocument();
        expect(screen.queryByText(/Version 1 \(Historical\)/i)).not.toBeInTheDocument();
    });

    it("QUO-08 (ClientDetailPage): displays explicit error + Retry when client quotation loading fails", async () => {
        vi.spyOn(api, "getClientById").mockResolvedValue({
            id: 14,
            name: "Acme Builders",
            company: "Acme Corp",
        });
        vi.spyOn(api, "getProjects").mockResolvedValue([]);
        vi.spyOn(api, "getClientCommunications").mockResolvedValue([]);
        const clientQuotesSpy = vi
            .spyOn(api, "getClientQuotations")
            .mockRejectedValueOnce(new Error("Quotations API 500"))
            .mockResolvedValue([
                {
                    id: 10,
                    title: "Recovered Quote",
                    projectName: "Villa Aurora",
                    amount: 11800,
                    status: "draft",
                },
            ]);

        render(
            <MemoryRouter initialEntries={["/clients/14"]}>
                <Routes>
                    <Route path="/clients/:id" element={<ClientDetailPage />} />
                </Routes>
            </MemoryRouter>
        );

        await waitFor(() => {
            expect(screen.getByTestId("client-quotations-error")).toBeInTheDocument();
        });
        expect(screen.getByText("Quotations API 500")).toBeInTheDocument();
        expect(screen.queryByText(/No quotations yet/i)).not.toBeInTheDocument();

        fireEvent.click(screen.getByTestId("client-quotations-retry"));
        await waitFor(() => {
            expect(clientQuotesSpy).toHaveBeenCalledTimes(2);
            expect(screen.getByText("Recovered Quote")).toBeInTheDocument();
        });
    });

    it("QUO-09: maps both taxRate & tax_rate, enforces discount at subtotal 0, removes duplicate Save Changes, blocks approval while dirty, and renders validUntil", async () => {
        expect(mapQuotationToApi({ title: "Q1", projectId: 7, tax_rate: 18 }).tax_rate).toBe(18);
        expect(mapQuotationToApi({ title: "Q2", projectId: 7, taxRate: 12 }).tax_rate).toBe(12);
        expect(mapQuotationToApi({ title: "Q3", projectId: 7, tax_rate: 0 }).tax_rate).toBe(0);

        const toastErrorSpy = vi.spyOn(toast, "error");
        const zeroSubtotalDraft = mapApiQuotation(
            makeQuotationApiPayload({
                id: 30,
                status: "draft",
                validUntil: "2026-11-30",
                taxRate: "0.00",
                amount: "0.00",
                versions: [{ version: 1, amount: 0, changes: "Empty draft", createdAt: "2026-10-01" }],
                currentVersion: {
                    id: 401,
                    quotation: 30,
                    versionNumber: 1,
                    discount: "0.00",
                    subtotal: "0.00",
                    taxAmount: "0.00",
                    grandTotal: "0.00",
                    isCurrent: true,
                    isSuperseded: false,
                    isFrozen: false,
                    lineItems: [],
                },
            })
        );

        vi.spyOn(api, "getQuotationById").mockResolvedValue(zeroSubtotalDraft);
        vi.spyOn(api, "getQuotationVersions").mockResolvedValue([zeroSubtotalDraft.currentVersion]);
        const updateSpy = vi.spyOn(api, "updateQuotation").mockResolvedValue({
            ...zeroSubtotalDraft,
            taxRate: 18,
            currentVersion: { ...zeroSubtotalDraft.currentVersion, discount: 0 },
        });

        render(
            <MemoryRouter initialEntries={["/quotations/30"]}>
                <Routes>
                    <Route path="/quotations/:id" element={<QuotationDetailPage />} />
                </Routes>
            </MemoryRouter>
        );

        await waitFor(() => {
            expect(screen.getByTestId("quotation-valid-until")).toHaveTextContent("Valid until 2026-11-30");
        });

        // Confirm duplicate Save Changes button was removed (strictly 1 in Financial Terms)
        expect(screen.getAllByRole("button", { name: "Save Changes" })).toHaveLength(1);

        // Positive discount when subtotal is 0 must be rejected before API PATCH
        const discountInput = screen.getByLabelText(/Discount/i);
        fireEvent.change(discountInput, { target: { value: "50" } });
        fireEvent.click(screen.getByRole("button", { name: "Save Changes" }));

        await waitFor(() => {
            expect(screen.getByText(/Discount cannot exceed the subtotal/i)).toBeInTheDocument();
        });
        expect(updateSpy).not.toHaveBeenCalled();

        // Reset discount to 0 and edit tax rate -> unsaved changes must block Send for Approval
        fireEvent.change(discountInput, { target: { value: "0" } });
        fireEvent.change(screen.getByLabelText(/Tax Rate/i), { target: { value: "18" } });

        expect(screen.getByTestId("quotation-unsaved-approval-note")).toBeInTheDocument();
        fireEvent.click(screen.getByRole("button", { name: "Send for Approval" }));

        expect(toastErrorSpy).toHaveBeenCalledWith(
            "Unsaved changes",
            expect.objectContaining({
                description: expect.stringMatching(/save your pending discount or tax rate/i),
            })
        );
        expect(updateSpy).not.toHaveBeenCalled();

        // Save pending edits first -> Send for Approval succeeds cleanly
        fireEvent.click(screen.getByRole("button", { name: "Save Changes" }));
        await waitFor(() => {
            expect(updateSpy).toHaveBeenCalledWith(30, { discount: 0, tax_rate: 18 });
        });

        fireEvent.click(screen.getByRole("button", { name: "Send for Approval" }));
        await waitFor(() => {
            expect(updateSpy).toHaveBeenCalledWith(30, { status: "sent" });
        });
    });
});
