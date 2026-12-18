import { createQuotationRecord } from "@/services/quotationsService";
import { getProjectByIdFromStore } from "@/lib/store/project-store";
import { calculateBoqEstimate, groupEstimateByTrade } from "@/lib/boq/estimate-calculator";
import { ApiError, getProjects } from "@/lib/api";
import { getAuthUser, hasPermission } from "@/lib/auth/session";

async function resolveNumericProjectId(inputProjectId, projectName) {
    if (inputProjectId && /^\d+$/.test(String(inputProjectId))) {
        return Number(inputProjectId);
    }
    try {
        const res = await getProjects();
        const list = Array.isArray(res) ? res : res?.data ?? res?.results ?? [];
        if (inputProjectId) {
            const normSlug = String(inputProjectId).replace(/^proj-/, "").replace(/[-_]/g, " ").toLowerCase();
            const matched = list.find((p) => {
                if (String(p.id) === String(inputProjectId)) return true;
                const pName = (p.name || "").toLowerCase();
                return pName.includes(normSlug) || normSlug.includes(pName);
            });
            if (matched?.id && /^\d+$/.test(String(matched.id))) {
                return Number(matched.id);
            }
        }
        if (projectName) {
            const pNorm = String(projectName).toLowerCase();
            const matched = list.find((p) => (p.name || "").toLowerCase().includes(pNorm));
            if (matched?.id && /^\d+$/.test(String(matched.id))) {
                return Number(matched.id);
            }
        }
        if (list.length > 0 && /^\d+$/.test(String(list[0].id))) {
            return Number(list[0].id);
        }
    } catch {
        // Fallback
    }
    return 1;
}

export async function generateQuotationFromBoq(boq, strategy = "by_trade", options = {}) {
    const actor = options && Object.prototype.hasOwnProperty.call(options, "actor")
        ? options.actor
        : getAuthUser();
    if (!hasPermission(actor, "quotations.create")) {
        throw new ApiError("You do not have permission to create quotations.", 403);
    }
    const project = getProjectByIdFromStore(boq.projectId);
    const estimate = calculateBoqEstimate(boq.items || []);
    let items;
    if (strategy === "single") {
        items = [{ description: boq.title || "BOQ Estimate", amount: Math.round(estimate.grandTotal) }];
    }
    else if (strategy === "by_room") {
        const byRoom = {};
        (boq.items || []).forEach((line) => {
            const room = line.room || "General";
            const lineTotal = calculateBoqEstimate([line]).grandTotal;
            byRoom[room] = (byRoom[room] ?? 0) + lineTotal;
        });
        items = Object.entries(byRoom).map(([room, amount]) => ({
            description: room,
            amount: Math.round(amount),
        }));
    }
    else {
        const byTrade = groupEstimateByTrade(boq.items || []);
        const tradeLabels = {
            civil_construction: "Civil & Structure",
            interior: "Interior Finishes",
            architectural: "Architectural",
            doors_windows: "Doors & Windows",
            modular_kitchen: "Kitchen & Wardrobes",
            electrical: "Electrical",
            plumbing: "Plumbing & Sanitary",
            hvac: "HVAC",
            fire_safety: "Fire Safety",
            furniture: "Furniture",
            smart_home: "Smart Home",
            landscape: "Landscape",
            miscellaneous: "Miscellaneous",
        };
        items = Object.entries(byTrade).map(([trade, amount]) => ({
            description: tradeLabels[trade] ?? trade.replace(/_/g, " "),
            amount: Math.round(amount),
        }));
    }

    if (!items || items.length === 0) {
        items = [{ description: boq.title || "BOQ Estimate", amount: Math.round(estimate.grandTotal) || 0 }];
    }

    const validUntil = new Date();
    validUntil.setMonth(validUntil.getMonth() + 1);

    const numericProjectId = await resolveNumericProjectId(boq.projectId, project?.name);

    return createQuotationRecord({
        projectId: numericProjectId,
        title: `Estimate — ${boq.title || "BOQ"}`,
        validUntil: validUntil.toISOString().split("T")[0],
        tax_rate: 0,
        items,
    }, {
        projectName: project?.name || boq.projectName || "Project",
        clientId: project?.clientId || boq.clientId,
        clientName: project?.clientName || boq.clientName,
    }, { actor });
}
