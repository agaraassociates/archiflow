import {
    ApiError,
    getDesigns,
    getProjectDesigns,
    getDesignById,
    createDesign,
    updateDesign,
    deleteDesign,
    getDeletedDesigns,
    restoreDesign,
    permanentDeleteDesign,
} from "@/lib/api";
import { getAuthUser, isFounder } from "@/lib/auth/session";

/**
 * Service layer for Design and Drawing lifecycle operations.
 * Communicates with Django backend via centralized API facade.
 */

export async function fetchDesigns(params = {}) {
    return getDesigns(params);
}

export async function fetchProjectDesigns(projectId) {
    return getProjectDesigns(projectId);
}

export async function fetchDesignById(id) {
    return getDesignById(id);
}

export async function uploadDesign(payload) {
    return createDesign(payload);
}

export async function createDesignRecord(payload) {
    return createDesign(payload);
}

export async function updateDesignRecord(id, payload) {
    return updateDesign(id, payload);
}

export async function deleteDesignRecord(id) {
    return deleteDesign(id);
}

export async function fetchDeletedDesigns(params = {}) {
    return getDeletedDesigns(params);
}

export async function restoreDesignRecord(id) {
    return restoreDesign(id);
}

export async function permanentDeleteDesignRecord(id, options = {}) {
    const actor = options && Object.prototype.hasOwnProperty.call(options, "actor")
        ? options.actor
        : getAuthUser();
    if (!isFounder(actor)) {
        throw new ApiError("Only Founder accounts can permanently delete designs.", 403);
    }
    return permanentDeleteDesign(id, { actor });
}
