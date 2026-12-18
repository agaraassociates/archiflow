import {
    getDocuments,
    getDeletedDocuments,
    getDocumentById,
    createDocument,
    updateDocument,
    deleteDocument,
    restoreDocument,
    permanentDeleteDocument,
    getSitePhotos,
    ApiError,
} from "@/lib/api";
import { getAuthUser, isFounder } from "@/lib/auth/session";

/**
 * Loads active documents from backend API (no mock-store fallback).
 */
export async function fetchDocuments(params = {}) {
    const res = await getDocuments(params);
    return Array.isArray(res?.items) ? res.items : [];
}

/**
 * Loads deleted documents (Recycle Bin) from backend API.
 */
export async function fetchDeletedDocuments(params = {}) {
    const res = await getDeletedDocuments(params);
    return Array.isArray(res?.items) ? res.items : [];
}

/**
 * Loads documents for a specific project.
 */
export async function fetchDocumentsForProject(projectId, params = {}) {
    if (!projectId) return [];
    const res = await getDocuments({ projectId, ...params });
    return Array.isArray(res?.items) ? res.items : [];
}

/**
 * Fetches single document details by ID.
 */
export async function fetchDocumentById(id) {
    if (!id) return null;
    const doc = await getDocumentById(id);
    return doc ?? null;
}

/**
 * Uploads a document via POST /api/documents/.
 */
export async function uploadDocument(payload) {
    return createDocument(payload);
}

/**
 * Updates a document via PATCH /api/documents/<id>/.
 */
export async function updateDocumentRecord(id, patch) {
    return updateDocument(id, patch);
}

/**
 * Soft deletes a document via DELETE /api/documents/<id>/.
 */
export async function deleteDocumentRecord(id) {
    return deleteDocument(id);
}

/**
 * Restores a soft-deleted document via POST /api/documents/<id>/restore/.
 */
export async function restoreDocumentRecord(id) {
    return restoreDocument(id);
}

/**
 * Permanently deletes a soft-deleted document via DELETE /api/documents/<id>/permanent/.
 * Frontend service guard aligned with backend Founder-only policy.
 */
export async function permanentDeleteDocumentRecord(id, options = {}) {
    const actor = options && Object.prototype.hasOwnProperty.call(options, "actor")
        ? options.actor
        : getAuthUser();
    if (!isFounder(actor)) {
        throw new ApiError("Only Founder accounts can permanently delete documents.", 403);
    }
    return permanentDeleteDocument(id, { actor });
}

export async function fetchSitePhotos(projectId, params = {}) {
    return getSitePhotos(projectId, params);
}

export { downloadDocumentFile, resolveDownloadFilename } from "@/lib/download";

export {
    getDocuments,
    getDeletedDocuments,
    getDocumentById,
    createDocument,
    updateDocument,
    deleteDocument,
    restoreDocument,
    permanentDeleteDocument,
    getSitePhotos,
};
