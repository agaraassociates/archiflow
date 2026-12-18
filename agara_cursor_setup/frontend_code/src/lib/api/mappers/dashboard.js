import { isClientApprovedRoute } from "../../../routes/route-guards.js";

export function mapBusinessAlert(alert) {
    if (!alert) {
        return null;
    }
    return {
        id: alert.id,
        type: alert.type,
        title: alert.title,
        description: alert.description,
        projectName: alert.project?.name ?? "",
        dueAt: alert.dueAt,
        severity: alert.severity,
        href: alert.href,
        sourceType: alert.sourceType,
        sourceId: alert.sourceId,
        project: alert.project,
    };
}

export function mapBusinessAlerts(alerts) {
    if (!Array.isArray(alerts)) {
        return [];
    }
    return alerts.map(mapBusinessAlert).filter(Boolean);
}

/**
 * Maps business alerts specifically for Client Portal users:
 * - Excludes internal approvals and administrative workflows.
 * - Allows only client-safe types: deadline, payment, project_status, site_visit, calendar.
 * - Filters out any alerts whose target link is a studio-only route.
 */
export function mapClientBusinessAlerts(alerts) {
    if (!Array.isArray(alerts)) {
        return [];
    }
    const safeTypes = new Set(["deadline", "payment", "project_status", "site_visit", "calendar"]);
    return alerts
        .map(mapBusinessAlert)
        .filter((alert) => {
            if (!alert) return false;
            if (alert.type === "approval" || !safeTypes.has(alert.type)) {
                return false;
            }
            if (alert.href && !isClientApprovedRoute(alert.href)) {
                return false;
            }
            return true;
        });
}

export function mapDashboardKpis(dashboard) {
    const kpis = dashboard?.kpis ?? {};
    return {
        runningProjects: Number(kpis.activeProjects ?? dashboard?.activeProjects ?? 0),
        pendingApprovals: Number(kpis.pendingApprovals ?? 0),
        revenue: Number(kpis.revenue ?? 0),
        executionPercent: Number(kpis.executionPercent ?? 0),
        approvalsPercent: Number(kpis.approvalsPercent ?? 0),
    };
}

/**
 * Maps dashboard KPIs specifically for Client Portal users:
 * - Extracts client-safe fields from backend ClientDashboardSerializer.
 * - Explicitly exposes ZERO revenue, profit, or internal approval metrics.
 */
export function mapClientDashboardKpis(dashboard) {
    const kpis = dashboard?.kpis ?? {};
    const rawBalance = dashboard?.outstandingInvoiceBalance ?? 0;
    return {
        totalProjects: Number(dashboard?.totalProjects ?? 0),
        activeProjects: Number(dashboard?.activeProjects ?? kpis.activeProjects ?? 0),
        completedProjects: Number(dashboard?.completedProjects ?? 0),
        executionPercent: Number(kpis.executionPercent ?? 0),
        pendingInvoiceCount: Number(dashboard?.pendingInvoiceCount ?? 0),
        outstandingInvoiceBalance: Number(rawBalance),
    };
}

export function mapApprovalQueueItem(item) {
    if (!item) {
        return null;
    }
    return {
        id: item.id,
        title: item.title,
        description: item.description ?? "",
        projectName: item.projectName ?? "",
        priority: item.priority ?? "medium",
        actionLabel: item.actionLabel ?? "Review",
        href: item.href ?? "/dashboard",
    };
}

export function mapApprovalQueue(items) {
    if (!Array.isArray(items)) {
        return [];
    }
    return items.map(mapApprovalQueueItem).filter(Boolean);
}

export { mapCompanySettings } from "./settings.js";
