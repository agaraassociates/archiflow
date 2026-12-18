import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { clearAuth, setAuth } from "@/lib/auth/session";
import * as materialsService from "@/services/materialsService";
import * as materialStore from "@/lib/store/material-store";
import { MaterialLibrary } from "@/components/organisms/material-library/material-library";

function clickRadixTab(el) {
    fireEvent.mouseDown(el, { button: 0, ctrlKey: false });
    fireEvent.click(el);
}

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

const DELETE_ONLY_ADMIN = {
    id: 3,
    email: "deleter@agara.test",
    name: "Delete Admin",
    role: "admin",
    rawRole: "admin",
    isActive: true,
    restrictions: { "materials.view": true, "materials.delete": true },
};

const RESTORE_ONLY_ADMIN = {
    id: 4,
    email: "restorer@agara.test",
    name: "Restore Admin",
    role: "admin",
    rawRole: "admin",
    isActive: true,
    restrictions: { "materials.view": true, "materials.restore": true },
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

const LEGACY_CO_FOUNDER = {
    id: 6,
    email: "legacy@agara.test",
    name: "Legacy CoFounder",
    role: "co_founder",
    rawRole: "co_founder",
    isActive: true,
    restrictions: { "materials.view": true, "materials.delete": true, "materials.restore": true },
};

function jsonResponse(body, status = 200) {
    return new Response(JSON.stringify(body), {
        status,
        headers: { "Content-Type": "application/json" },
    });
}

function makeMaterialPayload(id, overrides = {}) {
    return {
        id,
        sku: `MAT-${String(id).padStart(4, "0")}`,
        name: `Material ${id}`,
        categoryId: 10,
        category: { id: 10, name: "Civil Construction" },
        subcategoryId: 20,
        subcategory: { id: 20, name: "Cement", categoryId: 10, category: { id: 10, name: "Civil Construction" } },
        unit: "bag",
        rate: "363.00",
        supplier: "UltraTech",
        isDeleted: false,
        deletedAt: null,
        deletedBy: null,
        ...overrides,
    };
}

describe("F5-M1 Materials Frontend Lifecycle & Recycle Bin Integration", () => {
    beforeEach(() => {
        clearAuth();
        vi.restoreAllMocks();
        materialsService.clearLiveMaterialsCache?.();
        setAuth({ token: "founder-tok", user: FOUNDER_USER });
    });

    it("propagates API failures in getDeletedMaterialsPage and lifecycle mutations without falling back to material-store", async () => {
        const storeReadSpy = vi.spyOn(materialStore, "getAllMasterMaterials");
        const storeArchiveSpy = vi.spyOn(materialStore, "archiveMaterial");
        const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
            jsonResponse({ success: false, message: "Backend offline" }, 503),
        );

        await expect(materialsService.getDeletedMaterialsPage({}, 1)).rejects.toThrow(/Backend offline|503/);
        await expect(materialsService.archiveMaterialRecord(101)).rejects.toThrow(/Backend offline|503/);
        await expect(materialsService.restoreMaterialRecord(101)).rejects.toThrow(/Backend offline|503/);
        await expect(materialsService.permanentDeleteMaterialRecord(101)).rejects.toThrow(/Backend offline|503/);
        await expect(materialsService.getDeletedMaterialCategoriesPage(1)).rejects.toThrow(/Backend offline|503/);
        await expect(materialsService.getDeletedMaterialSubcategoriesPage(1)).rejects.toThrow(/Backend offline|503/);

        expect(fetchSpy).toHaveBeenCalledTimes(6);
        expect(storeReadSpy).not.toHaveBeenCalled();
        expect(storeArchiveSpy).not.toHaveBeenCalled();
    });

    it("fails closed for non-numeric or invalid IDs across material, category, and subcategory lifecycle methods", async () => {
        const fetchSpy = vi.spyOn(globalThis, "fetch");

        for (const badId of ["mat-1", "abc", "0", "-5", "", null, undefined]) {
            await expect(materialsService.archiveMaterialRecord(badId)).rejects.toThrow();
            await expect(materialsService.restoreMaterialRecord(badId)).rejects.toThrow();
            await expect(materialsService.permanentDeleteMaterialRecord(badId)).rejects.toThrow();
            await expect(materialsService.archiveMaterialCategoryRecord(badId)).rejects.toThrow();
            await expect(materialsService.restoreMaterialCategoryRecord(badId)).rejects.toThrow();
            await expect(materialsService.permanentDeleteMaterialCategoryRecord(badId)).rejects.toThrow();
            await expect(materialsService.archiveMaterialSubcategoryRecord(badId)).rejects.toThrow();
            await expect(materialsService.restoreMaterialSubcategoryRecord(badId)).rejects.toThrow();
            await expect(materialsService.permanentDeleteMaterialSubcategoryRecord(badId)).rejects.toThrow();
        }

        expect(fetchSpy).not.toHaveBeenCalled();
    });

    it("enforces granular RBAC and Founder-only permanent-delete checks in service helpers", async () => {
        const fetchSpy = vi.spyOn(globalThis, "fetch");

        for (const denied of [VIEW_ONLY_ADMIN, CLIENT_USER, LEGACY_CO_FOUNDER, null]) {
            await expect(materialsService.getDeletedMaterialsPage({}, 1, 50, { actor: denied })).rejects.toThrow();
            await expect(materialsService.archiveMaterialRecord(101, { actor: denied })).rejects.toThrow();
            await expect(materialsService.restoreMaterialRecord(101, { actor: denied })).rejects.toThrow();
            await expect(materialsService.permanentDeleteMaterialRecord(101, { actor: denied })).rejects.toThrow();
        }

        await expect(materialsService.restoreMaterialRecord(101, { actor: DELETE_ONLY_ADMIN })).rejects.toThrow();
        await expect(materialsService.permanentDeleteMaterialRecord(101, { actor: DELETE_ONLY_ADMIN })).rejects.toThrow();
        await expect(materialsService.archiveMaterialRecord(101, { actor: RESTORE_ONLY_ADMIN })).rejects.toThrow();
        await expect(materialsService.permanentDeleteMaterialRecord(101, { actor: RESTORE_ONLY_ADMIN })).rejects.toThrow();

        expect(fetchSpy).not.toHaveBeenCalled();
    });

    it("completes archive, Recycle Bin error/retry, restore, and Founder permanent delete via backend APIs", async () => {
        let activeList = [makeMaterialPayload(101, { name: "Active Granite" })];
        let deletedList = [
            makeMaterialPayload(102, {
                name: "Disposable Material",
                isDeleted: true,
                deletedAt: "2026-12-16T21:00:00Z",
                deletedBy: 1,
            }),
        ];
        let deletedFetchCount = 0;
        let failRestoreOnce = true;

        vi.spyOn(globalThis, "fetch").mockImplementation((url, init) => {
            const method = init?.method || "GET";
            if (url.includes("/materials/categories/")) {
                return Promise.resolve(jsonResponse({ success: true, data: [{ id: 10, name: "Civil Construction" }] }));
            }
            if (url.includes("/materials/subcategories/")) {
                return Promise.resolve(jsonResponse({ success: true, data: [{ id: 20, name: "Cement", categoryId: 10 }] }));
            }
            if (url.includes("/materials/deleted/")) {
                deletedFetchCount += 1;
                if (deletedFetchCount === 2) {
                    return Promise.resolve(jsonResponse({ success: false, message: "Deleted list unavailable" }, 500));
                }
                return Promise.resolve(jsonResponse({
                    success: true,
                    count: deletedList.length,
                    data: deletedList,
                }));
            }
            if (url.endsWith("/materials/101/") && method === "DELETE") {
                const moved = activeList.find((m) => m.id === 101);
                activeList = activeList.filter((m) => m.id !== 101);
                deletedList = [
                    ...deletedList,
                    {
                        ...moved,
                        isDeleted: true,
                        deletedAt: "2026-12-16T21:00:00Z",
                        deletedBy: 1,
                    },
                ];
                return Promise.resolve(jsonResponse({ success: true }));
            }
            if (url.endsWith("/materials/101/restore/") && method === "POST") {
                if (failRestoreOnce) {
                    failRestoreOnce = false;
                    return Promise.resolve(jsonResponse({ success: false, message: "Parent subcategory deleted" }, 400));
                }
                const item = deletedList.find((m) => m.id === 101);
                deletedList = deletedList.filter((m) => m.id !== 101);
                activeList = [{ ...item, isDeleted: false, deletedAt: null, deletedBy: null }];
                return Promise.resolve(jsonResponse({ success: true, data: activeList[0] }));
            }
            if (url.endsWith("/materials/102/permanent/") && method === "DELETE") {
                deletedList = deletedList.filter((m) => m.id !== 102);
                return Promise.resolve(jsonResponse({ success: true }));
            }
            if (url.includes("/materials/?")) {
                return Promise.resolve(jsonResponse({
                    success: true,
                    count: activeList.length,
                    data: activeList,
                }));
            }
            return Promise.resolve(jsonResponse({ success: true }));
        });

        render(
            <MemoryRouter>
                <MaterialLibrary />
            </MemoryRouter>,
        );

        await waitFor(() => {
            expect(screen.getByText("Active Granite")).toBeTruthy();
        });

        // Archive from Detail Sheet
        fireEvent.click(screen.getByText("Active Granite"));
        const archiveBtn = await screen.findByTestId("archive-material-btn");
        fireEvent.click(archiveBtn);
        fireEvent.click(await screen.findByTestId("confirm-archive-material-btn"));

        await waitFor(() => {
            expect(screen.queryByTestId("archive-material-dialog")).toBeNull();
        });

        // Switch to Recycle Bin: first fetch fails -> shows error & Retry (no mock data)
        clickRadixTab(screen.getByTestId("tab-recycle-bin"));
        await waitFor(() => {
            expect(screen.getByTestId("recycle-bin-error")).toBeTruthy();
        });

        fireEvent.click(screen.getByTestId("recycle-bin-retry-btn"));
        const deletedRow = await screen.findByTestId("deleted-material-row-101");
        expect(deletedRow.textContent).toContain("Active Granite");
        expect(deletedRow.textContent).toContain("User #1");

        // Failed restore keeps item in UI & surfaces error alert
        fireEvent.click(screen.getByTestId("restore-material-btn-101"));
        fireEvent.click(await screen.findByTestId("confirm-restore-material-btn"));
        const restoreDialog = await screen.findByTestId("restore-material-dialog");
        await waitFor(() => {
            expect(within(restoreDialog).getByRole("alert").textContent).toContain("Parent subcategory deleted");
        });
        expect(screen.getByTestId("deleted-material-row-101")).toBeTruthy();

        // Retry restore -> succeeds & removes from Recycle Bin
        fireEvent.click(within(restoreDialog).getByTestId("confirm-restore-material-btn"));
        await waitFor(() => {
            expect(screen.queryByTestId("restore-material-dialog")).toBeNull();
        });
        await waitFor(() => {
            expect(screen.queryByTestId("deleted-material-row-101")).toBeNull();
        });

        // Active list reflects restored item
        clickRadixTab(screen.getByTestId("tab-active-materials"));
        await waitFor(() => {
            expect(screen.getByText("Active Granite")).toBeTruthy();
        });

        // Permanent delete by Founder on deleted item #102
        clickRadixTab(screen.getByTestId("tab-recycle-bin"));
        const permBtn = await screen.findByTestId("permanent-delete-material-btn-102");
        fireEvent.click(permBtn);
        fireEvent.click(await screen.findByTestId("confirm-permanent-delete-material-btn"));

        await waitFor(() => {
            expect(screen.queryByTestId("permanent-delete-material-dialog")).toBeNull();
            expect(screen.queryByTestId("deleted-material-row-102")).toBeNull();
        });
    });

    it("supports deleted Categories and Subcategories restore/permanent delete and enforces Founder-only UI gating", async () => {
        clearAuth();
        setAuth({ token: "restore-tok", user: RESTORE_ONLY_ADMIN });

        let deletedCategories = [
            { id: 30, name: "Archived Category", isDeleted: true, deletedAt: "2026-12-16T20:00:00Z", deletedBy: 1 },
        ];
        let deletedSubcategories = [
            {
                id: 40,
                name: "Archived Subcategory",
                categoryId: 10,
                category: { id: 10, name: "Civil Construction" },
                isDeleted: true,
                deletedAt: "2026-12-16T20:00:00Z",
                deletedBy: 1,
            },
        ];

        const fetchSpy = vi.spyOn(globalThis, "fetch").mockImplementation((url, init) => {
            const method = init?.method || "GET";
            if (url.includes("/materials/categories/deleted/")) {
                return Promise.resolve(jsonResponse({ success: true, count: deletedCategories.length, data: deletedCategories }));
            }
            if (url.includes("/materials/subcategories/deleted/")) {
                return Promise.resolve(jsonResponse({ success: true, count: deletedSubcategories.length, data: deletedSubcategories }));
            }
            if (url.endsWith("/materials/categories/30/restore/") && method === "POST") {
                deletedCategories = [];
                return Promise.resolve(jsonResponse({ success: true, data: { id: 30, name: "Archived Category" } }));
            }
            if (url.endsWith("/materials/subcategories/40/permanent/") && method === "DELETE") {
                deletedSubcategories = [];
                return Promise.resolve(jsonResponse({ success: true }));
            }
            if (url.includes("/materials/categories/")) {
                return Promise.resolve(jsonResponse({ success: true, data: [] }));
            }
            if (url.includes("/materials/subcategories/")) {
                return Promise.resolve(jsonResponse({ success: true, data: [] }));
            }
            if (url.includes("/materials/deleted/")) {
                return Promise.resolve(jsonResponse({ success: true, count: 0, data: [] }));
            }
            if (url.includes("/materials/?")) {
                return Promise.resolve(jsonResponse({ success: true, count: 0, data: [] }));
            }
            return Promise.resolve(jsonResponse({ success: true }));
        });

        const { unmount } = render(
            <MemoryRouter>
                <MaterialLibrary />
            </MemoryRouter>,
        );

        clickRadixTab(screen.getByTestId("tab-recycle-bin"));
        fireEvent.click(await screen.findByTestId("recycle-subtab-categories"));

        await waitFor(() => {
            expect(screen.getByTestId("deleted-category-row-30")).toBeTruthy();
        });
        // Non-Founder cannot see permanent-delete button
        expect(screen.queryByTestId("permanent-delete-category-btn-30")).toBeNull();

        fireEvent.click(screen.getByTestId("restore-category-btn-30"));
        fireEvent.click(await screen.findByTestId("confirm-restore-material-btn"));

        await waitFor(() => {
            expect(screen.queryByTestId("deleted-category-row-30")).toBeNull();
        });
        expect(fetchSpy.mock.calls.some(([u, i]) => u.endsWith("/materials/categories/30/restore/") && i?.method === "POST")).toBe(true);
        unmount();

        // Switch to Founder to verify permanent delete on deleted Subcategory
        clearAuth();
        setAuth({ token: "founder-tok", user: FOUNDER_USER });
        render(
            <MemoryRouter>
                <MaterialLibrary />
            </MemoryRouter>,
        );

        clickRadixTab(screen.getByTestId("tab-recycle-bin"));
        fireEvent.click(await screen.findByTestId("recycle-subtab-subcategories"));

        await waitFor(() => {
            expect(screen.getByTestId("deleted-subcategory-row-40")).toBeTruthy();
        });
        fireEvent.click(screen.getByTestId("permanent-delete-subcategory-btn-40"));
        fireEvent.click(await screen.findByTestId("confirm-permanent-delete-material-btn"));

        await waitFor(() => {
            expect(screen.queryByTestId("deleted-subcategory-row-40")).toBeNull();
        });
        expect(fetchSpy.mock.calls.some(([u, i]) => u.endsWith("/materials/subcategories/40/permanent/") && i?.method === "DELETE")).toBe(true);
    });
});
