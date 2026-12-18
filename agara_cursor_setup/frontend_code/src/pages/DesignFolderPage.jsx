import { useState, useEffect, useMemo, useCallback } from "react";
import { useParams, Link, Navigate } from "react-router-dom";
import { toast } from "sonner";
import {
    ArrowLeft,
    UploadCloud,
    Eye,
    Download,
    Trash2,
    RotateCcw,
    AlertTriangle,
    FileText,
} from "lucide-react";
import { getProjectById } from "@/lib/api";
import {
    getAuthUser,
    hasAnyPermission,
    hasPermission,
    isClientUser,
    isFounder,
} from "@/lib/auth/session";
import { downloadDocumentFile, isValidAssetUrl } from "@/lib/download";
import {
    fetchProjectDesigns,
    fetchDeletedDesigns,
    deleteDesignRecord,
    restoreDesignRecord,
    permanentDeleteDesignRecord,
} from "@/services/designsService";
import { PageHeader } from "@/components/templates/page-header";
import { Button } from "@/components/common/Button";
import { Card, CardContent } from "@/components/common/Card";
import { Badge } from "@/components/common/Badge";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
    Dialog,
    DialogContent,
    DialogHeader,
    DialogTitle,
} from "@/components/ui/dialog";
import { DrawingUploadDialog } from "@/components/organisms/drawing-upload-dialog";
import "@/assets/styles/pages/DesignFolderPage.scss";

const FOLDER_CONFIG = {
    concept_design: { label: "Concept Design", description: "Conceptual designs and sketches" },
    floor_plan: { label: "Floor Plans", description: "Floor plan layouts and dimensions" },
    furniture_layout: { label: "Furniture Layout", description: "Furniture and space planning" },
    electrical_layout: { label: "Electrical Layout", description: "Electrical plans and schematics" },
    plumbing_layout: { label: "Plumbing Layout", description: "Plumbing plans and specifications" },
    ceiling_layout: { label: "Ceiling Layout", description: "Ceiling designs and layouts" },
    elevation: { label: "Elevations", description: "Front, side and elevation drawings" },
    section: { label: "Sections", description: "Cross sections and details" },
    working_drawing: { label: "Working Drawings", description: "Detailed working drawings" },
    structural_drawing: { label: "Structural Drawings", description: "Structural plans and details" },
    approval_drawing: { label: "Approval Drawings", description: "Municipal approval drawings" },
    "3d_render": { label: "3D Renders", description: "3D visualizations" },
    walkthrough_video: { label: "Walkthrough Videos", description: "Project walkthroughs" },
    other: { label: "Other Designs", description: "Other project design files" },
};

function formatDate(dateValue) {
    if (!dateValue) return "—";
    const date = new Date(dateValue);
    if (Number.isNaN(date.getTime())) return dateValue;
    return new Intl.DateTimeFormat("en", {
        day: "numeric",
        month: "short",
        year: "numeric",
    }).format(date);
}

function isImageFile(file) {
    if (file?.fileType && file.fileType.startsWith("image/")) return true;
    const name = file?.originalFilename || file?.name || "";
    return /\.(jpe?g|png|webp|gif|svg)$/i.test(name);
}

export function DesignFolderPage() {
    const { projectId, folderId } = useParams();
    const authUser = getAuthUser();
    const isClient = isClientUser(authUser);
    const canViewDesigns = isClient || hasPermission(authUser, "designs.view");
    const canUploadDesigns = !isClient && hasPermission(authUser, "designs.upload");
    const canDeleteDesigns = !isClient && hasPermission(authUser, "designs.delete");
    const canRestoreDesigns = !isClient && hasPermission(authUser, "designs.restore");
    const canViewDeleted = !isClient && hasAnyPermission(authUser, ["designs.restore", "designs.delete"]);
    const canPermanentlyDelete = isFounder(authUser);
    const isCustomFolder = Boolean(folderId && !FOLDER_CONFIG[folderId]);
    const [project, setProject] = useState(null);
    const [activeDrawings, setActiveDrawings] = useState([]);
    const [deletedDrawings, setDeletedDrawings] = useState([]);
    const [viewMode, setViewMode] = useState("active"); // "active" | "recycle-bin"
    const [loading, setLoading] = useState(true);
    const [loadError, setLoadError] = useState(null);
    const [notFound, setNotFound] = useState(false);
    const [isUploadOpen, setIsUploadOpen] = useState(false);
    const [searchTerm, setSearchTerm] = useState("");
    const [sortBy, setSortBy] = useState("date");

    // Lifecycle dialog states
    const [deleteDialogOpen, setDeleteDialogOpen] = useState(false);
    const [deleteTarget, setDeleteTarget] = useState(null);
    const [isDeleting, setIsDeleting] = useState(false);
    const [deleteError, setDeleteError] = useState(null);

    const [restoreDialogOpen, setRestoreDialogOpen] = useState(false);
    const [restoreTarget, setRestoreTarget] = useState(null);
    const [isRestoring, setIsRestoring] = useState(false);
    const [restoreError, setRestoreError] = useState(null);

    const [permanentDeleteDialogOpen, setPermanentDeleteDialogOpen] = useState(false);
    const [permanentDeleteTarget, setPermanentDeleteTarget] = useState(null);
    const [isPermanentDeleting, setIsPermanentDeleting] = useState(false);
    const [permanentDeleteError, setPermanentDeleteError] = useState(null);

    const fetchFolderData = useCallback(async () => {
        setLoadError(null);
        if (!canViewDesigns && !canViewDeleted) {
            setActiveDrawings([]);
            setDeletedDrawings([]);
            setLoading(false);
            return;
        }
        try {
            const [projData, activeData] = await Promise.all([
                getProjectById(projectId),
                canViewDesigns ? fetchProjectDesigns(projectId) : Promise.resolve([]),
            ]);

            if (!projData) {
                setNotFound(true);
                setLoading(false);
                return;
            }

            setProject(projData);
            setActiveDrawings(Array.isArray(activeData) ? activeData : []);
        } catch (err) {
            console.error("Failed to load design folder data", err);
            if (err?.status === 404) {
                setNotFound(true);
            } else {
                const msg = err?.message || "Failed to load designs data.";
                setLoadError(msg);
                toast.error(msg);
            }
            setLoading(false);
            return;
        }

        if (canViewDeleted) {
            try {
                const deletedData = await fetchDeletedDesigns({ projectId });
                setDeletedDrawings(Array.isArray(deletedData) ? deletedData : []);
            } catch {
                // Deleted-list 403/error must not clear or fail active designs
                setDeletedDrawings([]);
            }
        } else {
            setDeletedDrawings([]);
        }

        setLoading(false);
    }, [projectId, canViewDesigns, canViewDeleted]);

    useEffect(() => {
        let cancelled = false;
        setLoading(true);
        setNotFound(false);

        fetchFolderData().finally(() => {
            if (cancelled) return;
        });

        return () => {
            cancelled = true;
        };
    }, [fetchFolderData]);

    const folderConfig = FOLDER_CONFIG[folderId] || {
        label: (folderId || "").replace(/_/g, " "),
        description: "Design folder",
    };

    const folderFiles = useMemo(() => {
        const list = viewMode === "active" ? activeDrawings : deletedDrawings;
        const files = list.filter((drawing) => drawing.type === folderId);

        // Search filter
        const filtered = files.filter((file) =>
            (file.name || "").toLowerCase().includes(searchTerm.toLowerCase()) ||
            (file.description || "").toLowerCase().includes(searchTerm.toLowerCase())
        );

        // Sort
        if (sortBy === "name") {
            return [...filtered].sort((a, b) => (a.name || "").localeCompare(b.name || ""));
        } else if (sortBy === "date") {
            return [...filtered].sort((a, b) => {
                const dateA = new Date(a.updatedAt || a.createdAt || 0);
                const dateB = new Date(b.updatedAt || b.createdAt || 0);
                return dateB - dateA;
            });
        }
        return filtered;
    }, [activeDrawings, deletedDrawings, folderId, searchTerm, sortBy, viewMode]);

    const activeCount = useMemo(() => {
        return activeDrawings.filter((d) => d.type === folderId).length;
    }, [activeDrawings, folderId]);

    const deletedCount = useMemo(() => {
        return deletedDrawings.filter((d) => d.type === folderId).length;
    }, [deletedDrawings, folderId]);

    // Preview handler
    const handlePreview = (file) => {
        const url = file.secureUrl || file.fileUrl || file.thumbnail;
        if (!isValidAssetUrl(url)) {
            toast.error(`No valid preview URL available for "${file.name}".`);
            return;
        }
        window.open(url.trim(), "_blank", "noopener,noreferrer");
    };

    // Download handler
    const handleDownload = async (file) => {
        await downloadDocumentFile(file, { fallbackName: "design" });
    };

    // Soft Delete Actions
    const handleOpenDeleteDialog = (file) => {
        if (!canDeleteDesigns) return;
        setDeleteTarget(file);
        setDeleteError(null);
        setDeleteDialogOpen(true);
    };

    const handleConfirmSoftDelete = async () => {
        if (!canDeleteDesigns || !deleteTarget?.id) return;
        setIsDeleting(true);
        setDeleteError(null);
        try {
            await deleteDesignRecord(deleteTarget.id);
            toast.success(`"${deleteTarget.name}" moved to Recycle Bin.`);
            setActiveDrawings((prev) => prev.filter((d) => String(d.id) !== String(deleteTarget.id)));
            setDeletedDrawings((prev) => [
                {
                    ...deleteTarget,
                    isDeleted: true,
                    deletedAt: new Date().toISOString(),
                },
                ...prev,
            ]);
            setDeleteDialogOpen(false);
            setDeleteTarget(null);
        } catch (err) {
            const msg = err?.message || "Failed to delete design.";
            setDeleteError(msg);
            toast.error(msg);
        } finally {
            setIsDeleting(false);
        }
    };

    // Restore Actions
    const handleOpenRestoreDialog = (file) => {
        if (!canRestoreDesigns) return;
        setRestoreTarget(file);
        setRestoreError(null);
        setRestoreDialogOpen(true);
    };

    const handleConfirmRestore = async () => {
        if (!canRestoreDesigns || !restoreTarget?.id) return;
        setIsRestoring(true);
        setRestoreError(null);
        try {
            const res = await restoreDesignRecord(restoreTarget.id);
            if (res?.fileAvailable === false) {
                toast.warning(
                    res?.fileDetail ||
                    `"${restoreTarget.name}" restored, but remote asset could not be verified on Cloudinary.`
                );
            } else {
                toast.success(`"${restoreTarget.name}" restored to active designs.`);
            }
            setDeletedDrawings((prev) => prev.filter((d) => String(d.id) !== String(restoreTarget.id)));
            setActiveDrawings((prev) => [
                res?.data || { ...restoreTarget, isDeleted: false },
                ...prev,
            ]);
            setRestoreDialogOpen(false);
            setRestoreTarget(null);
        } catch (err) {
            const msg = err?.message || "Failed to restore design.";
            setRestoreError(msg);
            toast.error(msg);
        } finally {
            setIsRestoring(false);
        }
    };

    // Permanent Delete Actions
    const handleOpenPermanentDeleteDialog = (file) => {
        if (!canPermanentlyDelete) return;
        setPermanentDeleteTarget(file);
        setPermanentDeleteError(null);
        setPermanentDeleteDialogOpen(true);
    };

    const handleConfirmPermanentDelete = async () => {
        if (!canPermanentlyDelete || !permanentDeleteTarget?.id) return;
        setIsPermanentDeleting(true);
        setPermanentDeleteError(null);
        try {
            await permanentDeleteDesignRecord(permanentDeleteTarget.id, { actor: authUser });
            toast.success(`"${permanentDeleteTarget.name}" permanently deleted.`);
            setDeletedDrawings((prev) =>
                prev.filter((d) => String(d.id) !== String(permanentDeleteTarget.id))
            );
            setPermanentDeleteDialogOpen(false);
            setPermanentDeleteTarget(null);
        } catch (err) {
            const msg = err?.message || "Failed to permanently delete design.";
            setPermanentDeleteError(msg);
            toast.error(msg);
        } finally {
            setIsPermanentDeleting(false);
        }
    };

    if (loading) {
        return (
            <div className="design-folder">
                <div style={{ padding: "3rem", textAlign: "center" }}>
                    <p>Loading folder contents...</p>
                </div>
            </div>
        );
    }

    if (loadError) {
        return (
            <div className="design-folder" data-testid="design-folder-error-state">
                <div style={{ padding: "3rem", textAlign: "center" }}>
                    <p style={{ color: "var(--color-danger, #b95c5c)", fontWeight: 600 }}>Failed to load designs data</p>
                    <p style={{ marginTop: "0.5rem" }}>{loadError}</p>
                    <Button variant="outline" size="sm" onClick={fetchFolderData} style={{ marginTop: "1rem" }}>
                        Try Again
                    </Button>
                </div>
            </div>
        );
    }

    if (!canViewDesigns && !canViewDeleted) {
        return (
            <div className="design-folder" data-testid="designs-restricted-state">
                <div style={{ padding: "3rem", textAlign: "center" }}>
                    <p style={{ fontWeight: 600 }}>Restricted Access</p>
                    <p style={{ marginTop: "0.5rem" }}>
                        You do not have permission to view project designs.
                    </p>
                </div>
            </div>
        );
    }

    if (notFound || !project) {
        return <Navigate to="/app/projects" replace />;
    }

    return (
        <div className="design-folder">
            {/* Header */}
            <div className="design-folder__header">
                <Link
                    to={`/app/projects/${projectId}/designs`}
                    className="design-folder__back-link"
                >
                    <ArrowLeft size={20} />
                    Back to Design Library
                </Link>

                <PageHeader
                    title={isCustomFolder ? "Session-Only Folder" : folderConfig.label}
                    description={isCustomFolder ? "Session-only folders are not saved on the server and cannot accept uploads." : folderConfig.description}
                >
                    {viewMode === "active" && !isCustomFolder && canUploadDesigns && (
                        <Button
                            variant="secondary"
                            size="sm"
                            onClick={() => {
                                if (!canUploadDesigns) return;
                                setIsUploadOpen(true);
                            }}
                            data-testid="upload-drawing-btn"
                        >
                            <UploadCloud size={16} />
                            Upload File
                        </Button>
                    )}
                </PageHeader>
            </div>

            {isCustomFolder && (
                <div
                    role="status"
                    data-testid="custom-folder-notice"
                    style={{
                        padding: "0.875rem 1rem",
                        borderRadius: "0.5rem",
                        border: "1px solid rgba(100, 116, 139, 0.25)",
                        background: "rgba(100, 116, 139, 0.08)",
                        marginBottom: "1rem",
                        fontSize: "0.875rem",
                    }}
                >
                    This folder is session-only and not persisted to the server. File uploads are disabled here; select a standard design category folder in Design Library to upload files.
                </div>
            )}

            {/* Mode Navigation Tabs */}
            <div className="design-folder__nav-bar">
                <Tabs value={canViewDeleted ? viewMode : "active"} onValueChange={setViewMode} className="design-folder__mode-tabs">
                    <TabsList>
                        <TabsTrigger value="active" data-testid="tab-mode-active">
                            Active
                            <span className="design-folder__badge-count">
                                {activeCount}
                            </span>
                        </TabsTrigger>
                        {canViewDeleted && (
                            <TabsTrigger value="recycle-bin" data-testid="tab-mode-recycle-bin">
                                <Trash2 size={13} style={{ marginRight: "0.375rem" }} />
                                Recycle Bin
                                {deletedCount > 0 && (
                                    <span className="design-folder__badge-count design-folder__badge-count--alert">
                                        {deletedCount}
                                    </span>
                                )}
                            </TabsTrigger>
                        )}
                    </TabsList>
                </Tabs>
            </div>

            {/* Controls */}
            <div className="design-folder__controls">
                <input
                    type="text"
                    placeholder="Search files..."
                    className="design-folder__search-input"
                    value={searchTerm}
                    onChange={(e) => setSearchTerm(e.target.value)}
                />
                <select
                    className="design-folder__sort-select"
                    value={sortBy}
                    onChange={(e) => setSortBy(e.target.value)}
                >
                    <option value="date">Sort by Date</option>
                    <option value="name">Sort by Name</option>
                </select>
            </div>

            {/* File Grid */}
            {folderFiles.length > 0 ? (
                <div className="design-folder__file-grid">
                    {folderFiles.map((file) => (
                        <Card key={file.id} className="design-folder__file-card">
                            <div className="design-folder__file-preview">
                                {isImageFile(file) && (file.thumbnail || file.secureUrl) ? (
                                    <img
                                        src={file.thumbnail || file.secureUrl}
                                        alt={file.name}
                                        className="design-folder__file-image-preview"
                                        loading="lazy"
                                    />
                                ) : (
                                    <div className="design-folder__file-icon-placeholder">
                                        <FileText size={40} className="text-muted-foreground" />
                                    </div>
                                )}
                                <span className="design-folder__file-type">
                                    {(file.type || "").replace(/_/g, " ")}
                                </span>
                            </div>

                            <CardContent className="design-folder__file-content">
                                <div className="design-folder__file-info">
                                    <h4 className="design-folder__file-name">{file.name}</h4>
                                    {file.description && (
                                        <p className="design-folder__file-description">
                                            {file.description}
                                        </p>
                                    )}
                                    <p className="design-folder__file-meta">
                                        {file.version} · {formatDate(file.updatedAt || file.createdAt)}
                                    </p>
                                    <p className="design-folder__file-uploader">
                                        By {file.uploadedBy || "Team"}
                                    </p>

                                    {viewMode === "recycle-bin" && (
                                        <div className="design-folder__file-deleted-meta">
                                            <p>
                                                <strong>Deleted:</strong> {formatDate(file.deletedAt)}
                                            </p>
                                            {file.deletedBy && (
                                                <p>
                                                    <strong>By:</strong> {file.deletedBy}
                                                </p>
                                            )}
                                        </div>
                                    )}
                                </div>

                                <div className="design-folder__file-status">
                                    <Badge variant={viewMode === "recycle-bin" ? "destructive" : getStatusVariant(file.status)}>
                                        {viewMode === "recycle-bin" ? "Deleted" : formatStatus(file.status)}
                                    </Badge>
                                </div>

                                <div className="design-folder__file-actions">
                                    <button
                                        type="button"
                                        className="design-folder__action-button"
                                        title="Preview"
                                        onClick={() => handlePreview(file)}
                                        data-testid={`preview-btn-${file.id}`}
                                    >
                                        <Eye size={18} />
                                    </button>
                                    <button
                                        type="button"
                                        className="design-folder__action-button"
                                        title="Download"
                                        onClick={() => handleDownload(file)}
                                        data-testid={`download-btn-${file.id}`}
                                    >
                                        <Download size={18} />
                                    </button>

                                    {viewMode === "active" ? (
                                        canDeleteDesigns && (
                                            <button
                                                type="button"
                                                className="design-folder__action-button design-folder__action-button--danger"
                                                title="Move to Recycle Bin"
                                                onClick={() => handleOpenDeleteDialog(file)}
                                                data-testid={`delete-btn-${file.id}`}
                                            >
                                                <Trash2 size={18} />
                                            </button>
                                        )
                                    ) : (
                                        <>
                                            {canRestoreDesigns && (
                                                <button
                                                    type="button"
                                                    className="design-folder__action-button design-folder__action-button--restore"
                                                    title="Restore Design"
                                                    onClick={() => handleOpenRestoreDialog(file)}
                                                    data-testid={`restore-btn-${file.id}`}
                                                >
                                                    <RotateCcw size={18} />
                                                </button>
                                            )}
                                            {canPermanentlyDelete && (
                                                <button
                                                    type="button"
                                                    className="design-folder__action-button design-folder__action-button--danger"
                                                    title="Permanently Delete"
                                                    onClick={() => handleOpenPermanentDeleteDialog(file)}
                                                    data-testid={`permanent-delete-btn-${file.id}`}
                                                >
                                                    <Trash2 size={18} />
                                                </button>
                                            )}
                                        </>
                                    )}
                                </div>
                            </CardContent>
                        </Card>
                    ))}
                </div>
            ) : (
                <div className="design-folder__empty-state">
                    {viewMode === "active" ? (
                        !canViewDesigns ? (
                            <div data-testid="designs-view-restricted">
                                <h3>Active designs restricted</h3>
                                <p>You do not have permission to view active designs.</p>
                            </div>
                        ) : (
                            <>
                                <UploadCloud size={48} />
                                <h3>{isCustomFolder ? "Session-only folder" : "No active files in this folder"}</h3>
                                <p>{isCustomFolder ? "Choose a standard design category folder in Design Library to upload files." : "Upload your first file to get started."}</p>
                                {!isCustomFolder && canUploadDesigns && (
                                    <Button
                                        onClick={() => {
                                            if (!canUploadDesigns) return;
                                            setIsUploadOpen(true);
                                        }}
                                        data-testid="empty-upload-drawing-btn"
                                    >
                                        <UploadCloud size={16} />
                                        Upload File
                                    </Button>
                                )}
                            </>
                        )
                    ) : (
                        <>
                            <Trash2 size={48} />
                            <h3>Recycle Bin is empty</h3>
                            <p>There are no deleted designs in this category.</p>
                        </>
                    )}
                </div>
            )}

            {/* Upload Dialog */}
            {!isCustomFolder && canUploadDesigns && (
                <DrawingUploadDialog
                    open={isUploadOpen}
                    onOpenChange={setIsUploadOpen}
                    projectId={projectId}
                    defaultType={folderId}
                    onUploaded={fetchFolderData}
                />
            )}

            {/* 1. SOFT DELETE CONFIRMATION DIALOG */}
            <Dialog open={deleteDialogOpen} onOpenChange={setDeleteDialogOpen}>
                <DialogContent className="design-folder__dialog">
                    <DialogHeader>
                        <DialogTitle>Move Design to Recycle Bin</DialogTitle>
                    </DialogHeader>
                    <div className="design-folder__dialog-body">
                        <p>
                            Are you sure you want to delete <strong>{deleteTarget?.name}</strong>?
                        </p>
                        <div className="design-folder__dialog-alert design-folder__dialog-alert--warning">
                            <AlertTriangle size={15} style={{ marginRight: "0.375rem", flexShrink: 0 }} />
                            <span>
                                This design will be moved to the Recycle Bin. It can be restored later.
                            </span>
                        </div>
                        {deleteError && (
                            <div className="design-folder__dialog-error">
                                {deleteError}
                            </div>
                        )}
                        <div className="design-folder__dialog-actions">
                            <Button
                                variant="outline"
                                size="sm"
                                onClick={() => setDeleteDialogOpen(false)}
                                disabled={isDeleting}
                            >
                                Cancel
                            </Button>
                            <Button
                                variant="destructive"
                                size="sm"
                                onClick={handleConfirmSoftDelete}
                                disabled={isDeleting}
                                data-testid="confirm-delete-btn"
                            >
                                {isDeleting ? "Deleting..." : "Move to Recycle Bin"}
                            </Button>
                        </div>
                    </div>
                </DialogContent>
            </Dialog>

            {/* 2. RESTORE CONFIRMATION DIALOG */}
            <Dialog open={restoreDialogOpen} onOpenChange={setRestoreDialogOpen}>
                <DialogContent className="design-folder__dialog">
                    <DialogHeader>
                        <DialogTitle>Restore Design</DialogTitle>
                    </DialogHeader>
                    <div className="design-folder__dialog-body">
                        <p>
                            Restore <strong>{restoreTarget?.name}</strong> to the active design library?
                        </p>
                        <div className="design-folder__dialog-alert design-folder__dialog-alert--info">
                            <RotateCcw size={15} style={{ marginRight: "0.375rem", flexShrink: 0 }} />
                            <span>
                                The design record and its file will be restored to <strong>{folderConfig.label}</strong>.
                            </span>
                        </div>
                        {restoreError && (
                            <div className="design-folder__dialog-error">
                                {restoreError}
                            </div>
                        )}
                        <div className="design-folder__dialog-actions">
                            <Button
                                variant="outline"
                                size="sm"
                                onClick={() => setRestoreDialogOpen(false)}
                                disabled={isRestoring}
                            >
                                Cancel
                            </Button>
                            <Button
                                size="sm"
                                onClick={handleConfirmRestore}
                                disabled={isRestoring}
                                data-testid="confirm-restore-btn"
                            >
                                {isRestoring ? "Restoring..." : "Restore Design"}
                            </Button>
                        </div>
                    </div>
                </DialogContent>
            </Dialog>

            {/* 3. PERMANENT DELETE CONFIRMATION DIALOG */}
            <Dialog open={permanentDeleteDialogOpen} onOpenChange={setPermanentDeleteDialogOpen}>
                <DialogContent className="design-folder__dialog">
                    <DialogHeader>
                        <DialogTitle>Permanently Delete Design</DialogTitle>
                    </DialogHeader>
                    <div className="design-folder__dialog-body">
                        <p>
                            Are you sure you want to permanently delete <strong>{permanentDeleteTarget?.name}</strong>?
                        </p>
                        <div className="design-folder__dialog-alert design-folder__dialog-alert--danger">
                            <AlertTriangle size={15} style={{ marginRight: "0.375rem", flexShrink: 0 }} />
                            <span>
                                <strong>Warning:</strong> This action cannot be undone. The design and its remote Cloudinary asset will be permanently destroyed.
                            </span>
                        </div>
                        {permanentDeleteError && (
                            <div className="design-folder__dialog-error">
                                {permanentDeleteError}
                            </div>
                        )}
                        <div className="design-folder__dialog-actions">
                            <Button
                                variant="outline"
                                size="sm"
                                onClick={() => setPermanentDeleteDialogOpen(false)}
                                disabled={isPermanentDeleting}
                            >
                                Cancel
                            </Button>
                            <Button
                                variant="destructive"
                                size="sm"
                                onClick={handleConfirmPermanentDelete}
                                disabled={isPermanentDeleting}
                                data-testid="confirm-permanent-delete-btn"
                            >
                                {isPermanentDeleting ? "Deleting..." : "Permanently Delete"}
                            </Button>
                        </div>
                    </div>
                </DialogContent>
            </Dialog>
        </div>
    );
}

function getStatusVariant(status) {
    if (status === "approved") return "success";
    if (["review", "under_review", "pending_client", "revision_required"].includes(status))
        return "warning";
    return "secondary";
}

function formatStatus(status) {
    const statusMap = {
        draft: "Draft",
        review: "Review",
        under_review: "Under Review",
        reviewed: "Reviewed",
        pending_client: "Client Review",
        revision_required: "Revision Required",
        approved: "Approved",
    };
    return statusMap[status] || status.replace(/_/g, " ");
}
