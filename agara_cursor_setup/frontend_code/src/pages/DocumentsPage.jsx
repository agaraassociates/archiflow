"use client";
import { useCallback, useEffect, useState } from "react";
import {
    fetchDocuments,
    fetchDeletedDocuments,
    deleteDocumentRecord,
    restoreDocumentRecord,
    permanentDeleteDocumentRecord,
    updateDocumentRecord,
    downloadDocumentFile,
} from "@/services/documentsService";
import {
    getAuthUser,
    hasAnyPermission,
    hasPermission,
    isClientUser,
    isFounder,
} from "@/lib/auth/session";
import { PageHeader } from "@/components/templates/page-header";
import { Card, CardContent } from "@/components/common/Card";
import { Button } from "@/components/common/Button";
import { Badge } from "@/components/common/Badge";
import {
    FileText,
    FolderOpen,
    ExternalLink,
    Upload,
    Trash2,
    RotateCcw,
    AlertTriangle,
    Eye,
    EyeOff,
    Calendar,
    HardDrive,
    Loader2,
    Download,
} from "lucide-react";
import { toast } from "sonner";
import {
    Dialog,
    DialogContent,
    DialogHeader,
    DialogTitle,
} from "@/components/ui/dialog";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { DocumentUploadDialog } from "@/components/organisms/document-upload-dialog";
import "@/assets/styles/pages/DocumentsPage.scss";

export function DocumentsPage() {
    const authUser = getAuthUser();
    const isClient = isClientUser(authUser);
    const canViewDocuments = isClient || hasPermission(authUser, "documents.view");
    const canUploadDocuments = !isClient && hasPermission(authUser, "documents.upload");
    const canUpdateDocuments = !isClient && hasPermission(authUser, "documents.update");
    const canDeleteDocuments = !isClient && hasPermission(authUser, "documents.delete");
    const canRestoreDocuments = !isClient && hasPermission(authUser, "documents.restore");
    const canViewDeleted = !isClient && hasAnyPermission(authUser, ["documents.restore", "documents.delete"]);
    const canAccessReports = !isClient && hasPermission(authUser, "finance.view");
    const canPermanentlyDelete = isFounder(authUser);

    const canAccessDocument = useCallback(
        (doc) => String(doc?.type || "").toLowerCase() !== "report" || canAccessReports,
        [canAccessReports]
    );

    const [activeTab, setActiveTab] = useState("active");
    const [documents, setDocuments] = useState([]);
    const [deletedDocuments, setDeletedDocuments] = useState([]);
    const [loading, setLoading] = useState(true);
    const [deletedLoading, setDeletedLoading] = useState(false);
    const [error, setError] = useState(null);
    const [deletedError, setDeletedError] = useState(null);

    const [uploadOpen, setUploadOpen] = useState(false);
    const [deleteConfirmOpen, setDeleteConfirmOpen] = useState(false);
    const [restoreConfirmOpen, setRestoreConfirmOpen] = useState(false);
    const [permanentDeleteConfirmOpen, setPermanentDeleteConfirmOpen] = useState(false);
    const [selectedDoc, setSelectedDoc] = useState(null);
    const [deleting, setDeleting] = useState(false);
    const [restoring, setRestoring] = useState(false);
    const [permanentDeleting, setPermanentDeleting] = useState(false);
    const [updatingVisibilityId, setUpdatingVisibilityId] = useState(null);
    const [downloadingDocId, setDownloadingDocId] = useState(null);

    const loadDocuments = useCallback(() => {
        if (!canViewDocuments) {
            setDocuments([]);
            setError(null);
            setLoading(false);
            return;
        }
        setLoading(true);
        setError(null);

        fetchDocuments()
            .then((data) => {
                const list = Array.isArray(data) ? data : [];
                setDocuments(list.filter(canAccessDocument));
                setLoading(false);
            })
            .catch((err) => {
                setError(err?.message || "Failed to load documents.");
                setLoading(false);
            });
    }, [canViewDocuments, canAccessDocument]);

    const loadDeletedDocuments = useCallback(() => {
        if (!canViewDeleted) {
            setDeletedDocuments([]);
            setDeletedLoading(false);
            return;
        }
        setDeletedLoading(true);
        setDeletedError(null);

        fetchDeletedDocuments()
            .then((data) => {
                const list = Array.isArray(data) ? data : [];
                setDeletedDocuments(list.filter(canAccessDocument));
                setDeletedLoading(false);
            })
            .catch((err) => {
                setDeletedError(err?.message || "Failed to load recycle bin.");
                setDeletedLoading(false);
            });
    }, [canViewDeleted, canAccessDocument]);

    useEffect(() => {
        loadDocuments();
        if (canViewDeleted) {
            loadDeletedDocuments();
        }
    }, [canViewDeleted, loadDocuments, loadDeletedDocuments]);

    const handleToggleVisibility = async (doc) => {
        if (!doc?.id || !canUpdateDocuments || !canAccessDocument(doc) || updatingVisibilityId) return;
        const newIsInternal = !doc.isInternal;
        setUpdatingVisibilityId(doc.id);
        try {
            const updated = await updateDocumentRecord(doc.id, { isInternal: newIsInternal });
            toast.success(
                newIsInternal
                    ? `Document "${doc.name}" marked as Internal (hidden from Client Portal).`
                    : `Document "${doc.name}" is now visible in Client Portal.`
            );
            setDocuments((prev) =>
                prev.map((d) => (d.id === doc.id ? { ...d, isInternal: newIsInternal, ...(updated || {}) } : d))
            );
        } catch (err) {
            toast.error(err?.message || "Failed to update document visibility.");
        } finally {
            setUpdatingVisibilityId(null);
        }
    };

    const handleConfirmDelete = async () => {
        if (!canDeleteDocuments || !selectedDoc?.id || !canAccessDocument(selectedDoc)) return;
        setDeleting(true);
        try {
            await deleteDocumentRecord(selectedDoc.id);
            toast.success(`Document "${selectedDoc.name}" moved to Recycle Bin.`);
            const deletedItem = {
                ...selectedDoc,
                isDeleted: true,
                deletedAt: new Date().toISOString().slice(0, 10),
            };
            setDocuments((prev) => prev.filter((d) => d.id !== selectedDoc.id));
            setDeletedDocuments((prev) => [deletedItem, ...prev.filter((d) => d.id !== selectedDoc.id)]);
            setDeleteConfirmOpen(false);
            setSelectedDoc(null);
        } catch (err) {
            toast.error(err?.message || "Failed to delete document.");
        } finally {
            setDeleting(false);
        }
    };

    const handleConfirmRestore = async () => {
        if (!canRestoreDocuments || !selectedDoc?.id || !canAccessDocument(selectedDoc)) return;
        setRestoring(true);
        try {
            const res = await restoreDocumentRecord(selectedDoc.id);
            const restored = res?.document || {
                ...selectedDoc,
                isDeleted: false,
                deletedAt: null,
            };

            if (res?.fileAvailable === false) {
                toast.warning(`Document "${selectedDoc.name}" restored, but original file is missing from cloud storage.`);
            } else {
                toast.success(`Document "${selectedDoc.name}" restored successfully.`);
            }

            setDeletedDocuments((prev) => prev.filter((d) => d.id !== selectedDoc.id));
            setDocuments((prev) => [restored, ...prev.filter((d) => d.id !== selectedDoc.id)]);
            setRestoreConfirmOpen(false);
            setSelectedDoc(null);
        } catch (err) {
            toast.error(err?.message || "Failed to restore document.");
        } finally {
            setRestoring(false);
        }
    };

    const handleConfirmPermanentDelete = async () => {
        if (!canPermanentlyDelete || !selectedDoc?.id || !canAccessDocument(selectedDoc) || permanentDeleting) return;
        setPermanentDeleting(true);
        try {
            await permanentDeleteDocumentRecord(selectedDoc.id, { actor: authUser });
            toast.success(`Document "${selectedDoc.name}" permanently deleted.`);
            setDeletedDocuments((prev) => prev.filter((d) => d.id !== selectedDoc.id));
            setPermanentDeleteConfirmOpen(false);
            setSelectedDoc(null);
        } catch (err) {
            toast.error(err?.message || "Failed to permanently delete document.");
        } finally {
            setPermanentDeleting(false);
        }
    };

    const handleDownloadDocument = async (doc) => {
        if (!doc || !canViewDocuments || !canAccessDocument(doc)) return;
        setDownloadingDocId(doc.id);
        try {
            await downloadDocumentFile(doc);
        } finally {
            setDownloadingDocId(null);
        }
    };

    if (!canViewDocuments && !canViewDeleted && !canUploadDocuments) {
        return (
            <div className="documents-page" data-testid="documents-restricted-state">
                <PageHeader
                    title="Documents"
                    description="Project files, contracts, drawings, and reports across your portfolio"
                />
                <Card>
                    <CardContent className="documents-page__card-content" style={{ padding: "2.5rem", textAlign: "center" }}>
                        <div style={{ width: "100%" }}>
                            <p className="documents-page__name">Restricted Access</p>
                            <p className="documents-page__project" style={{ marginTop: "0.5rem" }}>
                                You do not have permission to view or manage documents.
                            </p>
                        </div>
                    </CardContent>
                </Card>
            </div>
        );
    }

    return (
        <div className="documents-page">
            <PageHeader
                title="Documents"
                description="Project files, contracts, drawings, and reports across your portfolio"
            >
                {canUploadDocuments && (
                    <Button
                        onClick={() => {
                            if (!canUploadDocuments) return;
                            setUploadOpen(true);
                        }}
                    >
                        <Upload size={15} aria-hidden="true" />
                        <span>Upload Document</span>
                    </Button>
                )}
            </PageHeader>

            <Tabs
                value={canViewDeleted ? activeTab : "active"}
                onValueChange={(val) => {
                    if (!canViewDeleted && val !== "active") return;
                    setActiveTab(val);
                }}
                className="documents-page__tabs"
            >
                <TabsList>
                    <TabsTrigger value="active" data-testid="tab-active-documents">
                        Active Documents
                        <span className="documents-page__tab-count">{documents.length}</span>
                    </TabsTrigger>
                    {canViewDeleted && (
                        <TabsTrigger value="recycle-bin" data-testid="tab-recycle-bin">
                            Recycle Bin
                            <span className="documents-page__tab-count">{deletedDocuments.length}</span>
                        </TabsTrigger>
                    )}
                </TabsList>

                <TabsContent value="active">
                    {!canViewDocuments ? (
                        <Card data-testid="documents-view-restricted">
                            <CardContent className="documents-page__card-content" style={{ padding: "2.5rem", textAlign: "center" }}>
                                <div style={{ width: "100%" }}>
                                    <p className="documents-page__name">Active documents restricted</p>
                                    <p className="documents-page__project" style={{ marginTop: "0.5rem" }}>
                                        You do not have permission to view active documents.
                                    </p>
                                </div>
                            </CardContent>
                        </Card>
                    ) : loading ? (
                        <Card>
                            <CardContent className="documents-page__card-content" style={{ padding: "2.5rem", textAlign: "center" }}>
                                <p className="documents-page__project">Loading documents from portfolio...</p>
                            </CardContent>
                        </Card>
                    ) : error ? (
                        <Card>
                            <CardContent className="documents-page__card-content" style={{ padding: "2.5rem", textAlign: "center" }}>
                                <div style={{ width: "100%" }}>
                                    <p className="documents-page__name" style={{ color: "var(--color-danger, #b95c5c)" }}>Failed to load documents</p>
                                    <p className="documents-page__project" style={{ marginTop: "0.5rem" }}>{error}</p>
                                    <div style={{ marginTop: "1rem" }}>
                                        <Button variant="outline" size="sm" onClick={loadDocuments}>
                                            Try Again
                                        </Button>
                                    </div>
                                </div>
                            </CardContent>
                        </Card>
                    ) : documents.length === 0 ? (
                        <Card>
                            <CardContent className="documents-page__card-content" style={{ padding: "2.5rem", textAlign: "center" }}>
                                <div style={{ width: "100%" }}>
                                    <p className="documents-page__name">No documents found</p>
                                    <p className="documents-page__project" style={{ marginTop: "0.5rem" }}>
                                        Project contracts, specifications, and reports will appear here once uploaded.
                                    </p>
                                    {canUploadDocuments && (
                                        <div style={{ marginTop: "1rem" }}>
                                            <Button
                                                variant="outline"
                                                size="sm"
                                                onClick={() => {
                                                    if (!canUploadDocuments) return;
                                                    setUploadOpen(true);
                                                }}
                                            >
                                                <Upload size={14} aria-hidden="true" />
                                                <span>Upload First Document</span>
                                            </Button>
                                        </div>
                                    )}
                                </div>
                            </CardContent>
                        </Card>
                    ) : (
                        <div className="documents-page__grid">
                            {documents.map((doc) => (
                                <Card key={doc.id} className="documents-page__card">
                                    <CardContent className="documents-page__card-content">
                                        {/* Section A — Document Information */}
                                        <div className="documents-page__section-info">
                                            <div className="documents-page__icon-wrap">
                                                {doc.type === "drawing" ? (
                                                    <FolderOpen className="documents-page__icon" aria-hidden="true" />
                                                ) : (
                                                    <FileText className="documents-page__icon" aria-hidden="true" />
                                                )}
                                            </div>
                                            <div className="documents-page__header-text">
                                                <div className="documents-page__title-row">
                                                    <h3 className="documents-page__name" title={doc.name}>
                                                        {doc.name}
                                                    </h3>
                                                    <Badge variant="outline" className="documents-page__type-badge">
                                                        {doc.type}
                                                    </Badge>
                                                </div>
                                                <p className="documents-page__project" title={doc.projectName || "General Portfolio"}>
                                                    {doc.projectName || "General Portfolio"}
                                                </p>
                                            </div>
                                        </div>

                                        {/* Section B — Metadata */}
                                        <div className="documents-page__section-meta">
                                            <div className="documents-page__meta-badge-wrap">
                                                {!isClient && (
                                                    <Badge
                                                        variant="outline"
                                                        className={`documents-page__visibility-badge ${doc.isInternal ? "documents-page__visibility-badge--internal" : "documents-page__visibility-badge--client"}`}
                                                        title={doc.isInternal ? "Internal document — hidden from Client Portal" : "Visible in Client Portal"}
                                                    >
                                                        <span className="documents-page__visibility-dot" aria-hidden="true" />
                                                        <span>{doc.isInternal ? "Internal Only" : "Client Portal"}</span>
                                                    </Badge>
                                                )}
                                            </div>
                                            <div className="documents-page__meta-stats">
                                                <span className="documents-page__meta-item" title={`Last updated: ${doc.updatedAt}`}>
                                                    <Calendar size={12} className="documents-page__meta-icon" aria-hidden="true" />
                                                    <span>{doc.updatedAt}</span>
                                                </span>
                                                {doc.size && doc.size !== "—" && (
                                                    <>
                                                        <span className="documents-page__meta-divider" aria-hidden="true">·</span>
                                                        <span className="documents-page__meta-item" title={`File size: ${doc.size}`}>
                                                            <HardDrive size={12} className="documents-page__meta-icon" aria-hidden="true" />
                                                            <span>{doc.size}</span>
                                                        </span>
                                                    </>
                                                )}
                                            </div>
                                        </div>

                                        {/* Section C — Actions */}
                                        <div className="documents-page__section-actions">
                                            <div className="documents-page__actions-group">
                                                {doc.fileUrl ? (
                                                    <>
                                                        <Button variant="outline" size="sm" className="documents-page__btn documents-page__btn--open" asChild>
                                                            <a
                                                                href={doc.fileUrl}
                                                                target="_blank"
                                                                rel="noopener noreferrer"
                                                                aria-label={`Open ${doc.name}`}
                                                                title={`Open ${doc.name}`}
                                                            >
                                                                <ExternalLink size={13} aria-hidden="true" />
                                                                <span>Open</span>
                                                            </a>
                                                        </Button>
                                                        <Button
                                                            variant="outline"
                                                            size="sm"
                                                            className="documents-page__btn documents-page__btn--download"
                                                            onClick={() => handleDownloadDocument(doc)}
                                                            disabled={downloadingDocId === doc.id}
                                                            aria-label={`Download ${doc.name}`}
                                                            title={`Download ${doc.name}`}
                                                            data-testid={`download-doc-${doc.id}`}
                                                        >
                                                            {downloadingDocId === doc.id ? (
                                                                <Loader2 size={13} className="animate-spin" aria-hidden="true" />
                                                            ) : (
                                                                <Download size={13} aria-hidden="true" />
                                                            )}
                                                            <span>Download</span>
                                                        </Button>
                                                    </>
                                                ) : (
                                                    <>
                                                        <span className="documents-page__unavailable" title="Document file not available">
                                                            No file
                                                        </span>
                                                        <Button
                                                            variant="outline"
                                                            size="sm"
                                                            className="documents-page__btn documents-page__btn--download"
                                                            onClick={() => handleDownloadDocument(doc)}
                                                            disabled={downloadingDocId === doc.id}
                                                            aria-label={`Download ${doc.name}`}
                                                            title="Document file not available"
                                                            data-testid={`download-doc-${doc.id}`}
                                                        >
                                                            <Download size={13} aria-hidden="true" />
                                                            <span>Download</span>
                                                        </Button>
                                                    </>
                                                )}
                                                {canUpdateDocuments && (
                                                    <Button
                                                        variant="outline"
                                                        size="sm"
                                                        className={`documents-page__btn documents-page__btn--visibility ${doc.isInternal ? "documents-page__btn--visibility-share" : "documents-page__btn--visibility-private"}`}
                                                        onClick={() => handleToggleVisibility(doc)}
                                                        disabled={updatingVisibilityId === doc.id}
                                                        title={doc.isInternal ? "Share this document with the client" : "Hide this document from client"}
                                                    >
                                                        {updatingVisibilityId === doc.id ? (
                                                            <Loader2 size={13} className="animate-spin" aria-hidden="true" />
                                                        ) : doc.isInternal ? (
                                                            <Eye size={13} aria-hidden="true" />
                                                        ) : (
                                                            <EyeOff size={13} aria-hidden="true" />
                                                        )}
                                                        <span>{doc.isInternal ? "Share" : "Make Private"}</span>
                                                    </Button>
                                                )}
                                            </div>
                                            {canDeleteDocuments && (
                                                <div className="documents-page__actions-group documents-page__actions-group--end">
                                                    <Button
                                                        variant="outline"
                                                        size="sm"
                                                        className="documents-page__btn documents-page__btn--delete"
                                                        onClick={() => {
                                                            if (!canDeleteDocuments || !canAccessDocument(doc)) return;
                                                            setSelectedDoc(doc);
                                                            setDeleteConfirmOpen(true);
                                                        }}
                                                        aria-label={`Delete ${doc.name}`}
                                                        title={`Delete ${doc.name}`}
                                                        data-testid={`delete-doc-${doc.id}`}
                                                    >
                                                        <Trash2 size={13} aria-hidden="true" />
                                                        <span>Delete</span>
                                                    </Button>
                                                </div>
                                            )}
                                        </div>
                                    </CardContent>
                                </Card>
                            ))}
                        </div>
                    )}
                </TabsContent>

                {canViewDeleted && (
                    <TabsContent value="recycle-bin">
                        {deletedLoading ? (
                            <Card>
                                <CardContent className="documents-page__card-content" style={{ padding: "2.5rem", textAlign: "center" }}>
                                    <p className="documents-page__project">Loading recycle bin...</p>
                                </CardContent>
                            </Card>
                        ) : deletedError ? (
                            <Card>
                                <CardContent className="documents-page__card-content" style={{ padding: "2.5rem", textAlign: "center" }}>
                                    <div style={{ width: "100%" }}>
                                        <p className="documents-page__name" style={{ color: "var(--color-danger, #b95c5c)" }}>Failed to load recycle bin</p>
                                        <p className="documents-page__project" style={{ marginTop: "0.5rem" }}>{deletedError}</p>
                                        <div style={{ marginTop: "1rem" }}>
                                            <Button variant="outline" size="sm" onClick={loadDeletedDocuments}>
                                                Try Again
                                            </Button>
                                        </div>
                                    </div>
                                </CardContent>
                            </Card>
                        ) : deletedDocuments.length === 0 ? (
                            <Card>
                                <CardContent className="documents-page__card-content" style={{ padding: "2.5rem", textAlign: "center" }}>
                                    <div style={{ width: "100%" }}>
                                        <p className="documents-page__name">Recycle Bin is empty</p>
                                        <p className="documents-page__project" style={{ marginTop: "0.5rem" }}>
                                            Deleted documents will be kept here and can be restored at any time.
                                        </p>
                                    </div>
                                </CardContent>
                            </Card>
                        ) : (
                            <div className="documents-page__grid">
                                {deletedDocuments.map((doc) => (
                                    <Card key={doc.id} className="documents-page__card documents-page__card--deleted">
                                        <CardContent className="documents-page__card-content">
                                            {/* Section A — Document Information */}
                                            <div className="documents-page__section-info">
                                                <div className="documents-page__icon-wrap documents-page__icon-wrap--deleted">
                                                    <FileText className="documents-page__icon" aria-hidden="true" />
                                                </div>
                                                <div className="documents-page__header-text">
                                                    <div className="documents-page__title-row">
                                                        <h3 className="documents-page__name" title={doc.name}>
                                                            {doc.name}
                                                        </h3>
                                                        <Badge variant="outline" className="documents-page__type-badge">
                                                            {doc.type}
                                                        </Badge>
                                                    </div>
                                                    <p className="documents-page__project" title={doc.projectName || "General Portfolio"}>
                                                        {doc.projectName || "General Portfolio"}
                                                    </p>
                                                </div>
                                            </div>

                                            {/* Section B — Metadata */}
                                            <div className="documents-page__section-meta">
                                                <div className="documents-page__meta-badge-wrap">
                                                    {doc.fileAvailable ? (
                                                        <Badge variant="outline" className="documents-page__file-status documents-page__file-status--available">
                                                            File Available
                                                        </Badge>
                                                    ) : (
                                                        <Badge variant="destructive" className="documents-page__file-status documents-page__file-status--missing">
                                                            File Missing
                                                        </Badge>
                                                    )}
                                                </div>
                                                <div className="documents-page__meta-stats">
                                                    <span className="documents-page__deletion-meta" title={`Deleted by ${doc.deletedBy || "staff"}`}>
                                                        Deleted {doc.deletedAt || "recently"}
                                                        {doc.deletedBy ? ` · ${doc.deletedBy}` : ""}
                                                    </span>
                                                </div>
                                            </div>

                                            {/* Section C — Actions */}
                                            <div className="documents-page__section-actions">
                                                {canRestoreDocuments && (
                                                    <div className="documents-page__actions-group">
                                                        <Button
                                                            variant="outline"
                                                            size="sm"
                                                            className="documents-page__btn documents-page__btn--restore"
                                                            onClick={() => {
                                                                if (!canRestoreDocuments || !canAccessDocument(doc)) return;
                                                                setSelectedDoc(doc);
                                                                setRestoreConfirmOpen(true);
                                                            }}
                                                            disabled={restoring || permanentDeleting}
                                                            aria-label={`Restore ${doc.name}`}
                                                            title={`Restore ${doc.name}`}
                                                            data-testid={`restore-doc-${doc.id}`}
                                                        >
                                                            <RotateCcw size={13} aria-hidden="true" />
                                                            <span>Restore</span>
                                                        </Button>
                                                    </div>
                                                )}
                                                {canPermanentlyDelete && (
                                                    <div className="documents-page__actions-group documents-page__actions-group--end">
                                                        <Button
                                                            variant="outline"
                                                            size="sm"
                                                            className="documents-page__btn documents-page__btn--permanent-delete"
                                                            onClick={() => {
                                                                if (!canPermanentlyDelete || !canAccessDocument(doc)) return;
                                                                setSelectedDoc(doc);
                                                                setPermanentDeleteConfirmOpen(true);
                                                            }}
                                                            disabled={restoring || permanentDeleting}
                                                            aria-label={`Permanently delete ${doc.name}`}
                                                            title={`Permanently delete ${doc.name}`}
                                                            data-testid={`permanent-delete-doc-${doc.id}`}
                                                        >
                                                            <Trash2 size={13} aria-hidden="true" />
                                                            <span>Delete Permanently</span>
                                                        </Button>
                                                    </div>
                                                )}
                                            </div>
                                        </CardContent>
                                    </Card>
                                ))}
                            </div>
                        )}
                    </TabsContent>
                )}
            </Tabs>

            {!isClient && (
                <>
                    {/* Delete Confirmation Dialog */}
                    <Dialog
                        open={deleteConfirmOpen}
                        onOpenChange={(open) => {
                            if (!deleting) {
                                setDeleteConfirmOpen(open);
                                if (!open) setSelectedDoc(null);
                            }
                        }}
                    >
                        <DialogContent className="document-delete-dialog" data-testid="delete-confirm-dialog">
                            <DialogHeader>
                                <DialogTitle>Delete Document</DialogTitle>
                            </DialogHeader>
                            <p className="document-delete-dialog__message">
                                Are you sure you want to delete <strong>"{selectedDoc?.name}"</strong>? It will be moved to the Recycle Bin.
                            </p>
                            <div className="document-delete-dialog__actions">
                                <Button
                                    variant="outline"
                                    size="sm"
                                    onClick={() => {
                                        setDeleteConfirmOpen(false);
                                        setSelectedDoc(null);
                                    }}
                                    disabled={deleting}
                                >
                                    Cancel
                                </Button>
                                <Button
                                    variant="destructive"
                                    size="sm"
                                    onClick={handleConfirmDelete}
                                    disabled={deleting}
                                    data-testid="confirm-delete-btn"
                                >
                                    {deleting ? "Deleting..." : "Confirm Delete"}
                                </Button>
                            </div>
                        </DialogContent>
                    </Dialog>

                    {/* Restore Confirmation Dialog */}
                    <Dialog
                        open={restoreConfirmOpen}
                        onOpenChange={(open) => {
                            if (!restoring) {
                                setRestoreConfirmOpen(open);
                                if (!open) setSelectedDoc(null);
                            }
                        }}
                    >
                        <DialogContent className="document-restore-dialog" data-testid="restore-confirm-dialog">
                            <DialogHeader>
                                <DialogTitle>Restore Document</DialogTitle>
                            </DialogHeader>
                            <p className="document-restore-dialog__message">
                                Are you sure you want to restore <strong>"{selectedDoc?.name}"</strong>? It will be returned to the active documents portfolio.
                            </p>

                            {selectedDoc && !selectedDoc.fileAvailable && (
                                <div className="document-restore-dialog__warning">
                                    <AlertTriangle size={16} aria-hidden="true" style={{ flexShrink: 0, marginTop: "2px" }} />
                                    <span>
                                        Notice: The original file is not available in cloud storage. Restoring will reactivate the document record in your portfolio, but the original file cannot be downloaded.
                                    </span>
                                </div>
                            )}

                            <div className="document-restore-dialog__actions">
                                <Button
                                    variant="outline"
                                    size="sm"
                                    onClick={() => {
                                        setRestoreConfirmOpen(false);
                                        setSelectedDoc(null);
                                    }}
                                    disabled={restoring}
                                >
                                    Cancel
                                </Button>
                                <Button
                                    variant="default"
                                    size="sm"
                                    onClick={handleConfirmRestore}
                                    disabled={restoring}
                                    data-testid="confirm-restore-btn"
                                >
                                    {restoring ? "Restoring..." : "Confirm Restore"}
                                </Button>
                            </div>
                        </DialogContent>
                    </Dialog>

                    {/* Permanent Delete Confirmation Dialog */}
                    <Dialog
                        open={permanentDeleteConfirmOpen}
                        onOpenChange={(open) => {
                            if (!permanentDeleting) {
                                setPermanentDeleteConfirmOpen(open);
                                if (!open) setSelectedDoc(null);
                            }
                        }}
                    >
                        <DialogContent className="document-permanent-delete-dialog" data-testid="permanent-delete-confirm-dialog">
                            <DialogHeader>
                                <DialogTitle>Permanently Delete Document</DialogTitle>
                            </DialogHeader>
                            <p className="document-permanent-delete-dialog__message">
                                This action cannot be undone. Are you sure you want to permanently delete <strong>"{selectedDoc?.name}"</strong>? The document record and cloud storage file will be permanently removed.
                            </p>
                            <div className="document-permanent-delete-dialog__actions">
                                <Button
                                    variant="outline"
                                    size="sm"
                                    onClick={() => {
                                        setPermanentDeleteConfirmOpen(false);
                                        setSelectedDoc(null);
                                    }}
                                    disabled={permanentDeleting}
                                >
                                    Cancel
                                </Button>
                                <Button
                                    variant="destructive"
                                    size="sm"
                                    onClick={handleConfirmPermanentDelete}
                                    disabled={permanentDeleting}
                                    data-testid="confirm-permanent-delete-btn"
                                >
                                    {permanentDeleting ? "Deleting Permanently..." : "Delete Permanently"}
                                </Button>
                            </div>
                        </DialogContent>
                    </Dialog>

                    {canUploadDocuments && (
                        <DocumentUploadDialog
                            open={uploadOpen}
                            onOpenChange={setUploadOpen}
                            onUploaded={() => {
                                loadDocuments();
                            }}
                        />
                    )}
                </>
            )}
        </div>
    );
}
