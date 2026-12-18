"use client";
import { useState, useEffect, useMemo, useRef, useCallback } from "react";
import { toast } from "sonner";
import {
    Upload,
    FileCheck,
    Eye,
    Download,
    Edit2,
    Trash2,
    RotateCcw,
    AlertTriangle,
    FileText,
    ExternalLink,
} from "lucide-react";
import { getAuthUser, hasAnyPermission, hasPermission, isClientUser, isFounder } from "@/lib/auth/session";
import { getDesigns } from "@/lib/api";
import { downloadDocumentFile, isValidAssetUrl } from "@/lib/download";
import {
    fetchDeletedDesigns,
    updateDesignRecord,
    deleteDesignRecord,
    restoreDesignRecord,
    permanentDeleteDesignRecord,
} from "@/services/designsService";
import { DrawingUploadDialog } from "@/components/organisms/drawing-upload-dialog";
import { Card, CardContent } from "@/components/common/Card";
import { Badge } from "@/components/common/Badge";
import { Button } from "@/components/common/Button";
import { Input } from "@/components/common/Input";
import { Label } from "@/components/common/Label";
import { Select } from "@/components/common/Select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
    Dialog,
    DialogContent,
    DialogHeader,
    DialogTitle,
} from "@/components/ui/dialog";
import "@/assets/styles/components/DesignStudioClientView.scss";

const DRAWING_TYPES = [
    "floor_plan",
    "3d_render",
    "mood_board",
    "cad",
    "concept_design",
    "furniture_layout",
    "electrical_layout",
    "plumbing_layout",
    "ceiling_layout",
    "elevation",
    "section",
    "working_drawing",
    "structural_drawing",
    "approval_drawing",
    "walkthrough_video",
    "other",
];

const STATUS_OPTIONS = [
    { value: "draft", label: "Draft" },
    { value: "review", label: "Review" },
    { value: "under_review", label: "Under Review" },
    { value: "reviewed", label: "Reviewed" },
    { value: "pending_client", label: "Pending Client" },
    { value: "approved", label: "Approved" },
    { value: "revision_required", label: "Revision Required" },
];

const ALLOWED_EXTENSIONS = ".jpg,.jpeg,.png,.webp,.gif,.pdf,.zip,.dwg,.dxf,.skp,.rvt,.cad";

function formatType(type) {
    if (!type) return "Floor Plan";
    return type.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

function formatStatus(status) {
    if (!status) return "Draft";
    return status.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

function getStatusVariant(status) {
    switch (status) {
        case "approved":
            return "success";
        case "pending_client":
            return "warning";
        case "review":
        case "under_review":
        case "reviewed":
            return "info";
        case "revision_required":
            return "destructive";
        default:
            return "outline";
    }
}

function formatFileSize(bytes) {
    if (!bytes || bytes <= 0) return "—";
    const units = ["B", "KB", "MB", "GB"];
    const i = Math.floor(Math.log(bytes) / Math.log(1024));
    return `${(bytes / Math.pow(1024, i)).toFixed(i === 0 ? 0 : 1)} ${units[i]}`;
}

function formatDate(dateValue) {
    if (!dateValue) return "—";
    const date = new Date(dateValue);
    if (Number.isNaN(date.getTime())) return String(dateValue);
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

export function DesignStudioClientView({ clientId }) {
    const authUser = getAuthUser();
    const isClient = isClientUser(authUser);
    const canViewDesigns = isClient || hasPermission(authUser, "designs.view");
    const canUpload = !isClient && hasPermission(authUser, "designs.upload");
    const canEdit = !isClient && hasPermission(authUser, "designs.update");
    const canDelete = !isClient && hasPermission(authUser, "designs.delete");
    const canRestore = !isClient && hasPermission(authUser, "designs.restore");
    const canViewDeleted = !isClient && hasAnyPermission(authUser, ["designs.restore", "designs.delete"]);
    const canPermanentlyDelete = isFounder(authUser);

    const [version, setVersion] = useState(0);
    const [uploadOpen, setUploadOpen] = useState(false);
    const [drawings, setDrawings] = useState([]);
    const [deletedDrawings, setDeletedDrawings] = useState([]);
    const [viewMode, setViewMode] = useState("active"); // "active" | "recycle-bin"
    const [loading, setLoading] = useState(true);
    const [loadError, setLoadError] = useState(null);
    const [selectedType, setSelectedType] = useState("all");

    // Details Dialog state
    const [detailsOpen, setDetailsOpen] = useState(false);
    const [selectedDesign, setSelectedDesign] = useState(null);

    // Edit Dialog state
    const [editOpen, setEditOpen] = useState(false);
    const [editTarget, setEditTarget] = useState(null);
    const [editName, setEditName] = useState("");
    const [editType, setEditType] = useState("floor_plan");
    const [editStatus, setEditStatus] = useState("draft");
    const [editVersion, setEditVersion] = useState("v1.0");
    const [editFile, setEditFile] = useState(null);
    const [isSavingEdit, setIsSavingEdit] = useState(false);
    const editFileInputRef = useRef(null);

    // Soft Delete Dialog state
    const [deleteOpen, setDeleteOpen] = useState(false);
    const [deleteTarget, setDeleteTarget] = useState(null);
    const [isDeleting, setIsDeleting] = useState(false);

    // Restore Dialog state
    const [restoreOpen, setRestoreOpen] = useState(false);
    const [restoreTarget, setRestoreTarget] = useState(null);
    const [isRestoring, setIsRestoring] = useState(false);

    // Permanent Delete Dialog state
    const [permDeleteOpen, setPermDeleteOpen] = useState(false);
    const [permDeleteTarget, setPermDeleteTarget] = useState(null);
    const [isPermDeleting, setIsPermDeleting] = useState(false);

    const loadDesignsData = useCallback(async () => {
        setLoading(true);
        setLoadError(null);

        if (!canViewDesigns && !canViewDeleted) {
            setDrawings([]);
            setDeletedDrawings([]);
            setLoading(false);
            return;
        }

        if (canViewDesigns) {
            try {
                const activeData = await getDesigns({ clientId });
                const liveActive = Array.isArray(activeData) ? activeData : [];
                setDrawings(liveActive);
            } catch (err) {
                setDrawings([]);
                setDeletedDrawings([]);
                setLoadError(err?.message || "Failed to load design files.");
                setLoading(false);
                return;
            }
        } else {
            setDrawings([]);
        }

        if (canViewDeleted) {
            try {
                const deletedData = await fetchDeletedDesigns({ clientId });
                setDeletedDrawings(Array.isArray(deletedData) ? deletedData : []);
            } catch {
                // Deleted-list 403/error must not clear or fail active designs
                setDeletedDrawings([]);
            }
        } else {
            setDeletedDrawings([]);
        }

        setLoading(false);
    }, [clientId, canViewDesigns, canViewDeleted]);

    useEffect(() => {
        loadDesignsData();
    }, [loadDesignsData, version]);

    // Active types list: default types + any types present in loaded drawings
    const availableTypes = useMemo(() => {
        const set = new Set(["all", "floor_plan", "3d_render", "mood_board", "cad"]);
        const currentList = viewMode === "active" ? drawings : deletedDrawings;
        currentList.forEach((d) => {
            if (d.type) set.add(d.type);
        });
        return Array.from(set);
    }, [drawings, deletedDrawings, viewMode]);

    // Preview / Open URL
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

    // Details Modal Handlers
    const handleOpenDetails = (design) => {
        setSelectedDesign(design);
        setDetailsOpen(true);
    };

    // Edit Modal Handlers
    const handleOpenEdit = (design, e) => {
        if (e) e.stopPropagation();
        if (!canEdit) return;
        setEditTarget(design);
        setEditName(design.name || "");
        setEditType(design.type || design.designType || "floor_plan");
        setEditStatus(design.status || "draft");
        setEditVersion(design.version ?? design.versionLabel ?? "v1.0");
        setEditFile(null);
        if (editFileInputRef.current) editFileInputRef.current.value = "";
        setEditOpen(true);
    };

    const handleEditSubmit = async (e) => {
        e.preventDefault();
        if (!canEdit || !editTarget?.id) return;
        if (!editName.trim()) {
            toast.error("Drawing name is required.");
            return;
        }

        setIsSavingEdit(true);
        try {
            let payload;
            const trimmedVersion = editVersion.trim();
            if (editFile) {
                const formData = new FormData();
                formData.append("name", editName.trim());
                formData.append("design_type", editType);
                formData.append("status", editStatus);
                formData.append("version_label", trimmedVersion);
                formData.append("file", editFile);
                payload = formData;
            } else {
                payload = {
                    name: editName.trim(),
                    type: editType,
                    status: editStatus,
                    version: trimmedVersion,
                };
            }

            const updated = await updateDesignRecord(editTarget.id, payload);
            toast.success(`Drawing "${editName.trim()}" updated successfully.`);

            setDrawings((prev) =>
                prev.map((d) => (String(d.id) === String(editTarget.id) ? { ...d, ...updated } : d))
            );

            if (selectedDesign && String(selectedDesign.id) === String(editTarget.id)) {
                setSelectedDesign((prev) => ({ ...prev, ...updated }));
            }

            setEditOpen(false);
            setEditTarget(null);
            setEditFile(null);
        } catch (err) {
            toast.error(err?.message || "Failed to update drawing.");
        } finally {
            setIsSavingEdit(false);
        }
    };

    // Delete Handlers
    const handleOpenDelete = (design, e) => {
        if (e) e.stopPropagation();
        if (!canDelete) return;
        setDeleteTarget(design);
        setDeleteOpen(true);
    };

    const handleConfirmDelete = async () => {
        if (!canDelete || !deleteTarget?.id || isDeleting) return;
        setIsDeleting(true);
        try {
            await deleteDesignRecord(deleteTarget.id);
            toast.success(`"${deleteTarget.name}" moved to Recycle Bin.`);

            setDrawings((prev) => prev.filter((d) => String(d.id) !== String(deleteTarget.id)));
            setDeletedDrawings((prev) => [
                { ...deleteTarget, isDeleted: true, deletedAt: new Date().toISOString() },
                ...prev,
            ]);

            if (selectedDesign && String(selectedDesign.id) === String(deleteTarget.id)) {
                setDetailsOpen(false);
                setSelectedDesign(null);
            }

            setDeleteOpen(false);
            setDeleteTarget(null);
        } catch (err) {
            toast.error(err?.message || "Failed to delete design.");
        } finally {
            setIsDeleting(false);
        }
    };

    // Restore Handlers
    const handleOpenRestore = (design, e) => {
        if (e) e.stopPropagation();
        if (!canRestore) return;
        setRestoreTarget(design);
        setRestoreOpen(true);
    };

    const handleConfirmRestore = async () => {
        if (!canRestore || !restoreTarget?.id || isRestoring) return;
        setIsRestoring(true);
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
            setDrawings((prev) => [res?.data || { ...restoreTarget, isDeleted: false }, ...prev]);

            setRestoreOpen(false);
            setRestoreTarget(null);
        } catch (err) {
            toast.error(err?.message || "Failed to restore design.");
        } finally {
            setIsRestoring(false);
        }
    };

    // Permanent Delete Handlers
    const handleOpenPermDelete = (design, e) => {
        if (e) e.stopPropagation();
        if (!canPermanentlyDelete) return;
        setPermDeleteTarget(design);
        setPermDeleteOpen(true);
    };

    const handleConfirmPermDelete = async () => {
        if (!canPermanentlyDelete || !permDeleteTarget?.id || isPermDeleting) return;
        setIsPermDeleting(true);
        try {
            await permanentDeleteDesignRecord(permDeleteTarget.id, { actor: authUser });
            toast.success(`"${permDeleteTarget.name}" permanently deleted.`);

            setDeletedDrawings((prev) => prev.filter((d) => String(d.id) !== String(permDeleteTarget.id)));
            setPermDeleteOpen(false);
            setPermDeleteTarget(null);
        } catch (err) {
            toast.error(err?.message || "Failed to permanently delete design.");
        } finally {
            setIsPermDeleting(false);
        }
    };

    const currentList = viewMode === "active" ? drawings : deletedDrawings;

    if (!canViewDesigns && !canViewDeleted) {
        return (
            <Card className="design-studio-client-view__empty-card" data-testid="designs-restricted-state">
                <CardContent className="design-studio-client-view__empty-content">
                    <p className="design-studio-client-view__empty-title">Restricted Access</p>
                    <p className="design-studio-client-view__empty-subtitle">
                        You do not have permission to view designs.
                    </p>
                </CardContent>
            </Card>
        );
    }

    return (
        <>
            <div className="design-studio-client-view__toolbar">
                <div className="design-studio-client-view__view-toggle">
                    <Button
                        type="button"
                        variant={viewMode === "active" ? "default" : "outline"}
                        size="sm"
                        onClick={() => setViewMode("active")}
                        data-testid="tab-active-drawings"
                    >
                        Active Designs ({drawings.length})
                    </Button>
                    {canViewDeleted && (
                        <Button
                            type="button"
                            variant={viewMode === "recycle-bin" ? "default" : "outline"}
                            size="sm"
                            onClick={() => setViewMode("recycle-bin")}
                            data-testid="tab-recycle-bin"
                        >
                            Recycle Bin ({deletedDrawings.length})
                        </Button>
                    )}
                </div>

                {viewMode === "active" && canUpload && (
                    <Button
                        onClick={() => {
                            if (!canUpload) return;
                            setUploadOpen(true);
                        }}
                        data-testid="upload-drawing-btn"
                    >
                        <Upload className="design-studio-client-view__alert-icon" /> Upload Drawing
                    </Button>
                )}
            </div>

            {canUpload && (
                <DrawingUploadDialog
                    open={uploadOpen}
                    onOpenChange={setUploadOpen}
                    clientId={clientId}
                    onUploaded={() => setVersion((v) => v + 1)}
                />
            )}

            {!loading && viewMode === "active" && drawings.length > 0 && (
                <Card className="design-studio-client-view__alert-card">
                    <CardContent className="design-studio-client-view__alert-content">
                        <FileCheck className="design-studio-client-view__alert-icon" />
                        <p className="design-studio-client-view__alert-text">
                            <strong>Pending Review:</strong>{" "}
                            {
                                drawings.filter(
                                    (d) => d.status === "pending_client" || d.status === "review" || d.status === "under_review"
                                ).length
                            }{" "}
                            file(s) awaiting client sign-off for this workspace.
                        </p>
                    </CardContent>
                </Card>
            )}

            {loading ? (
                <Card className="design-studio-client-view__empty-card">
                    <CardContent className="design-studio-client-view__empty-content">
                        <p className="design-studio-client-view__empty-subtitle">Loading design files...</p>
                    </CardContent>
                </Card>
            ) : viewMode === "active" && !canViewDesigns ? (
                <Card className="design-studio-client-view__empty-card" data-testid="designs-view-restricted">
                    <CardContent className="design-studio-client-view__empty-content">
                        <p className="design-studio-client-view__empty-title">Active designs restricted</p>
                        <p className="design-studio-client-view__empty-subtitle">
                            You do not have permission to view active design files.
                        </p>
                    </CardContent>
                </Card>
            ) : loadError ? (
                <Card className="design-studio-client-view__empty-card" data-testid="designs-error-state">
                    <CardContent className="design-studio-client-view__empty-content">
                        <p className="design-studio-client-view__empty-title" style={{ color: "var(--color-danger, #b95c5c)" }}>
                            Failed to load design files
                        </p>
                        <p className="design-studio-client-view__empty-subtitle">{loadError}</p>
                        <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            onClick={loadDesignsData}
                            style={{ marginTop: "0.75rem" }}
                        >
                            Try Again
                        </Button>
                    </CardContent>
                </Card>
            ) : currentList.length === 0 ? (
                <Card className="design-studio-client-view__empty-card">
                    <CardContent className="design-studio-client-view__empty-content">
                        <p className="design-studio-client-view__empty-title">
                            {viewMode === "active" ? "No design files for this client" : "Recycle Bin is empty"}
                        </p>
                        <p className="design-studio-client-view__empty-subtitle">
                            {viewMode === "active"
                                ? "Upload drawings or link them to this client's projects."
                                : "There are no deleted drawings for this client."}
                        </p>
                    </CardContent>
                </Card>
            ) : (
                <Tabs value={selectedType} onValueChange={setSelectedType}>
                    <TabsList>
                        {availableTypes.map((t) => (
                            <TabsTrigger
                                key={t}
                                value={t}
                                className="design-studio-client-view__tab-trigger"
                                data-testid={`tab-filter-${t}`}
                            >
                                {t === "all" ? "All Files" : formatType(t)}
                            </TabsTrigger>
                        ))}
                    </TabsList>

                    {availableTypes.map((t) => (
                        <TabsContent key={t} value={t} className="design-studio-client-view__tab-content">
                            <div className="design-studio-client-view__grid">
                                {currentList
                                    .filter((d) => t === "all" || d.type === t)
                                    .map((d) => (
                                        <Card
                                            key={d.id}
                                            className="design-studio-client-view__file-card"
                                            onClick={() => handleOpenDetails(d)}
                                            tabIndex={0}
                                            role="button"
                                            onKeyDown={(e) => {
                                                if (e.key === "Enter" || e.key === " ") {
                                                    e.preventDefault();
                                                    handleOpenDetails(d);
                                                }
                                            }}
                                            data-testid={`design-card-${d.id}`}
                                        >
                                            <CardContent className="design-studio-client-view__file-content">
                                                <div className="design-studio-client-view__file-preview">
                                                    {isImageFile(d) && (d.thumbnail || d.secureUrl) ? (
                                                        <img
                                                            src={d.thumbnail || d.secureUrl}
                                                            alt={d.name}
                                                            loading="lazy"
                                                            onError={(e) => {
                                                                e.target.style.display = "none";
                                                            }}
                                                        />
                                                    ) : (
                                                        <FileText size={40} className="text-muted-foreground opacity-50" />
                                                    )}
                                                    <span className="design-studio-client-view__file-type">
                                                        {(d.type || "").replace(/_/g, " ").toUpperCase()}
                                                    </span>
                                                </div>

                                                <div className="design-studio-client-view__file-body">
                                                    <p className="design-studio-client-view__file-name" title={d.name}>
                                                        {d.name}
                                                    </p>
                                                    <div className="design-studio-client-view__file-meta">
                                                        <span className="design-studio-client-view__file-version">
                                                            {d.version || "v1.0"}
                                                        </span>
                                                        <Badge
                                                            variant={
                                                                viewMode === "recycle-bin"
                                                                    ? "destructive"
                                                                    : getStatusVariant(d.status)
                                                            }
                                                        >
                                                            {viewMode === "recycle-bin"
                                                                ? "Deleted"
                                                                : formatStatus(d.status)}
                                                        </Badge>
                                                    </div>
                                                </div>

                                                <div className="design-studio-client-view__file-actions">
                                                    {viewMode === "active" ? (
                                                        <>
                                                            <button
                                                                type="button"
                                                                className="design-studio-client-view__action-button"
                                                                title="View Details"
                                                                onClick={(e) => {
                                                                    e.stopPropagation();
                                                                    handleOpenDetails(d);
                                                                }}
                                                                data-testid={`preview-btn-${d.id}`}
                                                            >
                                                                <Eye size={16} />
                                                            </button>
                                                            <button
                                                                type="button"
                                                                className="design-studio-client-view__action-button"
                                                                title="Download"
                                                                onClick={(e) => {
                                                                    e.stopPropagation();
                                                                    handleDownload(d);
                                                                }}
                                                                data-testid={`download-btn-${d.id}`}
                                                            >
                                                                <Download size={16} />
                                                            </button>
                                                            {canEdit && (
                                                                <button
                                                                    type="button"
                                                                    className="design-studio-client-view__action-button"
                                                                    title="Edit Design"
                                                                    onClick={(e) => handleOpenEdit(d, e)}
                                                                    data-testid={`edit-btn-${d.id}`}
                                                                >
                                                                    <Edit2 size={16} />
                                                                </button>
                                                            )}
                                                            {canDelete && (
                                                                <button
                                                                    type="button"
                                                                    className="design-studio-client-view__action-button design-studio-client-view__action-button--danger"
                                                                    title="Move to Recycle Bin"
                                                                    onClick={(e) => handleOpenDelete(d, e)}
                                                                    data-testid={`delete-btn-${d.id}`}
                                                                >
                                                                    <Trash2 size={16} />
                                                                </button>
                                                            )}
                                                        </>
                                                    ) : (
                                                        <>
                                                            {canRestore && (
                                                                <button
                                                                    type="button"
                                                                    className="design-studio-client-view__action-button design-studio-client-view__action-button--restore"
                                                                    title="Restore Design"
                                                                    onClick={(e) => handleOpenRestore(d, e)}
                                                                    data-testid={`restore-btn-${d.id}`}
                                                                >
                                                                    <RotateCcw size={16} />
                                                                </button>
                                                            )}
                                                            {canPermanentlyDelete && (
                                                                <button
                                                                    type="button"
                                                                    className="design-studio-client-view__action-button design-studio-client-view__action-button--danger"
                                                                    title="Permanently Delete"
                                                                    onClick={(e) => handleOpenPermDelete(d, e)}
                                                                    data-testid={`permanent-delete-btn-${d.id}`}
                                                                >
                                                                    <Trash2 size={16} />
                                                                </button>
                                                            )}
                                                        </>
                                                    )}
                                                </div>
                                            </CardContent>
                                        </Card>
                                    ))}
                            </div>
                        </TabsContent>
                    ))}
                </Tabs>
            )}

            {/* 1. DESIGN DETAILS DIALOG */}
            <Dialog open={detailsOpen} onOpenChange={setDetailsOpen}>
                <DialogContent className="design-studio-client-view__dialog-content" data-testid="design-details-dialog">
                    <DialogHeader>
                        <DialogTitle className="flex items-center justify-between pr-4">
                            <span>{selectedDesign?.name}</span>
                        </DialogTitle>
                    </DialogHeader>

                    {selectedDesign && (
                        <div className="design-studio-client-view__details-body">
                            <div className="design-studio-client-view__preview-box">
                                {isImageFile(selectedDesign) && (selectedDesign.thumbnail || selectedDesign.secureUrl) ? (
                                    <img
                                        src={selectedDesign.thumbnail || selectedDesign.secureUrl}
                                        alt={selectedDesign.name}
                                    />
                                ) : (
                                    <div className="flex flex-col items-center gap-2 p-6 text-muted-foreground">
                                        <FileText size={48} />
                                        <span className="text-sm font-medium">
                                            {selectedDesign.originalFilename || selectedDesign.name}
                                        </span>
                                    </div>
                                )}
                            </div>

                            <div className="design-studio-client-view__meta-grid">
                                <div className="design-studio-client-view__meta-item">
                                    <span className="design-studio-client-view__meta-label">Category / Type</span>
                                    <span className="design-studio-client-view__meta-value">
                                        {formatType(selectedDesign.type)}
                                    </span>
                                </div>
                                <div className="design-studio-client-view__meta-item">
                                    <span className="design-studio-client-view__meta-label">Status</span>
                                    <span className="design-studio-client-view__meta-value">
                                        <Badge variant={getStatusVariant(selectedDesign.status)}>
                                            {formatStatus(selectedDesign.status)}
                                        </Badge>
                                    </span>
                                </div>
                                <div className="design-studio-client-view__meta-item">
                                    <span className="design-studio-client-view__meta-label">Version</span>
                                    <span className="design-studio-client-view__meta-value">
                                        {selectedDesign.version || "v1.0"}
                                    </span>
                                </div>
                                <div className="design-studio-client-view__meta-item">
                                    <span className="design-studio-client-view__meta-label">Project</span>
                                    <span className="design-studio-client-view__meta-value">
                                        {selectedDesign.projectName || "Standard Project"}
                                    </span>
                                </div>
                                <div className="design-studio-client-view__meta-item">
                                    <span className="design-studio-client-view__meta-label">Original File</span>
                                    <span className="design-studio-client-view__meta-value">
                                        {selectedDesign.originalFilename || selectedDesign.name}
                                    </span>
                                </div>
                                <div className="design-studio-client-view__meta-item">
                                    <span className="design-studio-client-view__meta-label">File Size</span>
                                    <span className="design-studio-client-view__meta-value">
                                        {formatFileSize(selectedDesign.fileSize)}
                                    </span>
                                </div>
                                <div className="design-studio-client-view__meta-item">
                                    <span className="design-studio-client-view__meta-label">Uploaded By</span>
                                    <span className="design-studio-client-view__meta-value">
                                        {selectedDesign.uploadedBy || "Team"}
                                    </span>
                                </div>
                                <div className="design-studio-client-view__meta-item">
                                    <span className="design-studio-client-view__meta-label">Date</span>
                                    <span className="design-studio-client-view__meta-value">
                                        {formatDate(selectedDesign.updatedAt || selectedDesign.createdAt)}
                                    </span>
                                </div>
                            </div>

                            <div className="design-studio-client-view__dialog-actions">
                                <Button
                                    type="button"
                                    variant="outline"
                                    size="sm"
                                    onClick={() => handlePreview(selectedDesign)}
                                >
                                    <ExternalLink size={15} style={{ marginRight: "0.375rem" }} /> Open Preview
                                </Button>
                                <Button
                                    type="button"
                                    variant="outline"
                                    size="sm"
                                    onClick={() => handleDownload(selectedDesign)}
                                >
                                    <Download size={15} style={{ marginRight: "0.375rem" }} /> Download
                                </Button>
                                {canEdit && (
                                    <Button
                                        type="button"
                                        variant="outline"
                                        size="sm"
                                        onClick={() => {
                                            setDetailsOpen(false);
                                            handleOpenEdit(selectedDesign);
                                        }}
                                        data-testid="details-edit-btn"
                                    >
                                        <Edit2 size={15} style={{ marginRight: "0.375rem" }} /> Edit
                                    </Button>
                                )}
                                {canDelete && (
                                    <Button
                                        type="button"
                                        variant="destructive"
                                        size="sm"
                                        onClick={() => {
                                            setDetailsOpen(false);
                                            handleOpenDelete(selectedDesign);
                                        }}
                                        data-testid="details-delete-btn"
                                    >
                                        <Trash2 size={15} style={{ marginRight: "0.375rem" }} /> Delete
                                    </Button>
                                )}
                            </div>
                        </div>
                    )}
                </DialogContent>
            </Dialog>

            {/* 2. EDIT DESIGN DIALOG */}
            <Dialog open={editOpen} onOpenChange={setEditOpen}>
                <DialogContent className="design-studio-client-view__dialog-content" data-testid="design-edit-dialog">
                    <DialogHeader>
                        <DialogTitle>Edit Drawing</DialogTitle>
                    </DialogHeader>

                    <form onSubmit={handleEditSubmit} className="design-studio-client-view__form">
                        <div className="design-studio-client-view__form-field">
                            <Label htmlFor="edit-name">Drawing Name <span style={{ color: "var(--color-danger, #ef4444)" }}>*</span></Label>
                            <Input
                                id="edit-name"
                                value={editName}
                                onChange={(e) => setEditName(e.target.value)}
                                placeholder="e.g. Master Bedroom Render"
                                required
                                data-testid="edit-design-name-input"
                            />
                        </div>

                        <div className="design-studio-client-view__form-field">
                            <Label htmlFor="edit-type">Design Type</Label>
                            <Select
                                id="edit-type"
                                value={editType}
                                onChange={(e) => setEditType(e.target.value)}
                                data-testid="edit-design-type-select"
                            >
                                {DRAWING_TYPES.map((t) => (
                                    <option key={t} value={t}>
                                        {formatType(t)}
                                    </option>
                                ))}
                            </Select>
                        </div>

                        <div className="design-studio-client-view__form-field">
                            <Label htmlFor="edit-status">Status</Label>
                            <Select
                                id="edit-status"
                                value={editStatus}
                                onChange={(e) => setEditStatus(e.target.value)}
                                data-testid="edit-design-status-select"
                            >
                                {STATUS_OPTIONS.map((s) => (
                                    <option key={s.value} value={s.value}>
                                        {s.label}
                                    </option>
                                ))}
                            </Select>
                        </div>

                        <div className="design-studio-client-view__form-field">
                            <Label htmlFor="edit-version">Version Label</Label>
                            <Input
                                id="edit-version"
                                value={editVersion}
                                onChange={(e) => setEditVersion(e.target.value)}
                                placeholder="e.g. v1.1 or Rev-B"
                                data-testid="edit-design-version-input"
                            />
                        </div>

                        <div className="design-studio-client-view__form-field">
                            <Label htmlFor="edit-file">Replacement File (Optional)</Label>
                            <Input
                                id="edit-file"
                                ref={editFileInputRef}
                                type="file"
                                accept={ALLOWED_EXTENSIONS}
                                onChange={(e) => setEditFile(e.target.files?.[0] || null)}
                                data-testid="edit-design-file-input"
                            />
                            <span style={{ fontSize: "0.75rem", color: "var(--color-muted-foreground, #6b7280)" }}>
                                Leave empty to keep existing file. Accepted: PDF, CAD, Images, ZIP.
                            </span>
                        </div>

                        <div className="design-studio-client-view__dialog-actions">
                            <Button
                                type="button"
                                variant="outline"
                                onClick={() => setEditOpen(false)}
                                disabled={isSavingEdit}
                            >
                                Cancel
                            </Button>
                            <Button
                                type="submit"
                                disabled={isSavingEdit || !editName.trim()}
                                data-testid="edit-design-submit-btn"
                            >
                                {isSavingEdit ? "Saving..." : "Save Changes"}
                            </Button>
                        </div>
                    </form>
                </DialogContent>
            </Dialog>

            {/* 3. SOFT DELETE CONFIRMATION DIALOG */}
            <Dialog open={deleteOpen} onOpenChange={setDeleteOpen}>
                <DialogContent className="design-studio-client-view__dialog-content" data-testid="design-delete-dialog">
                    <DialogHeader>
                        <DialogTitle>Move Drawing to Recycle Bin</DialogTitle>
                    </DialogHeader>

                    <div className="design-studio-client-view__dialog-body">
                        <p>
                            Are you sure you want to delete <strong>{deleteTarget?.name}</strong>?
                        </p>
                        <div className="design-studio-client-view__dialog-alert design-studio-client-view__dialog-alert--warning">
                            <AlertTriangle size={16} style={{ marginRight: "0.5rem", flexShrink: 0 }} />
                            <span>
                                This drawing will be moved to the Recycle Bin. You can restore it anytime.
                            </span>
                        </div>

                        <div className="design-studio-client-view__dialog-actions">
                            <Button
                                type="button"
                                variant="outline"
                                size="sm"
                                onClick={() => setDeleteOpen(false)}
                                disabled={isDeleting}
                            >
                                Cancel
                            </Button>
                            <Button
                                type="button"
                                variant="destructive"
                                size="sm"
                                onClick={handleConfirmDelete}
                                disabled={isDeleting}
                                data-testid="confirm-delete-btn"
                            >
                                {isDeleting ? "Deleting..." : "Move to Recycle Bin"}
                            </Button>
                        </div>
                    </div>
                </DialogContent>
            </Dialog>

            {/* 4. RESTORE CONFIRMATION DIALOG */}
            <Dialog open={restoreOpen} onOpenChange={setRestoreOpen}>
                <DialogContent className="design-studio-client-view__dialog-content">
                    <DialogHeader>
                        <DialogTitle>Restore Drawing</DialogTitle>
                    </DialogHeader>

                    <div className="design-studio-client-view__dialog-body">
                        <p>
                            Restore <strong>{restoreTarget?.name}</strong> to active designs?
                        </p>
                        <div className="design-studio-client-view__dialog-alert design-studio-client-view__dialog-alert--info">
                            <RotateCcw size={16} style={{ marginRight: "0.5rem", flexShrink: 0 }} />
                            <span>
                                The drawing record will be restored and visible to team members and clients.
                            </span>
                        </div>

                        <div className="design-studio-client-view__dialog-actions">
                            <Button
                                type="button"
                                variant="outline"
                                size="sm"
                                onClick={() => setRestoreOpen(false)}
                                disabled={isRestoring}
                            >
                                Cancel
                            </Button>
                            <Button
                                type="button"
                                size="sm"
                                onClick={handleConfirmRestore}
                                disabled={isRestoring}
                                data-testid="confirm-restore-btn"
                            >
                                {isRestoring ? "Restoring..." : "Restore Drawing"}
                            </Button>
                        </div>
                    </div>
                </DialogContent>
            </Dialog>

            {/* 5. PERMANENT DELETE CONFIRMATION DIALOG */}
            <Dialog open={permDeleteOpen} onOpenChange={setPermDeleteOpen}>
                <DialogContent className="design-studio-client-view__dialog-content">
                    <DialogHeader>
                        <DialogTitle>Permanently Delete Drawing</DialogTitle>
                    </DialogHeader>

                    <div className="design-studio-client-view__dialog-body">
                        <p>
                            Permanently delete <strong>{permDeleteTarget?.name}</strong>?
                        </p>
                        <div className="design-studio-client-view__dialog-alert design-studio-client-view__dialog-alert--danger">
                            <AlertTriangle size={16} style={{ marginRight: "0.5rem", flexShrink: 0 }} />
                            <span>
                                This action cannot be undone. The design record and remote Cloudinary asset will be permanently erased.
                            </span>
                        </div>

                        <div className="design-studio-client-view__dialog-actions">
                            <Button
                                type="button"
                                variant="outline"
                                size="sm"
                                onClick={() => setPermDeleteOpen(false)}
                                disabled={isPermDeleting}
                            >
                                Cancel
                            </Button>
                            <Button
                                type="button"
                                variant="destructive"
                                size="sm"
                                onClick={handleConfirmPermDelete}
                                disabled={isPermDeleting}
                                data-testid="confirm-perm-delete-btn"
                            >
                                {isPermDeleting ? "Erasing..." : "Permanently Delete"}
                            </Button>
                        </div>
                    </div>
                </DialogContent>
            </Dialog>
        </>
    );
}
