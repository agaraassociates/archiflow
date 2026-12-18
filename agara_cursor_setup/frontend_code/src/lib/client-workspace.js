import { getAllProjects, boqs as storeBoqs } from "@/lib/store/project-store";
import { getQuotationsByClientId } from "@/lib/store/quotation-store";
import { getDrawingsByProjectIds } from "@/lib/store/drawing-store";
import { getClientById } from "@/lib/store/client-store";
export function getProjectsForClient(clientId) {
    return getAllProjects().filter((p) => String(p.clientId) === String(clientId));
}
export function getProjectIdsForClient(clientId) {
    return getProjectsForClient(clientId).map((p) => p.id);
}
export function getClientWorkspaceStats(clientId, clientObj = null) {
    const hasLiveCount = clientObj && typeof clientObj.projectCount === "number" && !isNaN(clientObj.projectCount);
    const projects = hasLiveCount ? [] : getProjectsForClient(clientId);
    const projectIds = projects.map((p) => p.id);
    return {
        projectCount: hasLiveCount ? clientObj.projectCount : projects.length,
        quotationCount: getQuotationsByClientId(clientId).length,
        boqCount: storeBoqs.filter((b) => projectIds.includes(b.projectId)).length,
        drawingCount: getDrawingsByProjectIds(projectIds).length,
    };
}
export function getQuotationsForClient(clientId) {
    return getQuotationsByClientId(clientId);
}
export function getBoqsForClient(clientId) {
    const projectIds = getProjectIdsForClient(clientId);
    return storeBoqs.filter((b) => projectIds.includes(b.projectId));
}
export function getDrawingsForClient(clientId) {
    const projectIds = getProjectIdsForClient(clientId);
    return getDrawingsByProjectIds(projectIds);
}
export function resolveClientLabel(clientId, clientObj) {
    if (clientObj) {
        return clientObj.company ? `${clientObj.name} · ${clientObj.company}` : clientObj.name ?? "Client";
    }
    const client = getClientById(clientId);
    return client?.company ? `${client.name} · ${client.company}` : client?.name ?? "Client";
}
