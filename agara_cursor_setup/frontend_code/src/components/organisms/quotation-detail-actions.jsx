"use client";
import { useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/common/Button";
import {
    Download,
    PenLine,
    FilePlus,
    Check,
    X,
    RotateCcw,
    Trash2,
    Lock,
    ExternalLink,
    Loader2,
} from "lucide-react";
import {
    Dialog,
    DialogContent,
    DialogHeader,
    DialogTitle,
} from "@/components/ui/dialog";
import {
    updateQuotationRecord,
    generateQuotationPdfRecord,
    freezeQuotationVersionRecord,
} from "@/services/quotationsService";
import { isValidPdfDownloadUrl } from "@/services/reportsService";
import { getAuthUser, hasPermission } from "@/lib/auth/session";
import "@/assets/styles/components/QuotationDetailActions.scss";

export function QuotationDetailActions({
    quoteId,
    status,
    currentVersion,
    onUpdated,
    onSavePending,
    isSaving = false,
    hasPendingChanges = false,
    onCreateRevision,
    onDeleteQuotation,
    isDeleting = false,
}) {
    const [updatingStatus, setUpdatingStatus] = useState(false);
    const [rejectDialogOpen, setRejectDialogOpen] = useState(false);
    const [deleteDialogOpen, setDeleteDialogOpen] = useState(false);
    const [freezeDialogOpen, setFreezeDialogOpen] = useState(false);
    const [freezingVersion, setFreezingVersion] = useState(false);
    const [generatingPdf, setGeneratingPdf] = useState(false);

    const authUser = getAuthUser();
    const canCreateRevision = hasPermission(authUser, "quotations.create");
    const canUpdateQuotation = hasPermission(authUser, "quotations.update");
    const canDeletePerm = hasPermission(authUser, "quotations.delete");
    const canFreezePerm = hasPermission(authUser, "quotations.freeze");
    const canGeneratePdf = hasPermission(authUser, "quotations.generate_pdf");

    const currentStatus = String(status || "draft").toLowerCase().trim();
    const isStatusLocked =
        currentStatus === "sent" ||
        currentStatus === "approved" ||
        currentStatus === "accepted";

    const isFrozen = Boolean(currentVersion?.isFrozen);
    const isSuperseded = Boolean(currentVersion?.isSuperseded);
    const hasPdf = isValidPdfDownloadUrl(currentVersion?.pdfSecureUrl);
    const canFreeze = Boolean(currentVersion?.id && !isFrozen && !isSuperseded && !isStatusLocked && canFreezePerm);
    const isLockedWithoutSnapshot = Boolean(!isFrozen && (isStatusLocked || isSuperseded));

    const handleStatusTransition = async (nextStatus, successTitle, successDescription) => {
        if (!canUpdateQuotation) {
            toast.error("Permission denied", { description: "You do not have permission to update quotation status." });
            return;
        }
        if (!quoteId) return;
        setUpdatingStatus(true);
        try {
            const updated = await updateQuotationRecord(quoteId, { status: nextStatus });
            toast.success(successTitle, { description: successDescription });
            onUpdated?.(updated);
            return updated;
        } catch (err) {
            toast.error(err?.message || `Failed to update quotation status to ${nextStatus}.`);
            throw err;
        } finally {
            setUpdatingStatus(false);
        }
    };

    const handleSendForApproval = async () => {
        if (currentStatus !== "draft" || !canUpdateQuotation) return;
        if (hasPendingChanges) {
            toast.error("Unsaved changes", {
                description: "Please save your pending discount or tax rate edits before sending for approval.",
            });
            return;
        }
        try {
            await handleStatusTransition(
                "sent",
                "Sent for approval",
                "Quotation status updated to Sent."
            );
        } catch {
            // Error feedback handled in handleStatusTransition
        }
    };

    const handleApprove = async () => {
        if (currentStatus !== "sent" || !canUpdateQuotation) return;
        try {
            await handleStatusTransition(
                "approved",
                "Quotation approved",
                "Quotation marked as approved."
            );
        } catch {
            // Error feedback handled in handleStatusTransition
        }
    };

    const handleConfirmReject = async () => {
        if ((currentStatus !== "sent" && currentStatus !== "draft") || !canUpdateQuotation) return;
        try {
            await handleStatusTransition(
                "rejected",
                "Quotation rejected",
                "Quotation status updated to Rejected."
            );
            setRejectDialogOpen(false);
        } catch {
            // Error feedback handled in handleStatusTransition
        }
    };

    const handleReopenAsDraft = async () => {
        if (currentStatus !== "rejected" || !canUpdateQuotation) return;
        try {
            await handleStatusTransition(
                "draft",
                "Reopened as draft",
                "Quotation status reset to Draft for revisions."
            );
        } catch {
            // Error feedback handled in handleStatusTransition
        }
    };

    const handleConfirmFreeze = async () => {
        if (!canFreezePerm) {
            toast.error("Permission denied", { description: "You do not have permission to freeze quotation versions." });
            return;
        }
        if (!currentVersion?.id || freezingVersion) return;

        // If there are unsaved pending edits, save them first
        if (hasPendingChanges && onSavePending) {
            setFreezingVersion(true);
            try {
                const savedQuote = await onSavePending();
                if (!savedQuote) {
                    setFreezingVersion(false);
                    return;
                }
            } catch {
                setFreezingVersion(false);
                return;
            }
        }

        setFreezingVersion(true);
        try {
            const res = await freezeQuotationVersionRecord(currentVersion.id);
            const verNum = currentVersion.versionNumber || currentVersion.version || 1;
            toast.success("Version frozen successfully", {
                description: `Version ${verNum} is now frozen and immutable.`,
            });
            setFreezeDialogOpen(false);
            onUpdated?.(res);
        } catch (err) {
            toast.error(err?.message || "Failed to freeze quotation version.");
        } finally {
            setFreezingVersion(false);
        }
    };

    const handleGeneratePdf = async () => {
        if (!canGeneratePdf) {
            toast.error("Permission denied", {
                description: "You do not have permission to generate quotation PDFs.",
            });
            return;
        }
        if (!currentVersion?.id || generatingPdf) return;

        // Backend requires version to be frozen before generating PDF
        if (!isFrozen) {
            if (!canFreeze) {
                toast.info("Revision required for PDF", {
                    description: isStatusLocked
                        ? "This quotation is sent/approved without a frozen snapshot. Create a new revision to freeze and generate a PDF."
                        : "Superseded versions cannot be frozen directly. Create or select a mutable revision first.",
                });
                return;
            }
            toast.info("Freeze required", {
                description: "A quotation version must be frozen before generating an official PDF. Please freeze this version first.",
            });
            setFreezeDialogOpen(true);
            return;
        }

        setGeneratingPdf(true);
        try {
            const res = await generateQuotationPdfRecord(currentVersion.id, true);
            const pdfUrl = res?.pdfSecureUrl || res?.pdf_secure_url || res?.secure_url || "";
            if (!isValidPdfDownloadUrl(pdfUrl)) {
                toast.error("Quotation PDF unavailable", {
                    description: "The server did not return a valid PDF download URL.",
                });
                onUpdated?.(res);
                return;
            }
            window.open(pdfUrl, "_blank", "noopener,noreferrer");
            toast.success("PDF generated", {
                description: "Quotation PDF opened in a new tab.",
            });
            onUpdated?.(res);
        } catch (err) {
            toast.error(err?.message || "Failed to generate quotation PDF");
        } finally {
            setGeneratingPdf(false);
        }
    };

    const handleOpenExistingPdf = () => {
        if (isValidPdfDownloadUrl(currentVersion?.pdfSecureUrl)) {
            window.open(currentVersion.pdfSecureUrl, "_blank", "noopener,noreferrer");
        } else if (canGeneratePdf) {
            handleGeneratePdf();
        } else {
            toast.error("Quotation PDF unavailable", {
                description: "No generated PDF is available for this version.",
            });
        }
    };

    return (
        <div className="quotation-detail-actions">
            {onCreateRevision && canCreateRevision && (
                <Button
                    variant="outline"
                    onClick={onCreateRevision}
                    disabled={isSaving || updatingStatus || freezingVersion || generatingPdf}
                >
                    <FilePlus className="quotation-detail-actions__icon" /> Create Revision
                </Button>
            )}

            {/* Freeze Action: Displayed when version is eligible for freezing */}
            {canFreeze && (
                <Button
                    variant="outline"
                    onClick={() => setFreezeDialogOpen(true)}
                    disabled={isSaving || updatingStatus || freezingVersion || generatingPdf}
                    title="Freeze this quotation version to lock line items and enable PDF generation"
                >
                    <Lock className="quotation-detail-actions__icon" /> Freeze Version
                </Button>
            )}

            {/* Generate PDF / View PDF Action */}
            {isFrozen && hasPdf ? (
                <>
                    <Button
                        variant="outline"
                        data-testid="quotation-view-pdf-btn"
                        onClick={handleOpenExistingPdf}
                        disabled={generatingPdf || isSaving || updatingStatus || freezingVersion}
                        title="View generated quotation PDF in a new tab"
                    >
                        <ExternalLink className="quotation-detail-actions__icon" /> View PDF
                    </Button>
                    {canGeneratePdf && (
                        <Button
                            variant="ghost"
                            size="sm"
                            data-testid="quotation-regenerate-pdf-btn"
                            onClick={handleGeneratePdf}
                            disabled={generatingPdf || isSaving || updatingStatus || freezingVersion}
                            title="Regenerate quotation PDF"
                        >
                            <Download className="quotation-detail-actions__icon" />
                            {generatingPdf ? "Regenerating..." : "Regenerate PDF"}
                        </Button>
                    )}
                </>
            ) : canGeneratePdf && isFrozen ? (
                <Button
                    variant="outline"
                    data-testid="quotation-generate-pdf-btn"
                    onClick={handleGeneratePdf}
                    disabled={generatingPdf || isSaving || updatingStatus || freezingVersion}
                    title="Generate official quotation PDF"
                >
                    <Download className="quotation-detail-actions__icon" />{" "}
                    {generatingPdf ? "Generating..." : "Generate PDF"}
                </Button>
            ) : canGeneratePdf && canFreeze ? (
                <Button
                    variant="outline"
                    data-testid="quotation-generate-pdf-btn"
                    onClick={() => {
                        toast.info("Freeze required", {
                            description: "A quotation version must be frozen before an official PDF can be generated. Please freeze this version first.",
                        });
                        setFreezeDialogOpen(true);
                    }}
                    disabled={generatingPdf || isSaving || updatingStatus || freezingVersion}
                    title="Freeze version first to generate PDF"
                >
                    <Download className="quotation-detail-actions__icon" /> Generate PDF
                </Button>
            ) : null}

            <Button
                variant="outline"
                onClick={() =>
                    toast.info("E-signature link sent", {
                        description: "Client will receive a secure signing link via email",
                    })
                }
                disabled={isSaving || updatingStatus || freezingVersion || generatingPdf}
            >
                <PenLine className="quotation-detail-actions__icon" /> E-Signature
            </Button>

            {/* Status-specific actions */}
            {canUpdateQuotation && currentStatus === "draft" && (
                <Button
                    onClick={handleSendForApproval}
                    disabled={updatingStatus || isSaving || freezingVersion || generatingPdf}
                >
                    {updatingStatus ? "Sending..." : "Send for Approval"}
                </Button>
            )}

            {canUpdateQuotation && currentStatus === "sent" && (
                <>
                    <Button
                        variant="outline"
                        onClick={() => setRejectDialogOpen(true)}
                        disabled={updatingStatus || isSaving || freezingVersion || generatingPdf}
                    >
                        <X className="quotation-detail-actions__icon" /> Reject
                    </Button>
                    <Button
                        onClick={handleApprove}
                        disabled={updatingStatus || isSaving || freezingVersion || generatingPdf}
                    >
                        <Check className="quotation-detail-actions__icon" />{" "}
                        {updatingStatus ? "Approving..." : "Approve"}
                    </Button>
                </>
            )}

            {canUpdateQuotation && currentStatus === "rejected" && (
                <Button
                    variant="outline"
                    onClick={handleReopenAsDraft}
                    disabled={updatingStatus || isSaving || freezingVersion || generatingPdf}
                >
                    <RotateCcw className="quotation-detail-actions__icon" />{" "}
                    {updatingStatus ? "Reopening..." : "Reopen as Draft"}
                </Button>
            )}

            {onDeleteQuotation && canDeletePerm && (
                <Button
                    variant="outline"
                    className="text-destructive hover:bg-destructive/10"
                    onClick={() => setDeleteDialogOpen(true)}
                    disabled={updatingStatus || isSaving || isDeleting || freezingVersion || generatingPdf}
                    title="Move quotation to Recycle Bin"
                >
                    <Trash2 className="quotation-detail-actions__icon" /> Delete
                </Button>
            )}

            {isLockedWithoutSnapshot && (
                <p
                    className="quotation-detail-actions__guidance"
                    data-testid="quotation-freeze-locked-guidance"
                    role="status"
                    style={{ flexBasis: "100%", fontSize: "0.8rem", color: "var(--color-muted-foreground, #64748b)", margin: "0.25rem 0 0" }}
                >
                    {isStatusLocked
                        ? "This quotation is sent/approved and cannot be frozen or used for freeze-first PDF generation. Create a new revision if changes or PDF generation are required."
                        : "Superseded versions cannot be frozen directly. Select an active revision or create a new revision."}
                </p>
            )}

            {canUpdateQuotation && currentStatus === "draft" && hasPendingChanges && (
                <p
                    className="quotation-detail-actions__guidance"
                    data-testid="quotation-unsaved-approval-note"
                    role="status"
                    style={{ flexBasis: "100%", fontSize: "0.8rem", color: "var(--color-warning, #b45309)", margin: "0.25rem 0 0" }}
                >
                    Save pending discount/tax changes before sending this quotation for approval.
                </p>
            )}

            {/* Freeze Confirmation Dialog */}
            <Dialog open={freezeDialogOpen} onOpenChange={setFreezeDialogOpen}>
                <DialogContent className="quotation-freeze-dialog">
                    <DialogHeader>
                        <DialogTitle>Freeze Quotation Version</DialogTitle>
                    </DialogHeader>
                    <div className="quotation-freeze-dialog__body">
                        <p className="quotation-freeze-dialog__text">
                            Are you sure you want to freeze <strong>Version {currentVersion?.versionNumber || currentVersion?.version || 1}</strong>?
                        </p>
                        <p className="quotation-freeze-dialog__text">
                            Freezing will permanently lock all scope line items, rates, discounts, and totals from further edits. Once frozen, this version becomes immutable and official PDFs can be generated.
                        </p>
                        <p className="quotation-freeze-dialog__text" style={{ fontSize: "0.75rem", color: "var(--color-muted-foreground, #64748b)" }}>
                            Note: To make subsequent updates after freezing, you will need to create a new revision.
                        </p>
                        <div className="quotation-freeze-dialog__actions">
                            <Button
                                type="button"
                                variant="outline"
                                onClick={() => setFreezeDialogOpen(false)}
                                disabled={freezingVersion}
                            >
                                Cancel
                            </Button>
                            <Button
                                type="button"
                                onClick={handleConfirmFreeze}
                                disabled={freezingVersion}
                            >
                                {freezingVersion ? (
                                    <>
                                        <Loader2 className="animate-spin quotation-detail-actions__icon" aria-hidden="true" />
                                        <span>Freezing...</span>
                                    </>
                                ) : (
                                    <>
                                        <Lock className="quotation-detail-actions__icon" aria-hidden="true" />
                                        <span>Confirm Freeze</span>
                                    </>
                                )}
                            </Button>
                        </div>
                    </div>
                </DialogContent>
            </Dialog>

            {/* Rejection Confirmation Dialog */}
            <Dialog open={rejectDialogOpen} onOpenChange={setRejectDialogOpen}>
                <DialogContent className="quotation-reject-dialog">
                    <DialogHeader>
                        <DialogTitle>Reject Quotation</DialogTitle>
                    </DialogHeader>
                    <div className="quotation-reject-dialog__body">
                        <p className="quotation-reject-dialog__text">
                            Are you sure you want to mark this quotation as rejected? You can reopen it as a draft later to make revisions.
                        </p>
                        <div className="quotation-reject-dialog__actions">
                            <Button
                                type="button"
                                variant="outline"
                                onClick={() => setRejectDialogOpen(false)}
                                disabled={updatingStatus}
                            >
                                Cancel
                            </Button>
                            <Button
                                type="button"
                                variant="destructive"
                                onClick={handleConfirmReject}
                                disabled={updatingStatus}
                            >
                                {updatingStatus ? "Rejecting..." : "Reject Quotation"}
                            </Button>
                        </div>
                    </div>
                </DialogContent>
            </Dialog>

            {/* Delete Confirmation Dialog */}
            <Dialog open={deleteDialogOpen} onOpenChange={setDeleteDialogOpen}>
                <DialogContent className="quotation-delete-dialog">
                    <DialogHeader>
                        <DialogTitle>Move Quotation to Recycle Bin</DialogTitle>
                    </DialogHeader>
                    <div className="quotation-delete-dialog__body">
                        <p className="quotation-delete-dialog__text">
                            Are you sure you want to move this quotation to the Recycle Bin? You can restore it later from the client&apos;s quotations page.
                        </p>
                        <div className="quotation-delete-dialog__actions">
                            <Button
                                type="button"
                                variant="outline"
                                onClick={() => setDeleteDialogOpen(false)}
                                disabled={isDeleting}
                            >
                                Cancel
                            </Button>
                            <Button
                                type="button"
                                variant="destructive"
                                onClick={async () => {
                                    try {
                                        await onDeleteQuotation();
                                        setDeleteDialogOpen(false);
                                    } catch {
                                        // Error feedback handled by parent
                                    }
                                }}
                                disabled={isDeleting}
                            >
                                {isDeleting ? "Moving..." : "Move to Recycle Bin"}
                            </Button>
                        </div>
                    </div>
                </DialogContent>
            </Dialog>
        </div>
    );
}
