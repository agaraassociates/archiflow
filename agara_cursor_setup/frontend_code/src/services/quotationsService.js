import {
    ApiError,
    getQuotations,
    getQuotationById,
    createQuotation,
    updateQuotation,
    deleteQuotation,
    restoreQuotation,
    permanentDeleteQuotation,
    getDeletedQuotations,
    getQuotationVersions,
    createQuotationVersion,
    freezeQuotationVersion,
    generateQuotationPdf,
    getQuotationLineItems,
    addQuotationLineItem,
    updateQuotationLineItem,
    deleteQuotationLineItem,
} from "@/lib/api";
import {
    getAuthUser,
    hasAnyPermission,
    hasPermission,
    isFounder,
} from "@/lib/auth/session";

function resolveActor(options) {
    return options && Object.prototype.hasOwnProperty.call(options, "actor")
        ? options.actor
        : getAuthUser();
}

function assertPermission(actor, permissionKey, message) {
    if (!hasPermission(actor, permissionKey)) {
        throw new ApiError(message || `Permission "${permissionKey}" is required.`, 403);
    }
}

function assertAnyPermission(actor, permissionKeys, message) {
    if (!hasAnyPermission(actor, permissionKeys)) {
        throw new ApiError(message || "You do not have permission to perform this quotation action.", 403);
    }
}

/**
 * Loads quotations for a client from the backend API.
 * Enforces `quotations.view` and propagates errors cleanly.
 */
export async function fetchQuotationsForClient(clientId, params = {}, options = {}) {
    const actor = resolveActor(options);
    assertPermission(actor, "quotations.view", "You do not have permission to view quotations.");
    if (!clientId) return [];
    const res = await getQuotations({ clientId, ...params });
    if (Array.isArray(res?.items)) {
        return res.items;
    }
    return [];
}

/**
 * Loads quotations for a specific project from the backend API.
 * Enforces `quotations.view` and propagates errors cleanly.
 */
export async function fetchQuotationsForProject(projectId, params = {}, options = {}) {
    const actor = resolveActor(options);
    assertPermission(actor, "quotations.view", "You do not have permission to view quotations.");
    if (!projectId) return [];
    const res = await getQuotations({ projectId, ...params });
    if (Array.isArray(res?.items)) {
        return res.items;
    }
    return [];
}

/**
 * Fetches single quotation details by ID.
 */
export async function fetchQuotationById(id, options = {}) {
    const actor = resolveActor(options);
    assertPermission(actor, "quotations.view", "You do not have permission to view quotation details.");
    if (!id) return null;
    const quote = await getQuotationById(id);
    return quote ?? null;
}

/**
 * Creates a new quotation via POST /api/quotations/.
 */
export async function createQuotationRecord(payload, _meta = {}, options = {}) {
    const actor = resolveActor(options);
    assertPermission(actor, "quotations.create", "You do not have permission to create quotations.");
    return createQuotation(payload);
}

/**
 * Updates a quotation's status or metadata via PATCH /api/quotations/<id>/.
 */
export async function updateQuotationRecord(id, patch, options = {}) {
    const actor = resolveActor(options);
    assertPermission(actor, "quotations.update", "You do not have permission to update quotations.");
    return updateQuotation(id, patch);
}

/**
 * Ensures the target quotation version is frozen before generating PDF.
 * Enforces `quotations.generate_pdf` (and `quotations.freeze` if not frozen yet).
 */
export async function generateQuotationPdfRecord(versionId, isFrozen = false, options = {}) {
    const actor = resolveActor(options);
    assertPermission(actor, "quotations.generate_pdf", "You do not have permission to generate quotation PDFs.");
    if (!versionId) {
        throw new Error("Version ID is required to generate PDF.");
    }
    if (!isFrozen) {
        assertPermission(actor, "quotations.freeze", "You do not have permission to freeze quotation versions.");
        await freezeQuotationVersion(versionId);
    }
    const result = await generateQuotationPdf(versionId);
    return result;
}

export async function freezeQuotationVersionRecord(versionId, options = {}) {
    const actor = resolveActor(options);
    assertPermission(actor, "quotations.freeze", "You do not have permission to freeze quotation versions.");
    return freezeQuotationVersion(versionId);
}

export async function createQuotationVersionRecord(quotationId, payload = {}, options = {}) {
    const actor = resolveActor(options);
    assertPermission(actor, "quotations.create", "You do not have permission to create quotation revisions.");
    if (!quotationId) {
        throw new Error("Quotation ID is required to create a revision.");
    }
    return createQuotationVersion(quotationId, payload);
}

export async function addLineItemRecord(versionId, payload, options = {}) {
    const actor = resolveActor(options);
    assertPermission(actor, "quotations.create", "You do not have permission to add quotation line items.");
    if (!versionId) {
        throw new Error("Version ID is required to add a line item.");
    }
    return addQuotationLineItem(versionId, payload);
}

export async function updateLineItemRecord(versionId, lineItemId, payload, options = {}) {
    const actor = resolveActor(options);
    assertPermission(actor, "quotations.update", "You do not have permission to update quotation line items.");
    if (!lineItemId) {
        throw new Error("Line item ID is required to update.");
    }
    return updateQuotationLineItem(versionId, lineItemId, payload);
}

export async function deleteLineItemRecord(versionId, lineItemId, options = {}) {
    const actor = resolveActor(options);
    assertPermission(actor, "quotations.delete", "You do not have permission to delete quotation line items.");
    if (!lineItemId) {
        throw new Error("Line item ID is required to delete.");
    }
    return deleteQuotationLineItem(versionId, lineItemId);
}

export async function fetchDeletedQuotations(params = {}, options = {}) {
    const actor = resolveActor(options);
    assertAnyPermission(
        actor,
        ["quotations.restore", "quotations.delete"],
        "You do not have permission to view deleted quotations."
    );
    const queryParams = typeof params === "object" && params !== null ? params : { clientId: params };
    const res = await getDeletedQuotations(queryParams);
    if (Array.isArray(res?.items)) {
        return res.items;
    }
    if (Array.isArray(res)) {
        return res;
    }
    return [];
}

/**
 * Soft deletes a quotation via DELETE /api/quotations/<id>/.
 */
export async function deleteQuotationRecord(id, options = {}) {
    const actor = resolveActor(options);
    assertPermission(actor, "quotations.delete", "You do not have permission to delete quotations.");
    return deleteQuotation(id);
}

/**
 * Restores a soft-deleted quotation via POST /api/quotations/<id>/restore/.
 */
export async function restoreQuotationRecord(id, options = {}) {
    const actor = resolveActor(options);
    assertPermission(actor, "quotations.restore", "You do not have permission to restore quotations.");
    return restoreQuotation(id);
}

/**
 * Permanently deletes a soft-deleted quotation via DELETE /api/quotations/<id>/permanent/.
 * Restricted strictly to Founders.
 */
export async function permanentDeleteQuotationRecord(id, options = {}) {
    const actor = resolveActor(options);
    if (!isFounder(actor)) {
        throw new ApiError("Only Founders can permanently delete quotations.", 403);
    }
    return permanentDeleteQuotation(id, { ...options, actor });
}

export {
    getQuotations,
    getQuotationById,
    createQuotation,
    updateQuotation,
    deleteQuotation,
    restoreQuotation,
    permanentDeleteQuotation,
    getDeletedQuotations,
    getQuotationVersions,
    createQuotationVersion,
    freezeQuotationVersion,
    generateQuotationPdf,
    getQuotationLineItems,
    addQuotationLineItem,
    updateQuotationLineItem,
    deleteQuotationLineItem,
};
