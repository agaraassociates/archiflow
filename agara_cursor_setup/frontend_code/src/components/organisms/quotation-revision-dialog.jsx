"use client";
import { useState, useEffect } from "react";
import { toast } from "sonner";
import {
    Dialog,
    DialogContent,
    DialogHeader,
    DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/common/Button";
import { Input } from "@/components/common/Input";
import { Label } from "@/components/common/Label";
import { createQuotationVersionRecord } from "@/services/quotationsService";
import { getAuthUser, hasPermission } from "@/lib/auth/session";
import "@/assets/styles/components/QuotationRevisionDialog.scss";

export function QuotationRevisionDialog({
    open,
    onOpenChange,
    quotationId,
    currentVersionNumber = 1,
    onRevisionCreated,
}) {
    const nextVersion = Number(currentVersionNumber || 1) + 1;
    const [revisionNotes, setRevisionNotes] = useState("");
    const [copyFromCurrent, setCopyFromCurrent] = useState(true);
    const [submitting, setSubmitting] = useState(false);

    useEffect(() => {
        if (open) {
            setCopyFromCurrent(true);
            setRevisionNotes("");
            setSubmitting(false);
        }
    }, [open]);

    const handleSubmit = async (e) => {
        e.preventDefault();
        if (!hasPermission(getAuthUser(), "quotations.create")) {
            toast.error("Permission denied", { description: "You do not have permission to create quotation revisions." });
            return;
        }
        if (!quotationId) return;

        setSubmitting(true);
        try {
            const payload = {
                revisionNotes: revisionNotes.trim() || `Revision ${nextVersion}`,
                copyFromCurrent: Boolean(copyFromCurrent),
            };

            const createdVersion = await createQuotationVersionRecord(quotationId, payload);
            toast.success("Revision created", {
                description: `Version ${createdVersion?.versionNumber ?? nextVersion} is now the active current version.`,
            });
            onOpenChange(false);
            setRevisionNotes("");
            setCopyFromCurrent(true);
            onRevisionCreated?.(createdVersion);
        } catch (err) {
            toast.error(err?.message || "Failed to create quotation revision");
        } finally {
            setSubmitting(false);
        }
    };

    return (
        <Dialog open={open} onOpenChange={onOpenChange}>
            <DialogContent className="quotation-revision-dialog__content">
                <DialogHeader>
                    <DialogTitle>Create Revision (Version {nextVersion})</DialogTitle>
                </DialogHeader>
                <form onSubmit={handleSubmit} className="quotation-revision-dialog__form">
                    <p className="quotation-revision-dialog__description">
                        Create a new working version. Version {currentVersionNumber} will be preserved in history as a superseded, immutable record.
                    </p>

                    <div className="quotation-revision-dialog__field">
                        <Label htmlFor="quotation-revision-notes-input">Revision Notes</Label>
                        <Input
                            id="quotation-revision-notes-input"
                            value={revisionNotes}
                            onChange={(e) => setRevisionNotes(e.target.value)}
                            placeholder="e.g., Updated lighting package & marble specs"
                        />
                    </div>

                    <div className="quotation-revision-dialog__checkbox-field">
                        <label className="quotation-revision-dialog__checkbox-label">
                            <input
                                id="quotation-copy-items-checkbox"
                                type="checkbox"
                                checked={copyFromCurrent}
                                onChange={(e) => setCopyFromCurrent(e.target.checked)}
                                className="quotation-revision-dialog__checkbox"
                            />
                            <span>Copy line items from Version {currentVersionNumber}</span>
                        </label>
                        <p className="quotation-revision-dialog__checkbox-help">
                            Carries over all existing line items into the new revision so you don't have to re-enter them.
                        </p>
                    </div>

                    <div className="quotation-revision-dialog__actions">
                        <Button
                            type="button"
                            variant="outline"
                            onClick={() => onOpenChange(false)}
                            disabled={submitting}
                        >
                            Cancel
                        </Button>
                        <Button type="submit" disabled={submitting}>
                            {submitting ? "Creating..." : `Create Version ${nextVersion}`}
                        </Button>
                    </div>
                </form>
            </DialogContent>
        </Dialog>
    );
}
export default QuotationRevisionDialog;
