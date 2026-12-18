import {
    getInvoices,
    getInvoiceById,
    getProjectInvoices,
    createInvoice as apiCreateInvoice,
    updateInvoice as apiUpdateInvoice,
    deleteInvoice as apiDeleteInvoice,
    getDeletedInvoices,
    restoreInvoice as apiRestoreInvoice,
    permanentDeleteInvoice as apiPermanentDeleteInvoice,
    getExpenses,
    getExpenseById,
    getProjectExpenses,
    createExpense as apiCreateExpense,
    updateExpense as apiUpdateExpense,
    deleteExpense as apiDeleteExpense,
    getDeletedExpenses,
    restoreExpense as apiRestoreExpense,
    permanentDeleteExpense as apiPermanentDeleteExpense,
    getPayments,
    getPaymentById,
    getProjectPayments,
    createPayment as apiCreatePayment,
    updatePayment as apiUpdatePayment,
    deletePayment as apiDeletePayment,
    getDeletedPayments,
    restorePayment as apiRestorePayment,
    permanentDeletePayment as apiPermanentDeletePayment,
    getFinanceSummary,
    getProjectFinanceSummary,
    getProjects,
    ApiError,
} from "@/lib/api";
import { mapApiProjects } from "@/lib/api/mappers/projects";
import { getAuthUser, isClientUser, isFounder } from "@/lib/auth/session";

function assertFounderFinancePermanentDelete(options, entityLabel) {
    const actor = options && Object.prototype.hasOwnProperty.call(options, "actor")
        ? options.actor
        : getAuthUser();
    if (!isFounder(actor)) {
        throw new ApiError(`Only Founder accounts can permanently delete ${entityLabel}.`, 403);
    }
    return actor;
}

/**
 * Service layer for Finance operations.
 * Communicates with Django backend via centralized API facade.
 */

export async function fetchInvoices(params = {}) {
    return getInvoices(params);
}

export async function fetchInvoiceById(id) {
    return getInvoiceById(id);
}

export async function fetchProjectInvoices(projectId) {
    return getProjectInvoices(projectId);
}

export async function createInvoice(projectId, payload) {
    return apiCreateInvoice(projectId, payload);
}

export async function updateInvoice(id, payload) {
    return apiUpdateInvoice(id, payload);
}

export async function deleteInvoice(id) {
    return apiDeleteInvoice(id);
}

export async function deleteInvoiceRecord(id) {
    return apiDeleteInvoice(id);
}

export async function fetchDeletedInvoices(params = {}) {
    return getDeletedInvoices(params);
}

export async function restoreInvoice(id) {
    return apiRestoreInvoice(id);
}

export async function restoreInvoiceRecord(id) {
    return apiRestoreInvoice(id);
}

export async function permanentDeleteInvoice(id, options = {}) {
    const actor = assertFounderFinancePermanentDelete(options, "invoices");
    return apiPermanentDeleteInvoice(id, { actor });
}

export async function permanentDeleteInvoiceRecord(id, options = {}) {
    const actor = assertFounderFinancePermanentDelete(options, "invoices");
    return apiPermanentDeleteInvoice(id, { actor });
}

export async function fetchExpenses(params = {}) {
    return getExpenses(params);
}

export async function fetchExpenseById(id) {
    return getExpenseById(id);
}

export async function fetchProjectExpenses(projectId) {
    return getProjectExpenses(projectId);
}

export async function createExpense(projectId, payload) {
    return apiCreateExpense(projectId, payload);
}

export async function updateExpense(id, payload) {
    return apiUpdateExpense(id, payload);
}

export async function deleteExpense(id) {
    return apiDeleteExpense(id);
}

export async function deleteExpenseRecord(id) {
    return apiDeleteExpense(id);
}

export async function fetchDeletedExpenses(params = {}) {
    return getDeletedExpenses(params);
}

export async function restoreExpense(id) {
    return apiRestoreExpense(id);
}

export async function restoreExpenseRecord(id) {
    return apiRestoreExpense(id);
}

export async function permanentDeleteExpense(id, options = {}) {
    const actor = assertFounderFinancePermanentDelete(options, "expenses");
    return apiPermanentDeleteExpense(id, { actor });
}

export async function permanentDeleteExpenseRecord(id, options = {}) {
    const actor = assertFounderFinancePermanentDelete(options, "expenses");
    return apiPermanentDeleteExpense(id, { actor });
}

export async function fetchPayments(params = {}) {
    return getPayments(params);
}

export async function fetchPaymentById(id) {
    return getPaymentById(id);
}

export async function fetchProjectPayments(projectId) {
    return getProjectPayments(projectId);
}

export async function createPayment(projectId, payload) {
    return apiCreatePayment(projectId, payload);
}

export async function updatePayment(id, payload) {
    return apiUpdatePayment(id, payload);
}

export async function deletePayment(id) {
    return apiDeletePayment(id);
}

export async function deletePaymentRecord(id) {
    return apiDeletePayment(id);
}

export async function fetchDeletedPayments(params = {}) {
    return getDeletedPayments(params);
}

export async function restorePayment(id) {
    return apiRestorePayment(id);
}

export async function restorePaymentRecord(id) {
    return apiRestorePayment(id);
}

export async function permanentDeletePayment(id, options = {}) {
    const actor = assertFounderFinancePermanentDelete(options, "payments");
    return apiPermanentDeletePayment(id, { actor });
}

export async function permanentDeletePaymentRecord(id, options = {}) {
    const actor = assertFounderFinancePermanentDelete(options, "payments");
    return apiPermanentDeletePayment(id, { actor });
}

export async function fetchFinanceSummary() {
    return getFinanceSummary();
}


export async function fetchProjectFinanceSummary(projectId) {
    return getProjectFinanceSummary(projectId);
}

/**
 * Fetches dedicated, client-safe finance data for CLIENT users.
 * Never calls expenses endpoints (which return 403 Forbidden for clients).
 */
export async function fetchClientFinanceData(projectId = null) {
    if (projectId) {
        const [rawProjects, invoices, payments, financeSummary] = await Promise.all([
            getProjects(),
            getProjectInvoices(projectId),
            getProjectPayments(projectId),
            getProjectFinanceSummary(projectId).catch(() => null),
        ]);

        const mappedProjects = mapApiProjects(rawProjects);
        return {
            projects: Array.isArray(mappedProjects) ? mappedProjects : [],
            invoices: Array.isArray(invoices) ? invoices : [],
            expenses: [], // Client never has access to raw internal expenses
            payments: Array.isArray(payments) ? payments : [],
            financeSummary: financeSummary || null,
        };
    }

    const [rawProjects, invoices, payments, financeSummary] = await Promise.all([
        getProjects(),
        getInvoices(),
        getPayments(),
        getFinanceSummary(),
    ]);

    const mappedProjects = mapApiProjects(rawProjects);
    return {
        projects: Array.isArray(mappedProjects) ? mappedProjects : [],
        invoices: Array.isArray(invoices) ? invoices : [],
        expenses: [],
        payments: Array.isArray(payments) ? payments : [],
        financeSummary: financeSummary || null,
    };
}

export async function fetchFinanceDashboardData(projectId = null, options = {}) {
    const isClient = typeof options === "boolean"
        ? options
        : Boolean(options?.isClient ?? isClientUser(getAuthUser()));

    if (isClient) {
        return fetchClientFinanceData(projectId);
    }

    if (projectId) {
        const [rawProjects, invoices, expenses, payments, financeSummary] = await Promise.all([
            getProjects(),
            getProjectInvoices(projectId),
            getProjectExpenses(projectId),
            getProjectPayments(projectId),
            getProjectFinanceSummary(projectId).catch(() => null),
        ]);

        const mappedProjects = mapApiProjects(rawProjects);
        return {
            projects: Array.isArray(mappedProjects) ? mappedProjects : [],
            invoices: Array.isArray(invoices) ? invoices : [],
            expenses: Array.isArray(expenses) ? expenses : [],
            payments: Array.isArray(payments) ? payments : [],
            financeSummary: financeSummary || null,
        };
    }

    const [rawProjects, invoices, expenses, payments, financeSummary] = await Promise.all([
        getProjects(),
        getInvoices(),
        getExpenses(),
        getPayments(),
        getFinanceSummary(),
    ]);

    const mappedProjects = mapApiProjects(rawProjects);
    return {
        projects: Array.isArray(mappedProjects) ? mappedProjects : [],
        invoices: Array.isArray(invoices) ? invoices : [],
        expenses: Array.isArray(expenses) ? expenses : [],
        payments: Array.isArray(payments) ? payments : [],
        financeSummary: financeSummary || null,
    };
}

/**
 * Loads all soft-deleted finance records for the Recycle Bin.
 */
export async function fetchDeletedFinanceData(params = {}) {
    const [deletedInvoices, deletedExpenses, deletedPayments] = await Promise.all([
        getDeletedInvoices(params),
        getDeletedExpenses(params),
        getDeletedPayments(params),
    ]);
    return {
        deletedInvoices: Array.isArray(deletedInvoices) ? deletedInvoices : [],
        deletedExpenses: Array.isArray(deletedExpenses) ? deletedExpenses : [],
        deletedPayments: Array.isArray(deletedPayments) ? deletedPayments : [],
    };
}
