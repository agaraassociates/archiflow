"use client";
import { useMemo, useRef, useState } from "react";
import { toast } from "sonner";
import { AlertTriangle, Download, Loader2, RefreshCw, Upload } from "lucide-react";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Badge } from "@/components/common/Badge";
import { Button } from "@/components/common/Button";
import { Input } from "@/components/common/Input";
import { Label } from "@/components/common/Label";
import { getAuthUser, hasPermission, isClientUser, isStudioStaff } from "@/lib/auth/session";
import {
    confirmMaterialImportRecord,
    downloadMaterialImportTemplateRecord,
    previewMaterialImportRecord,
    validateManualRate,
} from "@/services/materialsService";
import "@/assets/styles/components/MaterialImportDialog.scss";

const MAX_IMPORT_BYTES = 5 * 1024 * 1024;

function triggerBlobDownload(blob, filename) {
    if (typeof URL === "undefined" || typeof URL.createObjectURL !== "function") {
        return;
    }
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = filename || "materials-import-template.xlsx";
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
}

function getActionBadgeVariant(action, hasError) {
    if (hasError || action === "error") return "destructive";
    if (action === "create") return "success";
    if (action === "update") return "warning";
    return "outline";
}

export function MaterialImportDialog({ open, onOpenChange, onImported }) {
    const authUser = getAuthUser();
    const canDownloadTemplate = isStudioStaff(authUser) && !isClientUser(authUser) && (hasPermission(authUser, "materials.view") || hasPermission(authUser, "materials.create"));
    const canCreateMaterials = isStudioStaff(authUser) && !isClientUser(authUser) && hasPermission(authUser, "materials.create");
    const canUpdateMaterials = isStudioStaff(authUser) && !isClientUser(authUser) && hasPermission(authUser, "materials.update");

    const fileInputRef = useRef(null);
    const [selectedFile, setSelectedFile] = useState(null);
    const [previewData, setPreviewData] = useState(null);
    const [rateOverrides, setRateOverrides] = useState({});
    const [downloadingTemplate, setDownloadingTemplate] = useState(false);
    const [previewLoading, setPreviewLoading] = useState(false);
    const [confirming, setConfirming] = useState(false);
    const [errorMessage, setErrorMessage] = useState(null);

    const resetDialogState = () => {
        setSelectedFile(null);
        setPreviewData(null);
        setRateOverrides({});
        setErrorMessage(null);
        if (fileInputRef.current) {
            fileInputRef.current.value = "";
        }
    };

    const handleClose = (nextOpen) => {
        if (confirming || previewLoading) return;
        if (!nextOpen) {
            resetDialogState();
        }
        onOpenChange(nextOpen);
    };

    const handleDownloadTemplate = async () => {
        setErrorMessage(null);
        setDownloadingTemplate(true);
        try {
            const { blob, filename } = await downloadMaterialImportTemplateRecord();
            triggerBlobDownload(blob, filename);
            toast.success("Excel template downloaded");
        } catch (err) {
            const msg = err?.message || "Failed to download Excel template.";
            setErrorMessage(msg);
            toast.error(msg);
        } finally {
            setDownloadingTemplate(false);
        }
    };

    const runPreviewUpload = async (file) => {
        if (!file) return;
        if (!String(file.name || "").toLowerCase().endsWith(".xlsx")) {
            setErrorMessage("Only .xlsx files are supported.");
            setPreviewData(null);
            return;
        }
        if (typeof file.size === "number" && file.size > MAX_IMPORT_BYTES) {
            setErrorMessage("Excel file exceeds the 5 MB limit.");
            setPreviewData(null);
            return;
        }

        setErrorMessage(null);
        setPreviewLoading(true);
        try {
            const data = await previewMaterialImportRecord(file);
            setPreviewData(data);
            setRateOverrides({});
        } catch (err) {
            const msg = err?.message || "Failed to preview Excel workbook.";
            setErrorMessage(msg);
            setPreviewData(null);
            toast.error(msg);
        } finally {
            setPreviewLoading(false);
        }
    };

    const handleFileChange = (e) => {
        const file = e.target.files?.[0] || null;
        setSelectedFile(file);
        setPreviewData(null);
        setRateOverrides({});
        setErrorMessage(null);
        if (file) {
            runPreviewUpload(file);
        }
    };

    const handleRateChange = (rowNumber, nextValue) => {
        setErrorMessage(null);
        setRateOverrides((prev) => ({
            ...prev,
            [String(rowNumber)]: nextValue,
        }));
    };

    const evaluatedRows = useMemo(() => {
        if (!previewData?.rows) return [];
        return previewData.rows.map((row) => {
            const key = String(row.rowNumber);
            const hasOverride = Object.prototype.hasOwnProperty.call(rateOverrides, key);
            const currentRateStr = hasOverride ? rateOverrides[key] : (row.rate ?? "");
            const rateCheck = validateManualRate(currentRateStr);

            const nonRateErrors = { ...(row.errors || {}) };
            delete nonRateErrors.rate;

            if (!rateCheck.valid) {
                nonRateErrors.rate = rateCheck.error;
            }

            let effectiveAction = row.action;
            if (Object.keys(nonRateErrors).length > 0) {
                effectiveAction = "error";
            } else if (row.existingMaterialId) {
                const existingNum = Number(row.existingRate);
                const unitChanged = row.existingUnit != null && row.unit !== row.existingUnit;
                effectiveAction = (rateCheck.value !== existingNum || unitChanged) ? "update" : "unchanged";
            } else if (row.action === "update" || row.action === "unchanged") {
                effectiveAction = row.action;
            } else {
                effectiveAction = "create";
            }

            let permissionError = null;
            if (Object.keys(nonRateErrors).length === 0) {
                const needsCreate = effectiveAction === "create" || row.willCreateCategory || row.willCreateSubcategory;
                const needsUpdate = effectiveAction === "update";
                if (needsCreate && !canCreateMaterials) {
                    permissionError = "Missing materials.create permission.";
                } else if (needsUpdate && !canUpdateMaterials) {
                    permissionError = "Missing materials.update permission.";
                }
            }

            const combinedErrors = permissionError
                ? { ...nonRateErrors, permission: permissionError }
                : nonRateErrors;

            return {
                ...row,
                editedRate: currentRateStr,
                effectiveAction,
                combinedErrors,
                hasRowError: Object.keys(combinedErrors).length > 0,
            };
        });
    }, [previewData, rateOverrides, canCreateMaterials, canUpdateMaterials]);

    const liveSummary = useMemo(() => {
        const createCount = evaluatedRows.filter((r) => !r.hasRowError && r.effectiveAction === "create").length;
        const updateCount = evaluatedRows.filter((r) => !r.hasRowError && r.effectiveAction === "update").length;
        const unchangedCount = evaluatedRows.filter((r) => !r.hasRowError && r.effectiveAction === "unchanged").length;
        const errorCount = evaluatedRows.filter((r) => r.hasRowError).length;
        return {
            totalRows: evaluatedRows.length,
            createCount,
            updateCount,
            unchangedCount,
            errorCount,
            hasBlockingErrors: errorCount > 0,
        };
    }, [evaluatedRows]);

    const handleConfirm = async () => {
        if (!previewData?.previewToken || liveSummary.hasBlockingErrors || confirming) {
            return;
        }
        setErrorMessage(null);
        setConfirming(true);
        try {
            const payloadOverrides = {};
            evaluatedRows.forEach((row) => {
                const key = String(row.rowNumber);
                if (Object.prototype.hasOwnProperty.call(rateOverrides, key)) {
                    payloadOverrides[key] = rateOverrides[key];
                }
            });
            const summary = await confirmMaterialImportRecord(previewData.previewToken, payloadOverrides);
            toast.success(
                `Import completed: ${summary.createdCount} created, ${summary.updatedCount} updated, ${summary.unchangedCount} unchanged`,
            );
            onImported?.(summary);
            resetDialogState();
            onOpenChange(false);
        } catch (err) {
            const msg = err?.message || "Failed to confirm Excel import.";
            setErrorMessage(msg);
            toast.error(msg);
        } finally {
            setConfirming(false);
        }
    };

    const canSubmitConfirm = Boolean(
        previewData?.previewToken &&
        evaluatedRows.length > 0 &&
        !liveSummary.hasBlockingErrors &&
        !previewLoading &&
        !confirming
    );

    return (
        <Dialog open={open} onOpenChange={handleClose}>
            <DialogContent className="material-import-dialog__content" data-testid="material-import-dialog">
                <DialogHeader>
                    <DialogTitle>Import Materials (Excel .xlsx)</DialogTitle>
                </DialogHeader>

                <div className="material-import-dialog__body">
                    <div className="material-import-dialog__top-bar">
                        <p className="material-import-dialog__hint">
                            Upload an <code>.xlsx</code> workbook with columns: <code>category, subcategory, name, unit, rate, supplier</code> (optional). Max 5 MB, 2,000 rows.
                        </p>
                        {canDownloadTemplate && (
                            <Button
                                type="button"
                                variant="outline"
                                size="sm"
                                className="material-import-dialog__btn"
                                onClick={handleDownloadTemplate}
                                disabled={downloadingTemplate || previewLoading || confirming}
                                data-testid="download-material-template-btn"
                            >
                                <Download size={14} style={{ marginRight: "0.375rem" }} />
                                {downloadingTemplate ? "Downloading..." : "Download Template (.xlsx)"}
                            </Button>
                        )}
                    </div>

                    <div className="material-import-dialog__upload-row">
                        <Label htmlFor="material-excel-file-input">Select Excel File (.xlsx)</Label>
                        <div className="material-import-dialog__file-controls">
                            <input
                                ref={fileInputRef}
                                id="material-excel-file-input"
                                data-testid="material-excel-file-input"
                                type="file"
                                accept=".xlsx"
                                onChange={handleFileChange}
                                disabled={previewLoading || confirming}
                            />
                            {selectedFile && !previewLoading && (
                                <Button
                                    type="button"
                                    variant="outline"
                                    size="sm"
                                    onClick={() => runPreviewUpload(selectedFile)}
                                    disabled={confirming}
                                    data-testid="retry-material-preview-btn"
                                >
                                    <RefreshCw size={14} style={{ marginRight: "0.375rem" }} />
                                    {previewData ? "Re-Preview" : "Retry"}
                                </Button>
                            )}
                        </div>
                    </div>

                    {previewLoading && (
                        <div className="material-import-dialog__loading" role="status">
                            <Loader2 size={16} className="animate-spin" />
                            <span>Validating workbook rows...</span>
                        </div>
                    )}

                    {errorMessage && (
                        <div className="material-import-dialog__error" role="alert" data-testid="material-import-error">
                            <AlertTriangle size={16} />
                            <span>{errorMessage}</span>
                        </div>
                    )}

                    {previewData && (
                        <>
                            <div className="material-import-dialog__summary" data-testid="material-import-summary">
                                <Badge variant="outline">Total: {liveSummary.totalRows}</Badge>
                                <Badge variant="success">Create: {liveSummary.createCount}</Badge>
                                <Badge variant="warning">Update: {liveSummary.updateCount}</Badge>
                                <Badge variant="secondary">Unchanged: {liveSummary.unchangedCount}</Badge>
                                {liveSummary.errorCount > 0 && (
                                    <Badge variant="destructive">Errors: {liveSummary.errorCount}</Badge>
                                )}
                            </div>

                            <div className="material-import-dialog__table-wrap">
                                <table className="material-import-dialog__table" data-testid="material-import-preview-table">
                                    <thead>
                                        <tr>
                                            <th>Row</th>
                                            <th>Category</th>
                                            <th>Subcategory</th>
                                            <th>Material</th>
                                            <th>Unit</th>
                                            <th>Supplier</th>
                                            <th>Status</th>
                                            <th>Current Rate</th>
                                            <th>Import Rate (₹)</th>
                                            <th>Validation</th>
                                        </tr>
                                    </thead>
                                    <tbody>
                                        {evaluatedRows.map((row) => (
                                            <tr
                                                key={row.rowNumber}
                                                className={row.hasRowError ? "material-import-dialog__row--error" : ""}
                                                data-testid={`import-preview-row-${row.rowNumber}`}
                                            >
                                                <td>{row.rowNumber}</td>
                                                <td>{row.category || "—"}</td>
                                                <td>{row.subcategory || "—"}</td>
                                                <td>{row.name || "—"}</td>
                                                <td>{row.unit || "—"}</td>
                                                <td>{row.supplier || "—"}</td>
                                                <td>
                                                    <Badge variant={getActionBadgeVariant(row.effectiveAction, row.hasRowError)}>
                                                        {row.hasRowError ? "error" : row.effectiveAction}
                                                    </Badge>
                                                </td>
                                                <td>{row.existingRate != null ? `₹${row.existingRate}` : "—"}</td>
                                                <td>
                                                    <Input
                                                        type="number"
                                                        step="0.01"
                                                        min="0"
                                                        value={row.editedRate}
                                                        onChange={(e) => handleRateChange(row.rowNumber, e.target.value)}
                                                        disabled={confirming}
                                                        aria-label={`Rate for row ${row.rowNumber}`}
                                                        data-testid={`import-rate-input-${row.rowNumber}`}
                                                        className="material-import-dialog__rate-input"
                                                    />
                                                </td>
                                                <td className="material-import-dialog__validation-cell">
                                                    {row.hasRowError
                                                        ? Object.values(row.combinedErrors).join(" ")
                                                        : "Valid"}
                                                </td>
                                            </tr>
                                        ))}
                                    </tbody>
                                </table>
                            </div>
                        </>
                    )}

                    <div className="material-import-dialog__actions">
                        <Button
                            type="button"
                            variant="outline"
                            className="material-import-dialog__btn"
                            onClick={() => handleClose(false)}
                            disabled={previewLoading || confirming}
                        >
                            Cancel
                        </Button>
                        <Button
                            type="button"
                            className="material-import-dialog__btn"
                            onClick={handleConfirm}
                            disabled={!canSubmitConfirm}
                            data-testid="confirm-material-import-btn"
                        >
                            {confirming ? (
                                <>
                                    <Loader2 size={14} className="animate-spin" style={{ marginRight: "0.375rem" }} />
                                    Saving...
                                </>
                            ) : (
                                <>
                                    <Upload size={14} style={{ marginRight: "0.375rem" }} />
                                    Confirm & Save
                                </>
                            )}
                        </Button>
                    </div>
                </div>
            </DialogContent>
        </Dialog>
    );
}
