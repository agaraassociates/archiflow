import { ensureMaterialStoreLoaded } from "@/lib/materials/material-loader.server";
import {
    getMasterMaterialById,
    getCategoryMaterialCounts,
    getAllSubcategoryMaterialCounts,
    getMaterialStats,
    getUniqueBrands,
    getUniqueVendors,
    toggleMaterialFavorite,
} from "@/lib/store/material-store";
import { MATERIAL_CATEGORIES } from "@/lib/materials/categories";
import { priceTrends, materialAlternatives } from "@/lib/mock/materials-meta";
import { getAuthUser, hasAnyPermission, hasPermission, isClientUser, isFounder, isStudioStaff } from "@/lib/auth/session";
import {
    ApiError,
    getMaterials,
    getMaterialById,
    createMaterial,
    updateMaterial,
    deleteMaterial,
    restoreMaterial,
    permanentDeleteMaterial,
    getDeletedMaterials,
    getMaterialCategories,
    getMaterialCategoryById,
    createMaterialCategory,
    updateMaterialCategory,
    deleteMaterialCategory,
    getDeletedMaterialCategories,
    restoreMaterialCategory,
    permanentDeleteMaterialCategory,
    getMaterialSubcategories,
    getMaterialSubcategoryById,
    createMaterialSubcategory,
    updateMaterialSubcategory,
    deleteMaterialSubcategory,
    getDeletedMaterialSubcategories,
    restoreMaterialSubcategory,
    permanentDeleteMaterialSubcategory,
    downloadMaterialImportTemplate,
    previewMaterialImport,
    confirmMaterialImport,
} from "@/lib/api";

const MAX_MANUAL_RATE = 9999999999.99;

function resolveActor(options) {
    return options && Object.prototype.hasOwnProperty.call(options, "actor")
        ? options.actor
        : getAuthUser();
}

function assertMaterialPermission(actor, permissionKey, message) {
    if (!isStudioStaff(actor) || isClientUser(actor) || !hasPermission(actor, permissionKey)) {
        throw new ApiError(message || `Permission "${permissionKey}" is required.`, 403);
    }
}

function assertAnyMaterialPermission(actor, permissionKeys, message) {
    if (!isStudioStaff(actor) || isClientUser(actor) || !hasAnyPermission(actor, permissionKeys)) {
        throw new ApiError(message || "You do not have permission to access this materials action.", 403);
    }
}

function assertFounderLifecyclePermission(actor, message) {
    if (!isStudioStaff(actor) || isClientUser(actor) || !isFounder(actor)) {
        throw new ApiError(message || "Permanent deletion is restricted to Founders.", 403);
    }
}

function assertPersistedNumericId(id, message) {
    const strId = id === null || id === undefined ? "" : String(id).trim();
    if (!/^\d+$/.test(strId) || Number(strId) <= 0) {
        throw new ApiError(message || "A valid persisted backend ID is required.", 400);
    }
    return Number(strId);
}

export function validateManualRate(rawValue) {
    if (rawValue === null || rawValue === undefined || typeof rawValue === "boolean") {
        return { valid: false, value: null, error: "Rate is required." };
    }
    const text = String(rawValue).trim();
    if (!text) {
        return { valid: false, value: null, error: "Rate is required." };
    }
    if (!/^-?\d+(?:\.\d+)?$/.test(text)) {
        return { valid: false, value: null, error: "Rate must be a valid decimal number." };
    }
    const parts = text.split(".");
    if (parts[1] && parts[1].replace(/0+$/, "").length > 2) {
        return { valid: false, value: null, error: "Rate cannot have more than 2 decimal places." };
    }
    const num = Number(text);
    if (!Number.isFinite(num)) {
        return { valid: false, value: null, error: "Rate must be a valid decimal number." };
    }
    if (num < 0) {
        return { valid: false, value: null, error: "Rate must be zero or greater." };
    }
    if (num > MAX_MANUAL_RATE) {
        return { valid: false, value: null, error: `Rate cannot exceed ${MAX_MANUAL_RATE}.` };
    }
    return { valid: true, value: Number(num.toFixed(2)), error: null };
}

export const SLUG_TO_BACKEND_ID = {
    civil_construction: 1,
    miscellaneous: 2,
    interior: 3,
    doors_windows: 4,
    architectural: 5,
    electrical: 6,
    smart_home: 7,
    plumbing: 8,
    hvac: 9,
    fire_safety: 10,
    modular_kitchen: 11,
    furniture: 12,
    landscape: 13,
};

export const BACKEND_ID_TO_SLUG = {
    1: "civil_construction",
    2: "miscellaneous",
    3: "interior",
    4: "doors_windows",
    5: "architectural",
    6: "electrical",
    7: "smart_home",
    8: "plumbing",
    9: "hvac",
    10: "fire_safety",
    11: "modular_kitchen",
    12: "furniture",
    13: "landscape",
};

async function ensureLoaded() {
    await ensureMaterialStoreLoaded();
}

export async function resolveSubcategoryId(categoryId, subcategoryInput) {
    if (!subcategoryInput) return null;
    if (/^\d+$/.test(String(subcategoryInput))) {
        return Number(subcategoryInput);
    }
    let catId = categoryId;
    if (catId && !/^\d+$/.test(String(catId))) {
        catId = SLUG_TO_BACKEND_ID[catId] || catId;
    }
    try {
        const res = await getMaterialSubcategories({ category: catId });
        const list = res.items || [];
        const norm = String(subcategoryInput).toLowerCase().replace(/[^a-z0-9]+/g, " ");
        const match = list.find((s) => {
            const sName = (s.name || "").toLowerCase();
            return sName.includes(norm) || norm.includes(sName);
        });
        if (match?.id) return match.id;
        if (list.length > 0) return list[0].id;
    } catch {
        // Fallback
    }
    return 1;
}

export async function getMaterialMeta() {
    try {
        const [catRes, matRes] = await Promise.all([
            getMaterialCategories().catch(() => ({ items: [] })),
            getMaterials({ page: 1 }).catch(() => ({ count: 0 })),
        ]);
        const categories = catRes.items || [];
        const totalCount = matRes.count || 0;

        await ensureLoaded();
        const storeStats = getMaterialStats();

        const categoryCounts = { ...getCategoryMaterialCounts() };
        categories.forEach((c) => {
            const slug = BACKEND_ID_TO_SLUG[c.id];
            if (slug && !(slug in categoryCounts)) {
                categoryCounts[slug] = 0;
            }
        });

        return {
            stats: {
                ...storeStats,
                total: totalCount || storeStats.total,
            },
            brands: getUniqueBrands(),
            vendors: getUniqueVendors(),
            categoryCounts,
            subcategoryCounts: getAllSubcategoryMaterialCounts(),
            priceTrends,
            alternatives: materialAlternatives,
        };
    } catch {
        await ensureLoaded();
        return {
            stats: getMaterialStats(),
            brands: getUniqueBrands(),
            vendors: getUniqueVendors(),
            categoryCounts: getCategoryMaterialCounts(),
            subcategoryCounts: getAllSubcategoryMaterialCounts(),
            priceTrends,
            alternatives: materialAlternatives,
        };
    }
}

export async function getMaterialsPage(filters, page, limit = 50) {
    const params = { page };
    if (filters?.search?.trim()) {
        params.search = filters.search.trim();
    }
    if (filters?.categoryId) {
        let catId = filters.categoryId;
        if (!/^\d+$/.test(String(catId))) {
            catId = SLUG_TO_BACKEND_ID[catId] || catId;
        }
        if (/^\d+$/.test(String(catId))) {
            params.category = catId;
        }
    }
    if (filters?.subcategoryId) {
        let subcatId = filters.subcategoryId;
        if (/^\d+$/.test(String(subcatId))) {
            params.subcategory = subcatId;
        }
    }

    const res = await getMaterials(params);
    let items = res.items || [];

    if (filters?.quickFilter === "favorites") {
        items = items.filter((m) => m.isFavorite);
    }
    if (filters?.brands?.length > 0) {
        items = items.filter((m) => filters.brands.includes(m.brand));
    }
    if (filters?.vendors?.length > 0) {
        items = items.filter((m) => filters.vendors.includes(m.supplier));
    }
    if (filters?.availability?.length > 0) {
        items = items.filter((m) => filters.availability.includes(m.availability));
    }
    if (filters?.priceMin != null) {
        items = items.filter((m) => m.currentPrice >= filters.priceMin);
    }
    if (filters?.priceMax != null) {
        items = items.filter((m) => m.currentPrice <= filters.priceMax);
    }

    const total = res.count ?? items.length;
    const totalPages = Math.max(1, Math.ceil(total / 20));

    return {
        materials: items,
        meta: {
            page,
            limit: 20,
            total,
            totalPages,
        },
    };
}

let liveMaterialsCache = null;
let liveMaterialsPromise = null;

export function clearLiveMaterialsCache() {
    liveMaterialsCache = null;
    liveMaterialsPromise = null;
}

export async function getLegacyMaterialAttributes(legacyId) {
    if (!legacyId) return null;
    try {
        await ensureLoaded();
        const legacy = getMasterMaterialById(legacyId);
        if (!legacy) return null;
        return {
            id: legacy.id,
            name: legacy.name,
            brand: legacy.brand,
            supplier: legacy.supplier,
            unit: legacy.unit,
            categoryId: legacy.categoryId,
            subcategoryId: legacy.subcategoryId,
            specification: legacy.specification || "",
        };
    } catch {
        return null;
    }
}

export async function getCompactMaterials(options = {}) {
    if (liveMaterialsCache && !options?.forceRefresh) {
        return liveMaterialsCache;
    }
    if (liveMaterialsPromise && !options?.forceRefresh) {
        return liveMaterialsPromise;
    }

    liveMaterialsPromise = (async () => {
        const firstPage = await getMaterials({ page: 1 });
        const allItems = [...(firstPage.items || [])];
        const total = firstPage.count || allItems.length;
        const pageSize = 20;
        const totalPages = Math.ceil(total / pageSize);

        if (totalPages > 1) {
            const pageNumbers = [];
            for (let p = 2; p <= totalPages; p++) {
                pageNumbers.push(p);
            }
            const batchSize = 8;
            for (let i = 0; i < pageNumbers.length; i += batchSize) {
                const batch = pageNumbers.slice(i, i + batchSize);
                const batchResults = await Promise.all(
                    batch.map((p) => getMaterials({ page: p }))
                );
                for (const res of batchResults) {
                    if (res?.items) {
                        allItems.push(...res.items);
                    }
                }
            }
        }

        const mapped = allItems.map((material) => ({
            id: Number(material.id),
            sku: material.sku,
            name: material.name,
            categoryId: material.categoryId,
            categoryName: material.categoryName || material.category,
            category: material.category || material.categoryName,
            subcategoryId: material.subcategoryId,
            subcategoryName: material.subcategoryName || material.subcategory,
            subcategory: material.subcategory || material.subcategoryName,
            brand: material.brand,
            supplier: material.supplier,
            unit: material.unit,
            currentPrice: material.currentPrice,
            previousPrice: material.previousPrice,
            gst: material.gst,
            availability: material.availability,
            usageCount: material.usageCount,
            isFavorite: material.isFavorite,
            specification: material.specification || "",
        }));

        liveMaterialsCache = mapped;
        return mapped;
    })();

    try {
        const result = await liveMaterialsPromise;
        return result;
    } catch (err) {
        liveMaterialsPromise = null;
        throw err;
    }
}

export async function getDeletedMaterialsPage(filters, page = 1, _limit = 50, options = {}) {
    const actor = resolveActor(options);
    assertAnyMaterialPermission(
        actor,
        ["materials.restore", "materials.delete"],
        "You do not have permission to view deleted materials.",
    );

    const params = { page };
    if (filters?.search?.trim()) {
        params.search = filters.search.trim();
    }
    if (filters?.categoryId) {
        let catId = filters.categoryId;
        if (!/^\d+$/.test(String(catId))) {
            catId = SLUG_TO_BACKEND_ID[catId] || catId;
        }
        if (/^\d+$/.test(String(catId))) {
            params.category = catId;
        }
    }
    if (filters?.subcategoryId) {
        let subcatId = filters.subcategoryId;
        if (/^\d+$/.test(String(subcatId))) {
            params.subcategory = subcatId;
        }
    }

    const res = await getDeletedMaterials(params);
    const items = res.items || [];
    const total = res.count ?? items.length;
    const totalPages = Math.max(1, Math.ceil(total / 20));

    return {
        materials: items,
        meta: {
            page,
            limit: 20,
            total,
            totalPages,
        },
    };
}

export async function addMaterialRecord(input, options = {}) {
    const actor = resolveActor(options);
    assertMaterialPermission(actor, "materials.create", "You do not have permission to create materials.");
    const rateCheck = validateManualRate(input?.currentPrice ?? input?.rate);
    if (!rateCheck.valid) {
        throw new ApiError(rateCheck.error, 400, { rate: [rateCheck.error] });
    }
    let subcatId = input.subcategoryId;
    if (!/^\d+$/.test(String(subcatId))) {
        subcatId = await resolveSubcategoryId(input.categoryId, input.subcategoryId);
    }
    const created = await createMaterial({
        name: input.name,
        unit: input.unit,
        currentPrice: rateCheck.value,
        rate: rateCheck.value,
        brand: input.brand,
        supplier: input.supplier || input.brand || "",
        subcategoryId: subcatId,
    });
    clearLiveMaterialsCache();
    return created;
}

export async function updateMaterialRecord(id, patch, options = {}) {
    const actor = resolveActor(options);
    assertMaterialPermission(actor, "materials.update", "You do not have permission to update materials.");
    if (!/^\d+$/.test(String(id))) {
        throw new ApiError("A persisted backend material ID is required to update pricing or details.", 400);
    }
    const nextPatch = { ...patch };
    if (Object.prototype.hasOwnProperty.call(nextPatch, "currentPrice") || Object.prototype.hasOwnProperty.call(nextPatch, "rate")) {
        const rawRate = Object.prototype.hasOwnProperty.call(nextPatch, "rate") ? nextPatch.rate : nextPatch.currentPrice;
        const rateCheck = validateManualRate(rawRate);
        if (!rateCheck.valid) {
            throw new ApiError(rateCheck.error, 400, { rate: [rateCheck.error] });
        }
        nextPatch.rate = rateCheck.value;
        nextPatch.currentPrice = rateCheck.value;
    }
    let subcatId = nextPatch.subcategoryId;
    if (subcatId && !/^\d+$/.test(String(subcatId))) {
        subcatId = await resolveSubcategoryId(nextPatch.categoryId, nextPatch.subcategoryId);
    }
    const updated = await updateMaterial(id, {
        ...nextPatch,
        subcategoryId: subcatId,
    });
    clearLiveMaterialsCache();
    return updated;
}

export async function downloadMaterialImportTemplateRecord(options = {}) {
    const actor = resolveActor(options);
    assertAnyMaterialPermission(
        actor,
        ["materials.view", "materials.create"],
        "You do not have permission to download the material import template.",
    );
    return downloadMaterialImportTemplate();
}

export async function previewMaterialImportRecord(file, options = {}) {
    const actor = resolveActor(options);
    assertAnyMaterialPermission(
        actor,
        ["materials.create", "materials.update"],
        "You do not have permission to preview material imports.",
    );
    return previewMaterialImport(file);
}

export async function confirmMaterialImportRecord(previewToken, rateOverrides = {}, options = {}) {
    const actor = resolveActor(options);
    assertAnyMaterialPermission(
        actor,
        ["materials.create", "materials.update"],
        "You do not have permission to confirm material imports.",
    );
    const summary = await confirmMaterialImport(previewToken, rateOverrides);
    clearLiveMaterialsCache();
    return summary;
}

export async function archiveMaterialRecord(id, options = {}) {
    const actor = resolveActor(options);
    assertMaterialPermission(actor, "materials.delete", "You do not have permission to archive materials.");
    const numericId = assertPersistedNumericId(id, "A persisted backend material ID is required to archive a material.");
    await deleteMaterial(numericId);
    clearLiveMaterialsCache();
}

export async function restoreMaterialRecord(id, options = {}) {
    const actor = resolveActor(options);
    assertMaterialPermission(actor, "materials.restore", "You do not have permission to restore materials.");
    const numericId = assertPersistedNumericId(id, "A persisted backend material ID is required to restore a material.");
    const restored = await restoreMaterial(numericId);
    clearLiveMaterialsCache();
    return restored;
}

export async function permanentDeleteMaterialRecord(id, options = {}) {
    const actor = resolveActor(options);
    assertFounderLifecyclePermission(actor, "Only Founders can permanently delete materials.");
    const numericId = assertPersistedNumericId(id, "A persisted backend material ID is required to permanently delete a material.");
    await permanentDeleteMaterial(numericId, { ...options, actor });
    clearLiveMaterialsCache();
}

export async function getDeletedMaterialCategoriesPage(page = 1, options = {}) {
    const actor = resolveActor(options);
    assertAnyMaterialPermission(
        actor,
        ["materials.restore", "materials.delete"],
        "You do not have permission to view deleted categories.",
    );
    const res = await getDeletedMaterialCategories({ page });
    const items = res.items || [];
    const total = res.count ?? items.length;
    return {
        categories: items,
        meta: {
            page,
            limit: 20,
            total,
            totalPages: Math.max(1, Math.ceil(total / 20)),
        },
    };
}

export async function archiveMaterialCategoryRecord(id, options = {}) {
    const actor = resolveActor(options);
    assertMaterialPermission(actor, "materials.delete", "You do not have permission to archive categories.");
    const numericId = assertPersistedNumericId(id, "A persisted backend category ID is required.");
    await deleteMaterialCategory(numericId);
    clearLiveMaterialsCache();
}

export async function restoreMaterialCategoryRecord(id, options = {}) {
    const actor = resolveActor(options);
    assertMaterialPermission(actor, "materials.restore", "You do not have permission to restore categories.");
    const numericId = assertPersistedNumericId(id, "A persisted backend category ID is required.");
    const restored = await restoreMaterialCategory(numericId);
    clearLiveMaterialsCache();
    return restored;
}

export async function permanentDeleteMaterialCategoryRecord(id, options = {}) {
    const actor = resolveActor(options);
    assertFounderLifecyclePermission(actor, "Only Founders can permanently delete categories.");
    const numericId = assertPersistedNumericId(id, "A persisted backend category ID is required.");
    await permanentDeleteMaterialCategory(numericId, { ...options, actor });
    clearLiveMaterialsCache();
}

export async function getDeletedMaterialSubcategoriesPage(page = 1, categoryId = null, options = {}) {
    const actor = resolveActor(options);
    assertAnyMaterialPermission(
        actor,
        ["materials.restore", "materials.delete"],
        "You do not have permission to view deleted subcategories.",
    );
    const params = { page };
    if (categoryId && /^\d+$/.test(String(categoryId))) {
        params.category = categoryId;
    }
    const res = await getDeletedMaterialSubcategories(params);
    const items = res.items || [];
    const total = res.count ?? items.length;
    return {
        subcategories: items,
        meta: {
            page,
            limit: 20,
            total,
            totalPages: Math.max(1, Math.ceil(total / 20)),
        },
    };
}

export async function archiveMaterialSubcategoryRecord(id, options = {}) {
    const actor = resolveActor(options);
    assertMaterialPermission(actor, "materials.delete", "You do not have permission to archive subcategories.");
    const numericId = assertPersistedNumericId(id, "A persisted backend subcategory ID is required.");
    await deleteMaterialSubcategory(numericId);
    clearLiveMaterialsCache();
}

export async function restoreMaterialSubcategoryRecord(id, options = {}) {
    const actor = resolveActor(options);
    assertMaterialPermission(actor, "materials.restore", "You do not have permission to restore subcategories.");
    const numericId = assertPersistedNumericId(id, "A persisted backend subcategory ID is required.");
    const restored = await restoreMaterialSubcategory(numericId);
    clearLiveMaterialsCache();
    return restored;
}

export async function permanentDeleteMaterialSubcategoryRecord(id, options = {}) {
    const actor = resolveActor(options);
    assertFounderLifecyclePermission(actor, "Only Founders can permanently delete subcategories.");
    const numericId = assertPersistedNumericId(id, "A persisted backend subcategory ID is required.");
    await permanentDeleteMaterialSubcategory(numericId, { ...options, actor });
    clearLiveMaterialsCache();
}

export async function toggleMaterialFavoriteRecord(id) {
    await ensureLoaded();
    return toggleMaterialFavorite(id);
}

export {
    MATERIAL_CATEGORIES,
    getMaterials,
    getMaterialById,
    createMaterial,
    updateMaterial,
    deleteMaterial,
    restoreMaterial,
    permanentDeleteMaterial,
    getDeletedMaterials,
    getMaterialCategories,
    getMaterialCategoryById,
    createMaterialCategory,
    updateMaterialCategory,
    deleteMaterialCategory,
    getDeletedMaterialCategories,
    restoreMaterialCategory,
    permanentDeleteMaterialCategory,
    getMaterialSubcategories,
    getMaterialSubcategoryById,
    createMaterialSubcategory,
    updateMaterialSubcategory,
    deleteMaterialSubcategory,
    getDeletedMaterialSubcategories,
    restoreMaterialSubcategory,
    permanentDeleteMaterialSubcategory,
};
