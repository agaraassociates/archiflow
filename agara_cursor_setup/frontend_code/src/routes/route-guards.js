/**
 * Route access control and classification for ArchiFlow.
 * Enforces role-based boundaries between Studio Staff and Client Portal users.
 */

/**
 * Route paths approved for Client users.
 * Clients may only access these routes; all other authenticated routes are studio-only.
 */
export const CLIENT_APPROVED_ROUTES = [
  "/dashboard",
  "/app/projects",
  "/site-progress",
  "/documents",
  "/finance",
  "/client/queries",
  "/settings",
];

/**
 * Studio-only route paths explicitly forbidden for Client users.
 */
export const STUDIO_ONLY_ROUTES = [
  "/app/projects/new",
  "/app/projects/:projectId/designs",
  "/app/projects/:projectId/designs/:folderId",
  "/clients",
  "/clients/:id",
  "/design-studio",
  "/boq",
  "/boq/new",
  "/boq/:id",
  "/quotations",
  "/quotations/:id",
  "/materials",
  "/vendors",
  "/procurement",
  "/approvals",
  "/team",
  "/calendar",
  "/reports",
  "/ai-assistant",
];

/**
 * Determines whether a given pathname is approved for Client role access.
 *
 * @param {string} pathname - Route pathname to evaluate.
 * @returns {boolean} True if client is permitted, false if studio-only.
 */
export function isClientApprovedRoute(pathname) {
  if (!pathname || typeof pathname !== "string") {
    return false;
  }

  // Normalize: remove trailing slashes and normalize case for permission evaluation
  const normalized = (pathname.replace(/\/+$/, "") || "/").toLowerCase();

  // Exact matches for client-approved routes
  if (
    normalized === "/dashboard" ||
    normalized === "/app/projects" ||
    normalized === "/site-progress" ||
    normalized === "/documents" ||
    normalized === "/finance" ||
    normalized === "/client/queries" ||
    normalized === "/settings"
  ) {
    return true;
  }

  // Project detail route: /app/projects/:id
  // Must NOT match:
  // - /app/projects/new
  // - /app/projects/:id/designs
  // - /app/projects/:id/designs/:folderId
  const projectDetailMatch = normalized.match(/^\/app\/projects\/([^/]+)$/);
  if (projectDetailMatch) {
    const idSegment = projectDetailMatch[1];
    if (idSegment !== "new") {
      return true;
    }
  }

  return false;
}

/**
 * Determines whether a given pathname is restricted to Studio Staff.
 *
 * @param {string} pathname - Route pathname to evaluate.
 * @returns {boolean} True if studio-only, false if client-approved.
 */
export function isStudioOnlyRoute(pathname) {
  return !isClientApprovedRoute(pathname);
}

