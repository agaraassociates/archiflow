import { BUILDING_SUMMARY_FIELD_IDS, findTakeoffField, getTakeoffTemplate, } from "@/lib/boq/takeoff-templates";
import { buildLineItemFromMaterial, } from "@/lib/boq/material-mapping";
const ROOM_FIELD_MAP = [
    { qtyKey: "flooringQty", fieldId: "vitrified_tiles", label: "Flooring" },
    { qtyKey: "paintQty", fieldId: "internal_paint", label: "Wall Paint" },
    { qtyKey: "falseCeilingQty", fieldId: "false_ceiling", label: "False Ceiling" },
    { qtyKey: "wallTilesQty", fieldId: "wall_tiles", label: "Wall Tiles" },
];
function linesFromQuantities(projectType, quantities, materialOverrides, catalog, rateOverrides = {}, itemOverrides = {}, unitOverrides = {}) {
    const lines = [];
    const template = getTakeoffTemplate(projectType);
    template.sections.forEach((section) => {
        section.fields.forEach((field) => {
            if (BUILDING_SUMMARY_FIELD_IDS.has(field.id))
                return;
            const qty = Number(quantities[field.id]) || 0;
            if (qty <= 0)
                return;
            const material = catalog.findMaterialForField(field, materialOverrides[field.id]);
            const customRate = rateOverrides[field.id];
            const customItem = itemOverrides[field.id];
            const customUnit = unitOverrides[field.id];

            const resolvedRate = (customRate !== undefined && customRate !== null && customRate !== "")
                ? Math.max(0, Number(customRate))
                : (material ? Number(material.currentPrice) || 0 : 0);

            const resolvedUnit = customUnit || field.unit;
            const resolvedItem = customItem || field.label;

            if (!material) {
                lines.push({
                    id: `bl-${field.id}`,
                    room: "General",
                    item: resolvedItem,
                    quantity: qty,
                    unit: resolvedUnit,
                    rate: resolvedRate,
                    amount: Math.round(qty * resolvedRate * 100) / 100,
                    gst: 0,
                    labour: 0,
                    margin: 0,
                    materialId: null,
                    hasCatalogMatch: false,
                    tradeId: field.categoryId,
                    sectionId: section.id,
                    takeoffFieldId: field.id,
                    source: "takeoff",
                });
                return;
            }

            const line = buildLineItemFromMaterial({
                id: `bl-${field.id}`,
                room: "General",
                field,
                quantity: qty,
                material,
                source: "takeoff",
                takeoffFieldId: field.id,
                itemLabel: material.name,
                rate: resolvedRate,
                unit: resolvedUnit,
            });
            line.amount = Math.round(qty * resolvedRate * 100) / 100;
            lines.push(line);
        });
    });
    return lines;
}
function linesFromRooms(projectType, rooms, materialOverrides, catalog, rateOverrides = {}, itemOverrides = {}, unitOverrides = {}) {
    const lines = [];
    rooms.forEach((room) => {
        if (!room.name.trim())
            return;
        ROOM_FIELD_MAP.forEach(({ qtyKey, fieldId, label }) => {
            const qty = Number(room[qtyKey]) || 0;
            if (qty <= 0)
                return;
            const field = findTakeoffField(projectType, fieldId);
            if (!field)
                return;
            const lineId = `bl-room-${room.id}-${fieldId}`;
            const overrideKey = `room_${room.id}_${fieldId}`;
            const material = catalog.findMaterialForField(field, materialOverrides[overrideKey] ?? materialOverrides[fieldId]);

            const customRate = rateOverrides[lineId] ?? rateOverrides[overrideKey] ?? rateOverrides[fieldId];
            const customUnit = unitOverrides[lineId] ?? unitOverrides[overrideKey];

            const resolvedRate = (customRate !== undefined && customRate !== null && customRate !== "")
                ? Math.max(0, Number(customRate))
                : (material ? Number(material.currentPrice) || 0 : 0);

            if (!material) {
                lines.push({
                    id: lineId,
                    room: `${room.name} (${room.floor})`,
                    item: `${label} — ${room.name}`,
                    quantity: qty,
                    unit: customUnit || field.unit,
                    rate: resolvedRate,
                    amount: Math.round(qty * resolvedRate * 100) / 100,
                    gst: 0,
                    labour: 0,
                    margin: 0,
                    materialId: null,
                    hasCatalogMatch: false,
                    tradeId: field.categoryId,
                    sectionId: field.id.split("_")[0],
                    takeoffFieldId: fieldId,
                    source: "room_schedule",
                });
                return;
            }

            const resolvedUnit = customUnit || (material.unit === "bag" && field.unit === "sqft" ? field.unit : material.unit);

            const line = buildLineItemFromMaterial({
                id: lineId,
                room: `${room.name} (${room.floor})`,
                field,
                quantity: qty,
                material,
                source: "room_schedule",
                takeoffFieldId: fieldId,
                itemLabel: material.name,
                rate: resolvedRate,
                unit: resolvedUnit,
            });
            line.amount = Math.round(qty * resolvedRate * 100) / 100;
            lines.push(line);
        });
    });
    return lines;
}
export function generateBoqLinesFromTakeoff(snapshot = {}, catalog) {
    const quantities = snapshot.quantities || {};
    const materialOverrides = snapshot.materialOverrides || {};
    const rooms = snapshot.rooms || [];
    const rateOverrides = snapshot.rateOverrides || {};
    const itemOverrides = snapshot.itemOverrides || {};
    const unitOverrides = snapshot.unitOverrides || {};
    const fromQuantities = linesFromQuantities(snapshot.projectType, quantities, materialOverrides, catalog, rateOverrides, itemOverrides, unitOverrides);
    const fromRooms = linesFromRooms(snapshot.projectType, rooms, materialOverrides, catalog, rateOverrides, itemOverrides, unitOverrides);
    return [...fromQuantities, ...fromRooms];
}
export function buildTakeoffSnapshot(params) {
    return {
        projectType: params.projectType,
        quantities: params.quantities,
        rooms: params.rooms,
        materialOverrides: params.materialOverrides,
        rateOverrides: params.rateOverrides || {},
        itemOverrides: params.itemOverrides || {},
        unitOverrides: params.unitOverrides || {},
        buildingSummary: {
            plotArea: params.quantities.plot_area ?? 0,
            builtUpArea: params.quantities.built_up_area ?? 0,
            numberOfFloors: params.quantities.number_of_floors ?? 0,
            numberOfRooms: params.quantities.number_of_rooms ?? 0,
            carpetArea: params.quantities.carpet_area ?? 0,
        },
    };
}
