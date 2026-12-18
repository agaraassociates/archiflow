import {
    ApiError,
    getProjects,
    getCompletedProjects,
    getDeletedProjects,
    mapApiProjects,
    updateProject,
    deleteProject,
    restoreProject,
    permanentDeleteProject,
    isNetworkError,
} from "@/lib/api";
import { getAuthUser, isFounder } from "@/lib/auth/session";
import {
    getAllProjects,
    getCompletedProjectsFromStore,
    setCompletedProjectsInStore,
    completeProjectInStore,
    getDeletedProjectsFromStore,
    setDeletedProjectsInStore,
    createProjectFromOnboarding,
    deleteProjectFromStore,
    restoreProjectInStore,
    permanentDeleteProjectFromStore,
} from "@/lib/store/project-store";

/**
 * Synchronous local project summary fallback.
 * Preserved for offline fallback and callers requiring immediate synchronous data.
 */
export function getProjectsSummary() {
    return getAllProjects().map((project) => ({
        id: project.id,
        name: project.name,
    }));
}

/**
 * Asynchronously fetches live projects from GET /api/projects/
 * and maps them to { id, name } summary records for AppHeader and CommandPalette.
 * Falls back to local store ONLY on genuine network/unavailable failure.
 */
export async function fetchProjectsSummary() {
    try {
        const raw = await getProjects();
        const mapped = mapApiProjects(raw);
        if (Array.isArray(mapped)) {
            return mapped.map((project) => ({
                id: project.id,
                name: project.name,
            }));
        }
    } catch (err) {
        console.warn("Failed to fetch live projects summary, using offline fallback:", err);
        return getProjectsSummary();
    }
    return getProjectsSummary();
}

/**
 * Loads deleted projects (Recycle Bin) from backend API.
 */
export async function fetchDeletedProjects(params = {}) {
    try {
        const raw = await getDeletedProjects(params);
        if (Array.isArray(raw)) {
            setDeletedProjectsInStore(raw);
            return raw;
        }
        return [];
    } catch (err) {
        if (isNetworkError(err)) {
            return getDeletedProjectsFromStore();
        }
        throw err;
    }
}

export function createProject(payload) {
    if (!payload.name?.trim()) {
        throw new Error("Project name is required");
    }
    if (!payload.clientId && !payload.clientName?.trim()) {
        throw new Error("Client is required");
    }
    if (!payload.serviceTypes?.length) {
        throw new Error("At least one service type is required");
    }
    if (payload.serviceTypes.includes("construction") && !payload.constructionDetails) {
        throw new Error("Construction details required when Construction service is selected");
    }
    return createProjectFromOnboarding(payload);
}

/**
 * Soft deletes a project via DELETE /api/projects/<id>/.
 * Synchronizes the local store only after confirmed backend success.
 * Network errors and HTTP errors (401, 403, 404, 500) are thrown so callers
 * keep visible items intact and display appropriate error feedback.
 */
export async function deleteProjectRecord(id) {
    const res = await deleteProject(id);
    deleteProjectFromStore(id);
    return res;
}

/**
 * Restores a soft-deleted project via POST /api/projects/<id>/restore/.
 * Synchronizes the local store only after confirmed backend success.
 */
export async function restoreProjectRecord(id) {
    const res = await restoreProject(id);
    if (res?.success) {
        restoreProjectInStore(id, res?.data);
    }
    return res;
}

/**
 * Loads completed projects from backend API GET /api/projects/completed/.
 */
export async function fetchCompletedProjects(params = {}) {
    try {
        const raw = await getCompletedProjects(params);
        if (Array.isArray(raw)) {
            setCompletedProjectsInStore(raw);
            return raw;
        }
        return [];
    } catch (err) {
        if (isNetworkError(err)) {
            return getCompletedProjectsFromStore();
        }
        throw err;
    }
}

/**
 * Moves a project to Completed via PATCH /api/projects/<id>/ with status: "completed".
 * Synchronizes the local store only after confirmed backend success.
 */
export async function completeProjectRecord(id) {
    const res = await updateProject(id, { status: "completed" });
    completeProjectInStore(id);
    return res;
}

/**
 * Permanently deletes a project from Completed via DELETE /api/projects/<id>/permanent/.
 * Synchronizes the local store only after confirmed backend success.
 */
export async function permanentDeleteProjectRecord(id, options = {}) {
    const actor = options && Object.prototype.hasOwnProperty.call(options, "actor")
        ? options.actor
        : getAuthUser();
    if (!isFounder(actor)) {
        throw new ApiError("Only Founder accounts can permanently delete projects.", 403);
    }
    const res = await permanentDeleteProject(id, { actor });
    permanentDeleteProjectFromStore(id);
    return res;
}

export { deleteProject, restoreProject, permanentDeleteProject, updateProject };

