import { quotations as seedQuotations } from "@/lib/mock/data-seed";
let quotations = [...seedQuotations];
export function getAllQuotations() {
    return quotations;
}
export function getQuotationById(id) {
    return quotations.find((q) => String(q.id) === String(id));
}
export function getQuotationsByProjectId(projectId) {
    return quotations.filter((q) => String(q.projectId) === String(projectId));
}
export function getQuotationsByClientId(clientId) {
    return quotations.filter((q) => String(q.clientId) === String(clientId));
}
export function createQuotation(input, meta) {
    const amount = input.items.reduce((s, i) => s + i.amount, 0);
    const id = `quote-${Date.now()}`;
    const quotation = {
        id,
        projectId: input.projectId,
        projectName: meta.projectName,
        clientId: meta.clientId,
        clientName: meta.clientName,
        title: input.title,
        status: "draft",
        amount,
        validUntil: input.validUntil,
        versions: [{ version: 1, amount, createdAt: new Date().toISOString().split("T")[0], changes: "Initial draft" }],
        items: input.items,
    };
    quotations = [quotation, ...quotations];
    return quotation;
}
export function updateQuotationStatus(id, status) {
    quotations = quotations.map((q) => (String(q.id) === String(id) ? { ...q, status } : q));
    return getQuotationById(id);
}

export function createQuotationVersion(id, payload = {}) {
    const quote = quotations.find((q) => String(q.id) === String(id));
    if (!quote) return null;
    const currentVersions = quote.versions || [];
    const nextVer = (currentVersions.length ? Math.max(...currentVersions.map((v) => v.version)) : 0) + 1;
    const notes = payload.revisionNotes || payload.revision_notes || `Version ${nextVer}`;
    const newVer = {
        version: nextVer,
        amount: quote.amount,
        createdAt: new Date().toISOString().split("T")[0],
        changes: notes,
    };
    quote.versions = [...currentVersions, newVer];
    const items = (payload.copyFromCurrent || payload.copy_from_current)
        ? [...(quote.items || [])]
        : [];
    quote.items = items;
    return {
        id: `ver-${nextVer}-${Date.now()}`,
        version: nextVer,
        versionNumber: nextVer,
        revisionNotes: notes,
        changes: notes,
        amount: quote.amount,
        grandTotal: quote.amount,
        subtotal: quote.amount,
        discount: 0,
        taxAmount: 0,
        isCurrent: true,
        isSuperseded: false,
        isFrozen: false,
        lineItems: items,
        createdAt: newVer.createdAt,
    };
}

export function addLineItem(versionId, item) {
    const amount = Number(item.quantity || 1) * Number(item.rate || 0);
    const newItem = {
        id: `item-${Date.now()}`,
        description: item.description,
        quantity: Number(item.quantity || 1),
        unit: item.unit || "item",
        rate: Number(item.rate || 0),
        amount,
    };
    return newItem;
}

export function updateLineItem(versionId, itemId, patch) {
    return {
        id: itemId,
        description: patch.description,
        quantity: Number(patch.quantity || 1),
        unit: patch.unit || "item",
        rate: Number(patch.rate || 0),
        amount: Number(patch.quantity || 1) * Number(patch.rate || 0),
    };
}

export function deleteLineItem(_versionId, _itemId) {
    return true;
}
