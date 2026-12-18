import {
    getProjectProgress,
    updateProjectProgress as apiUpdateProjectProgress,
    getProjectMilestones,
    createProjectMilestone,
    updateProjectMilestone,
    deleteProjectMilestone,
    getSitePhotos,
    updateDocument,
    deleteDocument,
    getProjectTasks,
    createProjectTask,
    getProjectTask,
    updateProjectTask,
    deleteProjectTask,
    getProjectIssues,
    createSiteIssue,
    getSiteIssue,
    updateSiteIssue,
    deleteSiteIssue,
    getProjectDailyLogs as apiGetProjectDailyLogs,
    createProjectDailyLog as apiCreateProjectDailyLog,
    getDailyLog as apiGetDailyLog,
    updateDailyLog as apiUpdateDailyLog,
    deleteDailyLog as apiDeleteDailyLog,
} from "@/lib/api";
import {
    getMilestonesByProjectId as getOfflineMilestonesByProjectId,
    getProjectByIdFromStore,
} from "@/lib/store/project-store";

/**
 * Loads authoritative project progress from backend GET /api/projects/<id>/progress/.
 * Returns normalized object containing:
 * { projectId, projectName, status, isActive, progress, progressPercent, milestoneSummary }
 * Falls back to local project store if backend request is unavailable.
 */
export async function fetchProjectProgress(projectId) {
    if (!projectId) return null;
    try {
        const progress = await getProjectProgress(projectId);
        if (progress) {
            return progress;
        }
    } catch (error) {
        console.warn(`[siteProgressService] Backend fetch failed for project progress ${projectId}:`, error);
    }

    // Offline / store fallback
    const storeProject = getProjectByIdFromStore(projectId);
    const storeMilestones = getOfflineMilestonesByProjectId(projectId);
    if (storeProject || storeMilestones.length > 0) {
        return {
            projectId,
            projectName: storeProject?.name || "",
            status: storeProject?.status || "planning",
            isActive: true,
            progress: storeProject?.progress || 0,
            progressPercent: storeProject?.progress || 0,
            milestoneSummary: {
                total: storeMilestones.length,
                upcoming: storeMilestones.filter((m) => m.status === "upcoming").length,
                inProgress: storeMilestones.filter((m) => m.status === "in_progress").length,
                completed: storeMilestones.filter((m) => m.status === "completed").length,
                delayed: storeMilestones.filter((m) => m.status === "delayed").length,
            },
        };
    }
    return null;
}

/**
 * Updates authoritative project progress via PATCH /api/projects/<id>/progress/.
 * Payload sent to backend: { progress_percent: <number> }.
 * Does NOT alter or auto-sync with the construction phase checklist.
 */
export async function updateProjectProgress(projectId, progressPercent) {
    if (!projectId) {
        throw new Error("Project ID is required");
    }
    const pct = Math.max(0, Math.min(100, Math.round(Number(progressPercent) || 0)));
    try {
        const updated = await apiUpdateProjectProgress(projectId, pct);
        if (updated) {
            return updated;
        }
    } catch (error) {
        console.error(`[siteProgressService] Failed to update progress for project ${projectId}:`, error);
        throw error;
    }
    return null;
}

/**
 * Loads detailed project milestones from GET /api/projects/<id>/milestones/.
 * Falls back to offline store milestones if needed.
 */
export async function fetchProjectMilestones(projectId) {
    if (!projectId) return [];
    try {
        const milestones = await getProjectMilestones(projectId);
        if (Array.isArray(milestones)) {
            return milestones;
        }
    } catch (error) {
        console.warn(`[siteProgressService] Backend fetch failed for project milestones ${projectId}:`, error);
    }
    return getOfflineMilestonesByProjectId(projectId);
}

/**
 * Creates a project milestone via POST /api/projects/<id>/milestones/.
 */
export async function createMilestoneRecord(projectId, data) {
    return createProjectMilestone(projectId, data);
}

/**
 * Updates an existing milestone via PATCH /api/milestones/<id>/.
 */
export async function updateMilestoneRecord(milestoneId, data) {
    return updateProjectMilestone(milestoneId, data);
}

/**
 * Soft deletes a milestone via DELETE /api/milestones/<id>/.
 */
export async function deleteMilestoneRecord(milestoneId) {
    return deleteProjectMilestone(milestoneId);
}

/**
 * Loads verified site photos via GET /api/documents/?project_id=<id>&document_type=site_photo.
 */
export async function fetchSitePhotos(projectId, params = {}) {
    return getSitePhotos(projectId, params);
}

/**
 * Updates photo caption via PATCH /api/documents/<id>/.
 */
export async function updatePhotoCaptionRecord(photoId, caption) {
    return updateDocument(photoId, { name: caption });
}

/**
 * Soft deletes a photo via DELETE /api/documents/<id>/.
 */
export async function deletePhotoRecord(photoId) {
    return deleteDocument(photoId);
}

/**
 * Loads project tasks via GET /api/projects/<id>/tasks/.
 */
export async function fetchProjectTasks(projectId, params = {}) {
    if (!projectId) return [];
    try {
        const tasks = await getProjectTasks(projectId, params);
        if (Array.isArray(tasks)) {
            return tasks;
        }
    } catch (error) {
        console.warn(`[siteProgressService] Backend fetch failed for project tasks ${projectId}:`, error);
        throw error;
    }
    return [];
}

/**
 * Creates a project task via POST /api/projects/<id>/tasks/.
 */
export async function createTaskRecord(projectId, data) {
    return createProjectTask(projectId, data);
}

/**
 * Fetches a single project task via GET /api/tasks/<id>/.
 */
export async function getTaskRecord(taskId) {
    return getProjectTask(taskId);
}

/**
 * Updates a project task via PATCH /api/tasks/<id>/.
 */
export async function updateTaskRecord(taskId, data) {
    return updateProjectTask(taskId, data);
}

/**
 * Soft deletes a project task via DELETE /api/tasks/<id>/.
 */
export async function deleteTaskRecord(taskId) {
    return deleteProjectTask(taskId);
}

/**
 * Loads project issues via GET /api/projects/<id>/issues/.
 */
export async function fetchProjectIssues(projectId, params = {}) {
    if (!projectId) return [];
    try {
        const issues = await getProjectIssues(projectId, params);
        if (Array.isArray(issues)) {
            return issues;
        }
    } catch (error) {
        console.warn(`[siteProgressService] Backend fetch failed for project issues ${projectId}:`, error);
        throw error;
    }
    return [];
}

/**
 * Creates a project issue via POST /api/projects/<id>/issues/.
 */
export async function createIssueRecord(projectId, data) {
    return createSiteIssue(projectId, data);
}

/**
 * Fetches a single site issue via GET /api/issues/<id>/.
 */
export async function getIssueRecord(issueId) {
    return getSiteIssue(issueId);
}

/**
 * Updates a site issue via PATCH /api/issues/<id>/.
 */
export async function updateIssueRecord(issueId, data) {
    return updateSiteIssue(issueId, data);
}

/**
 * Soft deletes a site issue via DELETE /api/issues/<id>/.
 */
export async function deleteIssueRecord(issueId) {
    return deleteSiteIssue(issueId);
}

/**
 * Loads project daily logs via GET /api/projects/<id>/daily-logs/.
 */
export async function fetchProjectDailyLogs(projectId) {
    if (!projectId) return [];
    try {
        const logs = await apiGetProjectDailyLogs(projectId);
        if (Array.isArray(logs)) {
            return logs;
        }
    } catch (error) {
        console.warn(`[siteProgressService] Backend fetch failed for project daily logs ${projectId}:`, error);
        throw error;
    }
    return [];
}

export const getProjectDailyLogs = fetchProjectDailyLogs;

/**
 * Creates a project daily log via POST /api/projects/<id>/daily-logs/.
 */
export async function createDailyLogRecord(projectId, data) {
    return apiCreateProjectDailyLog(projectId, data);
}

export const createDailyLog = createDailyLogRecord;

/**
 * Fetches a single daily log via GET /api/daily-logs/<id>/.
 */
export async function getDailyLogRecord(logId) {
    return apiGetDailyLog(logId);
}

export const getDailyLog = getDailyLogRecord;

/**
 * Updates a daily log via PATCH /api/daily-logs/<id>/.
 */
export async function updateDailyLogRecord(logId, data) {
    return apiUpdateDailyLog(logId, data);
}

export const updateDailyLog = updateDailyLogRecord;

/**
 * Soft deletes a daily log via DELETE /api/daily-logs/<id>/.
 */
export async function deleteDailyLogRecord(logId) {
    return apiDeleteDailyLog(logId);
}

export const deleteDailyLog = deleteDailyLogRecord;

