/**
 * Canonical 56-Permission RBAC Catalog & Role Authorization Helpers.
 *
 * Matches backend `Agara/apps/core/permissions.py::CANONICAL_PERMISSIONS`
 * across all 15 functional modules. Strict boolean `true` in `user.restrictions`
 * is required to grant an Admin permission.
 */

export const USER_ROLES = Object.freeze({
    FOUNDER: "founder",
    ADMIN: "admin",
    CLIENT: "client",
});

export const DEPRECATED_ROLES = Object.freeze([
    "co_founder",
    "cofounder",
]);

/**
 * Authoritative 15-module, 56-permission catalog matching backend CANONICAL_PERMISSIONS.
 */
export const CANONICAL_PERMISSION_GROUPS = Object.freeze([
    Object.freeze({
        id: "projects",
        label: "Projects",
        permissions: Object.freeze([
            Object.freeze({ key: "projects.view", label: "View Projects", description: "View project lists, details, and summaries" }),
            Object.freeze({ key: "projects.create", label: "Create Projects", description: "Create new studio projects" }),
            Object.freeze({ key: "projects.update", label: "Update Projects", description: "Edit project details, stages, and status" }),
            Object.freeze({ key: "projects.delete", label: "Delete Projects", description: "Soft-delete projects to the recycle bin" }),
            Object.freeze({ key: "projects.restore", label: "Restore Projects", description: "Restore soft-deleted projects" }),
        ]),
    }),
    Object.freeze({
        id: "queries",
        label: "Client Queries",
        permissions: Object.freeze([
            Object.freeze({ key: "queries.view", label: "View Queries", description: "View client queries and comment threads" }),
            Object.freeze({ key: "queries.manage", label: "Manage Queries", description: "Respond to, update, and close client queries" }),
        ]),
    }),
    Object.freeze({
        id: "site_progress",
        label: "Site Progress",
        permissions: Object.freeze([
            Object.freeze({ key: "site_progress.view", label: "View Site Progress", description: "View progress metrics, milestones, tasks, issues, and daily logs" }),
            Object.freeze({ key: "site_progress.manage", label: "Manage Site Progress", description: "Create and update progress, milestones, tasks, issues, and daily logs" }),
        ]),
    }),
    Object.freeze({
        id: "clients",
        label: "Clients & Portal",
        permissions: Object.freeze([
            Object.freeze({ key: "clients.view", label: "View Clients", description: "View CRM clients and client details" }),
            Object.freeze({ key: "clients.create", label: "Create Clients", description: "Create new CRM client records" }),
            Object.freeze({ key: "clients.update", label: "Update Clients", description: "Edit client profiles and CRM details" }),
            Object.freeze({ key: "clients.delete", label: "Delete Clients", description: "Soft-delete client records" }),
            Object.freeze({ key: "clients.restore", label: "Restore Clients", description: "Restore soft-deleted client records" }),
            Object.freeze({ key: "clients.manage_portal", label: "Manage Client Portal", description: "Create and manage client portal credentials" }),
        ]),
    }),
    Object.freeze({
        id: "communications",
        label: "Client Communications",
        permissions: Object.freeze([
            Object.freeze({ key: "communications.view", label: "View Communications", description: "View logged client communications" }),
            Object.freeze({ key: "communications.create", label: "Log Communications", description: "Record new client communication entries" }),
        ]),
    }),
    Object.freeze({
        id: "finance",
        label: "Finance",
        permissions: Object.freeze([
            Object.freeze({ key: "finance.view", label: "View Finance", description: "View invoices, expenses, payments, and financial summaries" }),
            Object.freeze({ key: "finance.create", label: "Create Finance Records", description: "Create invoices, expenses, and payments" }),
            Object.freeze({ key: "finance.update", label: "Update Finance Records", description: "Edit invoices, expenses, and payments" }),
            Object.freeze({ key: "finance.delete", label: "Delete Finance Records", description: "Soft-delete financial records" }),
            Object.freeze({ key: "finance.restore", label: "Restore Finance Records", description: "Restore soft-deleted financial records" }),
        ]),
    }),
    Object.freeze({
        id: "boq",
        label: "BOQ",
        permissions: Object.freeze([
            Object.freeze({ key: "boq.view", label: "View BOQ", description: "View bills of quantities, areas, categories, and items" }),
            Object.freeze({ key: "boq.create", label: "Create BOQ", description: "Create new bills of quantities and BOQ entries" }),
            Object.freeze({ key: "boq.update", label: "Update BOQ", description: "Edit BOQ structures and line items" }),
            Object.freeze({ key: "boq.delete", label: "Delete BOQ", description: "Soft-delete BOQ records" }),
            Object.freeze({ key: "boq.restore", label: "Restore BOQ", description: "Restore soft-deleted BOQ records" }),
        ]),
    }),
    Object.freeze({
        id: "quotations",
        label: "Quotations",
        permissions: Object.freeze([
            Object.freeze({ key: "quotations.view", label: "View Quotations", description: "View quotations, versions, and line items" }),
            Object.freeze({ key: "quotations.create", label: "Create Quotations", description: "Create new quotations and versions" }),
            Object.freeze({ key: "quotations.update", label: "Update Quotations", description: "Edit draft quotations and line items" }),
            Object.freeze({ key: "quotations.delete", label: "Delete Quotations", description: "Soft-delete quotations" }),
            Object.freeze({ key: "quotations.restore", label: "Restore Quotations", description: "Restore soft-deleted quotations" }),
            Object.freeze({ key: "quotations.freeze", label: "Freeze Quotation Versions", description: "Lock quotation versions against further edits" }),
            Object.freeze({ key: "quotations.generate_pdf", label: "Generate Quotation PDFs", description: "Generate and download quotation PDF documents" }),
        ]),
    }),
    Object.freeze({
        id: "materials",
        label: "Materials",
        permissions: Object.freeze([
            Object.freeze({ key: "materials.view", label: "View Materials", description: "View material catalog, categories, and subcategories" }),
            Object.freeze({ key: "materials.create", label: "Create Materials", description: "Add materials and catalog categories" }),
            Object.freeze({ key: "materials.update", label: "Update Materials", description: "Edit materials and catalog entries" }),
            Object.freeze({ key: "materials.delete", label: "Delete Materials", description: "Soft-delete material catalog records" }),
            Object.freeze({ key: "materials.restore", label: "Restore Materials", description: "Restore soft-deleted materials and categories" }),
        ]),
    }),
    Object.freeze({
        id: "designs",
        label: "Designs",
        permissions: Object.freeze([
            Object.freeze({ key: "designs.view", label: "View Designs", description: "View design drawings and folders" }),
            Object.freeze({ key: "designs.upload", label: "Upload Designs", description: "Upload new design drawings" }),
            Object.freeze({ key: "designs.update", label: "Update Designs", description: "Edit design metadata and approvals" }),
            Object.freeze({ key: "designs.delete", label: "Delete Designs", description: "Soft-delete design files" }),
            Object.freeze({ key: "designs.restore", label: "Restore Designs", description: "Restore soft-deleted design files" }),
        ]),
    }),
    Object.freeze({
        id: "documents",
        label: "Documents",
        permissions: Object.freeze([
            Object.freeze({ key: "documents.view", label: "View Documents", description: "View project and studio documents" }),
            Object.freeze({ key: "documents.upload", label: "Upload Documents", description: "Upload new documents" }),
            Object.freeze({ key: "documents.update", label: "Update Documents", description: "Edit and replace document records" }),
            Object.freeze({ key: "documents.delete", label: "Delete Documents", description: "Soft-delete documents" }),
            Object.freeze({ key: "documents.restore", label: "Restore Documents", description: "Restore soft-deleted documents" }),
        ]),
    }),
    Object.freeze({
        id: "calendar",
        label: "Calendar",
        permissions: Object.freeze([
            Object.freeze({ key: "calendar.view", label: "View Calendar", description: "View studio calendar events and milestones" }),
            Object.freeze({ key: "calendar.manage", label: "Manage Calendar", description: "Create, update, and delete calendar events and milestones" }),
        ]),
    }),
    Object.freeze({
        id: "reports",
        label: "Reports & Dashboard",
        permissions: Object.freeze([
            Object.freeze({ key: "reports.view", label: "View Reports", description: "Access studio analytical reports" }),
            Object.freeze({ key: "reports.export", label: "Export Reports", description: "Generate and export report PDFs" }),
        ]),
    }),
    Object.freeze({
        id: "settings",
        label: "Settings",
        permissions: Object.freeze([
            Object.freeze({ key: "settings.view", label: "View Settings", description: "View studio profile and configuration settings" }),
            Object.freeze({ key: "settings.update", label: "Update Settings", description: "Modify studio name, email, and contact settings" }),
        ]),
    }),
    Object.freeze({
        id: "users",
        label: "User Directory",
        permissions: Object.freeze([
            Object.freeze({ key: "users.view", label: "View User Directory", description: "Read-only access to view Admin and Client accounts" }),
        ]),
    }),
]);

export const CANONICAL_PERMISSION_KEYS = Object.freeze(
    CANONICAL_PERMISSION_GROUPS.flatMap((group) =>
        group.permissions.map((perm) => perm.key),
    ),
);

export const CANONICAL_PERMISSION_SET = new Set(CANONICAL_PERMISSION_KEYS);

export const CANONICAL_PERMISSION_MAP = Object.freeze(
    Object.fromEntries(
        CANONICAL_PERMISSION_GROUPS.flatMap((group) =>
            group.permissions.map((perm) => [perm.key, perm]),
        ),
    ),
);

/**
 * Checks whether a key belongs to the 56-permission canonical catalog.
 *
 * @param {string} key
 * @returns {boolean}
 */
export function isCanonicalPermissionKey(key) {
    return typeof key === "string" && CANONICAL_PERMISSION_SET.has(key);
}

/**
 * Normalizes a user role string from a user object or raw role value.
 * Never infers roles from names, emails, or staff/superuser flags.
 *
 * @param {object|string|null|undefined} userOrRole
 * @returns {string}
 */
export function normalizeUserRole(userOrRole) {
    if (!userOrRole) {
        return "";
    }

    const raw = typeof userOrRole === "string"
        ? userOrRole
        : (typeof userOrRole === "object" ? (userOrRole.rawRole || userOrRole.role || "") : "");

    if (typeof raw !== "string") {
        return "";
    }

    return raw
        .toLowerCase()
        .trim()
        .replace(/[\s-]+/g, "_");
}

/**
 * Determines whether a user object represents an active account.
 * Fails closed when `isActive`/`is_active` is explicitly false or non-boolean.
 *
 * @param {object|null|undefined} user
 * @returns {boolean}
 */
export function isUserActive(user) {
    if (!user || typeof user !== "object" || Array.isArray(user)) {
        return false;
    }

    if (Object.prototype.hasOwnProperty.call(user, "isActive")) {
        return user.isActive === true;
    }

    if (Object.prototype.hasOwnProperty.call(user, "is_active")) {
        return user.is_active === true;
    }

    return true;
}

/**
 * Checks whether a user holds the deprecated CO_FOUNDER role.
 *
 * @param {object|string|null|undefined} userOrRole
 * @returns {boolean}
 */
export function isDeprecatedCoFounder(userOrRole) {
    const role = normalizeUserRole(userOrRole);
    return DEPRECATED_ROLES.includes(role);
}

/**
 * Checks whether a user is an active Founder.
 * Only inspects `role`/`rawRole` and active state.
 *
 * @param {object|null|undefined} user
 * @returns {boolean}
 */
export function isFounder(user) {
    return isUserActive(user) && normalizeUserRole(user) === USER_ROLES.FOUNDER;
}

/**
 * Checks whether a user is an active Admin.
 *
 * @param {object|null|undefined} user
 * @returns {boolean}
 */
export function isAdmin(user) {
    return isUserActive(user) && normalizeUserRole(user) === USER_ROLES.ADMIN;
}

/**
 * Checks whether a user is a Client Portal user.
 *
 * @param {object|null|undefined} user
 * @returns {boolean}
 */
export function isClientUser(user) {
    if (!user || typeof user !== "object" || Array.isArray(user)) {
        return false;
    }
    return normalizeUserRole(user) === USER_ROLES.CLIENT;
}

/**
 * Checks whether a user is internal active Studio Staff (Founder or Admin).
 * Strictly excludes Client, deprecated Co-Founder, inactive, and unknown roles.
 * Does NOT fall back to `isStaff`.
 *
 * @param {object|null|undefined} user
 * @returns {boolean}
 */
export function isStudioStaff(user) {
    return isFounder(user) || isAdmin(user);
}

/**
 * Normalizes a backend `restrictions` payload to a plain dict containing only
 * canonical keys with strict boolean values. Unknown keys and non-boolean
 * values (e.g. `"true"`, `1`, `null`) are discarded cleanly.
 *
 * @param {unknown} rawRestrictions
 * @returns {Record<string, boolean>}
 */
export function normalizeRestrictions(rawRestrictions) {
    if (!rawRestrictions || typeof rawRestrictions !== "object" || Array.isArray(rawRestrictions)) {
        return {};
    }

    const normalized = {};
    for (const [key, value] of Object.entries(rawRestrictions)) {
        if (isCanonicalPermissionKey(key) && typeof value === "boolean") {
            normalized[key] = value;
        }
    }
    return normalized;
}

/**
 * Evaluates whether `user` holds a single canonical permission key.
 * - Fails closed on missing/unknown permission keys, inactive users, clients,
 *   deprecated CO_FOUNDER accounts, or malformed restriction values.
 * - Active Founders hold Founder-level authority across all canonical permissions.
 * - Active Admins require strict boolean `true` in `user.restrictions[permissionKey]`.
 *
 * @param {object|null|undefined} user
 * @param {string} permissionKey
 * @returns {boolean}
 */
export function hasPermission(user, permissionKey) {
    if (!isCanonicalPermissionKey(permissionKey)) {
        return false;
    }

    if (isFounder(user)) {
        return true;
    }

    if (!isAdmin(user)) {
        return false;
    }

    const restrictions = user?.restrictions;
    if (!restrictions || typeof restrictions !== "object" || Array.isArray(restrictions)) {
        return false;
    }

    return Object.prototype.hasOwnProperty.call(restrictions, permissionKey)
        && restrictions[permissionKey] === true;
}

/**
 * Evaluates whether `user` holds at least one of the specified canonical permissions.
 * Fails closed on empty or invalid permission lists.
 *
 * @param {object|null|undefined} user
 * @param {string[]|string} permissionKeys
 * @returns {boolean}
 */
export function hasAnyPermission(user, permissionKeys) {
    const keys = typeof permissionKeys === "string" ? [permissionKeys] : permissionKeys;
    if (!Array.isArray(keys) || keys.length === 0) {
        return false;
    }
    return keys.some((key) => hasPermission(user, key));
}

/**
 * Evaluates whether `user` holds all of the specified canonical permissions.
 * Fails closed on empty or invalid permission lists.
 *
 * @param {object|null|undefined} user
 * @param {string[]} permissionKeys
 * @returns {boolean}
 */
export function hasAllPermissions(user, permissionKeys) {
    if (!Array.isArray(permissionKeys) || permissionKeys.length === 0) {
        return false;
    }
    return permissionKeys.every((key) => hasPermission(user, key));
}
