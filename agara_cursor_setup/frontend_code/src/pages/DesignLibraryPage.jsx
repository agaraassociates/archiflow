import { useState, useEffect } from "react";
import { useParams, Link, Navigate, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import {
    FolderOpen,
    FolderPlus,
    MoreVertical,
    Trash2,
    Edit2,
    ArrowLeft,
} from "lucide-react";
import { getProjectById, getProjectDesigns } from "@/lib/api";
import { getAuthUser, hasPermission, isClientUser } from "@/lib/auth/session";
import { PageHeader } from "@/components/templates/page-header";
import { Button } from "@/components/common/Button";
import { Card } from "@/components/common/Card";
import { CreateDesignFolderModal } from "@/components/modals/create-design-folder-modal";
import "@/assets/styles/pages/DesignLibraryPage.scss";

const DESIGN_FOLDER_TEMPLATES = [
    { id: "concept_design", label: "Concept Design", description: "Conceptual designs and sketches", icon: "📐" },
    { id: "floor_plan", label: "Floor Plans", description: "Floor plan layouts and dimensions", icon: "📐" },
    { id: "furniture_layout", label: "Furniture Layout", description: "Furniture and space planning", icon: "🛋️" },
    { id: "electrical_layout", label: "Electrical Layout", description: "Electrical plans and schematics", icon: "⚡" },
    { id: "plumbing_layout", label: "Plumbing Layout", description: "Plumbing plans and specifications", icon: "🚰" },
    { id: "ceiling_layout", label: "Ceiling Layout", description: "Ceiling designs and layouts", icon: "🎨" },
    { id: "elevation", label: "Elevations", description: "Front, side and elevation drawings", icon: "🏢" },
    { id: "section", label: "Sections", description: "Cross sections and details", icon: "📋" },
    { id: "working_drawing", label: "Working Drawings", description: "Detailed working drawings", icon: "📄" },
    { id: "structural_drawing", label: "Structural Drawings", description: "Structural plans and details", icon: "🏗️" },
    { id: "approval_drawing", label: "Approval Drawings", description: "Municipal approval drawings", icon: "✅" },
    { id: "3d_render", label: "3D Renders", description: "3D visualizations", icon: "🎬" },
    { id: "walkthrough_video", label: "Walkthrough Videos", description: "Project walkthroughs", icon: "🎥" },
    { id: "other", label: "Other Designs", description: "Other project design files", icon: "📁" },
];

export function DesignLibraryPage() {
    const { projectId } = useParams();
    const navigate = useNavigate();
    const authUser = getAuthUser();
    const isClient = isClientUser(authUser);
    const canViewDesigns = isClient || hasPermission(authUser, "designs.view");
    const canUploadDesigns = !isClient && hasPermission(authUser, "designs.upload");
    const [project, setProject] = useState(null);
    const [loading, setLoading] = useState(true);
    const [loadError, setLoadError] = useState(null);
    const [notFound, setNotFound] = useState(false);
    const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
    const [folders, setFolders] = useState(() =>
        DESIGN_FOLDER_TEMPLATES.map((template) => ({
            ...template,
            fileCount: 0,
            createdAt: new Date().toISOString(),
        }))
    );

    useEffect(() => {
        if (!canViewDesigns) {
            setLoading(false);
            return;
        }
        let cancelled = false;
        setLoading(true);
        setLoadError(null);
        setNotFound(false);

        Promise.all([
            getProjectById(projectId),
            getProjectDesigns(projectId)
        ])
            .then(([projData, designsData]) => {
                if (cancelled) return;
                if (!projData) {
                    setNotFound(true);
                } else {
                    setProject(projData);
                    const designs = Array.isArray(designsData) ? designsData : [];
                    setFolders((prev) =>
                        prev.map((folder) => {
                            const count = designs.filter((d) => d.type === folder.id).length;
                            return { ...folder, fileCount: count };
                        })
                    );
                }
                setLoading(false);
            })
            .catch((err) => {
                if (cancelled) return;
                console.error("Failed to load design library data", err);
                if (err?.status === 404) {
                    setNotFound(true);
                } else {
                    setLoadError(err?.message || "Failed to load design library.");
                }
                setLoading(false);
            });

        return () => {
            cancelled = true;
        };
    }, [projectId, canViewDesigns]);

    if (!canViewDesigns) {
        return (
            <div className="design-library" data-testid="design-library-restricted-state">
                <div style={{ padding: "3rem", textAlign: "center" }}>
                    <p style={{ fontWeight: 600 }}>Restricted Access</p>
                    <p style={{ marginTop: "0.5rem" }}>You do not have permission to view the design library.</p>
                </div>
            </div>
        );
    }

    if (loading) {
        return (
            <div className="design-library">
                <div style={{ padding: "3rem", textAlign: "center" }}>
                    <p>Loading design library...</p>
                </div>
            </div>
        );
    }

    if (loadError) {
        return (
            <div className="design-library" data-testid="design-library-error-state">
                <div style={{ padding: "3rem", textAlign: "center" }}>
                    <p style={{ color: "var(--color-danger, #b95c5c)", fontWeight: 600 }}>Failed to load design library</p>
                    <p style={{ marginTop: "0.5rem" }}>{loadError}</p>
                    <Link to={`/app/projects/${projectId}`} className="design-library__back-link" style={{ display: "inline-flex", marginTop: "1rem" }}>
                        <ArrowLeft size={16} /> Back to Project
                    </Link>
                </div>
            </div>
        );
    }

    if (notFound || !project) {
        return <Navigate to="/app/projects" replace />;
    }

    const handleCreateFolder = (folderData) => {
        const newFolder = {
            id: `custom-${Date.now()}`,
            label: folderData.name,
            description: folderData.description,
            icon: "📁",
            fileCount: 0,
            createdAt: new Date().toISOString(),
            isCustom: true,
        };
        setFolders((prev) => [newFolder, ...prev]);
        setIsCreateModalOpen(false);
        toast.info(`Folder "${folderData.name}" created for this session (not saved to server).`);
    };

    const handleDeleteFolder = (folderId) => {
        const folder = folders.find((f) => f.id === folderId);
        setFolders((prev) => prev.filter((f) => f.id !== folderId));
        toast.success(`Folder "${folder?.label}" deleted`);
    };

    const handleRenameFolder = (folderId) => {
        toast.info("Rename folder - Feature coming soon");
    };

    return (
        <div className="design-library">
            {/* Header */}
            <div className="design-library__header">
                <Link to={`/app/projects/${projectId}`} className="design-library__back-link">
                    <ArrowLeft size={20} />
                </Link>
                <PageHeader title="Design Library" description="Manage all project design files and documents.">
                    {canUploadDesigns && (
                        <div className="design-library__actions">
                            <Button
                                variant="secondary"
                                size="sm"
                                onClick={() => setIsCreateModalOpen(true)}
                            >
                                <FolderPlus size={16} />
                                Create Folder
                            </Button>
                        </div>
                    )}
                </PageHeader>
            </div>

            {/* Folder Grid */}
            <div className="design-library__folders-grid">
                {folders.map((folder) => {
                    const folderCardContent = (
                        <>
                            <div className="design-library__folder-icon">
                                {folder.icon}
                            </div>
                            <div className="design-library__folder-info">
                                <h3 className="design-library__folder-name">
                                    {folder.label}
                                    {folder.isCustom && (
                                        <span style={{ fontSize: "0.65rem", padding: "2px 6px", borderRadius: "4px", background: "rgba(100, 116, 139, 0.12)", color: "#64748b", marginLeft: "0.5rem", fontWeight: 500 }}>
                                            Session Only
                                        </span>
                                    )}
                                </h3>
                                <p className="design-library__folder-description">{folder.description}</p>
                                <p className="design-library__folder-count">
                                    {folder.isCustom
                                        ? "Session-only (not saved to server)"
                                        : `${folder.fileCount} ${folder.fileCount === 1 ? "file" : "files"}`}
                                </p>
                            </div>
                        </>
                    );

                    return (
                    <div key={folder.id} className="design-library__folder-card">
                        {folder.isCustom ? (
                            <div
                                role="button"
                                tabIndex={0}
                                className="design-library__folder-link"
                                data-testid={`custom-folder-${folder.id}`}
                                onClick={() => {
                                    toast.info("Session-only folders are not saved to the server and cannot accept file uploads. Choose a standard design category folder instead.");
                                }}
                                onKeyDown={(e) => {
                                    if (e.key === "Enter" || e.key === " ") {
                                        e.preventDefault();
                                        toast.info("Session-only folders are not saved to the server and cannot accept file uploads. Choose a standard design category folder instead.");
                                    }
                                }}
                            >
                                {folderCardContent}
                            </div>
                        ) : (
                            <Link
                                to={`/app/projects/${projectId}/designs/${folder.id}`}
                                className="design-library__folder-link"
                            >
                                {folderCardContent}
                            </Link>
                        )}

                        {folder.isCustom && (
                            <div className="design-library__folder-actions">
                                <button
                                    type="button"
                                    className="design-library__action-button"
                                    title="More options"
                                    onClick={(e) => {
                                        e.stopPropagation();
                                    }}
                                >
                                    <MoreVertical size={18} />
                                    <div className="design-library__dropdown-menu">
                                        <button
                                            className="design-library__dropdown-item"
                                            onClick={(e) => {
                                                e.stopPropagation();
                                                handleRenameFolder(folder.id);
                                            }}
                                        >
                                            <Edit2 size={16} /> Rename
                                        </button>
                                        <button
                                            className="design-library__dropdown-item design-library__dropdown-item--danger"
                                            onClick={(e) => {
                                                e.stopPropagation();
                                                handleDeleteFolder(folder.id);
                                            }}
                                        >
                                            <Trash2 size={16} /> Delete
                                        </button>
                                    </div>
                                </button>
                            </div>
                        )}
                    </div>
                    );
                })}
            </div>

            {/* Empty State */}
            {folders.length === 0 && (
                <div className="design-library__empty-state">
                    <FolderOpen size={48} />
                    <h3>No design folders</h3>
                    <p>Create your first folder to start organizing design documents.</p>
                    <Button onClick={() => setIsCreateModalOpen(true)}>
                        <FolderPlus size={16} />
                        Create Folder
                    </Button>
                </div>
            )}

            {/* Create Folder Modal */}
            <CreateDesignFolderModal
                isOpen={isCreateModalOpen}
                onClose={() => setIsCreateModalOpen(false)}
                onCreateFolder={handleCreateFolder}
            />
        </div>
    );
}
