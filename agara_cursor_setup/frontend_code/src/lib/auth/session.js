export const SESSION_COOKIE = "archiflow_session";
export const AUTH_EXPIRED_EVENT = "agara:auth-expired";
export { verifySessionEdge as verifySession } from "./session-edge";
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

const TOKEN_STORAGE_KEY = "agara_api_token";
const USER_STORAGE_KEY = "agara_auth_user";

export function getApiToken() {
    if (typeof localStorage === "undefined") {
        return null;
    }
    return localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function getAuthUser() {
    if (typeof localStorage === "undefined") {
        return null;
    }

    const raw = localStorage.getItem(USER_STORAGE_KEY);
    if (!raw) {
        return null;
    }

    try {
        return JSON.parse(raw);
    }
    catch {
        return null;
    }
}

export function setAuth({ token, user }) {
    if (typeof localStorage === "undefined") {
        return;
    }

    localStorage.setItem(TOKEN_STORAGE_KEY, token);
    localStorage.setItem(USER_STORAGE_KEY, JSON.stringify(user));
    clearSessionCookie();
}

export function clearAuth() {
    if (typeof localStorage !== "undefined") {
        localStorage.removeItem(TOKEN_STORAGE_KEY);
        localStorage.removeItem(USER_STORAGE_KEY);
    }
    clearSessionCookie();
}

export function clearSessionCookie() {
    if (typeof document === "undefined") {
        return;
    }
    document.cookie = `${SESSION_COOKIE}=; Path=/; Max-Age=0; SameSite=Lax`;
}

function hasControlCharacter(str) {
    for (let i = 0; i < str.length; i += 1) {
        const code = str.charCodeAt(i);
        if (code <= 0x1f || code === 0x7f) {
            return true;
        }
    }
    return false;
}

export function sanitizeRedirectPath(rawRedirect) {
    if (typeof rawRedirect !== "string") {
        return "/dashboard";
    }

    const value = rawRedirect.trim();
    if (!value || !value.startsWith("/") || value.startsWith("//")) {
        return "/dashboard";
    }

    if (value.includes("\\") || hasControlCharacter(value)) {
        return "/dashboard";
    }

    try {
        const parsed = new URL(value, "https://app.local");
        if (
            parsed.origin !== "https://app.local" ||
            !parsed.pathname.startsWith("/") ||
            parsed.pathname.startsWith("//")
        ) {
            return "/dashboard";
        }
        return `${parsed.pathname}${parsed.search}${parsed.hash}`;
    } catch {
        return "/dashboard";
    }
}
