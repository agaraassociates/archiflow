import {
    ApiError,
    getInvoices,
    getExpenses,
    getMaterials,
    getFinancialSummaryReport,
    getProjectSummaryReport,
    getBoqSummaryReport,
    getReportTypes,
    generateReportPdf,
    buildRevenueChart,
    mapReportProjects,
    mapMaterialCostByCategory,
} from "@/lib/api";
import { getAuthUser, hasAnyPermission, hasPermission } from "@/lib/auth/session";

const MAX_MATERIAL_PAGES = 50;

export function isValidPdfDownloadUrl(url) {
    if (typeof url !== "string") return false;
    const trimmed = url.trim();
    if (!trimmed) return false;
    try {
        const parsed = new URL(trimmed);
        return parsed.protocol === "http:" || parsed.protocol === "https:";
    } catch {
        return false;
    }
}

async function fetchAllMaterialsForReports() {
    const firstPage = await getMaterials({ page: 1 });
    const allItems = [...(firstPage?.items ?? firstPage?.data ?? firstPage?.results ?? [])];
    let nextUrl = firstPage?.next || null;
    let page = 2;

    while (nextUrl && page <= MAX_MATERIAL_PAGES) {
        const nextPage = await getMaterials({ page });
        const pageItems = nextPage?.items ?? nextPage?.data ?? nextPage?.results ?? [];
        if (pageItems.length === 0) break;
        allItems.push(...pageItems);
        nextUrl = nextPage?.next || null;
        page += 1;
    }

    return allItems;
}

/**
 * Service orchestrating data retrieval and normalization for studio reports:
 * - Projects: GET /api/reports/project-summary/ (requires reports.view)
 * - Finance: GET /api/reports/financial-summary/, /api/reports/boq-summary/,
 *   /api/invoices/, /api/expenses/ (gated on reports.view + finance.view)
 * - Materials: GET /api/materials/ (gated on reports.view + materials.view)
 *
 * Preserves backend calculation rules, enforces canonical permissions before issuing
 * category requests, avoids fabricated data fallbacks, and surfaces API errors clearly.
 */
export async function fetchStudioReportsData(filters = {}, options = {}) {
    const actor = options && Object.prototype.hasOwnProperty.call(options, "actor")
        ? options.actor
        : getAuthUser();

    const canViewReports = hasPermission(actor, "reports.view");
    if (!canViewReports) {
        throw new ApiError("You do not have permission to view reports.", 403);
    }

    const canViewFinance = hasPermission(actor, "finance.view");
    const canViewMaterials = hasPermission(actor, "materials.view");

    const settled = await Promise.allSettled([
        getProjectSummaryReport(filters),
        canViewFinance ? getFinancialSummaryReport(filters) : Promise.resolve(null),
        canViewFinance ? getBoqSummaryReport(filters) : Promise.resolve(null),
        canViewFinance ? getInvoices(filters) : Promise.resolve(null),
        canViewFinance ? getExpenses(filters) : Promise.resolve(null),
        canViewMaterials ? fetchAllMaterialsForReports() : Promise.resolve(null),
    ]);

    const [
        projectSummaryResult,
        financialSummaryResult,
        boqSummaryResult,
        invoicesResult,
        expensesResult,
        materialsResult,
    ] = settled;

    const projectsFailed = projectSummaryResult.status === "rejected";
    const financialSummaryFailed = canViewFinance && financialSummaryResult.status === "rejected";

    // Fail loudly when core summary endpoints fail instead of returning fabricated zeros
    if (projectsFailed && (!canViewFinance || financialSummaryFailed)) {
        throw new Error(
            projectSummaryResult.reason?.message ||
            financialSummaryResult.reason?.message ||
            "Failed to load report data from the server.",
        );
    }

    const projectSummaryData = projectSummaryResult.status === "fulfilled" ? projectSummaryResult.value : null;
    const financialSummaryData = canViewFinance && financialSummaryResult.status === "fulfilled"
        ? financialSummaryResult.value
        : null;
    const boqSummaryData = canViewFinance && boqSummaryResult.status === "fulfilled"
        ? boqSummaryResult.value
        : null;

    // 1. Projects - combine authoritative project summary and (if permitted) finance + BOQ totals
    const projectSummaryList = projectSummaryData?.projects || [];
    const financeProjects = canViewFinance ? (financialSummaryData?.projects || []) : [];
    const boqProjects = canViewFinance ? (boqSummaryData?.projects || []) : [];

    const boqByProjectId = new Map();
    for (const bp of boqProjects) {
        const pId = bp.projectId ?? bp.project_id ?? bp.id;
        if (pId != null) boqByProjectId.set(Number(pId), bp);
    }

    const finByProjectId = new Map();
    for (const fp of financeProjects) {
        const pId = fp.project_id ?? fp.projectId ?? fp.id;
        if (pId != null) finByProjectId.set(Number(pId), fp);
    }

    const allProjectIds = new Set([
        ...projectSummaryList.map((p) => Number(p.id ?? p.project_id)),
        ...financeProjects.map((p) => Number(p.project_id ?? p.id)),
        ...boqProjects.map((p) => Number(p.projectId ?? p.project_id)),
    ]);

    const mergedProjects = [];
    for (const pid of allProjectIds) {
        if (!Number.isFinite(pid)) continue;
        const proj = projectSummaryList.find((p) => Number(p.id ?? p.project_id) === pid);
        const fin = finByProjectId.get(pid);
        const boq = boqByProjectId.get(pid);

        const name = proj?.name || fin?.project_name || boq?.projectName || `Project #${pid}`;
        const clientId = proj?.client_id ?? fin?.client_id ?? boq?.clientId;
        const clientName = proj?.client_name || fin?.client_name || boq?.clientName || "";

        const rawBudget = canViewFinance
            ? (boq?.boqTotal ?? boq?.boq_total ?? fin?.invoice_total ?? null)
            : null;
        const budget = rawBudget !== null && rawBudget !== undefined ? Number(rawBudget) : null;

        const profit = canViewFinance && fin && fin.paid_amount != null && fin.expense_total != null
            ? Number(fin.paid_amount) - Number(fin.expense_total)
            : null;

        mergedProjects.push({
            id: pid,
            name,
            clientId,
            clientName,
            status: proj?.status ?? null,
            progressPercent: proj?.progress_percent ?? null,
            milestoneSummary: proj?.milestone_summary ?? null,
            budget,
            profit,
        });
    }

    const projects = mapReportProjects(mergedProjects.length > 0 ? mergedProjects : projectSummaryList);

    // 2. Timeline chart - only build when finance.view is granted and timeline feeds succeed
    const invoicesFailed = canViewFinance && invoicesResult.status === "rejected";
    const expensesFailed = canViewFinance && expensesResult.status === "rejected";
    const financeErrorMessage = canViewFinance
        ? (
            (financialSummaryFailed && financialSummaryResult.reason?.message) ||
            (invoicesFailed && invoicesResult.reason?.message) ||
            (expensesFailed && expensesResult.reason?.message) ||
            null
        )
        : null;

    let revenueChart = [];
    if (canViewFinance && !invoicesFailed && !expensesFailed) {
        const rawInvoices = invoicesResult.status === "fulfilled" && invoicesResult.value
            ? (Array.isArray(invoicesResult.value) ? invoicesResult.value : (invoicesResult.value.data ?? invoicesResult.value.results ?? []))
            : [];
        const rawExpenses = expensesResult.status === "fulfilled" && expensesResult.value
            ? (Array.isArray(expensesResult.value) ? expensesResult.value : (expensesResult.value.data ?? expensesResult.value.results ?? []))
            : [];
        revenueChart = buildRevenueChart(rawInvoices, rawExpenses);
    }

    // 3. Materials / BOQ Category costs - only compute when materials.view is granted
    let materialCostByCategory = [];
    let materialsErrorMessage = null;
    if (canViewMaterials) {
        const pricedBoqCategories = canViewFinance
            ? boqProjects
                .flatMap((p) => p.categories || [])
                .filter((cat) => cat.total !== undefined && cat.total !== null)
            : [];

        if (pricedBoqCategories.length > 0) {
            materialCostByCategory = mapMaterialCostByCategory(pricedBoqCategories);
        } else if (materialsResult.status === "fulfilled" && Array.isArray(materialsResult.value)) {
            materialCostByCategory = mapMaterialCostByCategory(materialsResult.value);
        } else if (materialsResult.status === "rejected") {
            materialsErrorMessage = materialsResult.reason?.message || "Failed to load material cost data.";
        }
    }

    return {
        projects,
        revenueChart,
        materialCostByCategory,
        isOffline: false,
        permissions: {
            canViewReports,
            canViewFinance,
            canViewMaterials,
        },
        errors: {
            projects: projectsFailed ? (projectSummaryResult.reason?.message || "Failed to load project summary.") : null,
            finance: financeErrorMessage,
            materials: materialsErrorMessage,
        },
        summary: {
            finance: financialSummaryData?.summary || null,
            projects: projectSummaryData?.summary || null,
            boq: boqSummaryData?.summary || null,
        },
    };
}

/**
 * Triggers backend PDF generation for a specified report type and client/project context.
 * Enforces `reports.export` (and `finance.view` for `financial-summary`) and validates returned PDF URLs.
 */
export async function exportStudioReportPdf({
    reportType = "financial-summary",
    clientId,
    projectId,
    status,
    dateFrom,
    dateTo,
    actor: actorOverride,
} = {}) {
    const actor = actorOverride !== undefined ? actorOverride : getAuthUser();

    if (!hasPermission(actor, "reports.export")) {
        throw new ApiError("You do not have permission to export report PDFs.", 403);
    }

    if (reportType === "financial-summary" && !hasPermission(actor, "finance.view")) {
        throw new ApiError("You do not have permission to export Financial Summary reports.", 403);
    }

    if (!clientId) {
        throw new Error("A valid client must be selected to generate a report PDF.");
    }

    const payload = {
        clientId,
        projectId: projectId ?? undefined,
        status: status ?? undefined,
        dateFrom: dateFrom ?? undefined,
        dateTo: dateTo ?? undefined,
    };

    const result = await generateReportPdf(reportType, payload);
    const pdfUrl = result?.secure_url || result?.secureUrl || result?.pdf_url || result?.url || "";
    if (!isValidPdfDownloadUrl(pdfUrl)) {
        throw new Error("Report PDF could not be downloaded because the server did not return a valid PDF URL.");
    }

    return {
        ...result,
        secure_url: pdfUrl,
    };
}

/**
 * Fetches dynamic report type definitions from the reporting engine.
 */
export async function fetchReportTypes(options = {}) {
    const actor = options && Object.prototype.hasOwnProperty.call(options, "actor")
        ? options.actor
        : getAuthUser();
    if (!hasAnyPermission(actor, ["reports.view", "reports.export"])) {
        throw new ApiError("You do not have permission to view report types.", 403);
    }
    return await getReportTypes();
}
