/**
 * Team User Management Service.
 * Coordinates user API requests, filtering, mutations, and client-side RBAC guardrails
 * aligned with backend `CanManageUsers`, `UserCreateSerializer`, `UserUpdateSerializer`,
 * Two-Founder mutual protection, and the 56-key canonical Admin permission catalog.
 */
import {
    getUsers,
    getUserById,
    createUser,
    updateUser,
    activateUser,
    deactivateUser,
    deleteUser,
    ApiError,
} from "@/lib/api";
import {
    CANONICAL_PERMISSION_GROUPS,
    CANONICAL_PERMISSION_KEYS,
    USER_ROLES,
    getAuthUser,
    hasPermission,
    isAdmin,
    isDeprecatedCoFounder,
    isFounder,
    isStudioStaff,
    normalizeRestrictions,
    normalizeUserRole,
} from "@/lib/auth/session";

export { CANONICAL_PERMISSION_GROUPS, CANONICAL_PERMISSION_KEYS };

function isSameUser(actor, target) {
    if (!actor || !target) return false;
    if (actor.id != null && target.id != null) {
        return String(actor.id) === String(target.id);
    }
    return false;
}

/**
 * Checks whether the actor may view the Studio Staff directory.
 * - Active Founders: allowed
 * - Active Admins: allowed ONLY with canonical `users.view === true`
 * - Clients, deprecated CO_FOUNDER, inactive users: denied
 *
 * @param {object} authUser
 * @returns {boolean}
 */
export function canViewTeamDirectory(authUser) {
    if (isFounder(authUser)) {
        return true;
    }
    if (isAdmin(authUser)) {
        return hasPermission(authUser, "users.view");
    }
    return false;
}

/**
 * Checks whether the current user has user-management authority
 * (creating, editing others, activating/deactivating, or deleting accounts).
 * Strictly Founder-only per backend `CanManageUsers`.
 *
 * @param {object} authUser - Current session user.
 * @returns {boolean} True strictly for active Founder accounts.
 */
export function canUserManageUsers(authUser) {
    return isFounder(authUser);
}

/**
 * Checks whether the current user can configure Admin restrictions.
 * Strictly Founder-only per backend `UserCreateSerializer` / `UserUpdateSerializer`.
 *
 * @param {object} authUser - Current session user.
 * @returns {boolean} True strictly for active Founder accounts.
 */
export function canConfigureRestrictions(authUser) {
    return isFounder(authUser);
}

/**
 * Checks whether the actor is permitted to edit their own permitted profile fields
 * (`firstName`, `lastName`, optional `password`).
 *
 * @param {object} authUser
 * @param {object} targetUser
 * @returns {boolean}
 */
export function canActorEditOwnProfile(authUser, targetUser) {
    return isStudioStaff(authUser) && isSameUser(authUser, targetUser);
}

/**
 * Checks whether the Founder actor can manage (edit, toggle active, delete) a target user.
 * Enforces Two-Founder mutual protection: neither Founder can modify, deactivate,
 * restrict, or delete the other Founder or themselves.
 *
 * @param {object} authUser
 * @param {object} targetUser
 * @returns {boolean}
 */
export function canActorManageTarget(authUser, targetUser) {
    if (!isFounder(authUser) || !targetUser) {
        return false;
    }
    if (isSameUser(authUser, targetUser)) {
        return false;
    }
    const targetRole = normalizeUserRole(targetUser);
    return targetRole !== USER_ROLES.FOUNDER;
}

/**
 * Checks whether the actor can open Edit on the target user (either managing an
 * Admin/non-Founder as a Founder, or editing their own permitted profile fields).
 *
 * @param {object} authUser - Current actor user.
 * @param {object} targetUser - Target user object.
 * @returns {boolean}
 */
export function canActorModifyTarget(authUser, targetUser) {
    return canActorManageTarget(authUser, targetUser) || canActorEditOwnProfile(authUser, targetUser);
}

/**
 * Checks whether the actor can activate or deactivate the target user.
 * Strictly Founder-only, non-self, and never the other Founder.
 *
 * @param {object} authUser
 * @param {object} targetUser
 * @returns {boolean}
 */
export function canActorToggleTargetStatus(authUser, targetUser) {
    return canActorManageTarget(authUser, targetUser);
}

/**
 * Checks whether the actor can permanently delete the target user.
 * Strictly Founder-only, non-self, and never the other Founder.
 *
 * @param {object} authUser
 * @param {object} targetUser
 * @returns {boolean}
 */
export function canActorDeleteTarget(authUser, targetUser) {
    return canActorManageTarget(authUser, targetUser);
}

/**
 * Builds a clean strict-boolean 56-key restrictions map from an optional input object.
 * Unknown or malformed values default strictly to `false`.
 *
 * @param {object} [rawRestrictions={}]
 * @returns {Record<string, boolean>}
 */
export function buildCanonicalRestrictionsPayload(rawRestrictions = {}) {
    const normalized = normalizeRestrictions(rawRestrictions);
    const payload = {};
    for (const key of CANONICAL_PERMISSION_KEYS) {
        payload[key] = normalized[key] === true;
    }
    return payload;
}

/**
 * Loads the Studio Staff directory across all paginated pages from GET /api/users/.
 * Client accounts and deprecated CO_FOUNDER records are excluded.
 *
 * @param {object} [filters={}] - Optional query filters.
 * @param {string} [filters.search] - Substring search term.
 * @param {string} [filters.role] - Filter by studio role (founder, admin).
 * @param {boolean} [filters.isActive] - Filter by active status.
 * @param {object} [context={}] - Optional actor override.
 * @returns {Promise<Array>} List of mapped Studio Staff user objects.
 */
export async function fetchStudioTeam(filters = {}, { actor = getAuthUser() } = {}) {
    if (!canViewTeamDirectory(actor)) {
        throw new ApiError("You do not have permission to access the studio roster.", 403);
    }

    const params = { studioOnly: true };

    if (filters.search && filters.search.trim()) {
        params.search = filters.search.trim();
    }

    if (filters.role && filters.role !== "all") {
        const requestedRole = normalizeUserRole(filters.role);
        if (requestedRole === USER_ROLES.FOUNDER || requestedRole === USER_ROLES.ADMIN) {
            params.role = requestedRole;
        }
    }

    if (filters.isActive !== undefined && filters.isActive !== "all" && filters.isActive !== null) {
        params.isActive = Boolean(filters.isActive);
    }

    return getUsers(params);
}

/**
 * Retrieves full details for a single user by ID.
 *
 * @param {string|number} id - User ID.
 * @param {object} [context={}] - Optional actor override.
 * @returns {Promise<object>} Detailed mapped user record.
 */
export async function fetchUserDetails(id, { actor = getAuthUser() } = {}) {
    if (!isStudioStaff(actor)) {
        throw new ApiError("You do not have permission to view user details.", 403);
    }
    const isSelf = actor?.id != null && String(actor.id) === String(id);
    if (!isSelf && !canViewTeamDirectory(actor)) {
        throw new ApiError("Admin accounts require the 'users.view' permission.", 403);
    }
    return getUserById(id);
}

/**
 * Creates a new Admin studio team member account.
 * Client accounts belong to Client Management; Founder and deprecated Co-Founder
 * creation are blocked.
 *
 * @param {object} userData - Creation payload.
 * @param {object} [context={}] - Optional actor override.
 * @returns {Promise<object>} Newly created mapped user.
 */
export async function createTeamMember(userData = {}, { actor = getAuthUser() } = {}) {
    if (!isFounder(actor)) {
        throw new ApiError("Only Founder accounts can create studio team members.", 403);
    }

    const role = normalizeUserRole(userData.role || USER_ROLES.ADMIN);
    if (role === USER_ROLES.FOUNDER) {
        throw new ApiError("Founder accounts cannot be created via the API.", 400);
    }
    if (isDeprecatedCoFounder(role)) {
        throw new ApiError("The Co-Founder role is deprecated and cannot be created.", 400);
    }
    if (role === USER_ROLES.CLIENT) {
        throw new ApiError("Client accounts must be created through Client Management.", 400);
    }
    if (role !== USER_ROLES.ADMIN) {
        throw new ApiError(`Unsupported studio role '${role}'.`, 400);
    }

    const payload = {
        ...userData,
        role: USER_ROLES.ADMIN,
        restrictions: buildCanonicalRestrictionsPayload(userData.restrictions || {}),
    };

    return createUser(payload);
}

/**
 * Updates an existing team member or the actor's own permitted profile fields.
 * Enforces:
 * - Admins can edit ONLY their own `firstName`, `lastName`, and optional `password`.
 * - Founders editing themselves can edit ONLY `firstName`, `lastName`, and optional `password`.
 * - Founders CANNOT modify, demote, or configure restrictions on the other Founder.
 * - Deprecated `co_founder` role assignment is always rejected.
 *
 * @param {string|number} id - Target user ID.
 * @param {object} patchData - Updated attributes.
 * @param {object} [context={}] - Optional actor & targetUser context.
 * @returns {Promise<object>} Updated mapped user.
 */
export async function updateTeamMember(id, patchData = {}, { actor = getAuthUser(), targetUser = null } = {}) {
    if (!isStudioStaff(actor)) {
        throw new ApiError("You do not have permission to modify user accounts.", 403);
    }

    const target = targetUser || { id };
    const isSelf = isSameUser(actor, target);
    const targetRole = targetUser ? normalizeUserRole(targetUser) : "";

    if (!isFounder(actor) && !isSelf) {
        throw new ApiError("Only Founder accounts can modify other user accounts.", 403);
    }

    if (!isSelf && targetRole === USER_ROLES.FOUNDER) {
        throw new ApiError("Neither Founder can modify, deactivate, demote, restrict, or delete the other Founder.", 403);
    }

    if (isSelf) {
        const selfPayload = {};
        if (patchData.firstName !== undefined || patchData.first_name !== undefined) {
            selfPayload.firstName = patchData.firstName ?? patchData.first_name;
        }
        if (patchData.lastName !== undefined || patchData.last_name !== undefined) {
            selfPayload.lastName = patchData.lastName ?? patchData.last_name;
        }
        if (patchData.password !== undefined && String(patchData.password).trim()) {
            selfPayload.password = patchData.password;
        }
        return updateUser(id, selfPayload);
    }

    const requestedRole = patchData.role !== undefined ? normalizeUserRole(patchData.role) : "";
    if (requestedRole === USER_ROLES.FOUNDER) {
        throw new ApiError("Users cannot be promoted to Founder.", 400);
    }
    if (requestedRole && isDeprecatedCoFounder(requestedRole)) {
        throw new ApiError("The Co-Founder role is deprecated and cannot be assigned.", 400);
    }

    const founderPayload = {
        ...patchData,
    };
    if (patchData.restrictions !== undefined) {
        founderPayload.restrictions = buildCanonicalRestrictionsPayload(patchData.restrictions);
    }

    return updateUser(id, founderPayload);
}

/**
 * Activates an inactive non-Founder team member account.
 * Strictly Founder-only and blocks Founder mutual/self activation changes.
 *
 * @param {string|number} id - User ID.
 * @param {object} [context={}] - Optional actor & targetUser context.
 * @returns {Promise<object>} Updated mapped user with active=true.
 */
export async function activateTeamMember(id, { actor = getAuthUser(), targetUser = null } = {}) {
    if (!isFounder(actor)) {
        throw new ApiError("Only Founder accounts can activate user accounts.", 403);
    }
    const target = targetUser || { id };
    if (isSameUser(actor, target)) {
        throw new ApiError("Founders cannot change activation state on their own account.", 400);
    }
    if (targetUser && normalizeUserRole(targetUser) === USER_ROLES.FOUNDER) {
        throw new ApiError("Neither Founder can modify or activate the other Founder account.", 403);
    }
    return activateUser(id);
}

/**
 * Deactivates an active non-Founder team member account.
 * Strictly Founder-only and blocks deactivating self or the other Founder.
 *
 * @param {string|number} id - User ID.
 * @param {object} [context={}] - Optional actor & targetUser context.
 * @returns {Promise<object>} Updated mapped user with active=false.
 */
export async function deactivateTeamMember(id, { actor = getAuthUser(), targetUser = null } = {}) {
    if (!isFounder(actor)) {
        throw new ApiError("Only Founder accounts can deactivate user accounts.", 403);
    }
    const target = targetUser || { id };
    if (isSameUser(actor, target)) {
        throw new ApiError("Founders cannot deactivate their own account.", 400);
    }
    if (targetUser && normalizeUserRole(targetUser) === USER_ROLES.FOUNDER) {
        throw new ApiError("Neither Founder can modify, deactivate, demote, restrict, or delete the other Founder.", 403);
    }
    return deactivateUser(id);
}

/**
 * Permanently deletes a non-Founder team member account.
 * Strictly Founder-only and blocks deleting self or the other Founder.
 *
 * @param {string|number} id - User ID.
 * @param {object} [context={}] - Optional actor & targetUser context.
 * @returns {Promise<object>} Deletion response payload.
 */
export async function deleteTeamMember(id, { actor = getAuthUser(), targetUser = null } = {}) {
    if (!isFounder(actor)) {
        throw new ApiError("Only Founder accounts can permanently delete team members.", 403);
    }
    const target = targetUser || { id };
    if (isSameUser(actor, target)) {
        throw new ApiError("You cannot permanently delete your own account.", 400);
    }
    if (targetUser && normalizeUserRole(targetUser) === USER_ROLES.FOUNDER) {
        throw new ApiError("Neither Founder can modify, deactivate, demote, restrict, or delete the other Founder.", 403);
    }
    return deleteUser(id);
}
