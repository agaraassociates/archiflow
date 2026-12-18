"use client";
import { useEffect, useState, useCallback, useRef } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { Trash2, RotateCcw, AlertTriangle } from "lucide-react";
import {
    fetchQuotationsForClient,
    fetchDeletedQuotations,
    deleteQuotationRecord,
    restoreQuotationRecord,
    permanentDeleteQuotationRecord,
} from "@/services/quotationsService";
import { getAuthUser, hasAnyPermission, hasPermission, isClientUser, isFounder } from "@/lib/auth/session";
import { StatusChip } from "@/components/atoms/status-chip";
import { Card, CardContent } from "@/components/common/Card";
import { Button } from "@/components/common/Button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
    Dialog,
    DialogContent,
    DialogHeader,
    DialogTitle,
} from "@/components/ui/dialog";
import { formatCurrency } from "@/lib/utils";
import "@/assets/styles/components/QuotationsClientView.scss";

export function QuotationsClientView({ clientId, activeTab: externalTab, onTabChange }) {
    const authUser = getAuthUser();
    const isClient = isClientUser(authUser);
    const canViewQuotations = !isClient && hasPermission(authUser, "quotations.view");
    const canDeleteQuotation = !isClient && hasPermission(authUser, "quotations.delete");
    const canRestoreQuotation = !isClient && hasPermission(authUser, "quotations.restore");
    const canViewRecycleBin = !isClient && hasAnyPermission(authUser, ["quotations.restore", "quotations.delete"]);
    const canPermanentlyDelete = isFounder(authUser);
    const activeReqRef = useRef(0);
    const deletedReqRef = useRef(0);
    const [internalTab, setInternalTab] = useState("active");
    const activeTab = externalTab ?? internalTab;

    const handleTabChange = (val) => {
        setInternalTab(val);
        onTabChange?.(val);
    };

    const [quotations, setQuotations] = useState([]);
    const [deletedQuotations, setDeletedQuotations] = useState([]);
    const [loading, setLoading] = useState(true);
    const [deletedLoading, setDeletedLoading] = useState(false);
    const [error, setError] = useState(null);
    const [deletedError, setDeletedError] = useState(null);

    // Dialog & Action States
    const [selectedQuotation, setSelectedQuotation] = useState(null);
    const [deleteConfirmOpen, setDeleteConfirmOpen] = useState(false);
    const [restoreConfirmOpen, setRestoreConfirmOpen] = useState(false);
    const [permanentDeleteConfirmOpen, setPermanentDeleteConfirmOpen] = useState(false);

    const [deleting, setDeleting] = useState(false);
    const [restoring, setRestoring] = useState(false);
    const [permanentDeleting, setPermanentDeleting] = useState(false);

    const loadActiveQuotations = useCallback(async () => {
        if (!clientId || !canViewQuotations) {
            setLoading(false);
            setQuotations([]);
            return;
        }
        const reqId = ++activeReqRef.current;
        setLoading(true);
        setError(null);
        try {
            const data = await fetchQuotationsForClient(clientId);
            if (reqId !== activeReqRef.current) return;
            setQuotations(Array.isArray(data) ? data : []);
        } catch (err) {
            if (reqId !== activeReqRef.current) return;
            setError(err?.message || "Failed to load quotations.");
        } finally {
            if (reqId === activeReqRef.current) {
                setLoading(false);
            }
        }
    }, [clientId, canViewQuotations]);

    const loadDeletedQuotations = useCallback(async () => {
        if (!clientId || !canViewRecycleBin) {
            setDeletedLoading(false);
            setDeletedQuotations([]);
            return;
        }
        const reqId = ++deletedReqRef.current;
        setDeletedLoading(true);
        setDeletedError(null);
        try {
            const data = await fetchDeletedQuotations({ clientId });
            if (reqId !== deletedReqRef.current) return;
            setDeletedQuotations(Array.isArray(data) ? data : []);
        } catch (err) {
            if (reqId !== deletedReqRef.current) return;
            setDeletedError(err?.message || "Failed to load deleted quotations.");
        } finally {
            if (reqId === deletedReqRef.current) {
                setDeletedLoading(false);
            }
        }
    }, [clientId, canViewRecycleBin]);

    useEffect(() => {
        loadActiveQuotations();
        loadDeletedQuotations();
    }, [loadActiveQuotations, loadDeletedQuotations]);

    const handleOpenDelete = (e, q) => {
        e.preventDefault();
        e.stopPropagation();
        if (!canDeleteQuotation) {
            toast.error("Permission denied", { description: "You do not have permission to delete quotations." });
            return;
        }
        setSelectedQuotation(q);
        setDeleteConfirmOpen(true);
    };

    const handleOpenRestore = (e, q) => {
        e.preventDefault();
        e.stopPropagation();
        if (!canRestoreQuotation) {
            toast.error("Permission denied", { description: "You do not have permission to restore quotations." });
            return;
        }
        setSelectedQuotation(q);
        setRestoreConfirmOpen(true);
    };

    const handleOpenPermanentDelete = (e, q) => {
        e.preventDefault();
        e.stopPropagation();
        if (!canPermanentlyDelete) {
            toast.error("Permission denied", { description: "Only Founders can permanently delete quotations." });
            return;
        }
        setSelectedQuotation(q);
        setPermanentDeleteConfirmOpen(true);
    };

    const handleConfirmDelete = async () => {
        if (!selectedQuotation?.id || deleting || !canDeleteQuotation) return;
        setDeleting(true);
        try {
            await deleteQuotationRecord(selectedQuotation.id);
            toast.success(`Quotation "${selectedQuotation.title || "Quotation"}" moved to Recycle Bin.`);
            const deletedItem = {
                ...selectedQuotation,
                isDeleted: true,
                deletedAt: new Date().toISOString(),
            };
            setQuotations((prev) => prev.filter((q) => String(q.id) !== String(selectedQuotation.id)));
            setDeletedQuotations((prev) => [
                deletedItem,
                ...prev.filter((q) => String(q.id) !== String(selectedQuotation.id)),
            ]);
            setDeleteConfirmOpen(false);
            setSelectedQuotation(null);
        } catch (err) {
            toast.error(err?.message || "Failed to delete quotation.");
        } finally {
            setDeleting(false);
        }
    };

    const handleConfirmRestore = async () => {
        if (!selectedQuotation?.id || restoring || !canRestoreQuotation) return;
        setRestoring(true);
        try {
            const res = await restoreQuotationRecord(selectedQuotation.id);
            const restored = res?.data || {
                ...selectedQuotation,
                isDeleted: false,
                deletedAt: null,
            };
            toast.success(`Quotation "${selectedQuotation.title || "Quotation"}" restored successfully.`);
            setDeletedQuotations((prev) =>
                prev.filter((q) => String(q.id) !== String(selectedQuotation.id))
            );
            setQuotations((prev) => [
                restored,
                ...prev.filter((q) => String(q.id) !== String(selectedQuotation.id)),
            ]);
            setRestoreConfirmOpen(false);
            setSelectedQuotation(null);
        } catch (err) {
            toast.error(err?.message || "Failed to restore quotation.");
        } finally {
            setRestoring(false);
        }
    };

    const handleConfirmPermanentDelete = async () => {
        if (!selectedQuotation?.id || permanentDeleting || !canPermanentlyDelete) return;
        setPermanentDeleting(true);
        try {
            await permanentDeleteQuotationRecord(selectedQuotation.id);
            toast.success(`Quotation "${selectedQuotation.title || "Quotation"}" permanently deleted.`);
            setDeletedQuotations((prev) =>
                prev.filter((q) => String(q.id) !== String(selectedQuotation.id))
            );
            setPermanentDeleteConfirmOpen(false);
            setSelectedQuotation(null);
        } catch (err) {
            toast.error(err?.message || "Failed to permanently delete quotation.");
        } finally {
            setPermanentDeleting(false);
        }
    };

    if (!canViewQuotations) {
        return (
            <Card className="quotations-client-view__empty-card" data-testid="quotations-access-denied">
                <CardContent className="quotations-client-view__empty-content">
                    <p className="quotations-client-view__empty-title">Access Denied</p>
                    <p className="quotations-client-view__empty-subtitle">
                        You do not have permission to view quotations.
                    </p>
                </CardContent>
            </Card>
        );
    }

    return (
        <div className="quotations-client-view">
            <Tabs value={activeTab} onValueChange={handleTabChange} className="quotations-client-view__tabs">
                <TabsList>
                    <TabsTrigger value="active" data-testid="tab-active-quotations">
                        Active Quotations
                        <span className="quotations-client-view__tab-count">{quotations.length}</span>
                    </TabsTrigger>
                    {canViewRecycleBin && (
                        <TabsTrigger value="recycle-bin" data-testid="tab-recycle-bin">
                            Recycle Bin
                            <span className="quotations-client-view__tab-count">{deletedQuotations.length}</span>
                        </TabsTrigger>
                    )}
                </TabsList>

                {/* ACTIVE QUOTATIONS TAB */}
                <TabsContent value="active">
                    {loading ? (
                        <Card>
                            <CardContent className="quotations-client-view__card-content">
                                <p className="quotations-client-view__project">Loading client quotations...</p>
                            </CardContent>
                        </Card>
                    ) : error ? (
                        <Card className="quotations-client-view__empty-card">
                            <CardContent className="quotations-client-view__empty-content">
                                <p className="quotations-client-view__empty-title">Error loading quotations</p>
                                <p className="quotations-client-view__empty-subtitle">{error}</p>
                                <Button
                                    variant="outline"
                                    size="sm"
                                    className="mt-4"
                                    onClick={loadActiveQuotations}
                                >
                                    Retry
                                </Button>
                            </CardContent>
                        </Card>
                    ) : quotations.length === 0 ? (
                        <Card className="quotations-client-view__empty-card">
                            <CardContent className="quotations-client-view__empty-content">
                                <p className="quotations-client-view__empty-title">No quotations for this client</p>
                                <p className="quotations-client-view__empty-subtitle">
                                    Create a new quotation to send pricing for their projects.
                                </p>
                            </CardContent>
                        </Card>
                    ) : (
                        <div className="quotations-client-view__list">
                            {quotations.map((q) => (
                                <Link key={q.id} to={`/quotations/${q.id}?client=${clientId}`} className="quotations-client-view__card-link">
                                    <Card className="quotations-client-view__card">
                                        <CardContent className="quotations-client-view__card-content">
                                            <div className="quotations-client-view__info">
                                                <h3 className="quotations-client-view__title">{q.title}</h3>
                                                <p className="quotations-client-view__project">{q.projectName}</p>
                                                <p className="quotations-client-view__meta">
                                                    {q.validUntil ? `Valid until ${q.validUntil} · ` : ""}
                                                    {q.versions ? q.versions.length : 1} versions
                                                </p>
                                            </div>
                                            <div className="quotations-client-view__aside">
                                                <span className="quotations-client-view__amount">{formatCurrency(q.amount)}</span>
                                                <StatusChip status={q.status} type="quotation" />
                                                {canDeleteQuotation && (
                                                    <Button
                                                        type="button"
                                                        variant="ghost"
                                                        size="sm"
                                                        className="quotations-client-view__delete-btn"
                                                        onClick={(e) => handleOpenDelete(e, q)}
                                                        title="Move to Recycle Bin"
                                                        aria-label={`Delete quotation ${q.title}`}
                                                        data-testid={`delete-quotation-btn-${q.id}`}
                                                    >
                                                        <Trash2 className="quotations-client-view__action-icon text-destructive" />
                                                    </Button>
                                                )}
                                            </div>
                                        </CardContent>
                                    </Card>
                                </Link>
                            ))}
                        </div>
                    )}
                </TabsContent>

                {/* RECYCLE BIN TAB */}
                {canViewRecycleBin && (
                <TabsContent value="recycle-bin">
                    {deletedLoading ? (
                        <Card>
                            <CardContent className="quotations-client-view__card-content">
                                <p className="quotations-client-view__project">Loading deleted quotations...</p>
                            </CardContent>
                        </Card>
                    ) : deletedError ? (
                        <Card className="quotations-client-view__empty-card">
                            <CardContent className="quotations-client-view__empty-content">
                                <p className="quotations-client-view__empty-title">Error loading deleted quotations</p>
                                <p className="quotations-client-view__empty-subtitle">{deletedError}</p>
                                <Button
                                    variant="outline"
                                    size="sm"
                                    className="mt-4"
                                    onClick={loadDeletedQuotations}
                                >
                                    Retry
                                </Button>
                            </CardContent>
                        </Card>
                    ) : deletedQuotations.length === 0 ? (
                        <Card className="quotations-client-view__empty-card">
                            <CardContent className="quotations-client-view__empty-content">
                                <p className="quotations-client-view__empty-title">Recycle Bin is empty</p>
                                <p className="quotations-client-view__empty-subtitle">
                                    No deleted quotations for this client. Soft-deleted quotations can be restored or permanently deleted here.
                                </p>
                            </CardContent>
                        </Card>
                    ) : (
                        <div className="quotations-client-view__list">
                            {deletedQuotations.map((q) => {
                                const statusStr = String(q.status || "").toLowerCase();
                                const isApproved = statusStr === "approved" || statusStr === "accepted";
                                const hasFrozenVersion = Array.isArray(q.versions) && q.versions.some((v) => v.isFrozen || v.is_frozen);
                                const isPermanentDeleteBlocked = isApproved || hasFrozenVersion;

                                return (
                                    <Card key={q.id} className="quotations-client-view__deleted-card">
                                        <CardContent className="quotations-client-view__card-content">
                                            <div className="quotations-client-view__info">
                                                <div className="quotations-client-view__title-row">
                                                    <h3 className="quotations-client-view__title">{q.title}</h3>
                                                    <span className="quotations-client-view__deleted-tag">Recycle Bin</span>
                                                </div>
                                                <p className="quotations-client-view__project">{q.projectName}</p>
                                                <p className="quotations-client-view__meta">
                                                    {q.deletedAt || q.deleted_at
                                                        ? `Deleted on ${new Date(q.deletedAt || q.deleted_at).toLocaleDateString()} · `
                                                        : q.validUntil
                                                            ? `Valid until ${q.validUntil} · `
                                                            : ""}
                                                    {q.versions ? q.versions.length : 1} versions
                                                </p>
                                                {isPermanentDeleteBlocked && (
                                                    <p className="quotations-client-view__restriction-note">
                                                        {isApproved
                                                            ? "Approved quotations cannot be permanently deleted."
                                                            : "Quotations with frozen versions cannot be permanently deleted."}
                                                    </p>
                                                )}
                                            </div>
                                            <div className="quotations-client-view__aside">
                                                <span className="quotations-client-view__amount">{formatCurrency(q.amount)}</span>
                                                <StatusChip status={q.status} type="quotation" />
                                                <div className="quotations-client-view__action-group">
                                                    {canRestoreQuotation && (
                                                        <Button
                                                            type="button"
                                                            variant="outline"
                                                            size="sm"
                                                            className="quotations-client-view__restore-btn"
                                                            onClick={(e) => handleOpenRestore(e, q)}
                                                            disabled={restoring || permanentDeleting}
                                                            title="Restore quotation to active list"
                                                            data-testid={`restore-quotation-btn-${q.id}`}
                                                        >
                                                            <RotateCcw className="quotations-client-view__btn-icon" /> Restore
                                                        </Button>
                                                    )}
                                                    {canPermanentlyDelete && (
                                                        <Button
                                                            type="button"
                                                            variant="destructive"
                                                            size="sm"
                                                            className="quotations-client-view__perm-delete-btn"
                                                            onClick={(e) => handleOpenPermanentDelete(e, q)}
                                                            disabled={isPermanentDeleteBlocked || restoring || permanentDeleting}
                                                            title={
                                                                isPermanentDeleteBlocked
                                                                    ? "Permanent deletion blocked by business rule"
                                                                    : "Permanently delete quotation"
                                                            }
                                                        >
                                                            <Trash2 className="quotations-client-view__btn-icon" /> Permanent Delete
                                                        </Button>
                                                    )}
                                                </div>
                                            </div>
                                        </CardContent>
                                    </Card>
                                );
                            })}
                        </div>
                    )}
                </TabsContent>
                )}
            </Tabs>

            {/* SOFT DELETE CONFIRMATION DIALOG */}
            <Dialog open={deleteConfirmOpen} onOpenChange={setDeleteConfirmOpen}>
                <DialogContent className="quotation-delete-dialog">
                    <DialogHeader>
                        <DialogTitle>Move Quotation to Recycle Bin</DialogTitle>
                    </DialogHeader>
                    <div className="quotation-delete-dialog__body">
                        <p className="quotation-delete-dialog__message">
                            Are you sure you want to move{" "}
                            <strong>&ldquo;{selectedQuotation?.title}&rdquo;</strong> to the Recycle Bin?
                            You can restore it later if needed.
                        </p>
                        <div className="quotation-delete-dialog__actions">
                            <Button
                                type="button"
                                variant="outline"
                                onClick={() => {
                                    setDeleteConfirmOpen(false);
                                    setSelectedQuotation(null);
                                }}
                                disabled={deleting}
                            >
                                Cancel
                            </Button>
                            <Button
                                type="button"
                                variant="destructive"
                                onClick={handleConfirmDelete}
                                disabled={deleting}
                            >
                                {deleting ? "Moving..." : "Move to Recycle Bin"}
                            </Button>
                        </div>
                    </div>
                </DialogContent>
            </Dialog>

            {/* RESTORE CONFIRMATION DIALOG */}
            <Dialog open={restoreConfirmOpen} onOpenChange={setRestoreConfirmOpen}>
                <DialogContent className="quotation-restore-dialog">
                    <DialogHeader>
                        <DialogTitle>Restore Quotation</DialogTitle>
                    </DialogHeader>
                    <div className="quotation-restore-dialog__body">
                        <p className="quotation-restore-dialog__message">
                            Are you sure you want to restore{" "}
                            <strong>&ldquo;{selectedQuotation?.title}&rdquo;</strong>? It will return to
                            active quotations and be editable if currently in draft status.
                        </p>
                        <div className="quotation-restore-dialog__actions">
                            <Button
                                type="button"
                                variant="outline"
                                onClick={() => {
                                    setRestoreConfirmOpen(false);
                                    setSelectedQuotation(null);
                                }}
                                disabled={restoring}
                            >
                                Cancel
                            </Button>
                            <Button
                                type="button"
                                onClick={handleConfirmRestore}
                                disabled={restoring}
                            >
                                {restoring ? "Restoring..." : "Restore Quotation"}
                            </Button>
                        </div>
                    </div>
                </DialogContent>
            </Dialog>

            {/* PERMANENT DELETE CONFIRMATION DIALOG */}
            <Dialog open={permanentDeleteConfirmOpen} onOpenChange={setPermanentDeleteConfirmOpen}>
                <DialogContent className="quotation-permanent-delete-dialog">
                    <DialogHeader>
                        <DialogTitle className="text-destructive flex items-center gap-2">
                            <AlertTriangle className="h-5 w-5 text-destructive" /> Permanent Delete Quotation
                        </DialogTitle>
                    </DialogHeader>
                    <div className="quotation-permanent-delete-dialog__body">
                        <p className="quotation-permanent-delete-dialog__message">
                            Are you sure you want to permanently delete{" "}
                            <strong>&ldquo;{selectedQuotation?.title}&rdquo;</strong>?
                        </p>
                        <p className="quotation-permanent-delete-dialog__warning text-destructive text-sm mt-2">
                            This action is permanent and cannot be undone. All quotation versions, line items, and Cloudinary PDF attachments will be permanently erased.
                        </p>
                        <div className="quotation-permanent-delete-dialog__actions">
                            <Button
                                type="button"
                                variant="outline"
                                onClick={() => {
                                    setPermanentDeleteConfirmOpen(false);
                                    setSelectedQuotation(null);
                                }}
                                disabled={permanentDeleting}
                            >
                                Cancel
                            </Button>
                            <Button
                                type="button"
                                variant="destructive"
                                onClick={handleConfirmPermanentDelete}
                                disabled={permanentDeleting}
                            >
                                {permanentDeleting ? "Permanently Deleting..." : "Permanently Delete"}
                            </Button>
                        </div>
                    </div>
                </DialogContent>
            </Dialog>
        </div>
    );
}
