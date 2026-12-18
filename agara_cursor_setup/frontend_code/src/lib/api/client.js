import { AUTH_EXPIRED_EVENT, clearAuth, getApiToken } from "@/lib/auth/session";

const BASE = import.meta.env.VITE_API_URL ?? "";

export class ApiError extends Error {
    constructor(message, status, errors = null) {
        super(message);
        this.name = "ApiError";
        this.status = status;
        this.errors = errors;
    }
}

export function isNetworkError(err) {
    if (!err) return false;
    if (err instanceof ApiError || err?.name === "ApiError") {
        return err.status === 0;
    }
    if (err?.name === "TypeError" && typeof err?.message === "string" && (err.message.toLowerCase().includes("fetch") || err.message.toLowerCase().includes("network"))) {
        return true;
    }
    return false;
}

function resolveAuthToken() {
    const token = getApiToken();
    if (!token || typeof token !== "string") {
        return null;
    }
    const trimmed = token.trim();
    if (!trimmed || trimmed === "session-auth") {
        return null;
    }
    return trimmed;
}

function buildHeaders(extraHeaders = {}, { json = false, includeAuth = true } = {}) {
    const headers = { ...extraHeaders };

    if (json) {
        headers["Content-Type"] = "application/json";
    }

    if (includeAuth) {
        const token = resolveAuthToken();
        if (token) {
            headers.Authorization = `Token ${token}`;
        }
    }

    return headers;
}

async function readJson(response) {
    try {
        return await response.json();
    }
    catch {
        return null;
    }
}

function extractErrorMessage(json, status) {
    if (json?.detail) {
        return json.detail;
    }

    if (json?.message) {
        return json.message;
    }

    if (json?.errors?.non_field_errors?.[0]) {
        return json.errors.non_field_errors[0];
    }

    if (json?.errors && typeof json.errors === "object") {
        const firstField = Object.keys(json.errors)[0];
        const firstVal = json.errors[firstField];
        const firstMessage = Array.isArray(firstVal) ? firstVal[0] : firstVal;
        if (firstMessage) {
            return firstMessage;
        }
    }

    return `API error: ${status}`;
}

function resolveResponsePayload(json, responseKey) {
    if (responseKey === "dashboard") {
        if (json?.data !== undefined) {
            return json.data;
        }
        throw new ApiError("Invalid dashboard API response.", 500);
    }

    if (responseKey === "settings") {
        if (json?.settings !== undefined) {
            return json.settings;
        }
        throw new ApiError("Invalid settings API response.", 500);
    }

    if (responseKey === "raw") {
        return json;
    }

    if (responseKey === "user") {
        return json.user;
    }

    if (json?.data !== undefined) {
        return json.data;
    }

    return json;
}

export async function apiRequest(path, options = {}) {
    const {
        method = "GET",
        body,
        responseKey = "data",
        includeAuth = true,
        clearAuthOn401 = true,
    } = options;

    const isFormData = typeof FormData !== "undefined" && body instanceof FormData;

    let response;
    try {
        response = await fetch(`${BASE}${path}`, {
            method,
            cache: "no-store",
            headers: buildHeaders({}, { json: body !== undefined && !isFormData, includeAuth }),
            body: body !== undefined ? (isFormData ? body : JSON.stringify(body)) : undefined,
        });
    }
    catch {
        throw new ApiError("Unable to reach the server. Please try again.", 0);
    }

    const json = await readJson(response);

    if (response.status === 401) {
        if (clearAuthOn401 && includeAuth) {
            clearAuth();
            if (typeof window !== "undefined") {
                window.dispatchEvent(new CustomEvent(AUTH_EXPIRED_EVENT));
            }
        }
        throw new ApiError(extractErrorMessage(json, 401), 401, json?.errors ?? null);
    }

    if (!response.ok) {
        throw new ApiError(extractErrorMessage(json, response.status), response.status, json?.errors ?? null);
    }

    return resolveResponsePayload(json, responseKey);
}

export function apiGet(path, options = {}) {
    return apiRequest(path, { ...options, method: "GET" });
}

export function apiPost(path, body, options = {}) {
    return apiRequest(path, { ...options, method: "POST", body });
}

export function apiPatch(path, body, options = {}) {
    return apiRequest(path, { ...options, method: "PATCH", body });
}

export function apiDelete(path, options = {}) {
    return apiRequest(path, { ...options, method: "DELETE" });
}

function extractFilenameFromDisposition(headerValue, fallbackName = "download") {
    if (!headerValue || typeof headerValue !== "string") {
        return fallbackName;
    }
    const match = headerValue.match(/filename\*?=(?:UTF-8''|"?)([^";\n]+)"?/i);
    if (match?.[1]) {
        return decodeURIComponent(match[1].trim());
    }
    return fallbackName;
}

export async function apiDownloadBlob(path, options = {}) {
    const {
        includeAuth = true,
        clearAuthOn401 = true,
        fallbackFilename = "download.xlsx",
    } = options;

    let response;
    try {
        response = await fetch(`${BASE}${path}`, {
            method: "GET",
            cache: "no-store",
            headers: buildHeaders({}, { json: false, includeAuth }),
        });
    } catch {
        throw new ApiError("Unable to reach the server. Please try again.", 0);
    }

    if (response.status === 401) {
        const json = await readJson(response);
        if (clearAuthOn401 && includeAuth) {
            clearAuth();
            if (typeof window !== "undefined") {
                window.dispatchEvent(new CustomEvent(AUTH_EXPIRED_EVENT));
            }
        }
        throw new ApiError(extractErrorMessage(json, 401), 401, json?.errors ?? null);
    }

    if (!response.ok) {
        const json = await readJson(response);
        throw new ApiError(extractErrorMessage(json, response.status), response.status, json?.errors ?? null);
    }

    const blob = await response.blob();
    const disposition = response.headers?.get?.("Content-Disposition") || "";
    const filename = extractFilenameFromDisposition(disposition, fallbackFilename);
    return { blob, filename };
}
