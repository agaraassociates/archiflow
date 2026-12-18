const GRADIENTS = [
    "from-stone-300 to-stone-500",
    "from-slate-400 to-slate-600",
    "from-zinc-400 to-zinc-600",
    "from-amber-300 to-amber-500",
    "from-emerald-300 to-emerald-500",
    "from-sky-300 to-sky-500",
    "from-rose-300 to-rose-500",
    "from-indigo-300 to-indigo-500",
    "from-orange-300 to-orange-500",
    "from-teal-300 to-teal-500",
];

export function mapApiCategory(apiCategory) {
    if (!apiCategory) return null;
    return {
        id: apiCategory.id,
        name: apiCategory.name ?? "",
        label: apiCategory.name ?? "",
        isDeleted: Boolean(apiCategory.isDeleted ?? apiCategory.is_deleted ?? false),
        deletedAt: apiCategory.deletedAt ?? apiCategory.deleted_at ?? null,
        deletedBy: apiCategory.deletedBy ?? apiCategory.deleted_by ?? null,
        createdAt: apiCategory.createdAt ?? apiCategory.created_at ?? "",
        updatedAt: apiCategory.updatedAt ?? apiCategory.updated_at ?? "",
    };
}

export function mapApiCategories(data) {
    const list = Array.isArray(data)
        ? data
        : Array.isArray(data?.data)
            ? data.data
            : Array.isArray(data?.results)
                ? data.results
                : [];
    return list.map(mapApiCategory).filter(Boolean);
}

export function mapApiSubcategory(apiSub) {
    if (!apiSub) return null;
    return {
        id: apiSub.id,
        name: apiSub.name ?? "",
        label: apiSub.name ?? "",
        categoryId: apiSub.categoryId ?? apiSub.category_id ?? apiSub.category?.id,
        category: apiSub.category ? mapApiCategory(apiSub.category) : null,
        isDeleted: Boolean(apiSub.isDeleted ?? apiSub.is_deleted ?? false),
        deletedAt: apiSub.deletedAt ?? apiSub.deleted_at ?? null,
        deletedBy: apiSub.deletedBy ?? apiSub.deleted_by ?? null,
        createdAt: apiSub.createdAt ?? apiSub.created_at ?? "",
        updatedAt: apiSub.updatedAt ?? apiSub.updated_at ?? "",
    };
}

export function mapApiSubcategories(data) {
    const list = Array.isArray(data)
        ? data
        : Array.isArray(data?.data)
            ? data.data
            : Array.isArray(data?.results)
                ? data.results
                : [];
    return list.map(mapApiSubcategory).filter(Boolean);
}

export function mapApiMaterial(m) {
    if (!m) return null;
    const catId = m.categoryId ?? m.category_id ?? m.category?.id;
    const catName = typeof m.category === "string" ? m.category : (m.category?.name ?? "");
    const subcatId = m.subcategoryId ?? m.subcategory_id ?? m.subcategory?.id;
    const subcatName = typeof m.subcategory === "string" ? m.subcategory : (m.subcategory?.name ?? "");
    const rateVal = Number(m.currentPrice ?? m.rate ?? 0);
    const gradIndex = ((m.id || 0) + (catId || 0)) % GRADIENTS.length;

    return {
        id: m.id,
        sku: m.sku || `MAT-${String(m.id).padStart(4, "0")}`,
        name: m.name ?? "",
        categoryId: catId,
        categoryName: catName,
        category: catName,
        subcategoryId: subcatId,
        subcategoryName: subcatName,
        subcategory: subcatName,
        brand: m.brand || m.supplier || "Generic",
        manufacturer: m.brand || m.supplier || "Generic",
        supplier: m.supplier || m.brand || "Generic",
        unit: m.unit || "nos",
        currentPrice: rateVal,
        previousPrice: Number(m.previousPrice ?? rateVal),
        rate: rateVal,
        gst: Number(m.gst ?? 18),
        specification: m.specification ?? "",
        imageGradient: m.imageGradient || GRADIENTS[gradIndex],
        availability: m.availability || "in_stock",
        stockQuantity: Number(m.stockQuantity ?? 100),
        leadTimeDays: Number(m.leadTimeDays ?? 7),
        moq: Number(m.moq ?? 1),
        usageCount: Number(m.usageCount ?? 0),
        isFavorite: Boolean(m.isFavorite),
        archived: Boolean(m.isDeleted ?? m.is_deleted ?? m.archived ?? false),
        isDeleted: Boolean(m.isDeleted ?? m.is_deleted ?? false),
        deletedAt: m.deletedAt ?? m.deleted_at ?? null,
        deletedBy: m.deletedBy ?? m.deleted_by ?? null,
        vendors: m.vendors || [
            {
                id: `v-${m.id}`,
                name: m.supplier || m.brand || "Supplier",
                price: rateVal,
                leadTimeDays: 7,
                isPreferred: true,
            },
        ],
        preferredVendorId: m.preferredVendorId || `v-${m.id}`,
        createdAt: m.createdAt ?? m.created_at ?? "",
        updatedAt: m.updatedAt ?? m.updated_at ?? "",
    };
}

export function mapApiMaterials(data) {
    const list = Array.isArray(data)
        ? data
        : Array.isArray(data?.data)
            ? data.data
            : Array.isArray(data?.results)
                ? data.results
                : [];
    return list.map(mapApiMaterial).filter(Boolean);
}

export function mapMaterialToApi(payload) {
    if (!payload) return {};
    const body = {};
    if (payload.name !== undefined) body.name = String(payload.name).trim();
    if (payload.unit !== undefined) body.unit = String(payload.unit).trim();
    if (payload.currentPrice !== undefined) body.rate = Number(payload.currentPrice);
    else if (payload.rate !== undefined) body.rate = Number(payload.rate);

    if (payload.supplier !== undefined) body.supplier = String(payload.supplier).trim();
    else if (payload.brand !== undefined) body.supplier = String(payload.brand).trim();

    if (payload.subcategoryId !== undefined) body.subcategory_id = payload.subcategoryId;
    else if (payload.subcategory_id !== undefined) body.subcategory_id = payload.subcategory_id;

    return body;
}
