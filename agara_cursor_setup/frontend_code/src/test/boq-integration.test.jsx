import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { toast } from "sonner";
import { clearAuth, setAuth } from "@/lib/auth/session";
import * as api from "@/lib/api";
import * as materialsService from "@/services/materialsService";
import { mapApiBoqItem, mapApiBoq } from "@/lib/api/mappers/boq";
import { calculateLineTotal, calculateBoqEstimate } from "@/lib/boq/estimate-calculator";
import { getTakeoffTemplate } from "@/lib/boq/takeoff-templates";
import { createMaterialCatalog } from "@/lib/boq/material-mapping";
import { generateBoqLinesFromTakeoff } from "@/lib/boq/generate-boq-from-takeoff";
import { fetchBoqsForClient } from "@/services/boqService";
import { BoqQuantityTakeoffWizard } from "@/components/organisms/boq/boq-quantity-takeoff-wizard";
import { BoqDetailPage } from "@/pages/BoqDetailPage";
import { BoqClientView } from "@/components/organisms/boq-client-view";
import { BoqListPage } from "@/pages/BoqListPage";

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

describe("F4-M1 BOQ Pricing Integrity & Wizard Safety", () => {
    beforeEach(() => {
        clearAuth();
        vi.restoreAllMocks();
        setAuth({ token: "test-token", user: FOUNDER_USER });
    });

    it("BOQ-01: mapApiBoqItem and estimate-calculator compute strict Quantity x Rate without fabricated GST/margin defaults", () => {
        const mappedItem = mapApiBoqItem({
            id: 10,
            material_id: 5,
            item_name: "Italian Marble",
            quantity: "100",
            rate: "250",
            amount: "25000",
        });

        expect(mappedItem.gst).toBe(0);
        expect(mappedItem.labour).toBe(0);
        expect(mappedItem.margin).toBe(0);
        expect(mappedItem.amount).toBe(25000);
        expect(calculateLineTotal(mappedItem).total).toBe(25000);

        // Missing/undefined numeric fields never produce NaN
        expect(calculateLineTotal({ quantity: undefined, rate: undefined }).total).toBe(0);

        const boq = mapApiBoq({
            id: 42,
            project: { id: 7, name: "Villa Aurora" },
            total: "25000",
            items: [
                {
                    id: 10,
                    material_id: 5,
                    item_name: "Italian Marble",
                    quantity: 100,
                    rate: 250,
                    amount: 25000,
                },
            ],
        });

        const estimate = calculateBoqEstimate(boq.items);
        expect(estimate.subtotal).toBe(25000);
        expect(estimate.gst).toBe(0);
        expect(estimate.margin).toBe(0);
        expect(estimate.grandTotal).toBe(25000);
    });

    it("BOQ-04: createMaterialCatalog resolves dynamic category IDs and findMaterialForField returns null instead of safeCatalog[0]", () => {
        const dynamicCategories = [
            { id: 99, name: "Interiors" },
            { id: 88, name: "Civil & Structure" },
        ];
        const catalogMaterials = [
            {
                id: 101,
                name: "Vitrified Tile 2x2",
                sku: "FLR-01",
                categoryId: 99,
                categoryName: "Interiors",
                unit: "sq.ft",
                currentPrice: 120,
                rate: 120,
            },
            {
                id: 102,
                name: "OPC 53 Grade Cement",
                sku: "CIV-01",
                categoryId: 88,
                categoryName: "Civil & Structure",
                unit: "bag",
                currentPrice: 420,
                rate: 420,
            },
        ];

        const catalog = createMaterialCatalog(catalogMaterials, dynamicCategories);

        // Should match Interiors/Vitrified Tiles despite custom backend PK 99 (not legacy hardcoded 3)
        const matchedTile = catalog.findMaterialForField({
            id: "vitrified_tiles",
            label: "Vitrified Tiles",
            categoryId: "interior",
            subcategoryId: "tiles",
            unit: "sq.ft",
        });
        expect(matchedTile?.id).toBe(101);

        // Unmatched trade field (e.g. MEP electrical when no electrical category exists) returns null, NOT catalog[0]
        const unmatched = catalog.findMaterialForField({
            id: "electrical_points",
            label: "Electrical Points",
            categoryId: "electrical",
            subcategoryId: "wiring",
            unit: "pts",
        });
        expect(unmatched).toBeNull();

        // generateBoqLinesFromTakeoff preserves unmatched row with materialId: null instead of misbinding
        const generated = generateBoqLinesFromTakeoff(
            {
                projectType: "residential",
                quantities: { cove_lighting: 15, vitrified_tiles: 200 },
                materialOverrides: {},
                rooms: [],
            },
            catalog
        );
        const elecLine = generated.find((l) => l.takeoffFieldId === "cove_lighting");
        expect(elecLine).toBeTruthy();
        expect(elecLine.materialId).toBeNull();
        expect(elecLine.hasCatalogMatch).toBe(false);
        expect(elecLine.gst).toBe(0);
        expect(elecLine.margin).toBe(0);
    });

    it("BOQ-05: getTakeoffTemplate handles unknown or null Project.type safely without throwing", () => {
        const customVilla = getTakeoffTemplate("villa_custom");
        expect(customVilla.label).toBe("villa custom");
        expect(customVilla.sections.length).toBeGreaterThan(0);

        const emptyType = getTakeoffTemplate(null);
        expect(emptyType.projectType).toBe("residential");
        expect(emptyType.label).toBe("Residential");
        expect(emptyType.sections.length).toBeGreaterThan(0);

        const mixedCase = getTakeoffTemplate("Commercial-Interior");
        expect(mixedCase.projectType).toBe("commercial_interior");
    });

    it("BOQ-06: getBoqs parses /api/clients/ data envelope and fails closed when non-numeric clientId/projectId resolution fails", async () => {
        const fetchMock = vi.fn(async (url) => {
            const u = String(url);
            if (u.includes("/api/clients/")) {
                return jsonResponse({
                    success: true,
                    data: [{ id: 14, name: "Acme Builders", company: "Acme Corp" }],
                });
            }
            if (u.includes("/api/boq/?client_id=14")) {
                return jsonResponse({
                    success: true,
                    data: [{ id: 701, project: { id: 9, name: "Acme HQ" }, total: "10000", items: [] }],
                });
            }
            if (u.includes("/api/projects/")) {
                return jsonResponse({ success: true, data: [] });
            }
            throw new Error(`Unexpected URL called: ${u}`);
        });
        vi.stubGlobal("fetch", fetchMock);

        const resolved = await api.getBoqs({ clientId: "acme" });
        expect(Array.isArray(resolved) ? resolved : resolved.results).toHaveLength(1);
        expect(fetchMock).toHaveBeenCalledWith(
            expect.stringContaining("/api/boq/?client_id=14"),
            expect.anything()
        );

        fetchMock.mockClear();
        // Unresolvable non-numeric client slug must NOT hit unfiltered /api/boq/
        const failedClient = await api.getBoqs({ clientId: "unknown-slug" });
        expect(failedClient).toEqual([]);
        const boqCallsAfterFail = fetchMock.mock.calls.filter(([u]) =>
            String(u).includes("/api/boq/")
        );
        expect(boqCallsAfterFail).toHaveLength(0);

        fetchMock.mockClear();
        // Unresolvable non-numeric project slug in getDeletedBoqs must NOT hit unfiltered /api/boq/deleted/
        const failedDeleted = await api.getDeletedBoqs({ projectId: "nonexistent-project" });
        expect(failedDeleted).toEqual(
            expect.objectContaining({ results: [], count: 0, next: null, previous: null })
        );
        const deletedBoqCalls = fetchMock.mock.calls.filter(([u]) =>
            String(u).includes("/api/boq/deleted/")
        );
        expect(deletedBoqCalls).toHaveLength(0);
    });

    it("BOQ-08: fetchBoqsForClient propagates network errors and BoqClientView renders Retry", async () => {
        vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));

        await expect(fetchBoqsForClient(14)).rejects.toThrow();

        render(
            <MemoryRouter>
                <BoqClientView clientId="14" />
            </MemoryRouter>
        );

        await waitFor(() => {
            expect(screen.getByRole("button", { name: "Retry" })).toBeInTheDocument();
        });
        expect(screen.queryByText(/No BOQs/i)).not.toBeInTheDocument();

        // Retry recovers cleanly
        vi.stubGlobal(
            "fetch",
            vi.fn().mockResolvedValue(
                jsonResponse({
                    success: true,
                    data: [
                        {
                            id: 88,
                            project: { id: 3, name: "Skyline Villa" },
                            total: "50000",
                            items: [],
                        },
                    ],
                })
            )
        );

        fireEvent.click(screen.getByRole("button", { name: "Retry" }));
        await waitFor(() => {
            expect(screen.getByText("Skyline Villa")).toBeInTheDocument();
        });
    });

    it("BOQ-08 & BOQ-01: BoqDetailPage renders error + Retry on 500, shows Quantity x Rate without GST/margin, and never uses mock store on recalculate", async () => {
        vi.spyOn(materialsService, "getCompactMaterials").mockResolvedValue([
            { id: 5, name: "Italian Marble", unit: "sq.ft", currentPrice: 300, rate: 300, categoryId: 99, categoryName: "Interiors" },
        ]);
        vi.spyOn(api, "getMaterialCategories").mockResolvedValue({
            items: [{ id: 99, name: "Interiors" }],
        });

        const getBoqSpy = vi
            .spyOn(api, "getBoqById")
            .mockRejectedValueOnce(Object.assign(new Error("Server unavailable"), { status: 503 }))
            .mockResolvedValue({
                id: 50,
                projectId: 7,
                projectName: "Palm Grove",
                total: 25000,
                items: [
                    {
                        id: 501,
                        materialId: 5,
                        materialName: "Italian Marble",
                        item: "Italian Marble",
                        room: "Living Room",
                        quantity: 100,
                        rate: 250,
                        amount: 25000,
                        gst: 0,
                        labour: 0,
                        margin: 0,
                    },
                ],
            });

        const updateItemSpy = vi.spyOn(api, "updateBoqItem").mockResolvedValue({
            id: 501,
            material_id: 5,
            rate: 300,
        });

        render(
            <MemoryRouter initialEntries={["/boq/50?client=14"]}>
                <Routes>
                    <Route path="/boq/:id" element={<BoqDetailPage />} />
                </Routes>
            </MemoryRouter>
        );

        await waitFor(() => {
            expect(screen.getByTestId("boq-detail-error")).toBeInTheDocument();
        });
        expect(screen.getByText("Server unavailable")).toBeInTheDocument();

        fireEvent.click(screen.getByRole("button", { name: "Retry" }));

        await waitFor(() => {
            expect(screen.getByText("Italian Marble")).toBeInTheDocument();
        });
        expect(screen.queryByText(/GST/i)).not.toBeInTheDocument();
        expect(screen.queryByText(/Margin/i)).not.toBeInTheDocument();
        expect(screen.getByText(/Calculated strictly as Quantity × Rate/i)).toBeInTheDocument();
        expect(screen.getAllByText(/25\.0K/).length).toBeGreaterThan(0);

        // Recalculate calls backend PATCH /api/boq/items/:id/ and refreshes BOQ via getBoqById
        fireEvent.click(screen.getByRole("button", { name: /Recalculate from Library/i }));
        await waitFor(() => {
            expect(updateItemSpy).toHaveBeenCalledWith(501, { rate: 300 });
            expect(getBoqSpy).toHaveBeenCalledTimes(3);
        });
    });

    it("BOQ-09: BoqListPage / ClientWorkspaceShell omits fake mock BOQ count badge when backend omits boqCount", async () => {
        vi.stubGlobal(
            "fetch",
            vi.fn(async (url) => {
                const u = String(url);
                if (u.includes("/api/clients/")) {
                    return jsonResponse({
                        success: true,
                        data: [
                            {
                                id: 14,
                                name: "Acme Builders",
                                email: "acme@example.com",
                            },
                        ],
                    });
                }
                if (u.includes("/api/projects/")) {
                    return jsonResponse({
                        success: true,
                        data: [
                            { id: 101, name: "Project One", client_id: 14 },
                            { id: 102, name: "Project Two", client_id: 14 },
                        ],
                    });
                }
                return jsonResponse({ success: true, data: [] });
            })
        );

        render(
            <MemoryRouter>
                <BoqListPage />
            </MemoryRouter>
        );

        await waitFor(() => {
            expect(screen.getByText("Acme Builders")).toBeInTheDocument();
        });

        expect(screen.getByText(/0\s*project/i)).toBeInTheDocument();
        expect(screen.queryByText(/BOQs/i)).not.toBeInTheDocument();
    });

    it("BOQ-01, BOQ-02, BOQ-04, BOQ-05, BOQ-08: BoqQuantityTakeoffWizard handles retry, unknown Project.type, unmatched material manual pick + save block, and clean Qty x Rate display", async () => {
        const toastErrorSpy = vi.spyOn(toast, "error");

        // Fail initial projects + catalog fetch, then recover on Retry
        const getProjectsSpy = vi
            .spyOn(api, "getAllProjects")
            .mockRejectedValueOnce(new Error("Projects API timeout"))
            .mockResolvedValue([
                {
                    id: 77,
                    name: "Custom Villa Project",
                    client_id: 14,
                    type: "villa_custom_unknown",
                },
            ]);

        const getCompactSpy = vi
            .spyOn(materialsService, "getCompactMaterials")
            .mockRejectedValueOnce(new Error("Catalog unavailable"))
            .mockResolvedValue([
                {
                    id: 500,
                    name: "Custom Wall Finish",
                    sku: "FIN-500",
                    categoryId: 999,
                    categoryName: "Unmapped Category",
                    unit: "sq.ft",
                    currentPrice: 150,
                    rate: 150,
                },
            ]);
        vi.spyOn(api, "getMaterialCategories").mockResolvedValue({
            items: [{ id: 999, name: "Unmapped Category" }],
        });

        const createBoqSpy = vi.spyOn(api, "createBoq").mockResolvedValue({
            id: 901,
            projectId: 77,
            total: 3000,
            items: [{ id: 1, materialId: 500, quantity: 20, rate: 150, amount: 3000 }],
        });

        render(
            <MemoryRouter>
                <BoqQuantityTakeoffWizard clientId="14" />
            </MemoryRouter>
        );

        // Step 0: Projects error + Retry recovers with unknown project type handled safely
        await waitFor(() => {
            expect(screen.getByTestId("boq-wizard-projects-error")).toBeInTheDocument();
        });
        fireEvent.click(screen.getByTestId("boq-wizard-projects-retry"));

        await waitFor(() => {
            expect(getProjectsSpy).toHaveBeenCalledTimes(2);
            expect(screen.getByDisplayValue("BOQ — Custom Villa Project")).toBeInTheDocument();
        });
        expect(screen.getByText(/Takeoff Template/i)).toBeInTheDocument();

        // Advance to Step 1 (Trade Quantities) -> see catalog Retry and recover
        fireEvent.click(screen.getByRole("button", { name: /Next/i }));
        await waitFor(() => {
            expect(screen.getByTestId("boq-wizard-catalog-error")).toBeInTheDocument();
        });
        fireEvent.click(screen.getByTestId("boq-wizard-catalog-retry"));

        // Switch from Building Summary (non-billable summary fields) to Civil & Structure tab (Radix Tabs activates on mouseDown/pointerDown)
        const civilTab = screen.getByRole("tab", { name: /Civil/i });
        fireEvent.mouseDown(civilTab);
        fireEvent.click(civilTab);

        await waitFor(() => {
            expect(getCompactSpy).toHaveBeenCalledTimes(2);
            expect(
                screen.getAllByRole("combobox").some((sel) =>
                    within(sel).queryByText(/No catalog match — select material/i)
                )
            ).toBe(true);
        });

        // Enter quantity on first spinbutton in Civil & Structure (unmatched category -> materialId remains null)
        const qtyInputs = screen.getAllByRole("spinbutton");
        fireEvent.change(qtyInputs[0], { target: { value: "20" } });

        // Jump to Step 2 -> Step 3 WITHOUT selecting a material -> save must be blocked
        fireEvent.click(screen.getByRole("button", { name: /Next/i }));
        fireEvent.click(screen.getByRole("button", { name: /Next/i }));

        await waitFor(() => {
            expect(screen.getByText(/BOQ saves strictly as Quantity × Rate/i)).toBeInTheDocument();
        });
        // Ensure no $₹ typo exists anywhere in the wizard summary
        expect(screen.queryByText(/\$₹/)).not.toBeInTheDocument();
        expect(
            screen.getByText(/No material selected — assign a catalog material in Step 2 before saving/i)
        ).toBeInTheDocument();

        fireEvent.click(screen.getByRole("button", { name: "Save BOQ Estimate" }));
        expect(toastErrorSpy).toHaveBeenCalledWith(
            expect.stringMatching(/Select a Material Library item/i)
        );
        expect(createBoqSpy).not.toHaveBeenCalled();

        // Go back to Step 1 -> Civil & Structure tab, select catalog material 500 manually, proceed to Step 3 and submit
        fireEvent.click(screen.getByRole("button", { name: /Previous/i }));
        fireEvent.click(screen.getByRole("button", { name: /Previous/i }));
        const civilTabAgain = screen.getByRole("tab", { name: /Civil/i });
        fireEvent.mouseDown(civilTabAgain);
        fireEvent.click(civilTabAgain);

        const selectToBind = screen.getAllByRole("combobox").find((sel) =>
            within(sel).queryByText(/No catalog match — select material/i)
        );
        fireEvent.change(selectToBind, { target: { value: "500" } });

        fireEvent.click(screen.getByRole("button", { name: /Next/i }));
        fireEvent.click(screen.getByRole("button", { name: /Next/i }));

        await waitFor(() => {
            expect(screen.getByText(/BOQ saves strictly as Quantity × Rate/i)).toBeInTheDocument();
            expect(screen.getAllByText(/3\.0K/).length).toBeGreaterThan(0);
        });

        fireEvent.click(screen.getByRole("button", { name: "Save BOQ Estimate" }));

        await waitFor(() => {
            expect(createBoqSpy).toHaveBeenCalledTimes(1);
        });
        const payload = createBoqSpy.mock.calls[0][0];
        expect(payload.projectId).toBe(77);
        expect(payload.items).toHaveLength(1);
        expect(payload.items[0]).toMatchObject({
            materialId: 500,
            quantity: 20,
            rate: 150,
            amount: 3000,
            gst: 0,
            labour: 0,
            margin: 0,
        });
    });
});
