"use client";

import { useEffect, useId, useMemo, useState } from "react";
import { toast } from "sonner";
import { Download, Info, Loader2 } from "lucide-react";
import {
    Dialog,
    DialogContent,
    DialogHeader,
    DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/common/Button";
import { Label } from "@/components/common/Label";
import { Select } from "@/components/common/Select";
import {
    getClients,
    getClientPortfolioReport,
    getProjects,
    getProjectSummaryReport,
    getReportTypes,
    mapApiProjects,
} from "@/lib/api";
import { getAuthUser, hasPermission } from "@/lib/auth/session";
import "@/assets/styles/components/ReportExportDialog.scss";

const REPORT_TYPE_LABELS = {
    "financial-summary": "Financial Summary Report",
    "project-summary": "Project Summary Report",
    "boq-summary": "BOQ / Material Cost Summary Report",
    "client-portfolio": "Client Portfolio Report",
};

function getPermittedFallbackReportTypes(canViewFinance) {
    return Object.entries(REPORT_TYPE_LABELS)
        .filter(([slug]) => canViewFinance || slug !== "financial-summary")
        .map(([slug, label]) => ({ type: slug, label }));
}

export function ReportExportDialog({
    open,
    onOpenChange,
    reportType = "financial-summary",
    range,
    dateFrom,
    dateTo,
    projects: initialProjects = [],
    onConfirmExport,
}) {
    const authUser = getAuthUser();
    const canExportReports = hasPermission(authUser, "reports.export");
    const canViewReports = hasPermission(authUser, "reports.view");
    const canViewFinance = hasPermission(authUser, "finance.view");
    const canViewClients = hasPermission(authUser, "clients.view");
    const canViewProjects = hasPermission(authUser, "projects.view");

    const clientIdField = useId();
    const projectIdField = useId();
    const reportTypeField = useId();

    const defaultReportType = !canViewFinance && reportType === "financial-summary"
        ? "project-summary"
        : (reportType || (canViewFinance ? "financial-summary" : "project-summary"));

    const [selectedReportType, setSelectedReportType] = useState(defaultReportType);
    const [reportTypes, setReportTypes] = useState(() => getPermittedFallbackReportTypes(canViewFinance));
    const [loadingTypes, setLoadingTypes] = useState(false);

    const [clients, setClients] = useState([]);
    const [projects, setProjects] = useState(initialProjects || []);
    const [selectedClientId, setSelectedClientId] = useState("");
    const [selectedProjectId, setSelectedProjectId] = useState("");
    const [loadingOptions, setLoadingOptions] = useState(false);
    const [isSubmitting, setIsSubmitting] = useState(false);
    const [error, setError] = useState("");

    // Synchronize initial reportType when prop updates
    useEffect(() => {
        if (reportType) {
            if (!canViewFinance && reportType === "financial-summary") {
                setSelectedReportType("project-summary");
            } else {
                setSelectedReportType(reportType);
            }
        }
    }, [reportType, canViewFinance]);

    // Reset or refresh data when modal opens
    useEffect(() => {
        if (!open || !canExportReports) {
            setSelectedClientId("");
            setSelectedProjectId("");
            setError("");
            setIsSubmitting(false);
            return;
        }

        let active = true;
        setLoadingOptions(true);
        setLoadingTypes(true);
        setError("");

        const reportTypesPromise = canViewReports
            ? getReportTypes()
                .then((res) => {
                    const list = Array.isArray(res) ? res : res?.report_types ?? res?.types ?? [];
                    if (list.length > 0) {
                        const seen = new Set();
                        const unique = [];
                        for (const item of list) {
                            const slug = item.type || item.slug || item.id;
                            if (!canViewFinance && slug === "financial-summary") {
                                continue;
                            }
                            if (slug && !seen.has(slug)) {
                                seen.add(slug);
                                unique.push({
                                    type: slug,
                                    label: item.label || REPORT_TYPE_LABELS[slug] || slug.replace(/-/g, " ").toUpperCase(),
                                });
                            }
                        }
                        return unique.length > 0 ? unique : null;
                    }
                    return null;
                })
                .catch(() => null)
            : Promise.resolve(null);

        const clientsPromise = canViewClients
            ? getClients().catch(() => [])
            : canViewReports
                ? getClientPortfolioReport()
                    .then((res) =>
                        (res?.clients || []).map((c) => ({
                            id: c.client_id ?? c.clientId ?? c.id,
                            name: c.client_name ?? c.clientName ?? c.name,
                        })),
                    )
                    .catch(() => [])
                : Promise.resolve([]);

        const projectsPromise =
            initialProjects && initialProjects.length > 0
                ? Promise.resolve(initialProjects)
                : canViewProjects
                    ? getProjects()
                        .then((res) => mapApiProjects(res))
                        .catch(() => [])
                    : canViewReports
                        ? getProjectSummaryReport()
                            .then((res) =>
                                (res?.projects || []).map((p) => ({
                                    id: p.id,
                                    name: p.name,
                                    clientId: p.client_id ?? p.clientId,
                                    clientName: p.client_name ?? p.clientName,
                                })),
                            )
                            .catch(() => [])
                        : Promise.resolve([]);

        Promise.all([clientsPromise, projectsPromise, reportTypesPromise]).then(
            ([clientList, projectList, fetchedTypes]) => {
                if (!active) return;
                const validClients = Array.isArray(clientList)
                    ? clientList
                    : clientList?.data ?? clientList?.results ?? [];
                const validProjects = Array.isArray(projectList)
                    ? projectList
                    : projectList?.data ?? projectList?.results ?? [];

                if (validClients.length > 0) {
                    setClients(validClients);
                } else {
                    const derivedMap = new Map();
                    for (const p of validProjects) {
                        const cId = p.clientId ?? p.client ?? p.client_id;
                        if (cId != null && !derivedMap.has(String(cId))) {
                            derivedMap.set(String(cId), {
                                id: cId,
                                name: p.clientName ?? p.client_name ?? `Client #${cId}`,
                            });
                        }
                    }
                    setClients(Array.from(derivedMap.values()));
                }
                setProjects(validProjects);

                if (fetchedTypes && fetchedTypes.length > 0) {
                    setReportTypes(fetchedTypes);
                    setSelectedReportType((prev) => {
                        if (fetchedTypes.some((t) => t.type === prev)) return prev;
                        if (reportType && fetchedTypes.some((t) => t.type === reportType)) return reportType;
                        return fetchedTypes[0]?.type || prev;
                    });
                } else {
                    const fallbackList = getPermittedFallbackReportTypes(canViewFinance);
                    setReportTypes(fallbackList);
                    setSelectedReportType((prev) => (
                        fallbackList.some((t) => t.type === prev)
                            ? prev
                            : (fallbackList[0]?.type || "project-summary")
                    ));
                }

                setLoadingOptions(false);
                setLoadingTypes(false);
            }
        );

        return () => {
            active = false;
        };
    }, [open, initialProjects, reportType, canExportReports, canViewReports, canViewFinance, canViewClients, canViewProjects]);

    // Filter projects belonging to selected client
    const availableProjects = useMemo(() => {
        if (!selectedClientId) return [];
        return projects.filter(
            (p) => String(p.clientId ?? p.client ?? p.client_id ?? "") === String(selectedClientId)
        );
    }, [projects, selectedClientId]);

    // Handle client selection with cascading project reset
    const handleClientChange = (newClientId) => {
        setSelectedClientId(newClientId);
        setError("");

        // If a previously selected project does not belong to the new client, clear project selection
        if (selectedProjectId) {
            const currentProj = projects.find((p) => String(p.id) === String(selectedProjectId));
            if (
                !currentProj ||
                String(currentProj.clientId ?? currentProj.client ?? currentProj.client_id ?? "") !== String(newClientId)
            ) {
                setSelectedProjectId("");
            }
        }
    };

    const handleProjectChange = (newProjectId) => {
        setSelectedProjectId(newProjectId);
        setError("");
    };

    const selectedClientObj = useMemo(
        () => clients.find((c) => String(c.id) === String(selectedClientId)),
        [clients, selectedClientId]
    );

    const selectedProjectObj = useMemo(
        () => availableProjects.find((p) => String(p.id) === String(selectedProjectId)),
        [availableProjects, selectedProjectId]
    );

    const activeReportObj = useMemo(
        () => reportTypes.find((t) => t.type === selectedReportType),
        [reportTypes, selectedReportType]
    );
    const reportLabel = activeReportObj?.label || REPORT_TYPE_LABELS[selectedReportType] || selectedReportType.replace(/-/g, " ").toUpperCase();

    const handleSubmit = async (e) => {
        e.preventDefault();
        if (isSubmitting) return;

        if (!canExportReports) {
            const msg = "You do not have permission to export report PDFs.";
            setError(msg);
            toast.error("Permission denied", { description: msg });
            return;
        }

        if (selectedReportType === "financial-summary" && !canViewFinance) {
            const msg = "Financial Summary export requires the finance.view permission.";
            setError(msg);
            toast.error("Permission denied", { description: msg });
            return;
        }

        if (!selectedClientId) {
            setError("Please select a client to export this report.");
            return;
        }

        setIsSubmitting(true);
        setError("");

        try {
            if (onConfirmExport) {
                await onConfirmExport({
                    reportType: selectedReportType,
                    clientId: Number(selectedClientId),
                    projectId: selectedProjectId ? Number(selectedProjectId) : null,
                });
            }
            onOpenChange?.(false);
        } catch (err) {
            const msg = err?.message || "Failed to generate report PDF.";
            setError(msg);
            toast.error("Export failed", { description: msg });
        } finally {
            setIsSubmitting(false);
        }
    };

    return (
        <Dialog open={open} onOpenChange={(val) => { if (!isSubmitting) onOpenChange?.(val); }}>
            <DialogContent className="report-export-dialog__content">
                <DialogHeader>
                    <DialogTitle>Export Report PDF</DialogTitle>
                </DialogHeader>

                <form onSubmit={handleSubmit} className="report-export-dialog__form">
                    {/* Meta info box */}
                    <div className="report-export-dialog__meta-box">
                        <div className="report-export-dialog__meta-item">
                            <span className="report-export-dialog__meta-label">Selected Type:</span>
                            <span className="report-export-dialog__meta-val">{reportLabel}</span>
                        </div>
                        {range && (
                            <div className="report-export-dialog__meta-item">
                                <span className="report-export-dialog__meta-label">Range:</span>
                                <span className="report-export-dialog__meta-val">
                                    {range.toUpperCase()}
                                    {dateFrom && dateTo ? ` (${dateFrom} to ${dateTo})` : ""}
                                </span>
                            </div>
                        )}
                    </div>

                    {error && (
                        <div className="report-export-dialog__error-banner" role="alert">
                            {error}
                        </div>
                    )}

                    {/* Report Type Selection (Dynamic from backend with fallback) */}
                    <div className="report-export-dialog__field">
                        <Label htmlFor={reportTypeField}>
                            Report Type <span aria-hidden="true" style={{ color: "var(--color-danger, #ef4444)" }}>*</span>
                        </Label>
                        <Select
                            id={reportTypeField}
                            data-testid="report-type-select"
                            value={selectedReportType}
                            onChange={(e) => {
                                setSelectedReportType(e.target.value);
                                setError("");
                            }}
                            disabled={isSubmitting || loadingTypes}
                            required
                        >
                            {loadingTypes && reportTypes.length === 0 ? (
                                <option value="">Loading report types...</option>
                            ) : (
                                reportTypes.map((t) => (
                                    <option key={t.type} value={t.type}>
                                        {t.label}
                                    </option>
                                ))
                            )}
                        </Select>
                        <span className="report-export-dialog__field-help">
                            Select the target analytical report to export as a formatted PDF.
                        </span>
                    </div>

                    {/* Client Selection (Mandatory) */}
                    <div className="report-export-dialog__field">
                        <Label htmlFor={clientIdField}>
                            Client <span aria-hidden="true" style={{ color: "var(--color-danger, #ef4444)" }}>*</span>
                        </Label>
                        <Select
                            id={clientIdField}
                            value={selectedClientId}
                            onChange={(e) => handleClientChange(e.target.value)}
                            disabled={isSubmitting || loadingOptions}
                            required
                        >
                            <option value="">
                                {loadingOptions ? "Loading clients..." : "Select a client..."}
                            </option>
                            {clients.map((c) => (
                                <option key={c.id} value={c.id}>
                                    {c.name || c.company || `Client #${c.id}`}
                                </option>
                            ))}
                        </Select>
                        <span className="report-export-dialog__field-help">
                            Select the client whose data will be included in the PDF.
                        </span>
                    </div>

                    {/* Project Selection (Optional) */}
                    <div className="report-export-dialog__field">
                        <Label htmlFor={projectIdField}>
                            Project <span className="report-export-dialog__field-help">(Optional)</span>
                        </Label>
                        <Select
                            id={projectIdField}
                            value={selectedProjectId}
                            onChange={(e) => handleProjectChange(e.target.value)}
                            disabled={isSubmitting || loadingOptions || !selectedClientId}
                        >
                            <option value="">All Projects for this Client</option>
                            {availableProjects.map((p) => (
                                <option key={p.id} value={p.id}>
                                    {p.name || `Project #${p.id}`}
                                </option>
                            ))}
                        </Select>
                        <span className="report-export-dialog__field-help">
                            Leave as &quot;All Projects&quot; to aggregate across all eligible projects for this client.
                        </span>
                    </div>

                    {/* Scope Preview Box */}
                    <div className="report-export-dialog__scope-preview">
                        <div className="report-export-dialog__scope-header">
                            <Info className="report-export-dialog__scope-icon" />
                            <span>Export Scope Preview</span>
                        </div>
                        <div className="report-export-dialog__scope-desc">
                            {!selectedClientId ? (
                                <span>Please select a client above to preview and define the PDF scope.</span>
                            ) : selectedProjectId ? (
                                <span>
                                    PDF will be generated exclusively for project{" "}
                                    <span className="report-export-dialog__scope-target">
                                        &quot;{selectedProjectObj?.name || `Project #${selectedProjectId}`}&quot;
                                    </span>{" "}
                                    (Client: {selectedClientObj?.name || selectedClientObj?.company || `Client #${selectedClientId}`}).
                                    {selectedReportType === "financial-summary" && dateFrom && dateTo
                                        ? ` Includes invoices, expenses, and payments from ${dateFrom} to ${dateTo}.`
                                        : ""}
                                </span>
                            ) : (
                                <span>
                                    PDF will consolidate data across all active projects{" "}
                                    ({availableProjects.length} project{availableProjects.length === 1 ? "" : "s"} found) for client{" "}
                                    <span className="report-export-dialog__scope-target">
                                        &quot;{selectedClientObj?.name || selectedClientObj?.company || `Client #${selectedClientId}`}&quot;
                                    </span>.
                                    {selectedReportType === "financial-summary" && dateFrom && dateTo
                                        ? ` Includes client-wide transactions from ${dateFrom} to ${dateTo}.`
                                        : ""}
                                </span>
                            )}
                        </div>
                    </div>

                    {/* Action buttons */}
                    <div className="report-export-dialog__actions">
                        <Button
                            type="button"
                            variant="outline"
                            onClick={() => onOpenChange?.(false)}
                            disabled={isSubmitting}
                        >
                            Cancel
                        </Button>
                        <Button
                            type="submit"
                            disabled={!selectedClientId || isSubmitting || loadingOptions}
                        >
                            {isSubmitting ? (
                                <Loader2 className="animate-spin" style={{ width: "1rem", height: "1rem", marginRight: "0.5rem" }} />
                            ) : (
                                <Download style={{ width: "1rem", height: "1rem", marginRight: "0.5rem" }} />
                            )}
                            {isSubmitting ? "Exporting PDF..." : "Export PDF"}
                        </Button>
                    </div>
                </form>
            </DialogContent>
        </Dialog>
    );
}

export default ReportExportDialog;
