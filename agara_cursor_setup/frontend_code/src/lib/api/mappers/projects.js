/**
 * Normalizes live projects from GET /api/projects/ and GET /api/projects/<id>/
 * for ProjectsPage, ProjectDetailPage, and related live components.
 */
export function mapApiProject(raw) {
    if (!raw) return null;
    const meta = raw.construction_metadata || {};
    const client = raw.client || {};

    const serviceTypes = Array.isArray(raw.serviceTypes)
        ? raw.serviceTypes
        : Array.isArray(meta.serviceTypes)
            ? meta.serviceTypes
            : [];

    const constructionDetails = (raw.constructionDetails && typeof raw.constructionDetails === "object" && Object.keys(raw.constructionDetails).length > 0)
        ? raw.constructionDetails
        : (meta.constructionDetails && typeof meta.constructionDetails === "object" && Object.keys(meta.constructionDetails).length > 0)
            ? meta.constructionDetails
            : null;

    const location = raw.location || meta.location || "";
    const city = raw.city || meta.city || client.city || "";

    const startDate = raw.startDate || meta.startDate || (raw.createdAt ? raw.createdAt.slice(0, 10) : raw.created_at ? raw.created_at.slice(0, 10) : "");
    const expectedCompletion = raw.expectedCompletion || meta.expectedCompletion || raw.expectedDate || meta.expectedDate || "";
    const expectedDate = raw.expectedDate || meta.expectedDate || expectedCompletion;

    const team = Array.isArray(raw.team)
        ? raw.team
        : Array.isArray(meta.team)
            ? meta.team
            : [];

    const budget = raw.budget != null
        ? Number(raw.budget)
        : (meta.budget != null
            ? Number(meta.budget)
            : (raw.expectedTotalBudget != null ? Number(raw.expectedTotalBudget) : (meta.expectedTotalBudget != null ? Number(meta.expectedTotalBudget) : null)));
    const expectedTotalBudget = raw.expectedTotalBudget != null
        ? Number(raw.expectedTotalBudget)
        : (meta.expectedTotalBudget != null ? Number(meta.expectedTotalBudget) : budget);
    const spent = Number(raw.spent ?? meta.spent ?? (raw.expense_total ? Number(raw.expense_total) : 0));
    const profit = Number(raw.profit ?? meta.profit ?? 0);

    const progress = Math.max(0, Math.min(100, Number(raw.progress ?? raw.progress_percent ?? 0)));

    const createdAt = raw.createdAt || raw.created_at || "";
    const updatedAt = raw.updatedAt || raw.updated_at || "";

    let completedAt = raw.completedAt || raw.completed_at || null;
    if (!completedAt && (raw.status === "completed" || meta.status === "completed")) {
        completedAt = updatedAt || createdAt || null;
    }
    if (completedAt && typeof completedAt === "string" && completedAt.includes("T")) {
        completedAt = completedAt.slice(0, 10);
    }

    const isDeleted = Boolean(raw.isDeleted ?? raw.is_deleted ?? false);
    let deletedAt = raw.deletedAt ?? raw.deleted_at ?? null;
    if (deletedAt && typeof deletedAt === "string" && deletedAt.includes("T")) {
        deletedAt = deletedAt.slice(0, 10);
    }
    const deletedBy = raw.deletedBy || raw.deleted_by || "";

    return {
        ...raw,
        id: raw.id,
        name: raw.name || "Untitled Project",
        description: raw.description || meta.description || "",
        status: raw.status || "planning",
        type: raw.type || raw.projectType || "residential",
        projectType: raw.projectType || raw.type || "residential",
        clientName: raw.clientName || client.name || raw.client_name || "Unknown Client",
        clientId: raw.clientId ?? client.id ?? raw.client_id ?? null,
        location,
        city,
        serviceTypes,
        constructionDetails,
        startDate,
        expectedCompletion,
        expectedDate,
        team,
        budget,
        expectedTotalBudget,
        spent,
        profit,
        progress,
        roomsPlanned: raw.roomsPlanned || meta.roomsPlanned || (raw.type === "residential" ? 8 : 6),
        materials: Array.isArray(raw.materials) ? raw.materials : [],
        createdAt,
        updatedAt,
        completedAt,
        isDeleted,
        deletedAt,
        deletedBy,
    };
}

export function mapApiProjects(payload) {
    const list = Array.isArray(payload)
        ? payload
        : Array.isArray(payload?.data)
            ? payload.data
            : Array.isArray(payload?.results)
                ? payload.results
                : [];
    return list.map(mapApiProject);
}
