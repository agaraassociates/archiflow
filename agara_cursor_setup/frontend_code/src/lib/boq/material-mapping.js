export const CATEGORY_SLUG_ALIASES = {
    civil_construction: ["civil construction", "civil & structure", "civil", "structure"],
    miscellaneous: ["miscellaneous", "misc", "other", "general"],
    interior: ["interior", "interiors", "interior finishes", "finishes"],
    doors_windows: ["doors & windows", "doors windows", "doors", "windows"],
    architectural: ["architectural", "architecture", "facade"],
    electrical: ["electrical"],
    smart_home: ["smart home", "automation"],
    plumbing: ["plumbing", "plumbing & sanitary", "sanitary"],
    hvac: ["hvac", "air conditioning"],
    fire_safety: ["fire safety", "fire"],
    modular_kitchen: ["modular kitchen", "kitchen & wardrobes", "kitchen", "wardrobes"],
    furniture: ["furniture"],
    landscape: ["landscape", "landscaping"],
};

export const SUBCATEGORY_ALIASES = {
    concrete: ["concrete", "cementitious", "admixture", "cement"],
    structural_components: ["structural components", "tmt bar", "cement", "blocks & bricks", "blocks"],
    reinforcement: ["tmt bar", "reinforcement", "steel"],
    bricks: ["blocks & bricks", "bricks", "blocks"],
    plaster: ["plastering", "plaster"],
    waterproofing: ["waterproofing", "liquid membrane", "crystalline", "bituminous"],
    cement: ["cement"],
    tiles: ["vitrified tiles", "tiles", "tile adhesives"],
    marble: ["marble", "stone", "granite"],
    wooden_flooring: ["floor", "wooden flooring", "wood"],
    vinyl_flooring: ["floor", "vinyl flooring"],
    carpets: ["floor", "carpets"],
    paints: ["paint system", "paints", "paint"],
    decorative_finishes: ["paint system", "decorative", "decor"],
    wallpapers: ["wallpaper", "wallpapers"],
    wall_panels: ["wall panel", "wall panels", "panel"],
    false_ceiling: ["ceiling", "gypsum", "mineral fibre", "grid"],
    lighting: ["lighting", "led", "decorative"],
    wooden_doors: ["door shutters", "wooden doors", "door"],
    flush_doors: ["door shutters", "flush doors", "door"],
    upvc_windows: ["aluminium", "sliding", "upvc windows"],
    aluminium_windows: ["aluminium", "sliding", "aluminium windows"],
    hardware: ["hardware", "handles", "hinges", "locks"],
    cabinets: ["countertop", "furniture", "hardware", "cabinets"],
    kitchen_countertops: ["countertop", "granite", "quartz"],
    laminates: ["laminate", "laminates", "veneer"],
    switches: ["switches", "accessories"],
    wiring: ["wires", "power cable", "conduit"],
    fans: ["air conditioning", "accessories"],
    distribution_board: ["db", "mcb", "panels"],
    sanitary_ware: ["sanitaryware", "sanitary"],
    cp_fittings: ["cp fittings", "tap", "valves"],
    faucets: ["cp fittings", "kitchen sink", "faucets", "tap", "accessories"],
    cpvc: ["pipes", "piping", "pipe fittings", "cpvc"],
    water_supply: ["pipes", "pipe fittings", "piping"],
    drainage: ["drainage", "pipes", "pipe fittings"],
    geysers: ["equipment", "accessories"],
    ventilation: ["accessories", "air conditioning", "ventilation", "diffusers"],
    fire_extinguishers: ["fire safety", "accessories", "site", "detectors"],
    glass: ["curtain wall", "cladding", "interior", "film"],
    boards: ["workstation", "reception", "storage", "furniture", "conference", "boards"],
    security: ["access control", "intrusion", "perimeter", "security"],
    fabrics: ["guest room", "bedroom", "living", "curtains"],
};

function normalizeStr(str) {
    return String(str || "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
}

function resolveDynamicCategoryIds(categories = []) {
    const idsBySlug = new Map();
    const safeCategories = Array.isArray(categories) ? categories : [];

    for (const cat of safeCategories) {
        if (!cat || cat.id == null) continue;
        const normName = normalizeStr(cat.name);
        if (!normName) continue;

        for (const [slug, aliases] of Object.entries(CATEGORY_SLUG_ALIASES)) {
            if (
                normName === normalizeStr(slug) ||
                aliases.some((alias) => {
                    const normAlias = normalizeStr(alias);
                    return normName === normAlias || normName.includes(normAlias) || normAlias.includes(normName);
                })
            ) {
                if (!idsBySlug.has(slug)) {
                    idsBySlug.set(slug, new Set());
                }
                idsBySlug.get(slug).add(cat.id);
                idsBySlug.get(slug).add(String(cat.id));
            }
        }
    }

    return idsBySlug;
}

export function matchesCategory(m, fieldCategoryId, dynamicIdsBySlug = null) {
    if (!fieldCategoryId) return true;
    if (m.categoryId === fieldCategoryId) return true;
    if (/^\d+$/.test(String(fieldCategoryId)) && Number(m.categoryId) === Number(fieldCategoryId)) {
        return true;
    }

    const dynamicIds = dynamicIdsBySlug?.get(fieldCategoryId);
    if (dynamicIds && (dynamicIds.has(m.categoryId) || dynamicIds.has(String(m.categoryId)))) {
        return true;
    }

    const normField = normalizeStr(fieldCategoryId);
    const normCatName = normalizeStr(m.categoryName || m.category);
    if (!normCatName) return false;
    if (normCatName === normField || normCatName.includes(normField) || normField.includes(normCatName)) {
        return true;
    }

    const aliases = CATEGORY_SLUG_ALIASES[fieldCategoryId];
    return Boolean(
        aliases && aliases.some((alias) => {
            const normAlias = normalizeStr(alias);
            return normCatName === normAlias || normCatName.includes(normAlias) || normAlias.includes(normCatName);
        }),
    );
}

export function matchesSubcategory(m, fieldSubcategoryId) {
    if (!fieldSubcategoryId) return true;
    if (m.subcategoryId === fieldSubcategoryId) return true;
    if (/^\d+$/.test(String(fieldSubcategoryId)) && m.subcategoryId === Number(fieldSubcategoryId)) return true;
    const normField = normalizeStr(fieldSubcategoryId);
    const normSubName = normalizeStr(m.subcategoryName || m.subcategory);
    if (!normSubName) return false;
    if (normSubName === normField || normSubName.includes(normField) || normField.includes(normSubName)) {
        return true;
    }
    const aliases = SUBCATEGORY_ALIASES[fieldSubcategoryId];
    if (aliases && aliases.some((a) => {
        const normA = normalizeStr(a);
        return normSubName.includes(normA) || normA.includes(normSubName);
    })) {
        return true;
    }
    return false;
}

export function createMaterialCatalog(catalog = [], categories = []) {
    const safeCatalog = Array.isArray(catalog) ? catalog : [];
    const dynamicIdsBySlug = resolveDynamicCategoryIds(categories);
    const byId = new Map();
    safeCatalog.forEach((m) => {
        if (!m) return;
        byId.set(m.id, m);
        byId.set(String(m.id), m);
        if (/^\d+$/.test(String(m.id))) {
            byId.set(Number(m.id), m);
        }
    });

    function findMaterialForField(field, overrideMaterialId) {
        if (overrideMaterialId != null && overrideMaterialId !== "") {
            const found = byId.get(overrideMaterialId) ||
                          byId.get(String(overrideMaterialId)) ||
                          (/^\d+$/.test(String(overrideMaterialId)) ? byId.get(Number(overrideMaterialId)) : null);
            if (found) return found;
        }
        if (!field) return null;

        // 1. Exact match on both category and subcategory
        if (field.categoryId && field.subcategoryId) {
            const exact = safeCatalog.find((m) => matchesCategory(m, field.categoryId, dynamicIdsBySlug) && matchesSubcategory(m, field.subcategoryId));
            if (exact) return exact;
        }

        // 2. Match on subcategory
        if (field.subcategoryId) {
            const subMatch = safeCatalog.find((m) => matchesSubcategory(m, field.subcategoryId));
            if (subMatch) return subMatch;
        }

        // 3. Fallback to category
        if (field.categoryId) {
            const catMatch = safeCatalog.find((m) => matchesCategory(m, field.categoryId, dynamicIdsBySlug));
            if (catMatch) return catMatch;
        }

        return null;
    }

    function getMaterialsForField(field) {
        if (!field || (!field.categoryId && !field.subcategoryId)) return [];
        if (field.categoryId && field.subcategoryId) {
            const matched = safeCatalog.filter((m) => matchesCategory(m, field.categoryId, dynamicIdsBySlug) && matchesSubcategory(m, field.subcategoryId));
            if (matched.length > 0) return matched;
        }

        if (field.categoryId) {
            const catMatched = safeCatalog.filter((m) => matchesCategory(m, field.categoryId, dynamicIdsBySlug));
            if (catMatched.length > 0) return catMatched;
        }

        return [];
    }

    function getMasterMaterialById(id) {
        if (id == null) return null;
        return byId.get(id) || byId.get(String(id)) || (/^\d+$/.test(String(id)) ? byId.get(Number(id)) : null);
    }

    function refreshLineItemRates(line) {
        if (!line) return line;
        const mId = line.materialId ?? line.material_id;
        if (!mId) return line;
        const material = getMasterMaterialById(mId);
        if (!material) return line;
        return {
            ...line,
            item: material.name,
            rate: Number(material.currentPrice ?? material.rate ?? line.rate ?? 0),
            gst: Number(material.gst ?? 0),
            sku: material.sku,
        };
    }

    return {
        catalog: safeCatalog,
        findMaterialForField,
        getMaterialsForField,
        getMasterMaterialById,
        refreshLineItemRates,
    };
}

export function buildLineItemFromMaterial(params) {
    const { field, quantity, material, source, takeoffFieldId, room, id, itemLabel, rate, unit } = params;
    const finalRate = rate !== undefined && rate !== null && rate !== "" ? Number(rate) : Number(material.currentPrice ?? 0);
    const finalUnit = unit || (material.unit === "bag" && field.unit === "sqft" ? field.unit : material.unit);
    return {
        id,
        room,
        item: itemLabel ?? material.name,
        quantity,
        unit: finalUnit,
        rate: finalRate,
        amount: Math.round(quantity * finalRate * 100) / 100,
        gst: Number(material.gst ?? 0),
        labour: 0,
        margin: 0,
        materialId: material.id,
        hasCatalogMatch: true,
        sku: material.sku,
        tradeId: field.categoryId,
        sectionId: field.id.split("_")[0],
        takeoffFieldId: takeoffFieldId ?? field.id,
        source,
    };
}
