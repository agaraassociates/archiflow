import { purchaseOrders } from "@/lib/mock/data-seed";
import { getApprovalsByProjectId } from "@/lib/store/approval-store";
import {
    getProjectInvoices as getProjectInvoicesFromApi,
    getProjectPayments as getProjectPaymentsFromApi,
    getProjectActivities as getProjectActivitiesFromApi,
    getClientCommunications,
    getSitePhotos,
} from "@/lib/api";
import { fetchDocumentsForProject } from "@/services/documentsService";

export { getProjectMaterials } from "@/lib/project-modules.server";
export function getProjectPurchaseOrders(projectId) {
    return purchaseOrders.filter((po) => po.projectId === projectId);
}
export async function getProjectInvoices(projectId) {
    return getProjectInvoicesFromApi(projectId);
}
export async function getProjectPayments(projectId) {
    return getProjectPaymentsFromApi(projectId);
}
export async function getProjectDocuments(projectId) {
    return fetchDocumentsForProject(projectId);
}
export function getProjectApprovals(projectId) {
    return getApprovalsByProjectId(projectId);
}
export async function getProjectActivities(projectId) {
    return getProjectActivitiesFromApi(projectId);
}
export async function getProjectSitePhotos(projectId) {
    return getSitePhotos(projectId);
}
export async function getCommunicationsForClient(clientId) {
    return getClientCommunications(clientId);
}
