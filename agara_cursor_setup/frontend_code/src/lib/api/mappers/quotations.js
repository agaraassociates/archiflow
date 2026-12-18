/**
 * Normalizes live quotations from Django /api/quotations/ endpoints
 * for QuotationsPage, QuotationDetailPage, and BOQ integration.
 */

export function mapApiQuotationVersion(raw) {
    if (!raw) return null;
    const versionNumber = Number(raw.versionNumber ?? raw.version ?? 1);
    const amount = Number(raw.grandTotal ?? raw.grand_total ?? raw.amount ?? 0);
    const revisionNotes = raw.revisionNotes || raw.revision_notes || raw.changes || `Version ${versionNumber}`;

    const lineItems = Array.isArray(raw.lineItems)
        ? raw.lineItems
        : Array.isArray(raw.line_items)
            ? raw.line_items
            : [];

    return {
        id: raw.id,
        quotationId: raw.quotation ?? raw.quotationId ?? null,
        version: versionNumber,
        versionNumber,
        revisionNotes,
        changes: revisionNotes,
        discount: Number(raw.discount ?? 0),
        subtotal: Number(raw.subtotal ?? 0),
        taxAmount: Number(raw.taxAmount ?? raw.tax_amount ?? 0),
        grandTotal: amount,
        amount,
        isCurrent: Boolean(raw.isCurrent ?? raw.is_current ?? false),
        isSuperseded: Boolean(raw.isSuperseded ?? raw.is_superseded ?? false),
        isFrozen: Boolean(raw.isFrozen ?? raw.is_frozen ?? false),
        pdfSecureUrl: raw.pdfSecureUrl || raw.pdf_secure_url || "",
        lineItems: lineItems.map((line) => ({
            id: line.id,
            source: line.source || "manual",
            boqItemId: line.boqItem ?? line.boq_item ?? null,
            description: line.description || "",
            quantity: Number(line.quantity ?? 1),
            unit: line.unit || "item",
            rate: Number(line.rate ?? line.amount ?? 0),
            amount: Number(line.amount ?? 0),
            createdAt: line.createdAt || line.created_at || "",
        })),
        createdAt: raw.createdAt || raw.created_at || "",
        updatedAt: raw.updatedAt || raw.updated_at || "",
    };
}

export function mapApiQuotation(raw) {
    if (!raw) return null;

    const project = raw.project || {};
    const projectId = raw.projectId ?? raw.project_id ?? project.id ?? null;
    const projectName = raw.projectName || raw.project_name || project.name || "Project";
    const clientId = raw.clientId ?? raw.client_id ?? project.clientId ?? project.client_id ?? null;
    const clientName = raw.clientName || raw.client_name || project.clientName || (project.client?.company || project.client?.name) || "Client";

    let versions = [];
    if (Array.isArray(raw.versions)) {
        versions = raw.versions.map((v) => ({
            version: Number(v.version ?? v.versionNumber ?? 1),
            amount: Number(v.amount ?? v.grandTotal ?? 0),
            changes: v.changes || v.revisionNotes || `Version ${v.version ?? 1}`,
            createdAt: v.createdAt || (v.created_at ? v.created_at.slice(0, 10) : ""),
        }));
    }

    let items = [];
    if (Array.isArray(raw.items)) {
        items = raw.items.map((i) => ({
            id: i.id,
            source: i.source || "manual",
            boqItemId: i.boqItem ?? i.boq_item ?? null,
            description: i.description || "",
            quantity: Number(i.quantity ?? 1),
            unit: i.unit || "item",
            rate: Number(i.rate ?? i.amount ?? 0),
            amount: Number(i.amount ?? 0),
        }));
    } else if (raw.currentVersion?.lineItems) {
        items = raw.currentVersion.lineItems.map((line) => ({
            id: line.id,
            source: line.source || "manual",
            boqItemId: line.boqItem ?? line.boq_item ?? null,
            description: line.description || "",
            quantity: Number(line.quantity ?? 1),
            unit: line.unit || "item",
            rate: Number(line.rate ?? line.amount ?? 0),
            amount: Number(line.amount ?? 0),
        }));
    }

    const rawVersion = raw.currentVersion || raw.current_version;
    const currentVersion = rawVersion ? mapApiQuotationVersion(rawVersion) : null;
    const amount = Number(raw.amount ?? currentVersion?.grandTotal ?? 0);

    return {
        id: raw.id,
        projectId,
        projectName,
        clientId,
        clientName,
        title: raw.title || "Untitled Quotation",
        status: (raw.status || "draft").toLowerCase(),
        validUntil: raw.validUntil || raw.valid_until || "",
        amount,
        taxRate: Number(raw.taxRate ?? raw.tax_rate ?? 0),
        versions,
        items,
        currentVersion,
        isDeleted: Boolean(raw.isDeleted ?? raw.is_deleted ?? false),
        deletedAt: raw.deletedAt || raw.deleted_at || null,
        deletedBy: raw.deletedBy ?? raw.deleted_by ?? null,
        createdAt: raw.createdAt || raw.created_at || "",
        updatedAt: raw.updatedAt || raw.updated_at || "",
    };
}

export function mapApiQuotations(raw) {
    if (!raw) return [];
    const list = Array.isArray(raw)
        ? raw
        : Array.isArray(raw?.data)
            ? raw.data
            : Array.isArray(raw?.results)
                ? raw.results
                : [];
    return list.map(mapApiQuotation).filter(Boolean);
}

export function mapQuotationToApi(data) {
    if (!data) return {};
    const rawTaxRate = data.taxRate ?? data.tax_rate;
    const payload = {
        title: String(data.title || "").trim(),
        tax_rate: rawTaxRate != null && rawTaxRate !== "" ? Number(rawTaxRate) : 0,
    };

    if (data.projectId != null) {
        payload.project_id = Number(data.projectId);
    }
    if (data.validUntil) {
        payload.valid_until = data.validUntil;
    }
    if (Array.isArray(data.items)) {
        payload.items = data.items.map((item) => ({
            description: String(item.description || "").trim(),
            amount: Number(item.amount || 0),
        }));
    }
    if (Array.isArray(data.boq_item_ids)) {
        payload.boq_item_ids = data.boq_item_ids.map(Number);
    }
    if (data.discount != null) {
        payload.discount = Number(data.discount);
    }
    if (data.revisionNotes) {
        payload.revision_notes = String(data.revisionNotes).trim();
    }
    return payload;
}
