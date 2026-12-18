/**
 * Mapper for BOQ (Bill of Quantities) API responses.
 * Follows the source-of-truth hierarchy: Implemented Frontend -> Required API -> Existing Backend -> SQLite.
 */

/**
 * Maps a raw backend BOQ Item object into the frontend-expected shape.
 * Ensures calculation-safe defaults for gst, labour, margin, and rate
 * so that calculateLineTotal / calculateBoqEstimate never produce NaN.
 *
 * @param {Object} raw - Raw BOQ item from backend API
 * @returns {Object} Normalized BOQ item
 */
export function mapApiBoqItem(raw = {}) {
    if (!raw) return null;

    const quantity = Number(raw.quantity ?? 0);
    const rate = Number(raw.rate ?? raw.material?.currentPrice ?? raw.material?.rate ?? 0);
    const gst = Number(raw.gst ?? raw.material?.gst ?? 0);
    const labour = Number(raw.labour ?? 0);
    const margin = Number(raw.margin ?? 0);
    const amount = Number(raw.amount ?? raw.total ?? (quantity * rate));

    const categoryName = raw.categoryName || raw.category_name || raw.category?.name || "General";
    const room = raw.room || raw.floorAreaName || raw.floor_area_name || raw.category?.floor_area?.name || "General";
    const item = raw.item || raw.material?.name || "Item";
    const sku = raw.sku || (raw.materialId || raw.material_id ? `MAT-${String(raw.materialId || raw.material_id).padStart(4, "0")}` : (raw.material?.sku || ""));
    const tradeId = raw.tradeId || raw.trade || categoryName.toLowerCase().replace(/[^a-z0-9]+/g, "_") || "miscellaneous";

    return {
        id: raw.id,
        category: raw.category,
        categoryId: raw.categoryId ?? raw.category_id ?? (typeof raw.category === "object" ? raw.category?.id : raw.category),
        categoryName,
        room,
        item,
        sku,
        material: raw.material || null,
        materialId: raw.materialId ?? raw.material_id ?? raw.material?.id,
        quantity,
        unit: raw.unit || raw.material?.unit || "unit",
        rate,
        gst,
        labour,
        margin,
        tradeId,
        amount,
        total: amount,
        createdAt: raw.createdAt || raw.created_at || "",
        updatedAt: raw.updatedAt || raw.updated_at || "",
    };
}

/**
 * Maps a raw backend BOQ object into the frontend-expected shape.
 *
 * @param {Object} raw - Raw BOQ object from backend API
 * @returns {Object} Normalized BOQ object
 */
export function mapApiBoq(raw = {}) {
    if (!raw) return null;

    const items = Array.isArray(raw.items)
        ? raw.items.map(mapApiBoqItem).filter(Boolean)
        : [];

    const id = raw.id;
    const projectId = raw.projectId ?? raw.project_id ?? raw.project?.id;
    const projectName = raw.projectName || raw.project?.name || (projectId ? `Project #${projectId}` : "Project");
    const projectType = raw.projectType || raw.project_type || "";
    const title = raw.title || `BOQ #${id} — ${projectName}`;
    const total = Number(raw.total ?? raw.grandTotal ?? 0);
    const grandTotal = Number(raw.grandTotal ?? raw.total ?? 0);
    const createdDate = raw.createdAt || raw.created_at || "";
    const updatedDate = raw.updatedAt || raw.updated_at || "";

    return {
        id,
        projectId,
        projectName,
        projectType,
        title,
        total,
        grandTotal,
        items,
        itemsCount: raw.itemsCount ?? raw.items_count ?? items.length,
        takeoffSnapshot: raw.takeoffSnapshot || raw.takeoff_snapshot || null,
        isDeleted: Boolean(raw.isDeleted ?? raw.is_deleted),
        deletedAt: raw.deletedAt || raw.deleted_at || null,
        deletedBy: raw.deletedBy ?? raw.deleted_by ?? null,
        createdAt: createdDate ? createdDate.split("T")[0] : "",
        updatedAt: updatedDate ? updatedDate.split("T")[0] : "",
        rawCreatedAt: createdDate,
        rawUpdatedAt: updatedDate,
    };
}

/**
 * Normalizes a list/paginated response from the BOQ API into an array of mapped BOQs.
 *
 * @param {Object|Array} payload - Backend response payload
 * @returns {Array} Array of mapped BOQs
 */
export function mapApiBoqs(payload) {
    if (!payload) return [];
    const list = Array.isArray(payload)
        ? payload
        : Array.isArray(payload.data)
            ? payload.data
            : Array.isArray(payload.results)
                ? payload.results
                : [];
    return list.map(mapApiBoq).filter(Boolean);
}
