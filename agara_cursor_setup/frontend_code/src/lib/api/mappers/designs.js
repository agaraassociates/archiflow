/**
 * Mapper for Design / Drawing API responses.
 * Follows the source-of-truth hierarchy: Implemented Frontend -> Required API -> Existing Backend -> SQLite.
 */

/**
 * Maps a raw backend Design object into the frontend-expected shape.
 *
 * @param {Object} raw - Raw backend design object
 * @returns {Object} Normalized design object
 */
export function mapApiDesign(raw = {}) {
    if (!raw) return null;

    const id = raw.id;
    const projectId = raw.projectId ?? raw.project_id ?? (typeof raw.project === "object" && raw.project !== null ? raw.project.id : raw.project);
    const projectName = raw.projectName || raw.project_name || (typeof raw.project === "object" && raw.project !== null ? raw.project.name : null) || (projectId ? `Project #${projectId}` : "Project");
    const name = raw.name || "Untitled Design";
    const type = raw.type || raw.design_type || "floor_plan";
    const status = raw.status || "draft";
    const version = raw.version ?? raw.version_label ?? "v1.0";
    const thumbnail = raw.thumbnail || raw.secureUrl || raw.secure_url || "";
    const fileUrl = raw.fileUrl || raw.secureUrl || raw.secure_url || raw.thumbnail || "";
    const secureUrl = raw.secureUrl || raw.secure_url || raw.fileUrl || "";
    const description = raw.description || "";
    const uploadedBy = raw.uploadedBy || raw.uploaded_by_email || raw.uploaded_by?.email || "Team";

    const updatedRaw = raw.updatedAt || raw.updated_at || raw.createdAt || raw.created_at || "";
    const updatedDate = updatedRaw ? (updatedRaw.includes("T") ? updatedRaw.split("T")[0] : updatedRaw) : "";

    return {
        id,
        projectId,
        projectName,
        name,
        type,
        designType: type,
        status,
        version,
        versionLabel: version,
        thumbnail,
        fileUrl,
        secureUrl,
        description,
        uploadedBy,
        originalFilename: raw.originalFilename || raw.original_filename || "",
        fileType: raw.fileType || raw.file_type || "",
        fileSize: raw.fileSize || raw.file_size || 0,
        resourceType: raw.resourceType || raw.resource_type || "",
        cloudinaryPublicId: raw.cloudinaryPublicId || raw.cloudinary_public_id || "",
        isDeleted: Boolean(raw.isDeleted ?? raw.is_deleted ?? false),
        deletedAt: raw.deletedAt || raw.deleted_at || null,
        deletedBy: raw.deletedBy || raw.deleted_by || "",
        createdAt: raw.createdAt || raw.created_at || "",
        updatedAt: updatedDate,
        rawUpdatedAt: updatedRaw,
        rawCreatedAt: raw.createdAt || raw.created_at || "",
    };
}

/**
 * Normalizes a list or paginated response from the Designs API into an array of mapped designs.
 *
 * @param {Object|Array} payload - Backend response payload
 * @returns {Array} Array of mapped designs
 */
export function mapApiDesigns(payload) {
    if (!payload) return [];
    const list = Array.isArray(payload)
        ? payload
        : Array.isArray(payload.results)
            ? payload.results
            : Array.isArray(payload.data)
                ? payload.data
                : [];
    return list.map(mapApiDesign).filter(Boolean);
}
