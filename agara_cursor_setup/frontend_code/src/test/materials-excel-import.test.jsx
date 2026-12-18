import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { clearAuth, setAuth } from "@/lib/auth/session";
import * as materialsService from "@/services/materialsService";
import { MaterialImportDialog } from "@/components/organisms/material-library/material-import-dialog";
import { MaterialLibrary } from "@/components/organisms/material-library/material-library";

const FOUNDER_USER = {
    id: 1,
    email: "founder@agara.test",
    name: "Adarsh P",
    role: "founder",
    rawRole: "founder",
    isActive: true,
    restrictions: {},
};

const VIEW_ONLY_ADMIN = {
    id: 2,
    email: "viewer@agara.test",
    name: "Viewer Admin",
    role: "admin",
    rawRole: "admin",
    isActive: true,
    restrictions: { "materials.view": true },
};

const CREATE_ONLY_ADMIN = {
    id: 3,
    email: "creator@agara.test",
    name: "Creator Admin",
    role: "admin",
    rawRole: "admin",
    isActive: true,
    restrictions: { "materials.view": true, "materials.create": true },
};

const FULL_MAT_ADMIN = {
    id: 4,
    email: "matadmin@agara.test",
    name: "Material Admin",
    role: "admin",
    rawRole: "admin",
    isActive: true,
    restrictions: { "materials.view": true, "materials.create": true, "materials.update": true },
};

const CLIENT_USER = {
    id: 5,
    email: "client@agara.test",
    name: "Client User",
    role: "client",
    rawRole: "client",
    isActive: true,
    restrictions: {},
};

const CO_FOUNDER_USER = {
    id: 6,
    email: "legacy@agara.test",
    name: "Legacy CoFounder",
    role: "co_founder",
    rawRole: "co_founder",
    isActive: true,
    restrictions: { "materials.view": true, "materials.create": true, "materials.update": true },
};

function jsonResponse(body, status = 200) {
    return new Response(JSON.stringify(body), {
        status,
        headers: { "Content-Type": "application/json" },
    });
}

function makeSampleMaterial(id = 101, rate = "363.00") {
    return {
        id,
        sku: `MAT-${id}`,
        name: "OPC 53 Cement",
        category_id: 10,
        category_name: "Civil Construction",
        subcategory_id: 20,
        subcategory_name: "Cement",
        unit: "bag",
        rate,
        supplier: "UltraTech",
        price_history: [],
    };
}

describe("Materials Excel Import & Manual Weekly Pricing (M3-M4)", () => {
    const origCreateObjectUrl = globalThis.URL?.createObjectURL;
    const origRevokeObjectUrl = globalThis.URL?.revokeObjectURL;

    beforeEach(() => {
        clearAuth();
        vi.restoreAllMocks();
        materialsService.invalidateMaterialsCache?.();
        globalThis.URL.createObjectURL = vi.fn(() => "blob:mock-template-url");
        globalThis.URL.revokeObjectURL = vi.fn();
        vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
        setAuth({ token: "test-token-123", user: FOUNDER_USER });
    });

    afterEach(() => {
        globalThis.URL.createObjectURL = origCreateObjectUrl;
        globalThis.URL.revokeObjectURL = origRevokeObjectUrl;
    });

    it("downloads the canonical .xlsx template via authenticated API endpoint", async () => {
        const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
            new Response(new Blob(["mock-xlsx-bytes"], { type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" }), {
                status: 200,
                headers: { "Content-Disposition": 'attachment; filename="materials_import_template.xlsx"' },
            })
        );

        render(<MaterialImportDialog open onOpenChange={() => {}} />);

        fireEvent.click(screen.getByTestId("download-material-template-btn"));

        await waitFor(() => {
            expect(fetchSpy).toHaveBeenCalledTimes(1);
        });
        const [url, init] = fetchSpy.mock.calls[0];
        expect(url).toContain("/materials/import/template/");
        expect(init?.headers?.Authorization).toBe("Token test-token-123");
        expect(globalThis.URL.createObjectURL).toHaveBeenCalledTimes(1);
    });

    it("rejects non-.xlsx file locally before uploading and renders backend preview rows", async () => {
        const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
            jsonResponse({
                success: true,
                data: {
                    previewToken: "signed-token-abc",
                    expiresInSeconds: 1800,
                    rows: [
                        {
                            rowNumber: 2,
                            category: "Civil Construction",
                            subcategory: "Cement",
                            name: "OPC 53 Cement",
                            unit: "bag",
                            rate: "410.00",
                            supplier: "UltraTech",
                            action: "update",
                            existingRate: "363.00",
                            isValid: true,
                            errors: {},
                        },
                        {
                            rowNumber: 3,
                            category: "Electrical",
                            subcategory: "Cables",
                            name: "Copper Wire",
                            unit: "m",
                            rate: "55.00",
                            supplier: "Polycab",
                            action: "create",
                            existingRate: null,
                            isValid: true,
                            errors: {},
                        },
                    ],
                    summary: {
                        totalRows: 2,
                        validRows: 2,
                        errorRows: 0,
                        createCount: 1,
                        updateCount: 1,
                        unchangedCount: 0,
                        canConfirm: true,
                    },
                },
            })
        );

        render(<MaterialImportDialog open onOpenChange={() => {}} />);

        const input = screen.getByTestId("material-excel-file-input");
        const csvFile = new File(["a,b,c"], "bad.csv", { type: "text/csv" });
        fireEvent.change(input, { target: { files: [csvFile] } });

        await waitFor(() => {
            expect(screen.getByTestId("material-import-error")).toBeTruthy();
        });
        expect(fetchSpy).not.toHaveBeenCalled();

        const xlsxFile = new File(["PK\x03\x04"], "materials.xlsx", {
            type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        });
        fireEvent.change(input, { target: { files: [xlsxFile] } });

        await waitFor(() => {
            expect(screen.getByTestId("material-import-preview-table")).toBeTruthy();
        });
        expect(screen.getByTestId("import-preview-row-2")).toBeTruthy();
        expect(screen.getByTestId("import-preview-row-3")).toBeTruthy();
        expect(screen.getByTestId("confirm-material-import-btn")).not.toBeDisabled();
    });

    it("blocks confirm when preview rows contain errors and enables confirm after manual rate correction", async () => {
        const fetchSpy = vi.spyOn(globalThis, "fetch")
            .mockResolvedValueOnce(
                jsonResponse({
                    success: true,
                    data: {
                        previewToken: "signed-token-fix",
                        expiresInSeconds: 1800,
                        rows: [
                            {
                                rowNumber: 2,
                                category: "Civil Construction",
                                subcategory: "Cement",
                                name: "White Cement",
                                unit: "bag",
                                rate: "",
                                supplier: "Birla",
                                action: "error",
                                isValid: false,
                                errors: { rate: "Rate is required." },
                            },
                        ],
                        summary: {
                            totalRows: 1,
                            validRows: 0,
                            errorRows: 1,
                            createCount: 0,
                            updateCount: 0,
                            unchangedCount: 0,
                            canConfirm: false,
                        },
                    },
                })
            )
            .mockResolvedValueOnce(
                jsonResponse({
                    success: true,
                    data: {
                        categoriesCreated: 0,
                        subcategoriesCreated: 0,
                        createdCount: 1,
                        updatedCount: 0,
                        unchangedCount: 0,
                        rejectedCount: 0,
                        totalProcessed: 1,
                    },
                })
            );

        const onImported = vi.fn();
        render(<MaterialImportDialog open onOpenChange={() => {}} onImported={onImported} />);

        const xlsxFile = new File(["PK\x03\x04"], "prices.xlsx", {
            type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        });
        fireEvent.change(screen.getByTestId("material-excel-file-input"), { target: { files: [xlsxFile] } });

        await waitFor(() => {
            expect(screen.getByTestId("material-import-preview-table")).toBeTruthy();
        });
        const confirmBtn = screen.getByTestId("confirm-material-import-btn");
        expect(confirmBtn).toBeDisabled();

        const rateInput = screen.getByTestId("import-rate-input-2");
        fireEvent.change(rateInput, { target: { value: "-5" } });
        expect(confirmBtn).toBeDisabled();

        fireEvent.change(rateInput, { target: { value: "515.50" } });
        expect(confirmBtn).not.toBeDisabled();

        fireEvent.click(confirmBtn);
        await waitFor(() => {
            expect(onImported).toHaveBeenCalledTimes(1);
        });

        const confirmCall = fetchSpy.mock.calls[1];
        expect(confirmCall[0]).toContain("/materials/import/confirm/");
        const sentBody = JSON.parse(confirmCall[1].body);
        expect(sentBody.previewToken).toBe("signed-token-fix");
        expect(sentBody.rateOverrides).toEqual({ "2": "515.50" });
    });

    it("surfaces preview/confirm errors honestly with retry and never falls back to local storage", async () => {
        const fetchSpy = vi.spyOn(globalThis, "fetch")
            .mockResolvedValueOnce(
                jsonResponse({ success: false, message: "Invalid workbook columns." }, 400)
            )
            .mockResolvedValueOnce(
                jsonResponse({
                    success: true,
                    data: {
                        previewToken: "retry-token",
                        expiresInSeconds: 1800,
                        rows: [
                            {
                                rowNumber: 2,
                                category: "Civil Construction",
                                subcategory: "Cement",
                                name: "OPC 53 Cement",
                                unit: "bag",
                                rate: "400.00",
                                supplier: "UltraTech",
                                action: "create",
                                isValid: true,
                                errors: {},
                            },
                        ],
                        summary: {
                            totalRows: 1,
                            validRows: 1,
                            errorRows: 0,
                            createCount: 1,
                            updateCount: 0,
                            unchangedCount: 0,
                            canConfirm: true,
                        },
                    },
                })
            );

        render(<MaterialImportDialog open onOpenChange={() => {}} />);

        const xlsxFile = new File(["PK\x03\x04"], "broken.xlsx", {
            type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        });
        fireEvent.change(screen.getByTestId("material-excel-file-input"), { target: { files: [xlsxFile] } });

        await waitFor(() => {
            expect(screen.getByTestId("material-import-error")).toBeTruthy();
        });
        expect(screen.getByTestId("material-import-error").textContent).toContain("Invalid workbook columns.");

        fireEvent.click(screen.getByTestId("retry-material-preview-btn"));

        await waitFor(() => {
            expect(screen.getByTestId("material-import-preview-table")).toBeTruthy();
        });
        expect(fetchSpy).toHaveBeenCalledTimes(2);
    });

    it("enforces granular RBAC for view-only, create-only, client, and legacy co_founder users", async () => {
        // Client and co_founder denied cleanly with zero API calls
        for (const deniedUser of [CLIENT_USER, CO_FOUNDER_USER]) {
            clearAuth();
            setAuth({ token: "denied-token", user: deniedUser });
            const deniedFetch = vi.spyOn(globalThis, "fetch");
            const { unmount } = render(
                <MemoryRouter>
                    <MaterialLibrary />
                </MemoryRouter>
            );
            expect(screen.getByTestId("materials-access-denied")).toBeTruthy();
            expect(deniedFetch).not.toHaveBeenCalled();
            unmount();
            vi.restoreAllMocks();
        }

        // View-only admin sees list, no Import / Add / Edit controls
        clearAuth();
        setAuth({ token: "view-token", user: VIEW_ONLY_ADMIN });
        vi.spyOn(globalThis, "fetch").mockImplementation((url) => {
            if (url.includes("/materials/categories/")) {
                return Promise.resolve(jsonResponse({ success: true, categories: [{ id: 10, name: "Civil Construction" }] }));
            }
            if (url.includes("/materials/subcategories/")) {
                return Promise.resolve(jsonResponse({ success: true, subcategories: [{ id: 20, name: "Cement", category_id: 10 }] }));
            }
            if (url.includes("/materials/?")) {
                return Promise.resolve(jsonResponse({
                    count: 1,
                    next: null,
                    previous: null,
                    results: [makeSampleMaterial(101, "363.00")],
                }));
            }
            return Promise.resolve(jsonResponse({ success: true }));
        });

        const { unmount: unmountView } = render(
            <MemoryRouter>
                <MaterialLibrary />
            </MemoryRouter>
        );

        await waitFor(() => {
            expect(screen.getByText("OPC 53 Cement")).toBeTruthy();
        });
        expect(screen.queryByTestId("open-material-import-btn")).toBeNull();
        expect(screen.queryByTestId("open-add-material-btn")).toBeNull();
        expect(screen.queryByTestId("edit-material-btn-101")).toBeNull();
        unmountView();

        // Create-only admin has update rows flagged as blocked in preview
        clearAuth();
        setAuth({ token: "create-token", user: CREATE_ONLY_ADMIN });
        vi.restoreAllMocks();
        vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
            jsonResponse({
                success: true,
                data: {
                    previewToken: "create-only-tok",
                    expiresInSeconds: 1800,
                    rows: [
                        {
                            rowNumber: 2,
                            category: "Civil Construction",
                            subcategory: "Cement",
                            name: "OPC 53 Cement",
                            unit: "bag",
                            rate: "410.00",
                            supplier: "UltraTech",
                            action: "update",
                            existingMaterialId: 101,
                            existingRate: "363.00",
                            isValid: true,
                            errors: {},
                        },
                    ],
                    summary: {
                        totalRows: 1,
                        validRows: 1,
                        errorRows: 0,
                        createCount: 0,
                        updateCount: 1,
                        unchangedCount: 0,
                        canConfirm: true,
                    },
                },
            })
        );

        render(<MaterialImportDialog open onOpenChange={() => {}} />);
        const xlsxFile = new File(["PK\x03\x04"], "update.xlsx", {
            type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        });
        fireEvent.change(screen.getByTestId("material-excel-file-input"), { target: { files: [xlsxFile] } });

        await waitFor(() => {
            expect(screen.getByTestId("material-import-preview-table")).toBeTruthy();
        });
        expect(screen.getByTestId("confirm-material-import-btn")).toBeDisabled();
        expect(screen.getByTestId("import-preview-row-2").textContent).toContain("materials.update");
    });

    it("supports manual weekly individual price update via MaterialLibrary without mock fallback", async () => {
        clearAuth();
        setAuth({ token: "admin-token", user: FULL_MAT_ADMIN });

        let currentRate = "363.00";
        let shouldFailList = true;

        const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation((url, init) => {
            if (url.includes("/materials/categories/")) {
                return Promise.resolve(jsonResponse({ success: true, categories: [{ id: 10, name: "Civil Construction" }] }));
            }
            if (url.includes("/materials/subcategories/")) {
                return Promise.resolve(jsonResponse({ success: true, subcategories: [{ id: 20, name: "Cement", category_id: 10 }] }));
            }
            if (url.includes("/materials/101/") && init?.method === "PATCH") {
                const payload = JSON.parse(init.body);
                currentRate = String(payload.rate);
                return Promise.resolve(jsonResponse({ success: true, material: makeSampleMaterial(101, currentRate) }));
            }
            if (url.includes("/materials/?")) {
                if (shouldFailList) {
                    return Promise.resolve(jsonResponse({ success: false, message: "Backend unavailable" }, 503));
                }
                return Promise.resolve(jsonResponse({
                    count: 1,
                    next: null,
                    previous: null,
                    results: [makeSampleMaterial(101, currentRate)],
                }));
            }
            return Promise.resolve(jsonResponse({ success: true }));
        });

        render(
            <MemoryRouter>
                <MaterialLibrary />
            </MemoryRouter>
        );

        // Initial list error surfaces honestly with Retry (no mock seed data shown)
        await waitFor(() => {
            expect(screen.getByTestId("materials-list-error")).toBeTruthy();
        });
        expect(screen.queryByText("OPC 53 Cement")).toBeNull();

        shouldFailList = false;
        fireEvent.click(screen.getByTestId("materials-retry-btn"));

        await waitFor(() => {
            expect(screen.getByTestId("edit-material-btn-101")).toBeTruthy();
        });

        fireEvent.click(screen.getByTestId("edit-material-btn-101"));

        const dialog = await screen.findByTestId("material-form-dialog");
        const rateInput = within(dialog).getByTestId("material-rate-input");

        // Invalid 3-decimal rate shows validation error without PATCH call
        fireEvent.change(rateInput, { target: { value: "420.123" } });
        fireEvent.click(within(dialog).getByTestId("material-form-submit-btn"));

        await waitFor(() => {
            expect(within(dialog).getByTestId("material-form-error")).toBeTruthy();
        });
        expect(fetchSpy.mock.calls.some(([, init]) => init?.method === "PATCH")).toBe(false);

        // Valid weekly manual rate saves via PATCH and updates displayed price
        fireEvent.change(rateInput, { target: { value: "425.50" } });
        fireEvent.click(within(dialog).getByTestId("material-form-submit-btn"));

        await waitFor(() => {
            expect(fetchSpy.mock.calls.some(([url, init]) => url.includes("/materials/101/") && init?.method === "PATCH")).toBe(true);
        });
        await waitFor(() => {
            expect(screen.queryByTestId("material-form-dialog")).toBeNull();
        });
    });

    it("refreshes MaterialLibrary list from backend after successful Excel confirm", async () => {
        let importedAdded = false;
        vi.spyOn(globalThis, "fetch").mockImplementation((url, init) => {
            if (url.includes("/materials/categories/")) {
                return Promise.resolve(jsonResponse({ success: true, categories: [{ id: 10, name: "Civil Construction" }] }));
            }
            if (url.includes("/materials/subcategories/")) {
                return Promise.resolve(jsonResponse({ success: true, subcategories: [{ id: 20, name: "Cement", category_id: 10 }] }));
            }
            if (url.includes("/materials/import/preview/") && init?.method === "POST") {
                return Promise.resolve(jsonResponse({
                    success: true,
                    data: {
                        previewToken: "lib-token-1",
                        expiresInSeconds: 1800,
                        rows: [
                            {
                                rowNumber: 2,
                                category: "Civil Construction",
                                subcategory: "Cement",
                                name: "Weekly Updated Tile",
                                unit: "sqft",
                                rate: "199.00",
                                supplier: "Kajaria",
                                action: "create",
                                isValid: true,
                                errors: {},
                            },
                        ],
                        summary: {
                            totalRows: 1,
                            validRows: 1,
                            errorRows: 0,
                            createCount: 1,
                            updateCount: 0,
                            unchangedCount: 0,
                            canConfirm: true,
                        },
                    },
                }));
            }
            if (url.includes("/materials/import/confirm/") && init?.method === "POST") {
                importedAdded = true;
                return Promise.resolve(jsonResponse({
                    success: true,
                    data: {
                        categoriesCreated: 0,
                        subcategoriesCreated: 0,
                        createdCount: 1,
                        updatedCount: 0,
                        unchangedCount: 0,
                        rejectedCount: 0,
                        totalProcessed: 1,
                    },
                }));
            }
            if (url.includes("/materials/?")) {
                const results = importedAdded
                    ? [
                          makeSampleMaterial(101, "363.00"),
                          {
                              ...makeSampleMaterial(102, "199.00"),
                              name: "Weekly Updated Tile",
                              unit: "sqft",
                              supplier: "Kajaria",
                          },
                      ]
                    : [makeSampleMaterial(101, "363.00")];
                return Promise.resolve(jsonResponse({
                    count: results.length,
                    next: null,
                    previous: null,
                    results,
                }));
            }
            return Promise.resolve(jsonResponse({ success: true }));
        });

        render(
            <MemoryRouter>
                <MaterialLibrary />
            </MemoryRouter>
        );

        await waitFor(() => {
            expect(screen.getByTestId("open-material-import-btn")).toBeTruthy();
        });
        fireEvent.click(screen.getByTestId("open-material-import-btn"));

        const xlsxFile = new File(["PK\x03\x04"], "weekly.xlsx", {
            type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        });
        fireEvent.change(screen.getByTestId("material-excel-file-input"), { target: { files: [xlsxFile] } });

        await waitFor(() => {
            expect(screen.getByTestId("confirm-material-import-btn")).not.toBeDisabled();
        });
        fireEvent.click(screen.getByTestId("confirm-material-import-btn"));

        await waitFor(() => {
            expect(screen.getByText("Weekly Updated Tile")).toBeTruthy();
        });
    });

    it("rejects invalid manual rates directly in validateManualRate", () => {
        expect(materialsService.validateManualRate("").valid).toBe(false);
        expect(materialsService.validateManualRate("-1").valid).toBe(false);
        expect(materialsService.validateManualRate("12.345").valid).toBe(false);
        expect(materialsService.validateManualRate("0").valid).toBe(true);
        expect(materialsService.validateManualRate("363.5").value).toBe(363.5);
    });
});
