import { useEffect, useState, useCallback } from "react";
import { fetchStudioReportsData, exportStudioReportPdf, isValidPdfDownloadUrl } from "@/services/reportsService";
import { ReportsClient } from "@/components/features/reports/reports-client";
import { ReportExportDialog } from "@/components/organisms/report-export-dialog";
import { Button } from "@/components/common/Button";
import { getAuthUser, hasPermission } from "@/lib/auth/session";
import { ShieldAlert } from "lucide-react";
import { toast } from "sonner";
import "@/assets/styles/pages/ReportsPage.scss";

export function ReportsPage({ hideHeader = false }) {
    const authUser = getAuthUser();
    const canViewReports = hasPermission(authUser, "reports.view");
    const canViewFinance = canViewReports && hasPermission(authUser, "finance.view");
    const canViewMaterials = canViewReports && hasPermission(authUser, "materials.view");
    const canExportReports = canViewReports && hasPermission(authUser, "reports.export");

    const [projects, setProjects] = useState([]);
    const [revenueChart, setRevenueChart] = useState([]);
    const [materialCostByCategory, setMaterialCostByCategory] = useState([]);
    const [sectionErrors, setSectionErrors] = useState({
        projects: null,
        finance: null,
        materials: null,
    });
    const [, setIsOffline] = useState(false);
    const [loading, setLoading] = useState(canViewReports);
    const [error, setError] = useState(null);
    const [reloadToken, setReloadToken] = useState(0);

    // Explicit PDF export scope modal state
    const [exportDialogOpen, setExportDialogOpen] = useState(false);
    const [pendingExportConfig, setPendingExportConfig] = useState(null);

    useEffect(() => {
        if (!canViewReports) {
            setLoading(false);
            return;
        }

        let cancelled = false;
        setLoading(true);
        setError(null);

        fetchStudioReportsData()
            .then((data) => {
                if (cancelled) return;
                setProjects(data.projects || []);
                setRevenueChart(data.revenueChart || []);
                setMaterialCostByCategory(data.materialCostByCategory || []);
                setSectionErrors(data.errors || { projects: null, finance: null, materials: null });
                setIsOffline(Boolean(data.isOffline));
                setLoading(false);
            })
            .catch((err) => {
                if (cancelled) return;
                setError(err?.message || "Failed to load report data.");
                setLoading(false);
            });

        return () => {
            cancelled = true;
        };
    }, [canViewReports, reloadToken]);

    // Initiates export by opening the explicit client/project scope dialog
    const handleExport = useCallback(({ reportType, range }) => {
        if (!canViewReports || !canExportReports) {
            toast.error("Permission denied", {
                description: "You do not have permission to export report PDFs.",
            });
            return;
        }

        const requestedType = reportType || (canViewFinance ? "financial-summary" : "project-summary");
        if (requestedType === "financial-summary" && !canViewFinance) {
            toast.error("Permission denied", {
                description: "Financial Summary export requires the finance.view permission.",
            });
            return;
        }

        let dateFrom = null;
        const now = new Date();
        if (range === "3m") {
            const d = new Date(now);
            d.setMonth(d.getMonth() - 3);
            dateFrom = d.toISOString().slice(0, 10);
        } else if (range === "6m") {
            const d = new Date(now);
            d.setMonth(d.getMonth() - 6);
            dateFrom = d.toISOString().slice(0, 10);
        } else if (range === "1y") {
            const d = new Date(now);
            d.setFullYear(d.getFullYear() - 1);
            dateFrom = d.toISOString().slice(0, 10);
        }
        const dateTo = now.toISOString().slice(0, 10);

        setPendingExportConfig({
            reportType: requestedType,
            range,
            dateFrom,
            dateTo,
        });
        setExportDialogOpen(true);
    }, [canViewReports, canExportReports, canViewFinance]);

    // Executes PDF export once the user explicitly reviews and confirms the scope
    const handleConfirmExport = useCallback(async ({ reportType: dialogReportType, clientId, projectId }) => {
        if (!canViewReports || !canExportReports) {
            throw new Error("You do not have permission to export report PDFs.");
        }
        if (!pendingExportConfig && !dialogReportType) return;
        const reportType =
            dialogReportType ||
            pendingExportConfig?.reportType ||
            (canViewFinance ? "financial-summary" : "project-summary");

        if (reportType === "financial-summary" && !canViewFinance) {
            throw new Error("You do not have permission to export Financial Summary reports.");
        }

        const { dateFrom, dateTo } = pendingExportConfig || {};

        const result = await exportStudioReportPdf({
            reportType,
            clientId,
            projectId: projectId || undefined,
            dateFrom: reportType === "financial-summary" ? dateFrom : undefined,
            dateTo: reportType === "financial-summary" ? dateTo : undefined,
        });

        const pdfUrl = result?.secure_url || result?.secureUrl || "";
        if (!isValidPdfDownloadUrl(pdfUrl)) {
            throw new Error("Report PDF could not be downloaded because the server did not return a valid PDF URL.");
        }

        window.open(pdfUrl, "_blank", "noopener,noreferrer");
        toast.success("Report PDF exported successfully", {
            description: `${result.document_name || "Report"} ready for download.`,
        });
        return result;
    }, [canViewReports, canExportReports, canViewFinance, pendingExportConfig]);

    if (!canViewReports) {
        return (
            <div className="reports-page__access-denied" role="alert" data-testid="reports-access-denied">
                <ShieldAlert className="reports-page__access-denied-icon" />
                <h2 className="reports-page__access-denied-title">Access Restricted</h2>
                <p className="reports-page__access-denied-desc">
                    Studio reports require an authorized studio account with the <code>reports.view</code> permission.
                </p>
            </div>
        );
    }

    if (loading) {
        return <div className="reports-page__loading">Loading reports...</div>;
    }

    if (error && projects.length === 0 && revenueChart.length === 0 && materialCostByCategory.length === 0) {
        return (
            <div
                className="reports-page__loading"
                role="alert"
                data-testid="reports-load-error"
                style={{ color: "var(--color-danger, #ef4444)", flexDirection: "column", gap: "0.75rem" }}
            >
                <p>{error}</p>
                <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => setReloadToken((n) => n + 1)}
                >
                    Retry
                </Button>
            </div>
        );
    }

    return (
        <>
            <ReportsClient
                dashboard={{ revenueChart }}
                projects={projects}
                materialCostByCategory={materialCostByCategory}
                sectionErrors={sectionErrors}
                canViewFinance={canViewFinance}
                canViewMaterials={canViewMaterials}
                canExport={canExportReports}
                onExport={handleExport}
                hideHeader={hideHeader}
            />
            {canExportReports && (
                <ReportExportDialog
                    open={exportDialogOpen}
                    onOpenChange={setExportDialogOpen}
                    reportType={pendingExportConfig?.reportType}
                    range={pendingExportConfig?.range}
                    dateFrom={pendingExportConfig?.dateFrom}
                    dateTo={pendingExportConfig?.dateTo}
                    projects={projects}
                    onConfirmExport={handleConfirmExport}
                />
            )}
        </>
    );
}
