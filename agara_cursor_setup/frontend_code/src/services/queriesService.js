import {
    getProjectQueries,
    createProjectQuery,
    getQueryDetails,
    updateQueryStatus,
    getQueryComments,
    addQueryComment,
    updateQueryComment,
    deleteQueryComment,
    updateQuery,
    deleteQuery,
    isNetworkError,
} from "@/lib/api";

/**
 * Service for Client Queries & Comments backend integration.
 * Wraps Django REST Framework endpoints:
 * - GET /api/projects/{project_id}/queries/
 * - POST /api/projects/{project_id}/queries/
 * - GET /api/queries/{query_id}/
 * - PATCH /api/queries/{query_id}/ (Original Query Edit)
 * - DELETE /api/queries/{query_id}/ (Original Query Delete)
 * - PATCH /api/queries/{query_id}/status/
 * - GET /api/queries/{query_id}/comments/
 * - POST /api/queries/{query_id}/comments/
 * - PATCH /api/queries/{query_id}/comments/{comment_id}/
 * - DELETE /api/queries/{query_id}/comments/{comment_id}/
 */

export async function fetchProjectQueries(projectId, params = {}) {
    return getProjectQueries(projectId, params);
}

export async function submitProjectQuery(projectId, data) {
    return createProjectQuery(projectId, data);
}

export async function fetchQueryDetails(queryId) {
    return getQueryDetails(queryId);
}

export async function editQuery(queryId, data) {
    return updateQuery(queryId, data);
}

export async function removeQuery(queryId) {
    return deleteQuery(queryId);
}

export async function changeQueryStatus(queryId, status) {
    return updateQueryStatus(queryId, status);
}

export async function fetchQueryComments(queryId) {
    return getQueryComments(queryId);
}

export async function postQueryComment(queryId, data) {
    return addQueryComment(queryId, data);
}

export async function editQueryComment(queryId, commentId, data) {
    return updateQueryComment(queryId, commentId, data);
}

export async function removeQueryComment(queryId, commentId) {
    return deleteQueryComment(queryId, commentId);
}

export {
    getProjectQueries,
    createProjectQuery,
    getQueryDetails,
    updateQueryStatus,
    getQueryComments,
    addQueryComment,
    updateQueryComment,
    deleteQueryComment,
    updateQuery,
    deleteQuery,
    isNetworkError,
};
