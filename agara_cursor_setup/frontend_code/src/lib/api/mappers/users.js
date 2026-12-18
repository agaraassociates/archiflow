/**
 * Mappers for /api/users/ endpoints.
 * Maps backend User representations to studio roster and team view models.
 */
import {
    CANONICAL_PERMISSION_GROUPS,
    CANONICAL_PERMISSION_KEYS,
    isDeprecatedCoFounder,
    normalizeRestrictions,
    normalizeUserRole,
} from "@/lib/auth/permissions";

export { CANONICAL_PERMISSION_GROUPS, CANONICAL_PERMISSION_KEYS };

export const RBAC_ROLE_LABELS = Object.freeze({
    founder: "Founder",
    admin: "Admin",
    client: "Client",
});

function parseFounderSlot(raw) {
    const slot = raw?.founderSlot ?? raw?.founder_slot;
    if (slot === null || slot === undefined || slot === "") {
        return null;
    }
    const num = typeof slot === "number" ? slot : Number(slot);
    return Number.isInteger(num) && num > 0 ? num : null;
}

/**
 * Maps backend RBAC role key to user-facing display label.
 *
 * @param {string} role - Backend role string (founder, admin, client).
 * @returns {string} Formatted display label.
 */
export function formatUserRole(role) {
    if (!role || typeof role !== "string") return "Staff";
    const normalized = normalizeUserRole(role);
    if (!normalized) return "Staff";
    if (isDeprecatedCoFounder(normalized)) {
        return "Co-Founder (Deprecated)";
    }
    return RBAC_ROLE_LABELS[normalized] || (normalized.charAt(0).toUpperCase() + normalized.slice(1));
}

/**
 * Constructs a display name using first and last name, with email username as a fallback.
 *
 * @param {object} user - Raw user object from backend.
 * @returns {string} Formatted display name.
 */
export function formatUserDisplayName(user) {
    if (!user || typeof user !== "object") return "";
    const first = typeof (user.firstName ?? user.first_name) === "string" ? (user.firstName ?? user.first_name).trim() : "";
    const last = typeof (user.lastName ?? user.last_name) === "string" ? (user.lastName ?? user.last_name).trim() : "";
    const full = [first, last].filter(Boolean).join(" ").trim();
    if (full) return full;
    if (user.email && typeof user.email === "string" && user.email.trim()) {
        return user.email.split("@")[0].trim();
    }
    return "User";
}

/**
 * Maps a single raw backend user record to a clean frontend model.
 *
 * @param {object} raw - Raw user object from DRF UserSerializer.
 * @returns {object|null} Mapped user record or null if invalid.
 */
export function mapApiUser(raw) {
    if (!raw || typeof raw !== "object" || Array.isArray(raw)) return null;

    const id = raw.id ?? null;
    const email = typeof raw.email === "string" ? raw.email : "";
    const rawRole = normalizeUserRole(raw);
    const roleLabel = formatUserRole(rawRole);
    const displayName = formatUserDisplayName(raw);
    const isActive = raw.isActive !== undefined && raw.isActive !== null
        ? raw.isActive === true
        : (raw.is_active !== undefined && raw.is_active !== null ? raw.is_active === true : false);
    const restrictions = normalizeRestrictions(raw.restrictions);
    const dateJoined = raw.dateJoined ?? raw.date_joined ?? null;
    const lastLogin = raw.lastLogin ?? raw.last_login ?? null;
    const firstName = typeof (raw.firstName ?? raw.first_name) === "string" ? (raw.firstName ?? raw.first_name).trim() : "";
    const lastName = typeof (raw.lastName ?? raw.last_name) === "string" ? (raw.lastName ?? raw.last_name).trim() : "";
    const client = raw.client && typeof raw.client === "object" && !Array.isArray(raw.client)
        ? raw.client
        : null;

    return {
        id,
        name: displayName,
        displayName,
        firstName,
        lastName,
        email,
        role: roleLabel,
        rawRole,
        founderSlot: parseFounderSlot(raw),
        active: isActive,
        isActive,
        avatar: null, // User model does not provide avatar URLs; fallback displays initials
        client,
        isStaff: (raw.isStaff ?? raw.is_staff) === true,
        isSuperuser: (raw.isSuperuser ?? raw.is_superuser) === true,
        restrictions,
        dateJoined,
        lastLogin,
    };
}

/**
 * Filters a mapped user list to only include valid internal studio staff
 * (`founder` and `admin`), excluding external Client and deprecated roles.
 *
 * @param {Array} users - Array of mapped user objects.
 * @returns {Array} Filtered list containing only Founder and Admin users.
 */
export function filterStudioTeamMembers(users) {
    if (!Array.isArray(users)) return [];
    return users.filter(
        (u) => u && !u.client && (u.rawRole === "founder" || u.rawRole === "admin"),
    );
}

/**
 * Maps an array of raw backend user records.
 *
 * @param {Array} rawList - Raw user array from API response.
 * @param {object} options - Mapping options.
 * @param {boolean} [options.studioOnly=false] - Whether to filter out non-studio accounts.
 * @returns {Array} Mapped user records.
 */
export function mapApiUsers(rawList, { studioOnly = false } = {}) {
    if (!Array.isArray(rawList)) return [];
    const mapped = rawList.map(mapApiUser).filter(Boolean);
    if (studioOnly) {
        return filterStudioTeamMembers(mapped);
    }
    return mapped;
}
