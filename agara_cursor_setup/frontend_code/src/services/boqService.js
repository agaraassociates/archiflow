import {
    ApiError,
    getBoqs,
    getBoqById as getBoqByIdFromApi,
    getBoqsByProjectId,
    createBoq,
    updateBoqItem,
    deleteBoq,
    restoreBoq,
    permanentDeleteBoq,
    getDeletedBoqs,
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
        throw new ApiError(message || "You do not have permission to perform this BOQ action.", 403);
    }
}

/**
 * Loads active BOQs for a client from the backend API.
 * Enforces `boq.view` and preserves API/network errors instead of returning empty lists.
 */
export async function fetchBoqsForClient(clientId, params = {}, options = {}) {
    const actor = resolveActor(options);
    assertPermission(actor, "boq.view", "You do not have permission to view BOQs.");
    const res = await getBoqs({ clientId, ...params });
    if (Array.isArray(res)) {
        return res;
    }
    if (Array.isArray(res?.items)) {
        return res.items;
    }
    if (Array.isArray(res?.data)) {
        return res.data;
    }
    return [];
}

/**
 * Loads active BOQs for a project from the backend API.
 * Enforces `boq.view` and propagates errors cleanly.
 */
export async function fetchBoqsForProject(projectId, _params = {}, options = {}) {
    const actor = resolveActor(options);
    assertPermission(actor, "boq.view", "You do not have permission to view BOQs.");
    const res = await getBoqsByProjectId(projectId);
    if (Array.isArray(res)) {
        return res;
    }
    if (Array.isArray(res?.items)) {
        return res.items;
    }
    return [];
}

/**
 * Fetches a single BOQ by ID.
 */
export async function getBoqById(id, options = {}) {
    const actor = resolveActor(options);
    assertPermission(actor, "boq.view", "You do not have permission to view BOQ details.");
    if (!id) return null;
    return await getBoqByIdFromApi(id);
}

/**
 * Loads soft-deleted BOQs from the live backend API.
 * Requires `boq.restore` or `boq.delete`.
 */
export async function fetchDeletedBoqs(params = {}, options = {}) {
    const actor = resolveActor(options);
    assertAnyPermission(
        actor,
        ["boq.restore", "boq.delete"],
        "You do not have permission to view deleted BOQs."
    );
    const queryParams = typeof params === "object" && params !== null ? params : { clientId: params };
    const res = await getDeletedBoqs(queryParams);
    if (Array.isArray(res?.items)) {
        return res.items;
    }
    if (Array.isArray(res?.data)) {
        return res.data;
    }
    if (Array.isArray(res)) {
        return res;
    }
    return [];
}

/**
 * Creates a BOQ via POST /api/boq/.
 */
export async function createBoqRecord(payload, options = {}) {
    const actor = resolveActor(options);
    assertPermission(actor, "boq.create", "You do not have permission to create BOQs.");
    return createBoq(payload);
}

/**
 * Updates a BOQ item via PATCH /api/boq/items/<id>/.
 */
export async function updateBoqItemRecord(itemId, payload = {}, options = {}) {
    const actor = resolveActor(options);
    assertPermission(actor, "boq.update", "You do not have permission to update BOQ items.");
    return updateBoqItem(itemId, payload);
}

/**
 * Soft deletes a BOQ via DELETE /api/boq/<id>/.
 */
export async function deleteBoqRecord(id, options = {}) {
    const actor = resolveActor(options);
    assertPermission(actor, "boq.delete", "You do not have permission to delete BOQs.");
    return deleteBoq(id);
}

/**
 * Restores a soft-deleted BOQ via POST /api/boq/<id>/restore/.
 */
export async function restoreBoqRecord(id, options = {}) {
    const actor = resolveActor(options);
    assertPermission(actor, "boq.restore", "You do not have permission to restore BOQs.");
    return restoreBoq(id);
}

/**
 * Permanently deletes a soft-deleted BOQ via DELETE /api/boq/<id>/permanent/.
 * Restricted strictly to Founders.
 */
export async function permanentDeleteBoqRecord(id, options = {}) {
    const actor = resolveActor(options);
    if (!isFounder(actor)) {
        throw new ApiError("Only Founders can permanently delete BOQs.", 403);
    }
    return permanentDeleteBoq(id, { ...options, actor });
}

export {
    getBoqs,
    getBoqByIdFromApi,
    getBoqsByProjectId,
    createBoq,
    updateBoqItem,
    deleteBoq,
    restoreBoq,
    permanentDeleteBoq,
    getDeletedBoqs,
};
