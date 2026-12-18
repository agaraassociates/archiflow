import { mapApiUser } from "@/lib/api/mappers/auth";
import { mapApiUser as mapApiStudioUser, mapApiUsers } from "@/lib/api/mappers/users";
import { isFounder, normalizeRestrictions } from "@/lib/auth/permissions";
import { getAuthUser } from "@/lib/auth/session";
import { mapCompanySettingsToApi } from "@/lib/api/mappers/settings";
import {
    mapApiInvoice,
    mapApiInvoices,
    mapInvoiceToApi,
    mapApiExpense,
    mapApiExpenses,
    mapExpenseToApi,
    mapApiPayment,
    mapApiPayments,
    mapPaymentToApi,
    mapApiProjectFinanceSummary,
    mapApiGlobalFinanceSummary,
} from "@/lib/api/mappers/finance";
import {
    mapApiMilestone,
    mapApiMilestones,
    mapApiProjectProgress,
    mapApiTask,
    mapApiTasks,
    mapApiIssue,
    mapApiIssues,
    mapApiDailyLog,
    mapApiDailyLogs,
} from "@/lib/api/mappers/site-progress";
import { buildRevenueChart, mapReportProjects, mapMaterialCostByCategory } from "@/lib/api/mappers/reports";
import { mapApiProject, mapApiProjects } from "@/lib/api/mappers/projects";
import { mapApiBoq, mapApiBoqs, mapApiBoqItem } from "@/lib/api/mappers/boq";
import { mapApiDesign, mapApiDesigns } from "@/lib/api/mappers/designs";
import { mapApiClient, mapApiClients, mapClientToApi } from "@/lib/api/mappers/clients";
import {
    mapApiCategory,
    mapApiCategories,
    mapApiSubcategory,
    mapApiSubcategories,
    mapApiMaterial,
    mapApiMaterials,
    mapMaterialToApi,
} from "@/lib/api/mappers/materials";
import {
    mapApiQuotation,
    mapApiQuotations,
    mapApiQuotationVersion,
    mapQuotationToApi,
} from "@/lib/api/mappers/quotations";
import {
    mapApiDocument,
    mapApiDocuments,
    mapDocumentToApi,
} from "@/lib/api/mappers/documents";
import {
    mapApiCalendarEvent,
    mapApiCalendarEvents,
    mapCalendarEventToApi,
} from "@/lib/api/mappers/calendar";
import { apiGet, apiPatch, apiPost, apiDelete, apiRequest, apiDownloadBlob, ApiError, isNetworkError } from "./client";
export { apiGet, apiPatch, apiPost, apiDelete, apiRequest, ApiError, isNetworkError };
export { mapApiClient, mapApiClients, mapClientToApi } from "@/lib/api/mappers/clients";
export {
    mapApiCategory,
    mapApiCategories,
    mapApiSubcategory,
    mapApiSubcategories,
    mapApiMaterial,
    mapApiMaterials,
    mapMaterialToApi,
} from "@/lib/api/mappers/materials";
export {
    mapApiMilestone,
    mapApiMilestones,
    mapApiProjectProgress,
    mapApiTask,
    mapApiTasks,
    mapApiIssue,
    mapApiIssues,
    mapApiDailyLog,
    mapApiDailyLogs,
} from "@/lib/api/mappers/site-progress";
export {
    mapApiInvoice,
    mapApiInvoices,
    mapInvoiceToApi,
    mapApiExpense,
    mapApiExpenses,
    mapExpenseToApi,
    mapApiPayment,
    mapApiPayments,
    mapPaymentToApi,
    mapApiProjectFinanceSummary,
    mapApiGlobalFinanceSummary,
} from "@/lib/api/mappers/finance";
export { buildRevenueChart, mapReportProjects, mapMaterialCostByCategory } from "@/lib/api/mappers/reports";
export { mapApiProject, mapApiProjects } from "@/lib/api/mappers/projects";
export { mapApiBoqItem, mapApiBoq, mapApiBoqs } from "@/lib/api/mappers/boq";
export { mapApiDesign, mapApiDesigns } from "@/lib/api/mappers/designs";
export {
    mapApiQuotation,
    mapApiQuotations,
    mapApiQuotationVersion,
    mapQuotationToApi,
} from "@/lib/api/mappers/quotations";
export {
    mapApiDocument,
    mapApiDocuments,
    mapDocumentToApi,
} from "@/lib/api/mappers/documents";
export {
    mapApiCalendarEvent,
    mapApiCalendarEvents,
    mapCalendarEventToApi,
} from "@/lib/api/mappers/calendar";
export {
    mapApiUser as mapApiStudioUser,
    mapApiUsers,
    filterStudioTeamMembers,
    RBAC_ROLE_LABELS,
    formatUserRole,
    formatUserDisplayName,
} from "@/lib/api/mappers/users";
export {
    CANONICAL_PERMISSION_GROUPS,
    CANONICAL_PERMISSION_KEYS,
    CANONICAL_PERMISSION_SET,
    CANONICAL_PERMISSION_MAP,
    USER_ROLES,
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

export const getDashboard = () => apiGet("/api/dashboard/", { responseKey: "dashboard" });
export const getSettings = () => apiGet("/api/settings/", { responseKey: "settings" });

export async function updateSettings({ studioName, email, phone }) {
    return apiPatch(
        "/api/settings/",
        mapCompanySettingsToApi({ studioName, email, phone }),
        { responseKey: "settings" },
    );
}
export const getProjects = (params = {}, options = {}) => {
    const queryParams = new URLSearchParams();
    const rawClientId = params.clientId || params.client_id;
    if (rawClientId) {
        queryParams.set("client_id", rawClientId);
    }
    Object.entries(params).forEach(([k, v]) => {
        if (k !== "clientId" && k !== "client_id" && v !== undefined && v !== null && v !== "") {
            queryParams.set(k, v);
        }
    });
    const query = queryParams.toString();
    return apiGet(`/api/projects/${query ? `?${query}` : ""}`, options);
};

export function parsePaginationPath(urlStr) {
    if (!urlStr) return null;
    try {
        const base = typeof window !== "undefined" && window.location ? window.location.origin : "http://localhost";
        const parsed = new URL(urlStr, base);
        return `${parsed.pathname}${parsed.search}`;
    } catch {
        const match = String(urlStr).match(/\/api\/.*$/);
        return match ? match[0] : urlStr;
    }
}

const MAX_API_PAGINATION_PAGES = 100;

async function fetchPaginatedApiPages(initialPath, mapper, { explicitPage = false, maxPages = MAX_API_PAGINATION_PAGES, options = {} } = {}) {
    const initialRes = await apiGet(initialPath, { ...options, responseKey: "raw" });
    const rawItems = typeof mapper === "function"
        ? mapper(initialRes)
        : (Array.isArray(initialRes)
            ? initialRes
            : Array.isArray(initialRes?.data)
                ? initialRes.data
                : Array.isArray(initialRes?.results)
                    ? initialRes.results
                    : []);
    const accumulated = Array.isArray(rawItems) ? [...rawItems] : [];

    if (!explicitPage) {
        const visitedPaths = new Set([initialPath]);
        let nextUrl = initialRes?.next || null;

        while (nextUrl && visitedPaths.size < maxPages) {
            const nextPath = parsePaginationPath(nextUrl);
            if (!nextPath || !nextPath.startsWith("/") || visitedPaths.has(nextPath)) {
                break;
            }
            visitedPaths.add(nextPath);
            const pageRes = await apiGet(nextPath, { ...options, responseKey: "raw" });
            const pageItems = typeof mapper === "function"
                ? mapper(pageRes)
                : (Array.isArray(pageRes)
                    ? pageRes
                    : Array.isArray(pageRes?.data)
                        ? pageRes.data
                        : Array.isArray(pageRes?.results)
                            ? pageRes.results
                            : []);
            if (Array.isArray(pageItems)) {
                accumulated.push(...pageItems);
            }
            nextUrl = pageRes?.next || null;
        }
    }

    const seenIds = new Set();
    const items = [];
    for (const item of accumulated) {
        if (item && item.id != null) {
            const key = String(item.id);
            if (!seenIds.has(key)) {
                seenIds.add(key);
                items.push(item);
            }
        } else if (item) {
            items.push(item);
        }
    }

    return {
        items,
        initialRes,
        count: initialRes?.count ?? (Array.isArray(initialRes) ? initialRes.length : items.length),
        next: explicitPage ? (initialRes?.next ?? null) : null,
        previous: explicitPage ? (initialRes?.previous ?? null) : null,
    };
}

async function resolveNumericClientFilter(rawClientId) {
    if (!rawClientId) return null;
    if (/^\d+$/.test(String(rawClientId))) {
        return String(rawClientId);
    }
    try {
        const { items: list } = await fetchPaginatedApiPages("/api/clients/", null);
        const norm = String(rawClientId).replace(/^client-/, "").replace(/[-_]/g, " ").toLowerCase();
        const matched = list.find((c) => {
            if (String(c.id) === String(rawClientId)) return true;
            const name = (c.name || c.company || "").toLowerCase();
            return Boolean(name) && (name.includes(norm) || norm.includes(name));
        });
        if (matched?.id && /^\d+$/.test(String(matched.id))) {
            return String(matched.id);
        }
    } catch {
        // Handled via fail-closed caller check
    }
    return null;
}

async function resolveNumericProjectFilter(rawProjectId) {
    if (!rawProjectId) return null;
    if (/^\d+$/.test(String(rawProjectId))) {
        return String(rawProjectId);
    }
    try {
        const { items: list } = await fetchPaginatedApiPages("/api/projects/", null);
        const norm = String(rawProjectId).replace(/^proj-/, "").replace(/[-_]/g, " ").toLowerCase();
        const matched = list.find((p) => {
            if (String(p.id) === String(rawProjectId)) return true;
            if (p.construction_metadata?.seed_mock_id === rawProjectId) return true;
            const name = (p.name || "").toLowerCase();
            return Boolean(name) && (name.includes(norm) || norm.includes(name));
        });
        if (matched?.id && /^\d+$/.test(String(matched.id))) {
            return String(matched.id);
        }
    } catch {
        // Handled via fail-closed caller check
    }
    return null;
}

export async function getAllProjects(params = {}, options = {}) {
    const queryParams = new URLSearchParams();
    const rawClientId = params.clientId || params.client_id;
    if (rawClientId) {
        queryParams.set("client_id", rawClientId);
    }
    Object.entries(params || {}).forEach(([k, v]) => {
        if (k !== "clientId" && k !== "client_id" && v !== undefined && v !== null && v !== "") {
            queryParams.set(k, v);
        }
    });
    const query = queryParams.toString();
    const initialPath = `/api/projects/${query ? `?${query}` : ""}`;
    const explicitPage = params?.page !== undefined && params?.page !== null && params?.page !== "";

    const { items: deduplicated, initialRes, count: expectedCount } = await fetchPaginatedApiPages(
        initialPath,
        null,
        { explicitPage, maxPages: MAX_API_PAGINATION_PAGES, options },
    );

    const hasMismatch = expectedCount > 0 && deduplicated.length !== expectedCount;
    if (hasMismatch) {
        console.warn(
            `[getAllProjects] Record count mismatch: backend count is ${expectedCount}, but accumulated ${deduplicated.length} unique records.`
        );
    }

    if (options.responseKey === "raw") {
        return {
            success: initialRes?.success ?? true,
            count: expectedCount,
            loadedCount: deduplicated.length,
            countMismatch: hasMismatch,
            next: null,
            previous: null,
            data: deduplicated,
        };
    }

    return deduplicated;
}

export async function getClients(params = {}) {
    const query = new URLSearchParams(params).toString();
    const data = await apiGet(`/api/clients/${query ? `?${query}` : ""}`);
    return mapApiClients(data);
}

export async function getAllClients(params = {}, options = {}) {
    const query = new URLSearchParams(params || {}).toString();
    const initialPath = `/api/clients/${query ? `?${query}` : ""}`;
    const explicitPage = params?.page !== undefined && params?.page !== null && params?.page !== "";
    const { items } = await fetchPaginatedApiPages(
        initialPath,
        mapApiClients,
        { explicitPage, maxPages: MAX_API_PAGINATION_PAGES, options },
    );
    return items;
}

export async function getClientById(id) {
    if (!id) return null;
    if (/^\d+$/.test(String(id))) {
        const data = await apiGet(`/api/clients/${id}/`);
        return mapApiClient(data);
    }
    // Fallback resolution for legacy mock slugs
    try {
        const clients = await apiGet("/api/clients/");
        const list = Array.isArray(clients) ? clients : clients?.data ?? clients?.results ?? [];
        const normSlug = String(id).replace(/^client-/, "").replace(/[-_]/g, " ").toLowerCase();
        const matched = list.find((c) => {
            if (String(c.id) === String(id)) return true;
            const name = (c.name || "").toLowerCase();
            return name.includes(normSlug) || normSlug.includes(name);
        });
        if (matched?.id) {
            const data = await apiGet(`/api/clients/${matched.id}/`);
            return mapApiClient(data);
        }
    } catch {
        // Fall through
    }
    const data = await apiGet(`/api/clients/${id}/`);
    return mapApiClient(data);
}

export async function createClient(payload) {
    const body = mapClientToApi(payload);
    const data = await apiPost("/api/clients/", body);
    return mapApiClient(data);
}

export async function updateClient(id, payload) {
    const body = mapClientToApi(payload);
    const data = await apiPatch(`/api/clients/${id}/`, body);
    return mapApiClient(data);
}

export async function deleteClient(id) {
    return apiDelete(`/api/clients/${id}/`);
}

export async function restoreClient(id) {
    const data = await apiPost(`/api/clients/${id}/restore/`, {});
    return mapApiClient(data);
}

function assertFounderPermanentDelete(options = {}) {
    const actor = options && Object.prototype.hasOwnProperty.call(options, "actor")
        ? options.actor
        : getAuthUser();
    if (!isFounder(actor)) {
        throw new ApiError("Only Founder accounts can permanently delete records.", 403);
    }
}

export async function permanentDeleteClient(id, options = {}) {
    assertFounderPermanentDelete(options);
    return apiRequest(`/api/clients/${id}/permanent/`, { method: "DELETE", responseKey: "raw" });
}

export async function createClientAccount(id, payload = {}) {
    const body = {};
    if (payload.password !== undefined) body.password = payload.password;
    if (payload.email !== undefined && String(payload.email).trim()) body.email = String(payload.email).trim();
    return apiPost(`/api/clients/${id}/account/`, body, { responseKey: "raw" });
}

export async function activateClientAccount(id) {
    return apiPost(`/api/clients/${id}/account/activate/`, {}, { responseKey: "raw" });
}

export async function deactivateClientAccount(id) {
    return apiPost(`/api/clients/${id}/account/deactivate/`, {}, { responseKey: "raw" });
}

export async function getClientCommunications(clientId, params = {}) {
    if (!clientId) return [];
    let targetId = clientId;
    if (!/^\d+$/.test(String(clientId))) {
        try {
            const client = await getClientById(clientId);
            if (client?.id) targetId = client.id;
        } catch {
            // Ignore
        }
    }
    const query = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
        if (v !== undefined && v !== null && v !== "") {
            query.set(k, v);
        }
    });
    const queryString = query.toString();
    const res = await apiGet(`/api/clients/${targetId}/communications/${queryString ? `?${queryString}` : ""}`);
    return Array.isArray(res) ? res : res?.data ?? [];
}

export async function createClientCommunication(clientId, payload) {
    if (!clientId) throw new Error("Client ID is required");
    let targetId = clientId;
    if (!/^\d+$/.test(String(clientId))) {
        const client = await getClientById(clientId);
        if (client?.id) targetId = client.id;
    }
    const body = {
        type: String(payload.type || "").trim().toLowerCase(),
        subject: String(payload.subject || "").trim(),
        summary: String(payload.summary || "").trim(),
        date: payload.date || new Date().toISOString().split("T")[0],
    };
    const res = await apiPost(`/api/clients/${targetId}/communications/`, body);
    return res?.data ?? res;
}

export async function getDeletedClients(params = {}) {
    const query = new URLSearchParams();
    if (params.search) {
        query.set("search", params.search);
    }
    if (params.page) {
        query.set("page", params.page);
    }
    Object.entries(params).forEach(([k, v]) => {
        if (!["search", "page"].includes(k) && v !== undefined && v !== null && v !== "") {
            query.set(k, v);
        }
    });
    const queryString = query.toString();
    const data = await apiGet(`/api/clients/deleted/${queryString ? `?${queryString}` : ""}`);
    return mapApiClients(data);
}

// ─── Quotations API ────────────────────────────────────────────────────────────

export async function getQuotations(params = {}) {
    const emptyResult = { items: [], data: [], results: [], count: 0, next: null, previous: null };
    const query = new URLSearchParams();
    const rawClientId = params.clientId || params.client_id;
    const rawProjectId = params.projectId || params.project_id;

    if (rawClientId) {
        const resolvedClientId = await resolveNumericClientFilter(rawClientId);
        if (!resolvedClientId) {
            return emptyResult;
        }
        query.set("client_id", resolvedClientId);
    }

    if (rawProjectId) {
        const resolvedProjectId = await resolveNumericProjectFilter(rawProjectId);
        if (!resolvedProjectId) {
            return emptyResult;
        }
        query.set("project_id", resolvedProjectId);
    }

    if (params.status) {
        query.set("status", params.status);
    }
    const explicitPage = params.page !== undefined && params.page !== null && params.page !== "";
    if (explicitPage) {
        query.set("page", params.page);
    }
    const qs = query.toString();
    const initialPath = `/api/quotations/${qs ? `?${qs}` : ""}`;
    const { items, count, next, previous } = await fetchPaginatedApiPages(
        initialPath,
        mapApiQuotations,
        { explicitPage },
    );
    return {
        items,
        data: items,
        results: items,
        count,
        next,
        previous,
    };
}

export async function getClientQuotations(clientId) {
    if (!clientId) return [];
    const res = await getQuotations({ clientId });
    return res.items || [];
}

export async function getQuotationById(id) {
    if (!id) return null;
    if (/^\d+$/.test(String(id))) {
        const data = await apiGet(`/api/quotations/${id}/`, { responseKey: "raw" });
        const payload = data?.data ?? data;
        return mapApiQuotation(payload);
    }
    try {
        const res = await getQuotations();
        const matched = res.items.find((q) => String(q.id) === String(id));
        if (matched) return matched;
    } catch {
        // Fall through
    }
    return null;
}

export async function createQuotation(payload) {
    const body = mapQuotationToApi(payload);
    const data = await apiPost("/api/quotations/", body, { responseKey: "raw" });
    const created = data?.data ?? data;
    return mapApiQuotation(created);
}

export async function updateQuotation(id, patch) {
    const body = {};
    if (patch.title != null) body.title = patch.title;
    if (patch.status != null) body.status = patch.status;
    if (patch.validUntil != null) body.valid_until = patch.validUntil;
    if (patch.valid_until != null) body.valid_until = patch.valid_until;
    const rawTax = patch.taxRate ?? patch.tax_rate;
    if (rawTax != null) body.tax_rate = rawTax;
    if (patch.discount != null) body.discount = patch.discount;
    const data = await apiPatch(`/api/quotations/${id}/`, body, { responseKey: "raw" });
    const updated = data?.data ?? data;
    return mapApiQuotation(updated);
}

export async function deleteQuotation(id) {
    return apiDelete(`/api/quotations/${id}/`);
}

export async function restoreQuotation(id) {
    const data = await apiPost(`/api/quotations/${id}/restore/`, {}, { responseKey: "raw" });
    const payload = data?.data ?? data;
    return mapApiQuotation(payload);
}

export async function permanentDeleteQuotation(id, options = {}) {
    assertFounderPermanentDelete(options);
    return apiDelete(`/api/quotations/${id}/permanent/`, { responseKey: "raw" });
}

export async function getDeletedQuotations(params = {}) {
    const emptyResult = { items: [], data: [], results: [], count: 0, next: null, previous: null };
    const query = new URLSearchParams();
    const rawProjectId = params.projectId || params.project_id;
    if (rawProjectId) {
        const resolvedProjectId = await resolveNumericProjectFilter(rawProjectId);
        if (!resolvedProjectId) {
            return emptyResult;
        }
        query.set("project_id", resolvedProjectId);
    }
    const rawClientId = params.clientId || params.client_id;
    if (rawClientId) {
        const resolvedClientId = await resolveNumericClientFilter(rawClientId);
        if (!resolvedClientId) {
            return emptyResult;
        }
        query.set("client_id", resolvedClientId);
    }
    const explicitPage = params.page !== undefined && params.page !== null && params.page !== "";
    if (explicitPage) {
        query.set("page", params.page);
    }
    const qs = query.toString();
    const initialPath = `/api/quotations/deleted/${qs ? `?${qs}` : ""}`;
    const { items, count, next, previous } = await fetchPaginatedApiPages(
        initialPath,
        mapApiQuotations,
        { explicitPage },
    );
    return {
        items,
        data: items,
        results: items,
        count,
        next,
        previous,
    };
}


export async function getQuotationVersions(quotationId) {
    const data = await apiGet(`/api/quotations/${quotationId}/versions/`, { responseKey: "raw" });
    const list = Array.isArray(data?.versions) ? data.versions : [];
    return list.map(mapApiQuotationVersion);
}

export async function createQuotationVersion(quotationId, payload = {}) {
    const body = {
        revision_notes: payload.revisionNotes || payload.revision_notes || "",
        discount: payload.discount != null ? Number(payload.discount) : 0,
        copy_from_current: Boolean(payload.copyFromCurrent ?? payload.copy_from_current ?? false),
    };
    const data = await apiPost(`/api/quotations/${quotationId}/versions/`, body, { responseKey: "raw" });
    const v = data?.version ?? data?.data ?? data;
    return mapApiQuotationVersion(v);
}

export async function freezeQuotationVersion(versionId) {
    const data = await apiPost(`/api/quotations/versions/${versionId}/freeze/`, {}, { responseKey: "raw" });
    const v = data?.version ?? data?.data ?? data;
    return mapApiQuotationVersion(v);
}

export async function generateQuotationPdf(versionId) {
    const data = await apiPost(`/api/quotations/versions/${versionId}/generate-pdf/`, {}, { responseKey: "raw" });
    const v = data?.version ?? data?.data ?? data;
    return mapApiQuotationVersion(v);
}

export async function getQuotationLineItems(versionId) {
    const data = await apiGet(`/api/quotations/versions/${versionId}/line-items/`, { responseKey: "raw" });
    return Array.isArray(data?.line_items) ? data.line_items : [];
}

export async function addQuotationLineItem(versionId, payload) {
    const body = {
        description: payload.description,
        quantity: payload.quantity != null ? String(payload.quantity) : "1",
        unit: payload.unit || "item",
        rate: payload.rate != null ? String(payload.rate) : "0",
    };
    if (payload.boqItemId || payload.boq_item_id) {
        body.boq_item_id = payload.boqItemId || payload.boq_item_id;
    }
    const data = await apiPost(`/api/quotations/versions/${versionId}/line-items/`, body, { responseKey: "raw" });
    return data?.line_item ?? data?.data ?? data;
}

export async function updateQuotationLineItem(versionId, lineItemId, payload) {
    const body = {};
    if (payload.description != null) body.description = payload.description;
    if (payload.quantity != null) body.quantity = String(payload.quantity);
    if (payload.unit != null) body.unit = payload.unit;
    if (payload.rate != null) body.rate = String(payload.rate);

    const data = await apiPatch(`/api/quotations/versions/${versionId}/line-items/${lineItemId}/`, body, { responseKey: "raw" });
    return data?.line_item ?? data?.data ?? data;
}

export async function deleteQuotationLineItem(versionId, lineItemId) {
    return await apiDelete(`/api/quotations/versions/${versionId}/line-items/${lineItemId}/`, { responseKey: "raw" });
}


// ─── Materials API ────────────────────────────────────────────────────────────

export async function getMaterials(params = {}) {
    const query = new URLSearchParams();
    if (params.search) query.set("search", params.search);
    if (params.category || params.categoryId) {
        query.set("category", params.category || params.categoryId);
    }
    if (params.subcategory || params.subcategoryId) {
        query.set("subcategory", params.subcategory || params.subcategoryId);
    }
    if (params.page) query.set("page", params.page);
    const qs = query.toString();
    const data = await apiGet(`/api/materials/${qs ? `?${qs}` : ""}`, { responseKey: "raw" });
    const items = mapApiMaterials(data);
    return {
        items,
        data: items,
        results: items,
        count: data?.count ?? (Array.isArray(data) ? data.length : items.length),
        next: data?.next ?? null,
        previous: data?.previous ?? null,
    };
}

export async function getMaterialById(id) {
    if (!id) return null;
    const data = await apiGet(`/api/materials/${id}/`);
    return mapApiMaterial(data);
}

export async function createMaterial(payload) {
    const body = mapMaterialToApi(payload);
    const data = await apiPost("/api/materials/", body);
    return mapApiMaterial(data);
}

export async function updateMaterial(id, payload) {
    const body = mapMaterialToApi(payload);
    const data = await apiPatch(`/api/materials/${id}/`, body);
    return mapApiMaterial(data);
}

export async function deleteMaterial(id) {
    return apiDelete(`/api/materials/${id}/`);
}

export async function restoreMaterial(id) {
    const data = await apiPost(`/api/materials/${id}/restore/`, {});
    return mapApiMaterial(data);
}

export async function permanentDeleteMaterial(id, options = {}) {
    assertFounderPermanentDelete(options);
    return apiDelete(`/api/materials/${id}/permanent/`);
}

export async function downloadMaterialImportTemplate() {
    return apiDownloadBlob("/api/materials/import/template/", {
        fallbackFilename: "materials-import-template.xlsx",
    });
}

export async function previewMaterialImport(file) {
    const formData = new FormData();
    formData.append("file", file);
    return apiPost("/api/materials/import/preview/", formData, { responseKey: "data" });
}

export async function confirmMaterialImport(previewToken, rateOverrides = {}) {
    return apiPost(
        "/api/materials/import/confirm/",
        { previewToken, rateOverrides },
        { responseKey: "data" },
    );
}

export async function getDeletedMaterials(params = {}) {
    const query = new URLSearchParams();
    if (params.search) query.set("search", params.search);
    if (params.category || params.categoryId) {
        query.set("category", params.category || params.categoryId);
    }
    if (params.subcategory || params.subcategoryId) {
        query.set("subcategory", params.subcategory || params.subcategoryId);
    }
    if (params.page) query.set("page", params.page);
    const qs = query.toString();
    const data = await apiGet(`/api/materials/deleted/${qs ? `?${qs}` : ""}`, { responseKey: "raw" });
    const items = mapApiMaterials(data);
    return {
        items,
        data: items,
        results: items,
        count: data?.count ?? (Array.isArray(data) ? data.length : items.length),
        next: data?.next ?? null,
        previous: data?.previous ?? null,
    };
}

export async function getMaterialCategories(params = {}) {
    const query = new URLSearchParams(params).toString();
    const data = await apiGet(`/api/materials/categories/${query ? `?${query}` : ""}`, { responseKey: "raw" });
    return {
        items: mapApiCategories(data),
        data: mapApiCategories(data),
        count: data?.count ?? (Array.isArray(data) ? data.length : 0),
    };
}

export async function getMaterialCategoryById(id) {
    if (!id) return null;
    const data = await apiGet(`/api/materials/categories/${id}/`);
    return mapApiCategory(data);
}

export async function createMaterialCategory(payload) {
    const data = await apiPost("/api/materials/categories/", { name: payload.name });
    return mapApiCategory(data);
}

export async function updateMaterialCategory(id, payload) {
    const data = await apiPatch(`/api/materials/categories/${id}/`, { name: payload.name });
    return mapApiCategory(data);
}

export async function deleteMaterialCategory(id) {
    return apiDelete(`/api/materials/categories/${id}/`);
}

export async function getDeletedMaterialCategories(params = {}) {
    const query = new URLSearchParams(params).toString();
    const data = await apiGet(`/api/materials/categories/deleted/${query ? `?${query}` : ""}`, { responseKey: "raw" });
    return {
        items: mapApiCategories(data),
        data: mapApiCategories(data),
        count: data?.count ?? (Array.isArray(data) ? data.length : 0),
    };
}

export async function restoreMaterialCategory(id) {
    const data = await apiPost(`/api/materials/categories/${id}/restore/`, {});
    return mapApiCategory(data);
}

export async function permanentDeleteMaterialCategory(id, options = {}) {
    assertFounderPermanentDelete(options);
    return apiDelete(`/api/materials/categories/${id}/permanent/`);
}

export async function getMaterialSubcategories(params = {}) {
    const query = new URLSearchParams();
    if (params.category || params.categoryId) {
        query.set("category", params.category || params.categoryId);
    }
    const qs = query.toString();
    const data = await apiGet(`/api/materials/subcategories/${qs ? `?${qs}` : ""}`, { responseKey: "raw" });
    return {
        items: mapApiSubcategories(data),
        data: mapApiSubcategories(data),
        count: data?.count ?? (Array.isArray(data) ? data.length : 0),
    };
}

export async function getMaterialSubcategoryById(id) {
    if (!id) return null;
    const data = await apiGet(`/api/materials/subcategories/${id}/`);
    return mapApiSubcategory(data);
}

export async function createMaterialSubcategory(payload) {
    const data = await apiPost("/api/materials/subcategories/", {
        name: payload.name,
        category_id: payload.categoryId || payload.category_id,
    });
    return mapApiSubcategory(data);
}

export async function updateMaterialSubcategory(id, payload) {
    const body = {};
    if (payload.name) body.name = payload.name;
    if (payload.categoryId || payload.category_id) body.category_id = payload.categoryId || payload.category_id;
    const data = await apiPatch(`/api/materials/subcategories/${id}/`, body);
    return mapApiSubcategory(data);
}

export async function deleteMaterialSubcategory(id) {
    return apiDelete(`/api/materials/subcategories/${id}/`);
}

export async function getDeletedMaterialSubcategories(params = {}) {
    const query = new URLSearchParams();
    if (params.category || params.categoryId) {
        query.set("category", params.category || params.categoryId);
    }
    if (params.page) {
        query.set("page", params.page);
    }
    const qs = query.toString();
    const data = await apiGet(`/api/materials/subcategories/deleted/${qs ? `?${qs}` : ""}`, { responseKey: "raw" });
    return {
        items: mapApiSubcategories(data),
        data: mapApiSubcategories(data),
        count: data?.count ?? (Array.isArray(data) ? data.length : 0),
    };
}

export async function restoreMaterialSubcategory(id) {
    const data = await apiPost(`/api/materials/subcategories/${id}/restore/`, {});
    return mapApiSubcategory(data);
}

export async function permanentDeleteMaterialSubcategory(id, options = {}) {
    assertFounderPermanentDelete(options);
    return apiDelete(`/api/materials/subcategories/${id}/permanent/`);
}

export async function getProjectById(id) {
    if (!id) return null;
    if (/^\d+$/.test(String(id))) {
        return apiGet(`/api/projects/${id}/`);
    }
    // Fallback resolution for legacy mock slugs
    try {
        const projects = await apiGet("/api/projects/");
        const list = Array.isArray(projects) ? projects : projects?.data ?? projects?.results ?? [];
        const normSlug = String(id).replace(/^proj-/, "").replace(/[-_]/g, " ").toLowerCase();
        const matched = list.find((p) => {
            if (String(p.id) === String(id)) return true;
            if (p.construction_metadata?.seed_mock_id === id) return true;
            const name = (p.name || "").toLowerCase();
            return name.includes(normSlug) || normSlug.includes(name);
        });
        if (matched?.id) {
            return apiGet(`/api/projects/${matched.id}/`);
        }
    } catch {
        // Fall through
    }
    throw new ApiError("Project not found.", 404);
}

export async function updateProject(id, payload) {
    return apiPatch(`/api/projects/${id}/`, payload);
}

export async function deleteProject(id) {
    return apiRequest(`/api/projects/${id}/`, { method: "DELETE", responseKey: "raw" });
}

export async function restoreProject(id) {
    return apiPost(`/api/projects/${id}/restore/`, {});
}

export async function permanentDeleteProject(id, options = {}) {
    assertFounderPermanentDelete(options);
    return apiRequest(`/api/projects/${id}/permanent/`, { method: "DELETE", responseKey: "raw" });
}

export async function getDeletedProjects(params = {}) {
    const query = new URLSearchParams();
    const rawClientId = params.clientId || params.client_id;
    if (rawClientId && /^\d+$/.test(String(rawClientId))) {
        query.set("client_id", rawClientId);
    }
    if (params.page) {
        query.set("page", params.page);
    }
    Object.entries(params).forEach(([k, v]) => {
        if (!["clientId", "client_id", "page"].includes(k) && v !== undefined && v !== null && v !== "") {
            query.set(k, v);
        }
    });
    const queryString = query.toString();
    const data = await apiGet(`/api/projects/deleted/${queryString ? `?${queryString}` : ""}`);
    return mapApiProjects(data);
}

export async function getCompletedProjects(params = {}, options = {}) {
    const query = new URLSearchParams();
    const rawClientId = params.clientId || params.client_id;
    if (rawClientId && /^\d+$/.test(String(rawClientId))) {
        query.set("client_id", rawClientId);
    }

    // Single-page query mode if page is explicitly provided (unless allPages is requested)
    const isSinglePage = params.page !== undefined && params.page !== null && !params.allPages;
    if (isSinglePage) {
        query.set("page", String(params.page));
        Object.entries(params).forEach(([k, v]) => {
            if (!["clientId", "client_id", "page", "allPages"].includes(k) && v !== undefined && v !== null && v !== "") {
                query.set(k, v);
            }
        });
        const queryString = query.toString();
        const data = await apiGet(`/api/projects/completed/${queryString ? `?${queryString}` : ""}`, options);
        if (options.responseKey === "raw") {
            return data;
        }
        return mapApiProjects(data);
    }

    // Default/Catalog mode: follow next links to accumulate all pages
    Object.entries(params).forEach(([k, v]) => {
        if (!["clientId", "client_id", "page", "allPages"].includes(k) && v !== undefined && v !== null && v !== "") {
            query.set(k, v);
        }
    });
    const queryString = query.toString();
    const initialRes = await apiGet(`/api/projects/completed/${queryString ? `?${queryString}` : ""}`, {
        ...options,
        responseKey: "raw",
    });

    const initialList = Array.isArray(initialRes)
        ? initialRes
        : Array.isArray(initialRes?.data)
            ? initialRes.data
            : Array.isArray(initialRes?.results)
                ? initialRes.results
                : [];

    let nextUrl = initialRes?.next || null;
    const accumulated = [...initialList];

    while (nextUrl) {
        const nextPath = parsePaginationPath(nextUrl);
        if (!nextPath) break;
        const pageRes = await apiGet(nextPath, { ...options, responseKey: "raw" });
        const pageData = Array.isArray(pageRes)
            ? pageRes
            : Array.isArray(pageRes?.data)
                ? pageRes.data
                : Array.isArray(pageRes?.results)
                    ? pageRes.results
                    : [];
        accumulated.push(...pageData);
        nextUrl = pageRes?.next || null;
    }

    // Deduplicate by project ID
    const seenIds = new Set();
    const deduplicated = [];
    for (const item of accumulated) {
        if (item && item.id != null) {
            if (!seenIds.has(item.id)) {
                seenIds.add(item.id);
                deduplicated.push(item);
            }
        } else if (item) {
            deduplicated.push(item);
        }
    }

    if (options.responseKey === "raw") {
        return {
            success: initialRes?.success ?? true,
            count: Number(initialRes?.count ?? deduplicated.length),
            loadedCount: deduplicated.length,
            next: null,
            previous: null,
            data: deduplicated,
        };
    }

    return mapApiProjects(deduplicated);
}

export async function login(email, password) {
    const json = await apiPost(
        "/api/auth/login/",
        { email, password },
        { includeAuth: false, clearAuthOn401: false, responseKey: "raw" },
    );

    if (!json?.success || !json?.user) {
        throw new ApiError("Invalid login response.", 500);
    }

    const token = typeof json.token === "string" ? json.token.trim() : "";
    if (!token) {
        throw new ApiError("Authentication token missing from server response.", 500);
    }

    return {
        token,
        user: mapApiUser(json.user),
    };
}

export async function logout() {
    await apiPost("/api/auth/logout/", {}, { responseKey: "raw" });
}

export async function getMe() {
    const user = await apiGet("/api/auth/me/", { responseKey: "user" });
    return mapApiUser(user);
}

export async function requestPasswordReset(email) {
    return apiPost(
        "/api/auth/password-reset/",
        { email },
        { includeAuth: false, clearAuthOn401: false, responseKey: "raw" },
    );
}

export async function confirmPasswordReset(uid, token, newPassword) {
    return apiPost(
        "/api/auth/password-reset/confirm/",
        { uid, token, new_password: newPassword },
        { includeAuth: false, clearAuthOn401: false, responseKey: "raw" },
    );
}

export async function createProject(payload) {
    return apiPost("/api/projects/", payload);
}

async function resolveNumericProjectId(projectId) {
    if (!projectId) return null;
    if (/^\d+$/.test(String(projectId))) return Number(projectId);
    try {
        const projects = await apiGet("/api/projects/", { responseKey: "raw" });
        const list = Array.isArray(projects) ? projects : projects?.data ?? projects?.results ?? [];
        const normalizedSlug = String(projectId).replace(/^proj-/, "").replace(/[-_]/g, " ").toLowerCase();
        const matched = list.find((p) => {
            if (String(p.id) === String(projectId)) return true;
            if (p.construction_metadata?.seed_mock_id === projectId) return true;
            const name = (p.name || "").toLowerCase();
            return name.includes(normalizedSlug) || normalizedSlug.includes(name);
        });
        if (matched?.id) return matched.id;
    } catch {
        // Fall through
    }
    return null;
}

const MAX_FINANCE_PAGINATION_PAGES = 100;

function buildFinanceQueryString(params = {}) {
    const query = new URLSearchParams();
    Object.entries(params || {}).forEach(([key, value]) => {
        if (value !== undefined && value !== null && value !== "") {
            query.set(key, String(value));
        }
    });
    return query.toString();
}

async function fetchPaginatedFinanceList(initialPath, mapper, params = {}) {
    const initialRes = await apiGet(initialPath, { responseKey: "raw" });
    const accumulated = [...mapper(initialRes)];
    const hasExplicitPage = params?.page !== undefined && params?.page !== null && params?.page !== "";

    if (!hasExplicitPage) {
        const visitedPaths = new Set([initialPath]);
        let nextUrl = initialRes?.next || null;

        while (nextUrl && visitedPaths.size < MAX_FINANCE_PAGINATION_PAGES) {
            const nextPath = parsePaginationPath(nextUrl);
            if (!nextPath || !nextPath.startsWith("/") || visitedPaths.has(nextPath)) {
                break;
            }
            visitedPaths.add(nextPath);
            const pageRes = await apiGet(nextPath, { responseKey: "raw" });
            accumulated.push(...mapper(pageRes));
            nextUrl = pageRes?.next || null;
        }
    }

    const seenIds = new Set();
    const items = [];
    for (const item of accumulated) {
        if (item && item.id != null) {
            if (!seenIds.has(item.id)) {
                seenIds.add(item.id);
                items.push(item);
            }
        } else if (item) {
            items.push(item);
        }
    }
    return items;
}

export async function getFinanceSummary() {
    try {
        const data = await apiGet("/api/finance/summary/", { responseKey: "raw" });
        return mapApiGlobalFinanceSummary(data);
    } catch (err) {
        if (err?.status === 404) return null;
        throw err;
    }
}

export async function getInvoices(params = {}) {
    const query = buildFinanceQueryString(params);
    const path = `/api/invoices/${query ? `?${query}` : ""}`;
    return fetchPaginatedFinanceList(path, mapApiInvoices, params);
}

export async function getInvoiceById(id) {
    if (!id) return null;
    const data = await apiGet(`/api/invoices/${id}/`, { responseKey: "raw" });
    const raw = data?.data ?? data;
    return mapApiInvoice(raw);
}

export async function createInvoice(projectId, payload) {
    let targetId = projectId;
    if (!/^\d+$/.test(String(projectId))) {
        targetId = await resolveNumericProjectId(projectId);
    }
    const body = mapInvoiceToApi(payload);
    const data = await apiPost(`/api/projects/${targetId}/invoices/`, body, { responseKey: "raw" });
    const raw = data?.data ?? data;
    return mapApiInvoice(raw);
}

export async function updateInvoice(id, payload) {
    const body = mapInvoiceToApi(payload);
    const data = await apiPatch(`/api/invoices/${id}/`, body, { responseKey: "raw" });
    const raw = data?.data ?? data;
    return mapApiInvoice(raw);
}

export async function deleteInvoice(id) {
    return apiDelete(`/api/invoices/${id}/`, { responseKey: "raw" });
}

export async function getDeletedInvoices(params = {}) {
    const query = buildFinanceQueryString(params);
    const path = `/api/invoices/deleted/${query ? `?${query}` : ""}`;
    return fetchPaginatedFinanceList(path, mapApiInvoices, params);
}

export async function restoreInvoice(id) {
    const data = await apiPost(`/api/invoices/${id}/restore/`, {}, { responseKey: "raw" });
    const raw = data?.data ?? data;
    return mapApiInvoice(raw);
}

export async function permanentDeleteInvoice(id, options = {}) {
    assertFounderPermanentDelete(options);
    return apiDelete(`/api/invoices/${id}/permanent/`, { responseKey: "raw" });
}

export async function getExpenses(params = {}) {
    const query = buildFinanceQueryString(params);
    const path = `/api/expenses/${query ? `?${query}` : ""}`;
    return fetchPaginatedFinanceList(path, mapApiExpenses, params);
}

export async function getExpenseById(id) {
    if (!id) return null;
    const data = await apiGet(`/api/expenses/${id}/`, { responseKey: "raw" });
    const raw = data?.data ?? data;
    return mapApiExpense(raw);
}

export async function getProjectExpenses(projectId, params = {}) {
    if (!projectId) return [];
    const query = buildFinanceQueryString(params);
    const qs = query ? `?${query}` : "";
    if (/^\d+$/.test(String(projectId))) {
        return fetchPaginatedFinanceList(`/api/projects/${projectId}/expenses/${qs}`, mapApiExpenses, params);
    }
    try {
        const targetId = await resolveNumericProjectId(projectId);
        if (targetId) {
            return fetchPaginatedFinanceList(`/api/projects/${targetId}/expenses/${qs}`, mapApiExpenses, params);
        }
    } catch {
        // Fall through
    }
    const allExpenses = await getExpenses(params);
    return allExpenses.filter((exp) => String(exp.projectId) === String(projectId));
}

export async function createExpense(projectId, payload) {
    let targetId = projectId;
    if (!/^\d+$/.test(String(projectId))) {
        targetId = await resolveNumericProjectId(projectId);
    }
    const body = mapExpenseToApi(payload);
    const data = await apiPost(`/api/projects/${targetId}/expenses/`, body, { responseKey: "raw" });
    const raw = data?.data ?? data;
    return mapApiExpense(raw);
}

export async function updateExpense(id, payload) {
    const body = mapExpenseToApi(payload);
    const data = await apiPatch(`/api/expenses/${id}/`, body, { responseKey: "raw" });
    const raw = data?.data ?? data;
    return mapApiExpense(raw);
}

export async function deleteExpense(id) {
    return apiDelete(`/api/expenses/${id}/`, { responseKey: "raw" });
}

export async function getDeletedExpenses(params = {}) {
    const query = buildFinanceQueryString(params);
    const path = `/api/expenses/deleted/${query ? `?${query}` : ""}`;
    return fetchPaginatedFinanceList(path, mapApiExpenses, params);
}

export async function restoreExpense(id) {
    const data = await apiPost(`/api/expenses/${id}/restore/`, {}, { responseKey: "raw" });
    const raw = data?.data ?? data;
    return mapApiExpense(raw);
}

export async function permanentDeleteExpense(id, options = {}) {
    assertFounderPermanentDelete(options);
    return apiDelete(`/api/expenses/${id}/permanent/`, { responseKey: "raw" });
}

export async function getPayments(params = {}) {
    const query = buildFinanceQueryString(params);
    const path = `/api/payments/${query ? `?${query}` : ""}`;
    return fetchPaginatedFinanceList(path, mapApiPayments, params);
}

export async function getPaymentById(id) {
    if (!id) return null;
    const data = await apiGet(`/api/payments/${id}/`, { responseKey: "raw" });
    const raw = data?.data ?? data;
    return mapApiPayment(raw);
}

export async function getProjectPayments(projectId, params = {}) {
    if (!projectId) return [];
    const query = buildFinanceQueryString(params);
    const qs = query ? `?${query}` : "";
    if (/^\d+$/.test(String(projectId))) {
        return fetchPaginatedFinanceList(`/api/projects/${projectId}/payments/${qs}`, mapApiPayments, params);
    }
    try {
        const targetId = await resolveNumericProjectId(projectId);
        if (targetId) {
            return fetchPaginatedFinanceList(`/api/projects/${targetId}/payments/${qs}`, mapApiPayments, params);
        }
    } catch {
        // Fall through
    }
    const allPayments = await getPayments(params);
    return allPayments.filter((pmt) => String(pmt.projectId) === String(projectId));
}

export async function createPayment(projectId, payload) {
    let targetId = projectId;
    if (!/^\d+$/.test(String(projectId))) {
        targetId = await resolveNumericProjectId(projectId);
    }
    const body = mapPaymentToApi(payload);
    const data = await apiPost(`/api/projects/${targetId}/payments/`, body, { responseKey: "raw" });
    const raw = data?.data ?? data;
    return mapApiPayment(raw);
}

export async function updatePayment(id, payload) {
    const body = mapPaymentToApi(payload);
    const data = await apiPatch(`/api/payments/${id}/`, body, { responseKey: "raw" });
    const raw = data?.data ?? data;
    return mapApiPayment(raw);
}

export async function deletePayment(id) {
    return apiDelete(`/api/payments/${id}/`, { responseKey: "raw" });
}

export async function getDeletedPayments(params = {}) {
    const query = buildFinanceQueryString(params);
    const path = `/api/payments/deleted/${query ? `?${query}` : ""}`;
    return fetchPaginatedFinanceList(path, mapApiPayments, params);
}

export async function restorePayment(id) {
    const data = await apiPost(`/api/payments/${id}/restore/`, {}, { responseKey: "raw" });
    const raw = data?.data ?? data;
    return mapApiPayment(raw);
}

export async function permanentDeletePayment(id, options = {}) {
    assertFounderPermanentDelete(options);
    return apiDelete(`/api/payments/${id}/permanent/`, { responseKey: "raw" });
}


export async function getProjectFinanceSummary(projectId) {
    if (!projectId) return null;
    let targetId = projectId;
    if (!/^\d+$/.test(String(projectId))) {
        targetId = await resolveNumericProjectId(projectId);
    }
    if (!targetId) return null;
    try {
        const data = await apiGet(`/api/projects/${targetId}/finance-summary/`, { responseKey: "raw" });
        return mapApiProjectFinanceSummary(data);
    } catch (err) {
        if (err?.status === 404) return null;
        throw err;
    }
}

export async function getProjectInvoices(projectId, params = {}) {
    if (!projectId) return [];
    const query = buildFinanceQueryString(params);
    const qs = query ? `?${query}` : "";
    if (/^\d+$/.test(String(projectId))) {
        return fetchPaginatedFinanceList(`/api/projects/${projectId}/invoices/${qs}`, mapApiInvoices, params);
    }
    try {
        const targetId = await resolveNumericProjectId(projectId);
        if (targetId) {
            return fetchPaginatedFinanceList(`/api/projects/${targetId}/invoices/${qs}`, mapApiInvoices, params);
        }
    } catch {
        // Fallback to filtering global invoices if project endpoint fails
    }
    const allInvoices = await getInvoices(params);
    return allInvoices.filter((inv) => {
        if (String(inv.projectId) === String(projectId)) return true;
        const normSlug = String(projectId).replace(/^proj-/, "").replace(/[-_]/g, " ").toLowerCase();
        const name = (inv.projectName || "").toLowerCase();
        return name.includes(normSlug) || normSlug.includes(name);
    });
}

export async function getProjectMilestones(projectId) {
    if (!projectId) return [];
    if (/^\d+$/.test(String(projectId))) {
        const data = await apiGet(`/api/projects/${projectId}/milestones/`, { responseKey: "raw" });
        return mapApiMilestones(data);
    }
    try {
        const projects = await apiGet("/api/projects/", { responseKey: "raw" });
        const list = Array.isArray(projects) ? projects : projects?.data ?? projects?.results ?? [];
        const normalizedSlug = String(projectId).replace(/^proj-/, "").replace(/[-_]/g, " ").toLowerCase();
        const matched = list.find((p) => {
            if (String(p.id) === String(projectId)) return true;
            if (p.construction_metadata?.seed_mock_id === projectId) return true;
            const name = (p.name || "").toLowerCase();
            return name.includes(normalizedSlug) || normalizedSlug.includes(name);
        });
        if (matched?.id) {
            const data = await apiGet(`/api/projects/${matched.id}/milestones/`, { responseKey: "raw" });
            return mapApiMilestones(data);
        }
    } catch {
        // Fallback to global milestones if project-scoped endpoint fails
    }
    try {
        const data = await apiGet("/api/milestones/", { responseKey: "raw" });
        const mapped = mapApiMilestones(data);
        return mapped.filter((m) => {
            if (String(m.projectId) === String(projectId)) return true;
            const normSlug = String(projectId).replace(/^proj-/, "").replace(/[-_]/g, " ").toLowerCase();
            const name = (m.projectName || "").toLowerCase();
            return name.includes(normSlug) || normSlug.includes(name);
        });
    } catch {
        return [];
    }
}

export async function createProjectMilestone(projectId, data = {}) {
    if (!projectId) throw new ApiError("Project ID is required.", 400);
    let targetId = projectId;
    if (!/^\d+$/.test(String(projectId))) {
        try {
            const projects = await apiGet("/api/projects/", { responseKey: "raw" });
            const list = Array.isArray(projects) ? projects : projects?.data ?? projects?.results ?? [];
            const normalizedSlug = String(projectId).replace(/^proj-/, "").replace(/[-_]/g, " ").toLowerCase();
            const matched = list.find((p) => {
                if (String(p.id) === String(projectId)) return true;
                if (p.construction_metadata?.seed_mock_id === projectId) return true;
                const name = (p.name || "").toLowerCase();
                return name.includes(normalizedSlug) || normalizedSlug.includes(name);
            });
            if (matched?.id) {
                targetId = matched.id;
            }
        } catch {
            // Keep original targetId
        }
    }
    const payload = {
        title: (data.title || "").trim(),
        milestone_date: data.milestoneDate || data.milestone_date || data.date,
        status: data.status || "upcoming",
    };
    if (data.calendarEventId || data.calendar_event_id) {
        payload.calendar_event_id = data.calendarEventId || data.calendar_event_id;
    }
    const res = await apiPost(`/api/projects/${targetId}/milestones/`, payload, { responseKey: "raw" });
    const rawMilestone = res?.data ?? res?.milestone ?? res;
    return mapApiMilestone(rawMilestone);
}

export async function updateProjectMilestone(milestoneId, data = {}) {
    if (!milestoneId) throw new ApiError("Milestone ID is required.", 400);
    const payload = {};
    if (data.title !== undefined) payload.title = String(data.title).trim();
    if (data.milestoneDate !== undefined || data.milestone_date !== undefined || data.date !== undefined) {
        payload.milestone_date = data.milestoneDate || data.milestone_date || data.date;
    }
    if (data.status !== undefined) payload.status = data.status;
    if (data.calendarEventId !== undefined || data.calendar_event_id !== undefined) {
        payload.calendar_event_id = data.calendarEventId || data.calendar_event_id;
    }
    if (data.projectId !== undefined || data.project_id !== undefined) {
        payload.project_id = data.projectId || data.project_id;
    }
    const res = await apiPatch(`/api/milestones/${milestoneId}/`, payload, { responseKey: "raw" });
    const rawMilestone = res?.data ?? res?.milestone ?? res;
    return mapApiMilestone(rawMilestone);
}

export async function deleteProjectMilestone(milestoneId) {
    if (!milestoneId) throw new ApiError("Milestone ID is required.", 400);
    return apiDelete(`/api/milestones/${milestoneId}/`, { responseKey: "raw" });
}

export async function getProjectProgress(projectId) {
    if (!projectId) return null;
    let targetId = projectId;
    if (!/^\d+$/.test(String(projectId))) {
        try {
            const projects = await apiGet("/api/projects/", { responseKey: "raw" });
            const list = Array.isArray(projects) ? projects : projects?.data ?? projects?.results ?? [];
            const normalizedSlug = String(projectId).replace(/^proj-/, "").replace(/[-_]/g, " ").toLowerCase();
            const matched = list.find((p) => {
                if (String(p.id) === String(projectId)) return true;
                if (p.construction_metadata?.seed_mock_id === projectId) return true;
                const name = (p.name || "").toLowerCase();
                return name.includes(normalizedSlug) || normalizedSlug.includes(name);
            });
            if (matched?.id) {
                targetId = matched.id;
            }
        } catch {
            // Ignore
        }
    }
    const data = await apiGet(`/api/projects/${targetId}/progress/`, { responseKey: "raw" });
    return mapApiProjectProgress(data);
}

export async function updateProjectProgress(projectId, progressPercent) {
    if (!projectId) return null;
    let targetId = projectId;
    if (!/^\d+$/.test(String(projectId))) {
        try {
            const projects = await apiGet("/api/projects/", { responseKey: "raw" });
            const list = Array.isArray(projects) ? projects : projects?.data ?? projects?.results ?? [];
            const normalizedSlug = String(projectId).replace(/^proj-/, "").replace(/[-_]/g, " ").toLowerCase();
            const matched = list.find((p) => {
                if (String(p.id) === String(projectId)) return true;
                if (p.construction_metadata?.seed_mock_id === projectId) return true;
                const name = (p.name || "").toLowerCase();
                return name.includes(normalizedSlug) || normalizedSlug.includes(name);
            });
            if (matched?.id) {
                targetId = matched.id;
            }
        } catch {
            // Ignore
        }
    }
    const pct = Math.max(0, Math.min(100, Math.round(Number(progressPercent) || 0)));
    const data = await apiPatch(`/api/projects/${targetId}/progress/`, { progress_percent: pct }, { responseKey: "raw" });
    return mapApiProjectProgress(data);
}

export async function getProjectTasks(projectId, params = {}) {
    if (!projectId) return [];
    let targetId = projectId;
    if (!/^\d+$/.test(String(projectId))) {
        try {
            const projects = await apiGet("/api/projects/", { responseKey: "raw" });
            const list = Array.isArray(projects) ? projects : projects?.data ?? projects?.results ?? [];
            const normalizedSlug = String(projectId).replace(/^proj-/, "").replace(/[-_]/g, " ").toLowerCase();
            const matched = list.find((p) => {
                if (String(p.id) === String(projectId)) return true;
                if (p.construction_metadata?.seed_mock_id === projectId) return true;
                const name = (p.name || "").toLowerCase();
                return name.includes(normalizedSlug) || normalizedSlug.includes(name);
            });
            if (matched?.id) {
                targetId = matched.id;
            }
        } catch {
            // Keep targetId as fallback
        }
    }
    const queryParams = new URLSearchParams();
    if (params.column) queryParams.set("column", params.column);
    if (params.priority) queryParams.set("priority", params.priority);
    if (params.assignee) queryParams.set("assignee", params.assignee);
    if (params.search) queryParams.set("search", params.search);
    const queryStr = queryParams.toString() ? `?${queryParams.toString()}` : "";
    const res = await apiGet(`/api/projects/${targetId}/tasks/${queryStr}`, { responseKey: "raw" });
    return mapApiTasks(res);
}

export async function createProjectTask(projectId, data = {}) {
    if (!projectId) throw new ApiError("Project ID is required.", 400);
    let targetId = projectId;
    if (!/^\d+$/.test(String(projectId))) {
        try {
            const projects = await apiGet("/api/projects/", { responseKey: "raw" });
            const list = Array.isArray(projects) ? projects : projects?.data ?? projects?.results ?? [];
            const normalizedSlug = String(projectId).replace(/^proj-/, "").replace(/[-_]/g, " ").toLowerCase();
            const matched = list.find((p) => {
                if (String(p.id) === String(projectId)) return true;
                if (p.construction_metadata?.seed_mock_id === projectId) return true;
                const name = (p.name || "").toLowerCase();
                return name.includes(normalizedSlug) || normalizedSlug.includes(name);
            });
            if (matched?.id) {
                targetId = matched.id;
            }
        } catch {
            // Keep targetId as fallback
        }
    }
    const payload = {
        title: (data.title || "").trim(),
        description: data.description !== undefined ? String(data.description).trim() : "",
        column: data.column || "todo",
        priority: data.priority || "medium",
        assignee: data.assignee !== undefined ? String(data.assignee).trim() : "",
        due_date: data.dueDate || data.due_date || null,
    };
    if (typeof data.order === "number") {
        payload.order = data.order;
    }
    const res = await apiPost(`/api/projects/${targetId}/tasks/`, payload, { responseKey: "raw" });
    const rawTask = res?.data ?? res?.task ?? res;
    return mapApiTask(rawTask);
}

export async function getProjectTask(taskId) {
    if (!taskId) throw new ApiError("Task ID is required.", 400);
    const res = await apiGet(`/api/tasks/${taskId}/`, { responseKey: "raw" });
    const rawTask = res?.data ?? res?.task ?? res;
    return mapApiTask(rawTask);
}

export async function updateProjectTask(taskId, data = {}) {
    if (!taskId) throw new ApiError("Task ID is required.", 400);
    const payload = {};
    if (data.title !== undefined) payload.title = String(data.title).trim();
    if (data.description !== undefined) payload.description = String(data.description).trim();
    if (data.column !== undefined) payload.column = data.column;
    if (data.priority !== undefined) payload.priority = data.priority;
    if (data.assignee !== undefined) payload.assignee = String(data.assignee).trim();
    if (data.dueDate !== undefined || data.due_date !== undefined) {
        payload.due_date = data.dueDate || data.due_date || null;
    }
    if (typeof data.order === "number") payload.order = data.order;
    const res = await apiPatch(`/api/tasks/${taskId}/`, payload, { responseKey: "raw" });
    const rawTask = res?.data ?? res?.task ?? res;
    return mapApiTask(rawTask);
}

export async function deleteProjectTask(taskId) {
    if (!taskId) throw new ApiError("Task ID is required.", 400);
    return apiDelete(`/api/tasks/${taskId}/`, { responseKey: "raw" });
}

export async function getProjectIssues(projectId, params = {}) {
    if (!projectId) return [];
    let targetId = projectId;
    if (!/^\d+$/.test(String(projectId))) {
        try {
            const projects = await apiGet("/api/projects/", { responseKey: "raw" });
            const list = Array.isArray(projects) ? projects : projects?.data ?? projects?.results ?? [];
            const normalizedSlug = String(projectId).replace(/^proj-/, "").replace(/[-_]/g, " ").toLowerCase();
            const matched = list.find((p) => {
                if (String(p.id) === String(projectId)) return true;
                if (p.construction_metadata?.seed_mock_id === projectId) return true;
                const name = (p.name || "").toLowerCase();
                return name.includes(normalizedSlug) || normalizedSlug.includes(name);
            });
            if (matched?.id) {
                targetId = matched.id;
            }
        } catch {
            // Keep targetId as fallback
        }
    }
    const queryParams = new URLSearchParams();
    if (params.status && params.status !== "all") queryParams.set("status", params.status);
    if (params.priority && params.priority !== "all") queryParams.set("priority", params.priority);
    const queryStr = queryParams.toString() ? `?${queryParams.toString()}` : "";
    const res = await apiGet(`/api/projects/${targetId}/issues/${queryStr}`, { responseKey: "raw" });
    return mapApiIssues(res);
}

export async function createSiteIssue(projectId, data = {}) {
    if (!projectId) throw new ApiError("Project ID is required.", 400);
    let targetId = projectId;
    if (!/^\d+$/.test(String(projectId))) {
        try {
            const projects = await apiGet("/api/projects/", { responseKey: "raw" });
            const list = Array.isArray(projects) ? projects : projects?.data ?? projects?.results ?? [];
            const normalizedSlug = String(projectId).replace(/^proj-/, "").replace(/[-_]/g, " ").toLowerCase();
            const matched = list.find((p) => {
                if (String(p.id) === String(projectId)) return true;
                if (p.construction_metadata?.seed_mock_id === projectId) return true;
                const name = (p.name || "").toLowerCase();
                return name.includes(normalizedSlug) || normalizedSlug.includes(name);
            });
            if (matched?.id) {
                targetId = matched.id;
            }
        } catch {
            // Keep targetId as fallback
        }
    }
    const payload = {
        title: (data.title || "").trim(),
        description: data.description !== undefined ? String(data.description).trim() : "",
        priority: data.priority || "medium",
        status: data.status || "open",
        assignee: data.assignee !== undefined ? String(data.assignee).trim() : "",
        due_date: data.dueDate || data.due_date || null,
    };
    const res = await apiPost(`/api/projects/${targetId}/issues/`, payload, { responseKey: "raw" });
    const rawIssue = res?.data ?? res?.issue ?? res;
    return mapApiIssue(rawIssue);
}

export async function getSiteIssue(issueId) {
    if (!issueId) throw new ApiError("Issue ID is required.", 400);
    const res = await apiGet(`/api/issues/${issueId}/`, { responseKey: "raw" });
    const rawIssue = res?.data ?? res?.issue ?? res;
    return mapApiIssue(rawIssue);
}

export async function updateSiteIssue(issueId, data = {}) {
    if (!issueId) throw new ApiError("Issue ID is required.", 400);
    const payload = {};
    if (data.title !== undefined) payload.title = String(data.title).trim();
    if (data.description !== undefined) payload.description = String(data.description).trim();
    if (data.priority !== undefined) payload.priority = data.priority;
    if (data.status !== undefined) payload.status = data.status;
    if (data.assignee !== undefined) payload.assignee = String(data.assignee).trim();
    if (data.dueDate !== undefined || data.due_date !== undefined) {
        payload.due_date = data.dueDate || data.due_date || null;
    }
    const res = await apiPatch(`/api/issues/${issueId}/`, payload, { responseKey: "raw" });
    const rawIssue = res?.data ?? res?.issue ?? res;
    return mapApiIssue(rawIssue);
}

export async function deleteSiteIssue(issueId) {
    if (!issueId) throw new ApiError("Issue ID is required.", 400);
    return apiDelete(`/api/issues/${issueId}/`, { responseKey: "raw" });
}

export async function getProjectDailyLogs(projectId) {
    if (!projectId) return [];
    let targetId = projectId;
    if (!/^\d+$/.test(String(projectId))) {
        try {
            const projects = await apiGet("/api/projects/", { responseKey: "raw" });
            const list = Array.isArray(projects) ? projects : projects?.data ?? projects?.results ?? [];
            const normalizedSlug = String(projectId).replace(/^proj-/, "").replace(/[-_]/g, " ").toLowerCase();
            const matched = list.find((p) => {
                if (String(p.id) === String(projectId)) return true;
                if (p.construction_metadata?.seed_mock_id === projectId) return true;
                const name = (p.name || "").toLowerCase();
                return name.includes(normalizedSlug) || normalizedSlug.includes(name);
            });
            if (matched?.id) {
                targetId = matched.id;
            }
        } catch {
            // Keep targetId as fallback
        }
    }
    const res = await apiGet(`/api/projects/${targetId}/daily-logs/`, { responseKey: "raw" });
    return mapApiDailyLogs(res);
}

export async function createProjectDailyLog(projectId, data = {}) {
    if (!projectId) throw new ApiError("Project ID is required.", 400);
    let targetId = projectId;
    if (!/^\d+$/.test(String(projectId))) {
        try {
            const projects = await apiGet("/api/projects/", { responseKey: "raw" });
            const list = Array.isArray(projects) ? projects : projects?.data ?? projects?.results ?? [];
            const normalizedSlug = String(projectId).replace(/^proj-/, "").replace(/[-_]/g, " ").toLowerCase();
            const matched = list.find((p) => {
                if (String(p.id) === String(projectId)) return true;
                if (p.construction_metadata?.seed_mock_id === projectId) return true;
                const name = (p.name || "").toLowerCase();
                return name.includes(normalizedSlug) || normalizedSlug.includes(name);
            });
            if (matched?.id) {
                targetId = matched.id;
            }
        } catch {
            // Keep targetId as fallback
        }
    }
    const payload = {
        date: data.date,
        workers: typeof data.workers === "number" ? data.workers : (parseInt(data.workers, 10) || 0),
        summary: String(data.summary || "").trim(),
    };
    const res = await apiPost(`/api/projects/${targetId}/daily-logs/`, payload, { responseKey: "raw" });
    const rawLog = res?.data ?? res?.daily_log ?? res;
    return mapApiDailyLog(rawLog);
}

export const createDailyLog = createProjectDailyLog;

export async function getDailyLog(logId) {
    if (!logId) throw new ApiError("Daily Log ID is required.", 400);
    const res = await apiGet(`/api/daily-logs/${logId}/`, { responseKey: "raw" });
    const rawLog = res?.data ?? res?.daily_log ?? res;
    return mapApiDailyLog(rawLog);
}

export async function updateDailyLog(logId, data = {}) {
    if (!logId) throw new ApiError("Daily Log ID is required.", 400);
    const payload = {};
    if (data.date !== undefined) payload.date = data.date;
    if (data.workers !== undefined) {
        payload.workers = typeof data.workers === "number" ? data.workers : (parseInt(data.workers, 10) || 0);
    }
    if (data.summary !== undefined) payload.summary = String(data.summary).trim();
    const res = await apiPatch(`/api/daily-logs/${logId}/`, payload, { responseKey: "raw" });
    const rawLog = res?.data ?? res?.daily_log ?? res;
    return mapApiDailyLog(rawLog);
}

export async function deleteDailyLog(logId) {
    if (!logId) throw new ApiError("Daily Log ID is required.", 400);
    return apiDelete(`/api/daily-logs/${logId}/`, { responseKey: "raw" });
}

export async function getBoqs(params = {}) {
    const queryParams = new URLSearchParams();
    const rawProjectId = params.projectId || params.project_id;
    const rawClientId = params.clientId || params.client_id;

    if (rawProjectId) {
        const pId = await resolveNumericProjectFilter(rawProjectId);
        if (!pId) {
            return [];
        }
        queryParams.set("project_id", pId);
    }

    if (rawClientId) {
        const cId = await resolveNumericClientFilter(rawClientId);
        if (!cId) {
            return [];
        }
        queryParams.set("client_id", cId);
    }

    const explicitPage = params.page !== undefined && params.page !== null && params.page !== "";
    if (explicitPage) {
        queryParams.set("page", params.page);
    }

    const query = queryParams.toString();
    const initialPath = `/api/boq/${query ? `?${query}` : ""}`;
    const { items } = await fetchPaginatedApiPages(
        initialPath,
        mapApiBoqs,
        { explicitPage },
    );
    return items;
}

export async function getBoqsByProjectId(projectId) {
    if (!projectId) return [];
    return getBoqs({ projectId });
}

export async function getBoqById(id) {
    if (!id) return null;
    const rawId = String(id).trim();
    if (!rawId) return null;

    if (/^\d+$/.test(rawId)) {
        const data = await apiGet(`/api/boq/${rawId}/`, { responseKey: "raw" });
        const boq = data?.data || data?.boq || data;
        return mapApiBoq(boq);
    }

    // Non-numeric slug lookup: search paginated BOQs cleanly with fail-closed error propagation
    const { items: list } = await fetchPaginatedApiPages("/api/boq/", mapApiBoqs, {
        maxPages: MAX_API_PAGINATION_PAGES,
    });
    const normId = rawId.toLowerCase();
    const normSlug = normId.replace(/^boq-/, "").replace(/[-_]/g, " ").trim();
    const matched = list.find((b) => {
        if (String(b.id) === rawId) return true;
        if (b.projectId !== undefined && b.projectId !== null && String(b.projectId) === rawId) return true;
        const normTitle = (b.title || "").trim().toLowerCase();
        if (!normTitle) return false;
        return normTitle === normId || (Boolean(normSlug) && (normTitle === normSlug || normTitle.includes(normSlug)));
    });
    if (matched) return matched;

    throw new ApiError("BOQ not found.", 404);
}

export async function resolveMaterialId(item) {
    if (!item) {
        throw new ApiError("Material is required for every BOQ item.", 400);
    }

    let mId = item.materialId ?? item.material_id;

    // 1. Exact numeric database ID
    if (mId !== undefined && mId !== null && /^\d+$/.test(String(mId).trim())) {
        const numId = Number(mId);
        if (numId > 0) return numId;
    }

    let searchName = (item.item || item.name || "").trim();
    let supplierFilter = (item.supplier || item.brand || "").trim().toLowerCase();

    // 2. Legacy draft identifier (e.g. ml-*): resolve natural attributes from legacy library
    if (typeof mId === "string" && mId.startsWith("ml-")) {
        try {
            const { getLegacyMaterialAttributes } = await import("@/services/materialsService");
            const legacyAttrs = await getLegacyMaterialAttributes(mId);
            if (legacyAttrs) {
                if (!searchName) searchName = (legacyAttrs.name || "").trim();
                if (!supplierFilter) supplierFilter = (legacyAttrs.supplier || legacyAttrs.brand || "").trim().toLowerCase();
            }
        } catch {
            // Fall through
        }
    }

    // 3. Resolve via material name lookup
    if (!searchName) {
        if (mId) {
            throw new ApiError(`Material identifier "${mId}" could not be resolved to an active database material.`, 400);
        }
        throw new ApiError("Material is required for every BOQ item.", 400);
    }

    let searchRes;
    try {
        searchRes = await apiGet(`/api/materials/?search=${encodeURIComponent(searchName)}`);
    } catch (err) {
        throw new ApiError(`Failed to verify material "${searchName}" with backend: ${err.message || err}`, 502);
    }

    const items = searchRes?.items || searchRes?.data || (Array.isArray(searchRes) ? searchRes : []);

    if (!items || items.length === 0) {
        throw new ApiError(`Material "${searchName}" could not be found in active database catalog. Please select an active material.`, 400);
    }

    // Check exact name matches (case-insensitive)
    const exactNameMatches = items.filter(
        (m) => (m.name || "").trim().toLowerCase() === searchName.toLowerCase()
    );

    if (exactNameMatches.length === 1 && exactNameMatches[0]?.id && /^\d+$/.test(String(exactNameMatches[0].id))) {
        return Number(exactNameMatches[0].id);
    }

    if (exactNameMatches.length > 1) {
        // Disambiguate with supplier/brand if provided
        if (supplierFilter) {
            const supplierMatches = exactNameMatches.filter(
                (m) => (m.supplier || "").trim().toLowerCase() === supplierFilter ||
                       (m.brand || "").trim().toLowerCase() === supplierFilter
            );
            if (supplierMatches.length === 1 && supplierMatches[0]?.id && /^\d+$/.test(String(supplierMatches[0].id))) {
                return Number(supplierMatches[0].id);
            }
        }
        throw new ApiError(
            `Ambiguous material match for "${searchName}". Multiple materials found in catalog (${exactNameMatches.length} matches). Please select an exact material.`,
            400
        );
    }

    // Single unambiguous partial search match
    if (items.length === 1 && items[0]?.id && /^\d+$/.test(String(items[0].id))) {
        const candName = (items[0].name || "").trim().toLowerCase();
        const normSearch = searchName.toLowerCase();
        if (candName.includes(normSearch) || normSearch.includes(candName)) {
            return Number(items[0].id);
        }
    }

    throw new ApiError(
        `Ambiguous or unmatched material "${searchName}". Found ${items.length} catalog items, but none matched exactly. Please select an active material from the catalog.`,
        400
    );
}

export async function createBoq(payload) {
    let projectId = payload.projectId || payload.project_id;
    if (!projectId && payload.project) {
        projectId = payload.project.id || payload.project;
    }
    if (projectId && !/^\d+$/.test(String(projectId))) {
        try {
            const projects = await apiGet("/api/projects/", { responseKey: "raw" });
            const list = Array.isArray(projects) ? projects : projects?.data ?? projects?.results ?? [];
            const normSlug = String(projectId).replace(/^proj-/, "").replace(/[-_]/g, " ").toLowerCase();
            const matched = list.find((p) => {
                if (String(p.id) === String(projectId)) return true;
                if (p.construction_metadata?.seed_mock_id === projectId) return true;
                const name = (p.name || "").toLowerCase();
                return name.includes(normSlug) || normSlug.includes(name);
            });
            if (matched?.id) projectId = matched.id;
        } catch {
            // Ignore
        }
    }

    if (!projectId || !/^\d+$/.test(String(projectId))) {
        throw new ApiError("A valid numeric project ID is required to create a BOQ.", 400);
    }

    const body = {
        project_id: Number(projectId),
    };
    if (payload.title) body.title = payload.title;
    if (payload.projectType || payload.project_type) {
        body.project_type = payload.projectType || payload.project_type;
    }
    if (payload.takeoffSnapshot || payload.takeoff_snapshot) {
        body.takeoff_snapshot = payload.takeoffSnapshot || payload.takeoff_snapshot;
    }

    if (Array.isArray(payload.items) && payload.items.length > 0) {
        const resolvedItems = [];
        for (const it of payload.items) {
            const qty = Number(it.quantity);
            if (isNaN(qty) || qty <= 0) {
                throw new ApiError(`Invalid quantity for item "${it.item || it.name || "Item"}". Quantity must be greater than zero.`, 400);
            }

            const mId = await resolveMaterialId(it);

            resolvedItems.push({
                material_id: mId,
                quantity: qty,
                unit: it.unit || "unit",
                rate: it.rate !== undefined && it.rate !== null ? Number(it.rate) : undefined,
                room: (it.room || "General").trim(),
                category_name: (it.categoryName || it.category_name || (typeof it.category === "string" ? it.category : null) || "General").trim(),
            });
        }
        body.items = resolvedItems;
    }

    const res = await apiPost("/api/boq/", body);
    const rawBoq = res?.data || res?.boq || res;
    return mapApiBoq(rawBoq);
}

export async function updateBoqItem(itemId, payload = {}) {
    if (!itemId) throw new ApiError("Item ID is required.", 400);
    const body = {};
    if (payload.rate !== undefined && payload.rate !== null) {
        body.rate = Number(payload.rate);
    }
    if (payload.quantity !== undefined && payload.quantity !== null) {
        body.quantity = Number(payload.quantity);
    }
    if (payload.unit !== undefined && payload.unit !== null) {
        body.unit = String(payload.unit).trim();
    }
    if (payload.material_id !== undefined && payload.material_id !== null) {
        body.material_id = payload.material_id;
    } else if (payload.materialId !== undefined && payload.materialId !== null) {
        body.material_id = payload.materialId;
    }
    // Note: Do NOT send amount - backend validates and rejects client-provided amount
    const res = await apiPatch(`/api/boq/items/${itemId}/`, body, { responseKey: "raw" });
    const rawItem = res?.data || res?.item || res;
    return mapApiBoqItem(rawItem);
}

export async function deleteBoq(id) {
    if (!id) throw new ApiError("BOQ ID is required.", 400);
    return apiDelete(`/api/boq/${id}/`, { responseKey: "raw" });
}

export async function restoreBoq(id) {
    if (!id) throw new ApiError("BOQ ID is required.", 400);
    const data = await apiPost(`/api/boq/${id}/restore/`, {}, { responseKey: "raw" });
    const payload = data?.data ?? data;
    return mapApiBoq(payload);
}

export async function permanentDeleteBoq(id, options = {}) {
    assertFounderPermanentDelete(options);
    if (!id) throw new ApiError("BOQ ID is required.", 400);
    return apiDelete(`/api/boq/${id}/permanent/`, { responseKey: "raw" });
}

export async function getDeletedBoqs(params = {}) {
    const emptyResult = { items: [], data: [], results: [], count: 0, next: null, previous: null };
    const query = new URLSearchParams();
    const rawProjectId = params.projectId || params.project_id;
    if (rawProjectId) {
        const resolvedProjectId = await resolveNumericProjectFilter(rawProjectId);
        if (!resolvedProjectId) {
            return emptyResult;
        }
        query.set("project_id", resolvedProjectId);
    }
    const rawClientId = params.clientId || params.client_id;
    if (rawClientId) {
        const resolvedClientId = await resolveNumericClientFilter(rawClientId);
        if (!resolvedClientId) {
            return emptyResult;
        }
        query.set("client_id", resolvedClientId);
    }
    const explicitPage = params.page !== undefined && params.page !== null && params.page !== "";
    if (explicitPage) {
        query.set("page", params.page);
    }
    if (params.page_size || params.pageSize) {
        query.set("page_size", params.page_size || params.pageSize);
    }
    const qs = query.toString();
    const initialPath = `/api/boq/deleted/${qs ? `?${qs}` : ""}`;
    const { items, count, next, previous } = await fetchPaginatedApiPages(
        initialPath,
        mapApiBoqs,
        { explicitPage },
    );
    return {
        items,
        data: items,
        results: items,
        count,
        next,
        previous,
    };
}

export async function getDesigns(params = {}) {
    const queryParams = new URLSearchParams();

    if (params.projectId) {
        let pId = params.projectId;
        if (!/^\d+$/.test(String(pId))) {
            try {
                const projects = await apiGet("/api/projects/", { responseKey: "raw" });
                const list = Array.isArray(projects) ? projects : projects?.data ?? projects?.results ?? [];
                const normSlug = String(pId).replace(/^proj-/, "").replace(/[-_]/g, " ").toLowerCase();
                const matched = list.find((p) => {
                    if (String(p.id) === String(pId)) return true;
                    if (p.construction_metadata?.seed_mock_id === pId) return true;
                    const name = (p.name || "").toLowerCase();
                    return name.includes(normSlug) || normSlug.includes(name);
                });
                if (matched?.id) pId = matched.id;
            } catch {
                // Ignore
            }
        }
        if (/^\d+$/.test(String(pId))) {
            queryParams.set("project_id", pId);
        }
    }

    if (params.clientId) {
        let cId = params.clientId;
        if (!/^\d+$/.test(String(cId))) {
            try {
                const clients = await apiGet("/api/clients/", { responseKey: "raw" });
                const list = Array.isArray(clients) ? clients : clients?.results ?? [];
                const normSlug = String(cId).replace(/^client-/, "").replace(/[-_]/g, " ").toLowerCase();
                const matched = list.find((c) => {
                    if (String(c.id) === String(cId)) return true;
                    const name = (c.name || "").toLowerCase();
                    return name.includes(normSlug) || normSlug.includes(name);
                });
                if (matched?.id) cId = matched.id;
            } catch {
                // Ignore
            }
        }
        if (/^\d+$/.test(String(cId))) {
            queryParams.set("client_id", cId);
        }
    }

    if (params.type || params.design_type) {
        queryParams.set("design_type", params.type || params.design_type);
    }
    if (params.status) {
        queryParams.set("status", params.status);
    }

    const query = queryParams.toString();
    const data = await apiGet(`/api/designs/${query ? `?${query}` : ""}`, { responseKey: "raw" });
    return mapApiDesigns(data);
}

export async function getProjectDesigns(projectId) {
    if (!projectId) return [];
    return getDesigns({ projectId });
}

export async function getDesignById(id) {
    if (!id) return null;

    if (/^\d+$/.test(String(id))) {
        try {
            const data = await apiGet(`/api/designs/${id}/`, { responseKey: "raw" });
            const design = data?.design || data?.data || data;
            return mapApiDesign(design);
        } catch (err) {
            if (err?.status !== 404) throw err;
        }
    }

    // Fallback search
    try {
        const listData = await apiGet("/api/designs/", { responseKey: "raw" });
        const list = mapApiDesigns(listData);
        const normId = String(id).toLowerCase();
        const matched = list.find((d) => {
            if (String(d.id) === String(id)) return true;
            const normName = (d.name || "").toLowerCase();
            return normName.includes(normId) || normId.includes(normName);
        });
        if (matched) return matched;
    } catch {
        // Fall through
    }

    throw new ApiError("Design not found.", 404);
}

export async function createDesign(payload) {
    let body;
    if (payload instanceof FormData) {
        body = payload;
    } else {
        const formData = new FormData();
        let projectId = payload.projectId || payload.project_id;
        if (!projectId && payload.project) {
            projectId = payload.project.id || payload.project;
        }
        if (projectId && !/^\d+$/.test(String(projectId))) {
            try {
                const projects = await apiGet("/api/projects/", { responseKey: "raw" });
                const list = Array.isArray(projects) ? projects : projects?.data ?? projects?.results ?? [];
                const normSlug = String(projectId).replace(/^proj-/, "").replace(/[-_]/g, " ").toLowerCase();
                const matched = list.find((p) => {
                    if (String(p.id) === String(projectId)) return true;
                    if (p.construction_metadata?.seed_mock_id === projectId) return true;
                    const name = (p.name || "").toLowerCase();
                    return name.includes(normSlug) || normSlug.includes(name);
                });
                if (matched?.id) projectId = matched.id;
            } catch {
                // Ignore
            }
        }
        if (projectId) formData.append("project_id", projectId);
        formData.append("name", payload.name || "Untitled Design");
        formData.append("design_type", payload.type || payload.design_type || "floor_plan");
        if (payload.status) formData.append("status", payload.status);
        if (payload.version || payload.version_label) {
            formData.append("version_label", payload.version || payload.version_label);
        }

        if (payload.file instanceof File || payload.file instanceof Blob) {
            formData.append("file", payload.file);
        } else {
            throw new ApiError("Please select a design file to upload.", 400);
        }
        body = formData;
    }

    const res = await apiPost("/api/designs/", body, { responseKey: "raw" });
    const rawDesign = res?.design || res?.data || res;
    return mapApiDesign(rawDesign);
}

export async function updateDesign(id, payload) {
    let body = payload;
    if (payload && !(payload instanceof FormData) && typeof payload === "object") {
        const updateData = {};
        if (payload.name !== undefined) updateData.name = payload.name;
        const designTypeVal = payload.type !== undefined ? payload.type : payload.design_type;
        if (designTypeVal !== undefined) updateData.design_type = designTypeVal;
        if (payload.status !== undefined) updateData.status = payload.status;
        const versionVal = payload.version !== undefined ? payload.version : payload.version_label;
        if (versionVal !== undefined) updateData.version_label = versionVal;
        body = updateData;
    }
    const res = await apiPatch(`/api/designs/${id}/`, body, { responseKey: "raw" });
    const rawDesign = res?.design || res?.data || res;
    return mapApiDesign(rawDesign);
}

export async function deleteDesign(id) {
    return apiDelete(`/api/designs/${id}/`, { responseKey: "raw" });
}

export async function getDeletedDesigns(params = {}) {
    const queryParams = new URLSearchParams();

    if (params.projectId) {
        let pId = params.projectId;
        if (!/^\d+$/.test(String(pId))) {
            try {
                const projects = await apiGet("/api/projects/", { responseKey: "raw" });
                const list = Array.isArray(projects) ? projects : projects?.data ?? projects?.results ?? [];
                const normSlug = String(pId).replace(/^proj-/, "").replace(/[-_]/g, " ").toLowerCase();
                const matched = list.find((p) => {
                    if (String(p.id) === String(pId)) return true;
                    if (p.construction_metadata?.seed_mock_id === pId) return true;
                    const name = (p.name || "").toLowerCase();
                    return name.includes(normSlug) || normSlug.includes(name);
                });
                if (matched?.id) pId = matched.id;
            } catch {
                // Ignore
            }
        }
        if (/^\d+$/.test(String(pId))) {
            queryParams.set("project_id", pId);
        }
    }

    if (params.clientId) {
        let cId = params.clientId;
        if (/^\d+$/.test(String(cId))) {
            queryParams.set("client_id", cId);
        }
    }

    if (params.type || params.design_type) {
        queryParams.set("design_type", params.type || params.design_type);
    }
    if (params.status) {
        queryParams.set("status", params.status);
    }

    const query = queryParams.toString();
    const data = await apiGet(`/api/designs/deleted/${query ? `?${query}` : ""}`, { responseKey: "raw" });
    return mapApiDesigns(data);
}

export async function restoreDesign(id) {
    const res = await apiPost(`/api/designs/${id}/restore/`, {}, { responseKey: "raw" });
    const rawDesign = res?.design || res?.data || res;
    const mapped = mapApiDesign(rawDesign);
    return {
        success: res?.success !== undefined ? Boolean(res.success) : Boolean(mapped),
        design: mapped,
        data: mapped,
        fileAvailable: res?.fileAvailable ?? true,
        fileStatus: res?.fileStatus || "unknown",
        fileDetail: res?.fileDetail || "",
    };
}

export async function permanentDeleteDesign(id, options = {}) {
    assertFounderPermanentDelete(options);
    return apiDelete(`/api/designs/${id}/permanent/`, { responseKey: "raw" });
}

// ─── Documents API ────────────────────────────────────────────────────────────

async function fetchPaginatedDocuments(initialPath, params = {}) {
    const initialRes = await apiGet(initialPath, { responseKey: "raw" });
    const accumulated = [...mapApiDocuments(initialRes)];
    const hasExplicitPage = params.page !== undefined && params.page !== null && params.page !== "";

    if (!hasExplicitPage) {
        const visitedPaths = new Set([initialPath]);
        let nextUrl = initialRes?.next || null;

        while (nextUrl && visitedPaths.size < 100) {
            const nextPath = parsePaginationPath(nextUrl);
            if (!nextPath || !nextPath.startsWith("/") || visitedPaths.has(nextPath)) {
                break;
            }
            visitedPaths.add(nextPath);
            const pageRes = await apiGet(nextPath, { responseKey: "raw" });
            accumulated.push(...mapApiDocuments(pageRes));
            nextUrl = pageRes?.next || null;
        }
    }

    const seenIds = new Set();
    const items = [];
    for (const item of accumulated) {
        if (item && item.id != null) {
            if (!seenIds.has(item.id)) {
                seenIds.add(item.id);
                items.push(item);
            }
        } else if (item) {
            items.push(item);
        }
    }

    return {
        items,
        data: items,
        results: items,
        count: initialRes?.count ?? (Array.isArray(initialRes) ? initialRes.length : items.length),
        next: hasExplicitPage ? (initialRes?.next ?? null) : null,
        previous: hasExplicitPage ? (initialRes?.previous ?? null) : null,
    };
}

export async function getDocuments(params = {}) {
    const query = new URLSearchParams();
    const rawClientId = params.clientId || params.client_id;
    const rawProjectId = params.projectId || params.project_id;

    if (rawClientId) {
        if (/^\d+$/.test(String(rawClientId))) {
            query.set("client_id", rawClientId);
        } else {
            try {
                const clients = await apiGet("/api/clients/", { responseKey: "raw" });
                const list = Array.isArray(clients) ? clients : clients?.data ?? clients?.results ?? [];
                const norm = String(rawClientId).replace(/^client-/, "").replace(/[-_]/g, " ").toLowerCase();
                const matched = list.find((c) => {
                    if (String(c.id) === String(rawClientId)) return true;
                    const name = (c.name || c.company || "").toLowerCase();
                    return name.includes(norm) || norm.includes(name);
                });
                if (matched?.id && /^\d+$/.test(String(matched.id))) {
                    query.set("client_id", matched.id);
                }
            } catch {
                // Do not send invalid non-digit string
            }
        }
    }

    if (rawProjectId) {
        if (/^\d+$/.test(String(rawProjectId))) {
            query.set("project_id", rawProjectId);
        } else {
            try {
                const projects = await apiGet("/api/projects/", { responseKey: "raw" });
                const list = Array.isArray(projects) ? projects : projects?.data ?? projects?.results ?? [];
                const norm = String(rawProjectId).replace(/^proj-/, "").replace(/[-_]/g, " ").toLowerCase();
                const matched = list.find((p) => {
                    if (String(p.id) === String(rawProjectId)) return true;
                    if (p.construction_metadata?.seed_mock_id === rawProjectId) return true;
                    const name = (p.name || "").toLowerCase();
                    return name.includes(norm) || norm.includes(name);
                });
                if (matched?.id && /^\d+$/.test(String(matched.id))) {
                    query.set("project_id", matched.id);
                }
            } catch {
                // Do not send invalid non-digit string
            }
        }
    }

    const docType = params.type || params.documentType || params.document_type;
    if (docType) {
        query.set("document_type", String(docType).toLowerCase());
    }
    if (params.status) {
        query.set("status", String(params.status).toLowerCase());
    }
    if (params.deleted || params.is_deleted) {
        query.set("deleted", "true");
    }
    if (params.page !== undefined && params.page !== null && params.page !== "") {
        query.set("page", params.page);
    }

    const qs = query.toString();
    return fetchPaginatedDocuments(`/api/documents/${qs ? `?${qs}` : ""}`, params);
}

export async function getSitePhotos(projectId, params = {}) {
    if (!projectId) return [];
    let targetId = projectId;
    if (!/^\d+$/.test(String(projectId))) {
        try {
            const project = await getProjectById(projectId);
            if (project?.id) targetId = project.id;
        } catch {
            // Keep original
        }
    }
    const res = await getDocuments({
        ...params,
        projectId: targetId,
        document_type: "site_photo",
    });
    const list = res?.items ?? (Array.isArray(res) ? res : res?.data ?? []);
    return list.map((doc) => ({
        id: doc.id,
        projectId: doc.projectId || targetId,
        projectName: doc.projectName,
        clientId: doc.clientId,
        clientName: doc.clientName,
        caption: doc.name,
        name: doc.name,
        date: (doc.createdAt && typeof doc.createdAt === "string" && doc.createdAt.includes("T"))
            ? doc.createdAt.slice(0, 10)
            : (doc.updatedAt || doc.createdAt || ""),
        fileUrl: doc.fileUrl,
        size: doc.size,
        uploadedBy: doc.uploadedBy,
        status: doc.status,
    }));
}

export async function getDocumentById(id) {
    if (!id) return null;
    if (/^\d+$/.test(String(id))) {
        const data = await apiGet(`/api/documents/${id}/`, { responseKey: "raw" });
        const doc = data?.document ?? data?.data ?? data;
        return mapApiDocument(doc);
    }
    const res = await getDocuments();
    const matched = res.items.find((d) => String(d.id) === String(id));
    if (matched) return matched;
    throw new ApiError("Document not found.", 404);
}

export async function createDocument(payload) {
    let body;
    if (typeof FormData !== "undefined" && payload instanceof FormData) {
        const formFile = payload.get("file");
        if (!(formFile instanceof File || formFile instanceof Blob) || formFile.size <= 0) {
            throw new ApiError("Please select a file to upload.", 400);
        }
        body = payload;
    } else {
        const uploadedFile = payload?.file;
        if (!(uploadedFile instanceof File || uploadedFile instanceof Blob) || uploadedFile.size <= 0) {
            throw new ApiError("Please select a file to upload.", 400);
        }

        const formData = new FormData();
        let clientId = payload.clientId || payload.client_id;
        let projectId = payload.projectId || payload.project_id;

        if (projectId && !/^\d+$/.test(String(projectId))) {
            try {
                const projects = await apiGet("/api/projects/", { responseKey: "raw" });
                const list = Array.isArray(projects) ? projects : projects?.data ?? projects?.results ?? [];
                const normSlug = String(projectId).replace(/^proj-/, "").replace(/[-_]/g, " ").toLowerCase();
                const matched = list.find((p) => {
                    if (String(p.id) === String(projectId)) return true;
                    if (p.construction_metadata?.seed_mock_id === projectId) return true;
                    const name = (p.name || "").toLowerCase();
                    return name.includes(normSlug) || normSlug.includes(name);
                });
                if (matched?.id) projectId = matched.id;
            } catch {
                // Ignore
            }
        }

        if (clientId && !/^\d+$/.test(String(clientId))) {
            try {
                const clients = await apiGet("/api/clients/", { responseKey: "raw" });
                const list = Array.isArray(clients) ? clients : clients?.data ?? clients?.results ?? [];
                const norm = String(clientId).replace(/^client-/, "").replace(/[-_]/g, " ").toLowerCase();
                const matched = list.find((c) => {
                    if (String(c.id) === String(clientId)) return true;
                    const name = (c.name || c.company || "").toLowerCase();
                    return name.includes(norm) || norm.includes(name);
                });
                if (matched?.id) clientId = matched.id;
            } catch {
                // Ignore
            }
        }

        if (clientId) formData.append("client_id", clientId);
        if (projectId) formData.append("project_id", projectId);
        formData.append("name", payload.name || "Untitled Document");
        formData.append("document_type", String(payload.type || payload.documentType || payload.document_type || "general").toLowerCase());
        if (payload.status) formData.append("status", String(payload.status).toLowerCase());

        const isInternalVal = payload.isInternal !== undefined ? payload.isInternal : payload.is_internal;
        formData.append("is_internal", isInternalVal === false || isInternalVal === "false" ? "false" : "true");

        formData.append("file", uploadedFile);
        body = formData;
    }

    const res = await apiPost("/api/documents/", body, { responseKey: "raw" });
    const rawDoc = res?.document || res?.data || res;
    return mapApiDocument(rawDoc);
}

export async function updateDocument(id, payload) {
    let body = payload;
    if (typeof FormData !== "undefined" && !(payload instanceof FormData) && typeof payload === "object") {
        body = mapDocumentToApi(payload);
    }
    const res = await apiPatch(`/api/documents/${id}/`, body, { responseKey: "raw" });
    const rawDoc = res?.document || res?.data || res;
    return mapApiDocument(rawDoc);
}

export async function deleteDocument(id) {
    return apiRequest(`/api/documents/${id}/`, { method: "DELETE", responseKey: "raw" });
}

export async function getDeletedDocuments(params = {}) {
    const query = new URLSearchParams();
    let rawProjectId = params.projectId || params.project_id;
    if (rawProjectId && /^\d+$/.test(String(rawProjectId))) {
        query.set("project_id", rawProjectId);
    }
    let rawClientId = params.clientId || params.client_id;
    if (rawClientId && /^\d+$/.test(String(rawClientId))) {
        query.set("client_id", rawClientId);
    }
    const docType = params.type || params.documentType || params.document_type;
    if (docType) {
        query.set("document_type", String(docType).toLowerCase());
    }
    if (params.page !== undefined && params.page !== null && params.page !== "") {
        query.set("page", params.page);
    }
    const qs = query.toString();
    return fetchPaginatedDocuments(`/api/documents/deleted/${qs ? `?${qs}` : ""}`, params);
}

export async function restoreDocument(id) {
    const res = await apiPost(`/api/documents/${id}/restore/`, {}, { responseKey: "raw" });
    const rawDoc = res?.document || res?.data || res;
    return {
        success: Boolean(res?.success),
        document: mapApiDocument(rawDoc),
        data: mapApiDocument(rawDoc),
        fileAvailable: res?.fileAvailable ?? true,
        fileStatus: res?.fileStatus || "unknown",
        fileDetail: res?.fileDetail || "",
    };
}

export async function permanentDeleteDocument(id, options = {}) {
    assertFounderPermanentDelete(options);
    return apiRequest(`/api/documents/${id}/permanent/`, { method: "DELETE", responseKey: "raw" });
}

export async function getCalendarEvents(params = {}) {
    const query = new URLSearchParams();

    let rawProjectId = params.projectId || params.project_id;
    if (rawProjectId) {
        if (/^\d+$/.test(String(rawProjectId))) {
            query.set("project_id", rawProjectId);
        } else {
            try {
                const projects = await apiGet("/api/projects/", { responseKey: "raw" });
                const list = Array.isArray(projects) ? projects : projects?.data ?? projects?.results ?? [];
                const norm = String(rawProjectId).replace(/^proj-/, "").replace(/[-_]/g, " ").toLowerCase();
                const matched = list.find((p) => {
                    if (String(p.id) === String(rawProjectId)) return true;
                    if (p.construction_metadata?.seed_mock_id === rawProjectId) return true;
                    const name = (p.name || "").toLowerCase();
                    return name.includes(norm) || norm.includes(name);
                });
                if (matched?.id && /^\d+$/.test(String(matched.id))) {
                    query.set("project_id", matched.id);
                }
            } catch {
                // Do not send invalid non-digit string
            }
        }
    }

    const eventType = params.type || params.eventType || params.event_type;
    if (eventType) {
        query.set("event_type", String(eventType).toLowerCase());
    }

    const dateFrom = params.dateFrom || params.date_from;
    if (dateFrom) query.set("date_from", dateFrom);

    const dateTo = params.dateTo || params.date_to;
    if (dateTo) query.set("date_to", dateTo);

    if (params.page) query.set("page", params.page);
    if (params.pageSize || params.page_size) query.set("page_size", params.pageSize || params.page_size);

    const qs = query.toString();
    const data = await apiGet(`/api/calendar/events/${qs ? `?${qs}` : ""}`, { responseKey: "raw" });
    const items = mapApiCalendarEvents(data);
    return {
        items,
        data: items,
        results: items,
        count: data?.count ?? (Array.isArray(data) ? data.length : items.length),
        next: data?.next ?? null,
        previous: data?.previous ?? null,
    };
}

export async function getUpcomingCalendarEvents(params = {}) {
    const query = new URLSearchParams();
    if (params.days) query.set("days", params.days);
    if (params.limit) query.set("limit", params.limit);
    if (params.page) query.set("page", params.page);
    if (params.pageSize || params.page_size) query.set("page_size", params.pageSize || params.page_size);

    const qs = query.toString();
    const data = await apiGet(`/api/calendar/upcoming/${qs ? `?${qs}` : ""}`, { responseKey: "raw" });
    const items = mapApiCalendarEvents(data);
    return {
        items,
        data: items,
        results: items,
        count: data?.count ?? (Array.isArray(data) ? data.length : items.length),
        next: data?.next ?? null,
        previous: data?.previous ?? null,
    };
}

export async function getCalendarEventById(id) {
    if (!id) return null;
    if (/^\d+$/.test(String(id))) {
        try {
            const data = await apiGet(`/api/calendar/events/${id}/`, { responseKey: "raw" });
            const event = data?.event ?? data?.data ?? data;
            return mapApiCalendarEvent(event);
        } catch (err) {
            if (err?.status !== 404) throw err;
        }
    }
    try {
        const res = await getCalendarEvents();
        const matched = res.items.find((e) => String(e.id) === String(id));
        if (matched) return matched;
    } catch {
        // Fall through
    }
    throw new ApiError("Calendar event not found.", 404);
}

export async function createCalendarEvent(payload) {
    const body = mapCalendarEventToApi(payload);
    const res = await apiPost("/api/calendar/events/", body, { responseKey: "raw" });
    const rawEvent = res?.event ?? res?.data ?? res;
    return mapApiCalendarEvent(rawEvent);
}

export async function updateCalendarEvent(id, payload) {
    const body = mapCalendarEventToApi(payload);
    const res = await apiPatch(`/api/calendar/events/${id}/`, body, { responseKey: "raw" });
    const rawEvent = res?.event ?? res?.data ?? res;
    return mapApiCalendarEvent(rawEvent);
}

export async function deleteCalendarEvent(id) {
    return apiRequest(`/api/calendar/events/${id}/`, { method: "DELETE", responseKey: "raw" });
}

export async function getFinancialSummaryReport(params = {}) {
    const query = new URLSearchParams();
    if (params.clientId || params.client_id) query.set("client_id", params.clientId || params.client_id);
    if (params.projectId || params.project_id) query.set("project_id", params.projectId || params.project_id);
    if (params.status) query.set("status", params.status);
    if (params.dateFrom || params.date_from) query.set("date_from", params.dateFrom || params.date_from);
    if (params.dateTo || params.date_to) query.set("date_to", params.dateTo || params.date_to);

    const qs = query.toString();
    const res = await apiGet(`/api/reports/financial-summary/${qs ? `?${qs}` : ""}`, { responseKey: "raw" });
    return res?.report ?? res?.data ?? res;
}

export async function getProjectSummaryReport(params = {}) {
    const query = new URLSearchParams();
    if (params.clientId || params.client_id) query.set("client_id", params.clientId || params.client_id);
    if (params.projectId || params.project_id) query.set("project_id", params.projectId || params.project_id);
    if (params.status) query.set("status", params.status);

    const qs = query.toString();
    const res = await apiGet(`/api/reports/project-summary/${qs ? `?${qs}` : ""}`, { responseKey: "raw" });
    return res?.report ?? res?.data ?? res;
}

export async function getBoqSummaryReport(params = {}) {
    const query = new URLSearchParams();
    if (params.clientId || params.client_id) query.set("client_id", params.clientId || params.client_id);
    if (params.projectId || params.project_id) query.set("project_id", params.projectId || params.project_id);

    const qs = query.toString();
    const res = await apiGet(`/api/reports/boq-summary/${qs ? `?${qs}` : ""}`, { responseKey: "raw" });
    return res?.data ?? res?.report ?? res;
}

export async function getClientPortfolioReport(params = {}) {
    const query = new URLSearchParams();
    if (params.clientId || params.client_id) query.set("client_id", params.clientId || params.client_id);

    const qs = query.toString();
    const res = await apiGet(`/api/reports/client-portfolio/${qs ? `?${qs}` : ""}`, { responseKey: "raw" });
    return res?.report ?? res?.data ?? res;
}

export async function getReportTypes() {
    const res = await apiGet("/api/reports/types/", { responseKey: "raw" });
    const list = res?.report_types ?? res?.types ?? res?.data?.report_types ?? res?.data?.types ?? (Array.isArray(res?.data) ? res.data : (Array.isArray(res) ? res : []));
    return Array.isArray(list) ? list : [];
}

export async function generateReportPdf(reportType, payload = {}) {
    const body = {
        client_id: payload.clientId ?? payload.client_id,
        project_id: payload.projectId ?? payload.project_id ?? null,
        status: payload.status ?? null,
        date_from: payload.dateFrom ?? payload.date_from ?? null,
        date_to: payload.dateTo ?? payload.date_to ?? null,
    };
    const res = await apiPost(`/api/reports/${reportType}/generate-pdf/`, body, { responseKey: "raw" });
    return res?.result ?? res?.data ?? res;
}

export async function getProjectActivities(projectId) {
    if (!projectId) return [];
    let targetId = projectId;
    if (!/^\d+$/.test(String(projectId))) {
        try {
            const project = await getProjectById(projectId);
            if (project?.id) targetId = project.id;
        } catch {
            // Keep original
        }
    }
    const data = await apiGet(`/api/projects/${targetId}/activities/`);
    const list = Array.isArray(data) ? data : data?.data ?? [];
    return list.map((item) => ({
        id: item.id,
        projectId: item.projectId || targetId,
        user: item.user || item.userName || "System",
        userName: item.userName || item.user || "System",
        action: item.action || item.title || "Project activity",
        title: item.title || item.action || "Project activity",
        timestamp: item.timestamp || new Date().toISOString(),
        details: item.details || item.description || null,
        description: item.description || item.details || "",
    }));
}

export async function getProjectQueries(projectId, params = {}) {
    if (!projectId) return [];
    let targetId = projectId;
    if (!/^\d+$/.test(String(projectId))) {
        try {
            const project = await getProjectById(projectId);
            if (project?.id) targetId = project.id;
        } catch {
            // Keep original
        }
    }
    const query = new URLSearchParams();
    if (params.status && params.status !== "all") {
        query.append("status", params.status);
    }
    const qs = query.toString() ? `?${query.toString()}` : "";
    const res = await apiGet(`/api/projects/${targetId}/queries/${qs}`, { responseKey: "raw" });
    const list = res?.data ?? (Array.isArray(res) ? res : []);
    return Array.isArray(list) ? list : [];
}

export async function createProjectQuery(projectId, { subject, description }) {
    if (!projectId) throw new ApiError("Project ID is required.", 400);
    let targetId = projectId;
    if (!/^\d+$/.test(String(projectId))) {
        try {
            const project = await getProjectById(projectId);
            if (project?.id) targetId = project.id;
        } catch {
            // Keep original
        }
    }
    const payload = {
        subject: (subject || "").trim(),
        description: (description || "").trim(),
    };
    const res = await apiPost(`/api/projects/${targetId}/queries/`, payload, { responseKey: "raw" });
    return res?.data ?? res;
}

export async function getQueryDetails(queryId) {
    if (!queryId) throw new ApiError("Query ID is required.", 400);
    const res = await apiGet(`/api/queries/${queryId}/`, { responseKey: "raw" });
    return res?.data ?? res;
}

export async function updateQueryStatus(queryId, status) {
    if (!queryId) throw new ApiError("Query ID is required.", 400);
    const res = await apiPatch(`/api/queries/${queryId}/status/`, { status }, { responseKey: "raw" });
    return res?.data ?? res;
}

export async function getQueryComments(queryId) {
    if (!queryId) return [];
    const res = await apiGet(`/api/queries/${queryId}/comments/`, { responseKey: "raw" });
    const list = res?.data ?? (Array.isArray(res) ? res : []);
    return Array.isArray(list) ? list : [];
}

export async function addQueryComment(queryId, { content, visibility = "client_visible" }) {
    if (!queryId) throw new ApiError("Query ID is required.", 400);
    const payload = {
        content: (content || "").trim(),
        visibility: visibility || "client_visible",
    };
    const res = await apiPost(`/api/queries/${queryId}/comments/`, payload, { responseKey: "raw" });
    return res?.data ?? res;
}

export async function updateQueryComment(queryId, commentId, { content, visibility }) {
    if (!queryId) throw new ApiError("Query ID is required.", 400);
    if (!commentId) throw new ApiError("Comment ID is required.", 400);
    const payload = {
        content: (content || "").trim(),
    };
    if (visibility !== undefined) {
        payload.visibility = visibility;
    }
    const res = await apiPatch(`/api/queries/${queryId}/comments/${commentId}/`, payload, { responseKey: "raw" });
    return res?.data ?? res;
}

export async function deleteQueryComment(queryId, commentId) {
    if (!queryId) throw new ApiError("Query ID is required.", 400);
    if (!commentId) throw new ApiError("Comment ID is required.", 400);
    const res = await apiDelete(`/api/queries/${queryId}/comments/${commentId}/`, { responseKey: "raw" });
    return res?.data ?? res;
}

export async function updateQuery(queryId, { subject, description, content } = {}) {
    if (!queryId) throw new ApiError("Query ID is required.", 400);
    const payload = {};
    if (subject !== undefined) payload.subject = (subject || "").trim();
    if (description !== undefined) payload.description = (description || "").trim();
    if (content !== undefined && payload.description === undefined) payload.description = (content || "").trim();
    const res = await apiPatch(`/api/queries/${queryId}/`, payload, { responseKey: "raw" });
    return res?.data ?? res;
}

export async function deleteQuery(queryId) {
    if (!queryId) throw new ApiError("Query ID is required.", 400);
    const res = await apiDelete(`/api/queries/${queryId}/`, { responseKey: "raw" });
    return res?.data ?? res;
}

function extractUsersPageList(res) {
    if (Array.isArray(res)) {
        return res;
    }
    if (res && typeof res === "object") {
        if (Array.isArray(res.data)) {
            return res.data;
        }
        if (Array.isArray(res.results)) {
            return res.results;
        }
    }
    throw new ApiError("Invalid users API response.", 500);
}

/**
 * Fetches users from GET /api/users/.
 * Automatically traverses paginated pages unless an explicit `page` parameter
 * is provided, deduplicates combined records by ID, and propagates errors
 * instead of returning misleading partial pages.
 *
 * @param {object} [params={}] - Query options.
 * @param {string} [params.search] - Substring search across email and name.
 * @param {string} [params.role] - Filter by role (founder, admin, client).
 * @param {boolean} [params.isActive] - Filter by active status.
 * @param {boolean} [params.is_active] - Filter by active status (snake_case alias).
 * @param {number|string} [params.page] - Explicit page number (disables auto-pagination).
 * @param {boolean} [params.studioOnly=true] - When true, filters out non-studio accounts.
 * @param {object} [options={}] - Request options passed to apiGet.
 * @returns {Promise<Array>} Mapped user records.
 */
export async function getUsers(params = {}, options = {}) {
    const query = new URLSearchParams();
    if (params.search) query.set("search", params.search);
    if (params.role) query.set("role", params.role);
    if (params.isActive !== undefined) query.set("is_active", String(params.isActive));
    if (params.is_active !== undefined) query.set("is_active", String(params.is_active));
    if (params.page !== undefined && params.page !== null) query.set("page", String(params.page));

    const qs = query.toString() ? `?${query.toString()}` : "";
    const initialPath = `/api/users/${qs}`;
    const initialRes = await apiGet(initialPath, { ...options, responseKey: "raw" });
    const accumulated = [...extractUsersPageList(initialRes)];

    if (params.page === undefined || params.page === null) {
        const visitedPaths = new Set([initialPath]);
        let nextUrl = initialRes?.next || null;

        while (nextUrl) {
            const nextPath = parsePaginationPath(nextUrl);
            if (!nextPath || visitedPaths.has(nextPath)) {
                throw new ApiError("Invalid users pagination state.", 500);
            }
            visitedPaths.add(nextPath);

            const pageRes = await apiGet(nextPath, { ...options, responseKey: "raw" });
            accumulated.push(...extractUsersPageList(pageRes));
            nextUrl = pageRes?.next || null;
        }
    }

    const seenIds = new Set();
    const deduplicated = [];
    for (const item of accumulated) {
        if (item && item.id != null) {
            if (!seenIds.has(item.id)) {
                seenIds.add(item.id);
                deduplicated.push(item);
            }
        } else if (item && typeof item === "object") {
            deduplicated.push(item);
        }
    }

    const studioOnly = params.studioOnly !== false;
    return mapApiUsers(deduplicated, { studioOnly });
}

/**
 * Fetches single user details by ID from GET /api/users/<id>/.
 *
 * @param {string|number} id - User ID.
 * @returns {Promise<object>} Mapped user object.
 */
export async function getUserById(id) {
    if (!id) throw new ApiError("User ID is required.", 400);
    const res = await apiGet(`/api/users/${id}/`, { responseKey: "raw" });
    const raw = res?.data !== undefined ? res.data : res;
    return mapApiStudioUser(raw);
}

/**
 * Creates a new user account via POST /api/users/.
 *
 * @param {object} data - User creation payload.
 * @param {string} data.email - User email (required).
 * @param {string} data.password - User password (required).
 * @param {string} [data.role="admin"] - User role (admin, client).
 * @param {string} [data.firstName] - First name.
 * @param {string} [data.lastName] - Last name.
 * @param {string|number} [data.clientId] - CRM client ID (for client role).
 * @param {object} [data.restrictions] - Canonical 56-key Admin restrictions (Founder only).
 * @returns {Promise<object>} Mapped created user.
 */
export async function createUser(data = {}) {
    const payload = {
        email: data.email,
        password: data.password,
        role: data.role || "admin",
        first_name: data.firstName || data.first_name || "",
        last_name: data.lastName || data.last_name || "",
    };

    if (data.clientId || data.client) {
        payload.client = data.clientId || data.client;
    }

    if (data.restrictions && typeof data.restrictions === "object") {
        payload.restrictions = normalizeRestrictions(data.restrictions);
    }

    const res = await apiPost("/api/users/", payload, { responseKey: "raw" });
    const raw = res?.data !== undefined ? res.data : res;
    return mapApiStudioUser(raw);
}

/**
 * Updates an existing user account via PATCH /api/users/<id>/.
 *
 * @param {string|number} id - User ID.
 * @param {object} data - Fields to update.
 * @returns {Promise<object>} Mapped updated user.
 */
export async function updateUser(id, data = {}) {
    if (!id) throw new ApiError("User ID is required.", 400);

    const payload = {};
    if (data.email !== undefined) payload.email = data.email;
    if (data.role !== undefined) payload.role = data.role;
    if (data.firstName !== undefined || data.first_name !== undefined) {
        payload.first_name = data.firstName !== undefined ? data.firstName : data.first_name;
    }
    if (data.lastName !== undefined || data.last_name !== undefined) {
        payload.last_name = data.lastName !== undefined ? data.lastName : data.last_name;
    }
    if (data.password !== undefined && data.password) {
        payload.password = data.password;
    }
    if (data.isActive !== undefined) payload.is_active = Boolean(data.isActive);
    if (data.is_active !== undefined) payload.is_active = Boolean(data.is_active);
    if (data.clientId !== undefined || data.client !== undefined) {
        payload.client = data.clientId !== undefined ? data.clientId : data.client;
    }
    if (data.restrictions !== undefined && typeof data.restrictions === "object" && !Array.isArray(data.restrictions)) {
        payload.restrictions = normalizeRestrictions(data.restrictions);
    }

    const res = await apiPatch(`/api/users/${id}/`, payload, { responseKey: "raw" });
    const raw = res?.data !== undefined ? res.data : res;
    return mapApiStudioUser(raw);
}

/**
 * Activates an inactive user account via POST /api/users/<id>/activate/.
 *
 * @param {string|number} id - User ID.
 * @returns {Promise<object>} Mapped activated user.
 */
export async function activateUser(id) {
    if (!id) throw new ApiError("User ID is required.", 400);
    const res = await apiPost(`/api/users/${id}/activate/`, {}, { responseKey: "raw" });
    const raw = res?.data !== undefined ? res.data : res;
    return mapApiStudioUser(raw);
}

/**
 * Deactivates an active user account via POST /api/users/<id>/deactivate/.
 * Automatically revokes all active DRF authentication tokens for the user.
 *
 * @param {string|number} id - User ID.
 * @returns {Promise<object>} Mapped deactivated user.
 */
export async function deactivateUser(id) {
    if (!id) throw new ApiError("User ID is required.", 400);
    const res = await apiPost(`/api/users/${id}/deactivate/`, {}, { responseKey: "raw" });
    const raw = res?.data !== undefined ? res.data : res;
    return mapApiStudioUser(raw);
}

/**
 * Permanently deletes a user account via DELETE /api/users/<id>/.
 * Exclusively permitted for Founder accounts.
 *
 * @param {string|number} id - User ID.
 * @returns {Promise<object>} Deletion response.
 */
export async function deleteUser(id) {
    if (!id) throw new ApiError("User ID is required.", 400);
    const res = await apiDelete(`/api/users/${id}/`, { responseKey: "raw" });
    return res?.data !== undefined ? res.data : res;
}
