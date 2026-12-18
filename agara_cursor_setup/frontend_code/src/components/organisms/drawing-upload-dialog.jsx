"use client";
import { useState, useEffect, useRef } from "react";
import { toast } from "sonner";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Button } from "@/components/common/Button";
import { Input } from "@/components/common/Input";
import { Label } from "@/components/common/Label";
import { Select } from "@/components/common/Select";
import { getProjects } from "@/lib/api";
import { getAuthUser, hasPermission, isClientUser } from "@/lib/auth/session";
import { uploadDesign } from "@/services/designsService";
import "@/assets/styles/components/DrawingUploadDialog.scss";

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

function resolveSafeDrawingType(candidate) {
    return DRAWING_TYPES.includes(candidate) ? candidate : "floor_plan";
}

const ALLOWED_FILE_EXTENSIONS = ".jpg,.jpeg,.png,.webp,.gif,.pdf,.zip,.dwg,.dxf,.skp,.rvt,.cad";
const MAX_FILE_SIZE_BYTES = 524_288_000; // 500 MB (500 MiB = 500 * 1024 * 1024 bytes)

export function DrawingUploadDialog({
    open,
    onOpenChange,
    clientId,
    projectId: propProjectId,
    defaultType = "floor_plan",
    onUploaded
}) {
    const authUser = getAuthUser();
    const canUploadDesigns = !isClientUser(authUser) && hasPermission(authUser, "designs.upload");
    const [projects, setProjects] = useState([]);
    const [projectsError, setProjectsError] = useState("");
    const [projectId, setProjectId] = useState(propProjectId ? String(propProjectId) : "");
    const [name, setName] = useState("");
    const [type, setType] = useState(() => resolveSafeDrawingType(defaultType));
    const [file, setFile] = useState(null);
    const [isSubmitting, setIsSubmitting] = useState(false);
    const fileInputRef = useRef(null);

    useEffect(() => {
        if (!open || !canUploadDesigns) {
            setFile(null);
            setName("");
            setProjectsError("");
            if (fileInputRef.current) fileInputRef.current.value = "";
            return;
        }
        let cancelled = false;
        setProjectsError("");

        setType(resolveSafeDrawingType(defaultType));

        getProjects()
            .then((data) => {
                if (cancelled) return;
                const list = Array.isArray(data) ? data : data?.data || data?.results || [];
                const clientFiltered = clientId
                    ? list.filter((p) => String(p.client) === String(clientId) || String(p.clientId) === String(clientId))
                    : list;
                const available = clientFiltered.length > 0 ? clientFiltered : list;
                setProjects(available);

                setProjectId((current) => {
                    if (propProjectId) return String(propProjectId);
                    return current || (available.length > 0 ? String(available[0].id) : "");
                });
            })
            .catch((err) => {
                if (cancelled) return;
                setProjects([]);
                setProjectsError(err?.message || "Failed to load projects.");
                if (propProjectId) {
                    setProjectId(String(propProjectId));
                }
            });

        return () => {
            cancelled = true;
        };
    }, [open, clientId, propProjectId, defaultType, canUploadDesigns]);

    const handleFileChange = (e) => {
        const selected = e.target.files?.[0];
        if (!selected) {
            setFile(null);
            return;
        }

        if (selected.size > MAX_FILE_SIZE_BYTES) {
            toast.error("File exceeds 500MB maximum limit. Please choose a smaller file.");
            e.target.value = "";
            setFile(null);
            return;
        }

        setFile(selected);
        if (!name.trim()) {
            const baseName = selected.name.replace(/\.[^/.]+$/, "").replace(/[_-]/g, " ");
            setName(baseName);
        }
    };

    const handleSubmit = async (e) => {
        e.preventDefault();
        if (!canUploadDesigns) {
            toast.error("You do not have permission to upload designs.");
            return;
        }
        const targetProjectId = projectId || propProjectId;
        if (!targetProjectId) {
            toast.error("Please select a project.");
            return;
        }

        if (!name.trim()) {
            toast.error("Drawing name is required.");
            return;
        }

        if (!DRAWING_TYPES.includes(type)) {
            toast.error("Please select a valid design type.");
            return;
        }

        if (!file) {
            toast.error("Please select a design file to upload.");
            return;
        }

        setIsSubmitting(true);
        try {
            await uploadDesign({
                projectId: targetProjectId,
                name: name.trim(),
                type,
                status: "draft",
                version: "v1.0",
                file,
            });
            toast.success("Drawing uploaded successfully", { description: `${name.trim()} added as draft v1.0` });
            if (onUploaded) onUploaded();
            onOpenChange(false);
            setName("");
            setFile(null);
            if (fileInputRef.current) fileInputRef.current.value = "";
        } catch (err) {
            toast.error(err?.message || "Failed to upload drawing.");
        } finally {
            setIsSubmitting(false);
        }
    };

    return (
        <Dialog open={open} onOpenChange={onOpenChange}>
            <DialogContent className="drawing-upload-dialog__content">
                <DialogHeader>
                    <DialogTitle>Upload Drawing</DialogTitle>
                </DialogHeader>
                <form onSubmit={handleSubmit} className="drawing-upload-dialog__form">
                    {projectsError && (
                        <div
                            role="alert"
                            data-testid="drawing-upload-projects-error"
                            style={{ color: "var(--color-danger, #ef4444)", fontSize: "0.875rem", marginBottom: "0.75rem" }}
                        >
                            {projectsError}
                        </div>
                    )}
                    <div className="drawing-upload-dialog__field">
                        <Label>Project</Label>
                        <Select value={projectId} onChange={(e) => setProjectId(e.target.value)} disabled={Boolean(propProjectId)}>
                            {projects.length === 0 && !propProjectId && (
                                <option value="">{projectsError ? "Unable to load projects" : "Select a project..."}</option>
                            )}
                            {propProjectId && !projects.some((p) => String(p.id) === String(propProjectId)) && (
                                <option value={String(propProjectId)}>Project #{propProjectId}</option>
                            )}
                            {projects.map((p) => (
                                <option key={p.id} value={p.id}>{p.name}</option>
                            ))}
                        </Select>
                    </div>

                    <div className="drawing-upload-dialog__field">
                        <Label>Design File <span style={{ color: "var(--color-danger, #ef4444)" }}>*</span></Label>
                        <Input
                            ref={fileInputRef}
                            type="file"
                            accept={ALLOWED_FILE_EXTENSIONS}
                            onChange={handleFileChange}
                            required
                        />
                        <span style={{ fontSize: "0.75rem", color: "var(--color-muted-foreground, #6b7280)" }}>
                            Accepted: PDF, CAD (DWG, DXF, RVT, SKP), Images (JPG, PNG, WebP), ZIP. Max 500 MB.
                        </span>
                    </div>

                    <div className="drawing-upload-dialog__field">
                        <Label>File name</Label>
                        <Input
                            value={name}
                            onChange={(e) => setName(e.target.value)}
                            placeholder="e.g. Ground Floor Plan v2.5"
                            required
                        />
                    </div>

                    <div className="drawing-upload-dialog__field">
                        <Label>Type</Label>
                        <Select value={type} onChange={(e) => setType(e.target.value)}>
                            {DRAWING_TYPES.map((t) => (
                                <option key={t} value={t}>{t.replace(/_/g, " ")}</option>
                            ))}
                        </Select>
                    </div>

                    <div className="drawing-upload-dialog__actions">
                        <Button
                            type="button"
                            variant="outline"
                            onClick={() => onOpenChange(false)}
                            disabled={isSubmitting}
                        >
                            Cancel
                        </Button>
                        <Button type="submit" disabled={isSubmitting || !file}>
                            {isSubmitting ? "Uploading..." : "Upload"}
                        </Button>
                    </div>
                </form>
            </DialogContent>
        </Dialog>
    );
}
