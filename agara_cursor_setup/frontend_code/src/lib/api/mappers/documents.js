/**
 * Normalizes live documents from Django /api/documents/ endpoints
 * for DocumentsPage, ProjectDocumentsTab, and client views.
 */

export function mapApiDocument(raw) {
    if (!raw) return null;

    const id = raw.id != null ? raw.id : null;
    const name = raw.name || "Untitled Document";
    const type = (raw.type || raw.document_type || "general").toLowerCase();
    const status = (raw.status || "active").toLowerCase();
    const projectId = raw.projectId ?? raw.project_id ?? null;
    const projectName = raw.projectName || raw.project_name || (projectId ? `Project #${projectId}` : "General Portfolio");
    const clientId = raw.clientId ?? raw.client_id ?? null;
    const clientName = raw.clientName || raw.client_name || null;
    const size = raw.size || "—";
    const uploadedBy = raw.uploadedBy || raw.uploaded_by || "—";
    const createdAt = raw.createdAt || raw.created_at || "";

    // Normalize updatedAt: backend returns ISO string (e.g., "2026-09-11T07:48:26.326853Z")
    // UI expects YYYY-MM-DD or formatted date string
    let updatedAt = raw.updatedAt || raw.updated_at || "";
    if (updatedAt && typeof updatedAt === "string" && updatedAt.includes("T")) {
        updatedAt = updatedAt.slice(0, 10);
    }

    const fileUrl = raw.fileUrl || raw.file_url || raw.secureUrl || raw.secure_url || "";
    const originalFilename = raw.originalFilename || raw.original_filename || raw.original_name || "";
    const isInternal = Boolean(raw.isInternal ?? raw.is_internal ?? true);
    const isDeleted = Boolean(raw.isDeleted ?? raw.is_deleted ?? false);
    let deletedAt = raw.deletedAt ?? raw.deleted_at ?? null;
    if (deletedAt && typeof deletedAt === "string" && deletedAt.includes("T")) {
        deletedAt = deletedAt.slice(0, 10);
    }
    const deletedBy = raw.deletedBy || raw.deleted_by || "";
    const fileAvailable = raw.fileAvailable !== undefined ? Boolean(raw.fileAvailable) : Boolean(fileUrl);

    return {
        id,
        name,
        type,
        documentType: type,
        status,
        projectId,
        projectName,
        clientId,
        clientName,
        size,
        uploadedBy,
        createdAt,
        updatedAt,
        fileUrl,
        originalFilename,
        isInternal,
        isDeleted,
        deletedAt,
        deletedBy,
        fileAvailable,
    };
}

export function mapApiDocuments(raw) {
    if (!raw) return [];
    const list = Array.isArray(raw)
        ? raw
        : Array.isArray(raw?.data)
            ? raw.data
            : Array.isArray(raw?.results)
                ? raw.results
                : [];
    return list.map(mapApiDocument).filter(Boolean);
}

export function mapDocumentToApi(payload) {
    if (!payload) return {};
    if (typeof FormData !== "undefined" && payload instanceof FormData) {
        return payload;
    }

    const body = {};
    if (payload.name != null) body.name = String(payload.name).trim();
    if (payload.type != null || payload.documentType != null || payload.document_type != null) {
        body.document_type = String(payload.documentType || payload.document_type || payload.type).toLowerCase();
    }
    if (payload.clientId != null || payload.client_id != null) {
        body.client_id = Number(payload.clientId || payload.client_id);
    }
    if (payload.projectId != null || payload.project_id != null) {
        body.project_id = Number(payload.projectId || payload.project_id);
    }
    if (payload.status != null) {
        const s = String(payload.status).toLowerCase();
        body.status = s === "archived" ? "archived" : "active";
    }
    if (payload.isInternal !== undefined || payload.is_internal !== undefined) {
        const internalVal = payload.isInternal !== undefined ? payload.isInternal : payload.is_internal;
        body.is_internal = Boolean(internalVal === true || internalVal === "true");
    }
    return body;
}
