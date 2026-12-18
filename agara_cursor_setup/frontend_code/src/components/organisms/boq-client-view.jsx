"use client";
import { useEffect, useState, useCallback, useRef } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { ClipboardList, Trash2, RotateCcw, AlertTriangle } from "lucide-react";
import {
    fetchBoqsForClient,
    fetchDeletedBoqs,
    deleteBoqRecord,
    restoreBoqRecord,
    permanentDeleteBoqRecord,
} from "@/services/boqService";
import { getAuthUser, hasAnyPermission, hasPermission, isClientUser, isFounder } from "@/lib/auth/session";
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
import "@/assets/styles/components/BoqClientView.scss";

export function BoqClientView({ clientId, activeTab: externalTab, onTabChange }) {
    const [internalTab, setInternalTab] = useState("active");
    const activeTab = externalTab ?? internalTab;

    const handleTabChange = (val) => {
        setInternalTab(val);
        onTabChange?.(val);
    };

    const authUser = getAuthUser();
    const isClient = isClientUser(authUser);
    const canViewBoq = !isClient && hasPermission(authUser, "boq.view");
    const canDeleteBoq = !isClient && hasPermission(authUser, "boq.delete");
    const canRestoreBoq = !isClient && hasPermission(authUser, "boq.restore");
    const canViewRecycleBin = !isClient && hasAnyPermission(authUser, ["boq.restore", "boq.delete"]);
    const canPermanentlyDelete = isFounder(authUser);
    const activeReqRef = useRef(0);
    const deletedReqRef = useRef(0);

    const [boqs, setBoqs] = useState([]);
    const [deletedBoqs, setDeletedBoqs] = useState([]);
    const [loading, setLoading] = useState(true);
    const [deletedLoading, setDeletedLoading] = useState(false);
    const [error, setError] = useState(null);
    const [deletedError, setDeletedError] = useState(null);

    // Dialog & Action States
    const [selectedBoq, setSelectedBoq] = useState(null);
    const [deleteConfirmOpen, setDeleteConfirmOpen] = useState(false);
    const [restoreConfirmOpen, setRestoreConfirmOpen] = useState(false);
    const [permanentDeleteConfirmOpen, setPermanentDeleteConfirmOpen] = useState(false);

    const [deleting, setDeleting] = useState(false);
    const [restoring, setRestoring] = useState(false);
    const [permanentDeleting, setPermanentDeleting] = useState(false);

    const loadActiveBoqs = useCallback(async () => {
        if (!clientId || !canViewBoq) {
            setLoading(false);
            setBoqs([]);
            return;
        }
        const reqId = ++activeReqRef.current;
        setLoading(true);
        setError(null);
        try {
            const data = await fetchBoqsForClient(clientId);
            if (reqId !== activeReqRef.current) return;
            setBoqs(Array.isArray(data) ? data : []);
        } catch (err) {
            if (reqId !== activeReqRef.current) return;
            setError(err?.message || "Failed to load BOQs.");
        } finally {
            if (reqId === activeReqRef.current) {
                setLoading(false);
            }
        }
    }, [clientId, canViewBoq]);

    const loadDeletedBoqs = useCallback(async () => {
        if (!clientId || !canViewRecycleBin) {
            setDeletedLoading(false);
            setDeletedBoqs([]);
            return;
        }
        const reqId = ++deletedReqRef.current;
        setDeletedLoading(true);
        setDeletedError(null);
        try {
            const data = await fetchDeletedBoqs({ clientId });
            if (reqId !== deletedReqRef.current) return;
            setDeletedBoqs(Array.isArray(data) ? data : []);
        } catch (err) {
            if (reqId !== deletedReqRef.current) return;
            setDeletedError(err?.message || "Failed to load deleted BOQs.");
        } finally {
            if (reqId === deletedReqRef.current) {
                setDeletedLoading(false);
            }
        }
    }, [clientId, canViewRecycleBin]);

    useEffect(() => {
        loadActiveBoqs();
        loadDeletedBoqs();
    }, [loadActiveBoqs, loadDeletedBoqs]);

    const handleOpenDelete = (e, b) => {
        e.preventDefault();
        e.stopPropagation();
        if (!canDeleteBoq) {
            toast.error("Permission denied", { description: "You do not have permission to delete BOQs." });
            return;
        }
        setSelectedBoq(b);
        setDeleteConfirmOpen(true);
    };

    const handleOpenRestore = (e, b) => {
        e.preventDefault();
        e.stopPropagation();
        if (!canRestoreBoq) {
            toast.error("Permission denied", { description: "You do not have permission to restore BOQs." });
            return;
        }
        setSelectedBoq(b);
        setRestoreConfirmOpen(true);
    };

    const handleOpenPermanentDelete = (e, b) => {
        e.preventDefault();
        e.stopPropagation();
        if (!canPermanentlyDelete) {
            toast.error("Permission denied", { description: "Only Founders can permanently delete BOQs." });
            return;
        }
        setSelectedBoq(b);
        setPermanentDeleteConfirmOpen(true);
    };

    const handleConfirmDelete = async () => {
        if (!selectedBoq?.id || deleting || !canDeleteBoq) return;
        setDeleting(true);
        try {
            await deleteBoqRecord(selectedBoq.id);
            toast.success(`BOQ "${selectedBoq.title || "BOQ"}" moved to Recycle Bin.`);
            const deletedItem = {
                ...selectedBoq,
                isDeleted: true,
                deletedAt: new Date().toISOString(),
            };
            setBoqs((prev) => prev.filter((b) => String(b.id) !== String(selectedBoq.id)));
            setDeletedBoqs((prev) => [
                deletedItem,
                ...prev.filter((b) => String(b.id) !== String(selectedBoq.id)),
            ]);
            setDeleteConfirmOpen(false);
            setSelectedBoq(null);
        } catch (err) {
            toast.error(err?.message || "Failed to delete BOQ.");
        } finally {
            setDeleting(false);
        }
    };

    const handleConfirmRestore = async () => {
        if (!selectedBoq?.id || restoring || !canRestoreBoq) return;
        setRestoring(true);
        try {
            const res = await restoreBoqRecord(selectedBoq.id);
            const restored = res || {
                ...selectedBoq,
                isDeleted: false,
                deletedAt: null,
            };
            toast.success(`BOQ "${selectedBoq.title || "BOQ"}" restored successfully.`);
            setDeletedBoqs((prev) =>
                prev.filter((b) => String(b.id) !== String(selectedBoq.id))
            );
            setBoqs((prev) => [
                restored,
                ...prev.filter((b) => String(b.id) !== String(selectedBoq.id)),
            ]);
            setRestoreConfirmOpen(false);
            setSelectedBoq(null);
        } catch (err) {
            toast.error(err?.message || "Failed to restore BOQ.");
        } finally {
            setRestoring(false);
        }
    };

    const handleConfirmPermanentDelete = async () => {
        if (!selectedBoq?.id || permanentDeleting || !canPermanentlyDelete) return;
        setPermanentDeleting(true);
        try {
            await permanentDeleteBoqRecord(selectedBoq.id);
            toast.success(`BOQ "${selectedBoq.title || "BOQ"}" permanently deleted.`);
            setDeletedBoqs((prev) =>
                prev.filter((b) => String(b.id) !== String(selectedBoq.id))
            );
            setPermanentDeleteConfirmOpen(false);
            setSelectedBoq(null);
        } catch (err) {
            toast.error(err?.message || "Failed to permanently delete BOQ.");
        } finally {
            setPermanentDeleting(false);
        }
    };

    if (!canViewBoq) {
        return (
            <Card className="boq-client-view__empty" data-testid="boq-access-denied">
                <CardContent className="boq-client-view__empty-content">
                    <p className="boq-client-view__empty-title">Access Denied</p>
                    <p className="boq-client-view__empty-text">
                        You do not have permission to view BOQ records.
                    </p>
                </CardContent>
            </Card>
        );
    }

    return (
        <div className="boq-client-view">
            <Tabs value={activeTab} onValueChange={handleTabChange} className="boq-client-view__tabs">
                <TabsList>
                    <TabsTrigger value="active" data-testid="tab-active-boqs">
                        Active BOQs
                        <span className="boq-client-view__tab-count">{boqs.length}</span>
                    </TabsTrigger>
                    {canViewRecycleBin && (
                        <TabsTrigger value="recycle-bin" data-testid="tab-recycle-bin">
                            Recycle Bin
                            <span className="boq-client-view__tab-count">{deletedBoqs.length}</span>
                        </TabsTrigger>
                    )}
                </TabsList>

                {/* ACTIVE BOQS TAB */}
                <TabsContent value="active">
                    {loading ? (
                        <Card className="boq-client-view__empty">
                            <CardContent className="boq-client-view__empty-content">
                                <p className="boq-client-view__empty-title">Loading BOQs...</p>
                            </CardContent>
                        </Card>
                    ) : error ? (
                        <Card className="boq-client-view__empty">
                            <CardContent className="boq-client-view__empty-content">
                                <p className="boq-client-view__empty-title">Error loading BOQs</p>
                                <p className="boq-client-view__empty-text">{error}</p>
                                <Button
                                    variant="outline"
                                    size="sm"
                                    className="mt-4"
                                    onClick={loadActiveBoqs}
                                >
                                    Retry
                                </Button>
                            </CardContent>
                        </Card>
                    ) : boqs.length === 0 ? (
                        <Card className="boq-client-view__empty">
                            <CardContent className="boq-client-view__empty-content">
                                <p className="boq-client-view__empty-title">No BOQs for this client</p>
                                <p className="boq-client-view__empty-text">
                                    Create a project or add a BOQ linked to this client&apos;s work.
                                </p>
                            </CardContent>
                        </Card>
                    ) : (
                        <div className="boq-client-view__grid">
                            {boqs.map((boq) => (
                                <Link
                                    key={boq.id}
                                    to={`/boq/${boq.id}?client=${clientId}`}
                                    className="boq-client-view__card-link"
                                >
                                    <Card className="boq-client-view__card" data-testid={`boq-card-${boq.id}`}>
                                        <CardContent className="boq-client-view__card-content">
                                            <div className="boq-client-view__card-header">
                                                <div className="boq-client-view__card-header-main">
                                                    <div className="boq-client-view__card-icon-wrap">
                                                        <ClipboardList className="boq-client-view__card-icon" />
                                                    </div>
                                                    <div className="boq-client-view__card-title-wrap">
                                                        <h3 className="boq-client-view__card-title">{boq.title}</h3>
                                                        <p className="boq-client-view__card-project">{boq.projectName}</p>
                                                    </div>
                                                </div>
                                                {canDeleteBoq && (
                                                    <Button
                                                        type="button"
                                                        variant="ghost"
                                                        size="sm"
                                                        className="boq-client-view__delete-btn"
                                                        onClick={(e) => handleOpenDelete(e, boq)}
                                                        title="Move to Recycle Bin"
                                                        aria-label={`Delete BOQ ${boq.title}`}
                                                        data-testid={`delete-boq-btn-${boq.id}`}
                                                    >
                                                        <Trash2 className="boq-client-view__action-icon text-destructive" />
                                                    </Button>
                                                )}
                                            </div>
                                            <div className="boq-client-view__card-stats">
                                                <span className="boq-client-view__card-items">
                                                    {Array.isArray(boq.items) ? boq.items.length : (boq.itemsCount ?? 0)} line items
                                                </span>
                                                <span className="boq-client-view__card-total">
                                                    {formatCurrency(boq.total ?? boq.grandTotal ?? 0)}
                                                </span>
                                            </div>
                                            <div className="boq-client-view__card-footer">
                                                <p className="boq-client-view__card-updated">
                                                    Updated {boq.updatedAt || boq.createdAt || "recently"}
                                                </p>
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
                            <Card className="boq-client-view__empty">
                                <CardContent className="boq-client-view__empty-content">
                                    <p className="boq-client-view__empty-title">Loading deleted BOQs...</p>
                                </CardContent>
                            </Card>
                        ) : deletedError ? (
                            <Card className="boq-client-view__empty">
                                <CardContent className="boq-client-view__empty-content">
                                    <p className="boq-client-view__empty-title">Error loading deleted BOQs</p>
                                    <p className="boq-client-view__empty-text">{deletedError}</p>
                                    <Button
                                        variant="outline"
                                        size="sm"
                                        className="mt-4"
                                        onClick={loadDeletedBoqs}
                                    >
                                        Retry
                                    </Button>
                                </CardContent>
                            </Card>
                        ) : deletedBoqs.length === 0 ? (
                            <Card className="boq-client-view__empty">
                                <CardContent className="boq-client-view__empty-content">
                                    <p className="boq-client-view__empty-title">Recycle Bin is empty</p>
                                    <p className="boq-client-view__empty-text">
                                        No deleted BOQs for this client. Soft-deleted BOQs can be restored or permanently deleted here.
                                    </p>
                                </CardContent>
                            </Card>
                        ) : (
                            <div className="boq-client-view__grid">
                                {deletedBoqs.map((boq) => (
                                    <Card
                                        key={boq.id}
                                        className="boq-client-view__deleted-card"
                                        data-testid={`deleted-boq-card-${boq.id}`}
                                    >
                                        <CardContent className="boq-client-view__card-content">
                                            <div className="boq-client-view__card-header">
                                                <div className="boq-client-view__card-header-main">
                                                    <div className="boq-client-view__card-icon-wrap">
                                                        <ClipboardList className="boq-client-view__card-icon" />
                                                    </div>
                                                    <div className="boq-client-view__card-title-wrap">
                                                        <div className="boq-client-view__title-row">
                                                            <h3 className="boq-client-view__card-title">{boq.title}</h3>
                                                            <span className="boq-client-view__deleted-tag">Recycle Bin</span>
                                                        </div>
                                                        <p className="boq-client-view__card-project">{boq.projectName}</p>
                                                    </div>
                                                </div>
                                            </div>
                                            <div className="boq-client-view__card-stats">
                                                <span className="boq-client-view__card-items">
                                                    {Array.isArray(boq.items) ? boq.items.length : (boq.itemsCount ?? 0)} line items
                                                </span>
                                                <span className="boq-client-view__card-total">
                                                    {formatCurrency(boq.total ?? boq.grandTotal ?? 0)}
                                                </span>
                                            </div>
                                            <div className="boq-client-view__card-footer">
                                                <p className="boq-client-view__card-updated">
                                                    {boq.deletedAt
                                                        ? `Deleted on ${new Date(boq.deletedAt).toLocaleDateString()}`
                                                        : `Updated ${boq.updatedAt || boq.createdAt || "recently"}`}
                                                </p>
                                                <div className="boq-client-view__action-group">
                                                    {canRestoreBoq && (
                                                        <Button
                                                            type="button"
                                                            variant="outline"
                                                            size="sm"
                                                            className="boq-client-view__restore-btn"
                                                            onClick={(e) => handleOpenRestore(e, boq)}
                                                            disabled={restoring || permanentDeleting}
                                                            title="Restore BOQ to active list"
                                                            data-testid={`restore-boq-btn-${boq.id}`}
                                                        >
                                                            <RotateCcw className="boq-client-view__btn-icon" /> Restore
                                                        </Button>
                                                    )}
                                                    {canPermanentlyDelete && (
                                                        <Button
                                                            type="button"
                                                            variant="destructive"
                                                            size="sm"
                                                            className="boq-client-view__perm-delete-btn"
                                                            onClick={(e) => handleOpenPermanentDelete(e, boq)}
                                                            disabled={restoring || permanentDeleting}
                                                            title="Permanently delete BOQ"
                                                            data-testid={`permanent-delete-boq-btn-${boq.id}`}
                                                        >
                                                            <Trash2 className="boq-client-view__btn-icon" /> Permanent Delete
                                                        </Button>
                                                    )}
                                                </div>
                                            </div>
                                        </CardContent>
                                    </Card>
                                ))}
                            </div>
                        )}
                    </TabsContent>
                )}
            </Tabs>

            {/* SOFT DELETE CONFIRMATION DIALOG */}
            <Dialog open={deleteConfirmOpen} onOpenChange={setDeleteConfirmOpen}>
                <DialogContent className="boq-delete-dialog">
                    <DialogHeader>
                        <DialogTitle>Move BOQ to Recycle Bin</DialogTitle>
                    </DialogHeader>
                    <div className="boq-delete-dialog__body">
                        <p className="boq-delete-dialog__message">
                            Are you sure you want to move{" "}
                            <strong>&ldquo;{selectedBoq?.title}&rdquo;</strong> to the Recycle Bin?
                            You can restore it later if needed.
                        </p>
                        <div className="boq-delete-dialog__actions">
                            <Button
                                type="button"
                                variant="outline"
                                onClick={() => {
                                    setDeleteConfirmOpen(false);
                                    setSelectedBoq(null);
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
                                data-testid="confirm-soft-delete-btn"
                            >
                                {deleting ? "Moving..." : "Move to Recycle Bin"}
                            </Button>
                        </div>
                    </div>
                </DialogContent>
            </Dialog>

            {/* RESTORE CONFIRMATION DIALOG */}
            <Dialog open={restoreConfirmOpen} onOpenChange={setRestoreConfirmOpen}>
                <DialogContent className="boq-restore-dialog">
                    <DialogHeader>
                        <DialogTitle>Restore BOQ</DialogTitle>
                    </DialogHeader>
                    <div className="boq-restore-dialog__body">
                        <p className="boq-restore-dialog__message">
                            Are you sure you want to restore{" "}
                            <strong>&ldquo;{selectedBoq?.title}&rdquo;</strong>? It will return to
                            active BOQs.
                        </p>
                        <div className="boq-restore-dialog__actions">
                            <Button
                                type="button"
                                variant="outline"
                                onClick={() => {
                                    setRestoreConfirmOpen(false);
                                    setSelectedBoq(null);
                                }}
                                disabled={restoring}
                            >
                                Cancel
                            </Button>
                            <Button
                                type="button"
                                onClick={handleConfirmRestore}
                                disabled={restoring}
                                data-testid="confirm-restore-btn"
                            >
                                {restoring ? "Restoring..." : "Restore BOQ"}
                            </Button>
                        </div>
                    </div>
                </DialogContent>
            </Dialog>

            {/* PERMANENT DELETE CONFIRMATION DIALOG */}
            <Dialog open={permanentDeleteConfirmOpen} onOpenChange={setPermanentDeleteConfirmOpen}>
                <DialogContent className="boq-permanent-delete-dialog">
                    <DialogHeader>
                        <DialogTitle className="text-destructive flex items-center gap-2">
                            <AlertTriangle className="h-5 w-5 text-destructive" /> Permanent Delete BOQ
                        </DialogTitle>
                    </DialogHeader>
                    <div className="boq-permanent-delete-dialog__body">
                        <p className="boq-permanent-delete-dialog__message">
                            Are you sure you want to permanently delete{" "}
                            <strong>&ldquo;{selectedBoq?.title}&rdquo;</strong>?
                        </p>
                        <p className="boq-permanent-delete-dialog__warning text-destructive text-sm mt-2">
                            This action is permanent and cannot be undone. All child rooms, categories, and line items will be permanently erased.
                        </p>
                        <div className="boq-permanent-delete-dialog__actions">
                            <Button
                                type="button"
                                variant="outline"
                                onClick={() => {
                                    setPermanentDeleteConfirmOpen(false);
                                    setSelectedBoq(null);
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
                                data-testid="confirm-permanent-delete-btn"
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
