"use client";

import { useCallback, useEffect, useId, useRef, useState } from "react";
import { toast } from "sonner";
import { Loader2, Upload } from "lucide-react";
import {
    Dialog,
    DialogContent,
    DialogHeader,
    DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/common/Button";
import { Input } from "@/components/common/Input";
import { Label } from "@/components/common/Label";
import { Select } from "@/components/common/Select";
import { getClients, getProjects, mapApiProjects } from "@/lib/api";
import { getAuthUser, hasPermission, isClientUser } from "@/lib/auth/session";
import { uploadDocument } from "@/services/documentsService";
import "@/assets/styles/components/DocumentUploadDialog.scss";

export const DOCUMENT_TYPE_OPTIONS = [
    { value: "general", label: "General" },
    { value: "site_photo", label: "Site Photo" },
    { value: "contract", label: "Contract" },
    { value: "agreement", label: "Agreement" },
    { value: "report", label: "Report" },
    { value: "specification", label: "Specification" },
    { value: "drawing", label: "Drawing" },
    { value: "invoice", label: "Invoice" },
    { value: "other", label: "Other" },
];

const MAX_FILE_SIZE_BYTES = 524_288_000; // 500 MB (500 MiB = 500 * 1024 * 1024 bytes)

export function DocumentUploadDialog({
    open,
    onOpenChange,
    clientId: propClientId,
    projectId: propProjectId,
    defaultType = "general",
    lockType = false,
    title,
    accept,
    onUploaded,
}) {
    const nameId = useId();
    const typeId = useId();
    const clientIdField = useId();
    const projectIdField = useId();
    const fileId = useId();

    const [clients, setClients] = useState([]);
    const [projects, setProjects] = useState([]);
    const [loadingOptions, setLoadingOptions] = useState(false);
    const [lookupError, setLookupError] = useState("");
    const activeRequestRef = useRef(0);

    const [name, setName] = useState("");
    const [type, setType] = useState(defaultType || "general");
    const authUser = getAuthUser();
    const canUploadDocuments = !isClientUser(authUser) && hasPermission(authUser, "documents.upload");
    const canUploadReports = canUploadDocuments && hasPermission(authUser, "finance.view");
    const visibleDocumentTypeOptions = DOCUMENT_TYPE_OPTIONS.filter(
        (opt) => opt.value !== "report" || canUploadReports
    );
    const [selectedClientId, setSelectedClientId] = useState(propClientId ? String(propClientId) : "");
    const [selectedProjectId, setSelectedProjectId] = useState(propProjectId ? String(propProjectId) : "");
    const [isInternal, setIsInternal] = useState(true);
    const [file, setFile] = useState(null);

    const [error, setError] = useState("");
    const [fileError, setFileError] = useState("");
    const [isSubmitting, setIsSubmitting] = useState(false);

    const loadLookupOptions = useCallback(async () => {
        const requestId = ++activeRequestRef.current;
        setLoadingOptions(true);
        setLookupError("");

        try {
            const [clientList, projectRes] = await Promise.all([
                getClients(),
                getProjects(),
            ]);
            if (requestId !== activeRequestRef.current) return;

            const normalizedClients = Array.isArray(clientList) ? clientList : [];
            const normalizedProjects = mapApiProjects(projectRes);
            setClients(normalizedClients);
            setProjects(Array.isArray(normalizedProjects) ? normalizedProjects : []);
            setLoadingOptions(false);

            if (propProjectId) {
                const found = (Array.isArray(normalizedProjects) ? normalizedProjects : []).find(
                    (p) => String(p.id) === String(propProjectId)
                );
                const projClient = found?.clientId ?? found?.client;
                if (projClient && !propClientId) {
                    setSelectedClientId(String(projClient));
                }
            }
        } catch (err) {
            if (requestId !== activeRequestRef.current) return;
            setClients([]);
            setProjects([]);
            setLookupError(err?.message || "Failed to load clients and projects.");
            setLoadingOptions(false);
        }
    }, [propClientId, propProjectId]);

    // Load clients & projects when dialog opens
    useEffect(() => {
        if (!open || !canUploadDocuments) {
            activeRequestRef.current += 1;
            return;
        }
        setError("");
        setFileError("");
        setLookupError("");
        const initialType = defaultType || "general";
        setType(initialType === "report" && !canUploadReports ? "general" : initialType);
        setIsInternal(true);

        if (propClientId) {
            setSelectedClientId(String(propClientId));
        }
        if (propProjectId) {
            setSelectedProjectId(String(propProjectId));
        }

        loadLookupOptions();

        return () => {
            activeRequestRef.current += 1;
        };
    }, [open, propClientId, propProjectId, defaultType, loadLookupOptions, canUploadDocuments, canUploadReports]);

    // Filter projects for selected client
    const availableProjects = selectedClientId
        ? projects.filter(
            (p) => String(p.clientId ?? p.client ?? "") === String(selectedClientId)
        )
        : projects;

    const handleClientChange = (newClientId) => {
        setSelectedClientId(newClientId);
        // If a project was selected that doesn't belong to the newly selected client, clear it
        if (newClientId && selectedProjectId) {
            const currentProj = projects.find((p) => String(p.id) === String(selectedProjectId));
            if (currentProj && String(currentProj.clientId ?? currentProj.client ?? "") !== String(newClientId)) {
                setSelectedProjectId("");
            }
        }
    };

    const handleProjectChange = (newProjectId) => {
        setSelectedProjectId(newProjectId);
        if (newProjectId) {
            const currentProj = projects.find((p) => String(p.id) === String(newProjectId));
            const projClient = currentProj?.clientId ?? currentProj?.client;
            if (projClient && (!selectedClientId || String(selectedClientId) !== String(projClient))) {
                setSelectedClientId(String(projClient));
            }
        }
    };

    const handleFileChange = (e) => {
        const selected = e.target.files?.[0] || null;
        setFile(selected);
        if (selected) {
            if (selected.size > MAX_FILE_SIZE_BYTES) {
                setFileError("File exceeds the maximum allowed size of 500 MB.");
            } else if (selected.size === 0) {
                setFileError("Selected file is empty.");
            } else {
                setFileError("");
                if (!name.trim()) {
                    const baseName = selected.name.replace(/\.[^/.]+$/, "");
                    setName(baseName);
                }
            }
        } else {
            setFileError("");
        }
    };

    const resetForm = () => {
        setName("");
        setType(defaultType || "general");
        setSelectedClientId(propClientId ? String(propClientId) : "");
        setSelectedProjectId(propProjectId ? String(propProjectId) : "");
        setIsInternal(true);
        setFile(null);
        setError("");
        setFileError("");
    };

    const handleClose = () => {
        if (isSubmitting) return;
        resetForm();
        onOpenChange?.(false);
    };

    const handleSubmit = async (e) => {
        e.preventDefault();
        setError("");

        if (!canUploadDocuments) {
            const message = "You do not have permission to upload documents.";
            setError(message);
            toast.error(message);
            return;
        }

        if (String(type || "").toLowerCase() === "report" && !canUploadReports) {
            const message = "You do not have permission to upload finance report documents.";
            setError(message);
            toast.error(message);
            return;
        }

        if (!name.trim()) {
            setError("Document name is required.");
            return;
        }

        if (!selectedClientId && !selectedProjectId) {
            setError("Please select a client (or select a project).");
            return;
        }

        if (!file) {
            setError("Please select a file to upload.");
            return;
        }

        if (file.size > MAX_FILE_SIZE_BYTES) {
            setError("File exceeds the maximum allowed size of 500 MB.");
            return;
        }

        if (file.size === 0) {
            setError("Selected file is empty.");
            return;
        }

        setIsSubmitting(true);

        try {
            const payload = {
                name: name.trim(),
                type,
                file,
                isInternal,
            };

            if (selectedClientId) {
                payload.clientId = Number(selectedClientId);
            }
            if (selectedProjectId) {
                payload.projectId = Number(selectedProjectId);
            }

            const created = await uploadDocument(payload);
            toast.success(`Document "${created.name || name.trim()}" uploaded successfully.`);
            if (onUploaded) {
                onUploaded(created);
            }
            handleClose();
        } catch (err) {
            const message = err?.message || "Failed to upload document. Please try again.";
            setError(message);
            toast.error(message);
        } finally {
            setIsSubmitting(false);
        }
    };

    return (
        <Dialog open={open} onOpenChange={(val) => { if (!val) handleClose(); else onOpenChange?.(true); }}>
            <DialogContent className="document-upload-dialog__content">
                <DialogHeader>
                    <DialogTitle>{title || "Upload Document"}</DialogTitle>
                </DialogHeader>

                <form onSubmit={handleSubmit} className="document-upload-dialog__form">
                    {lookupError && (
                        <div className="document-upload-dialog__error-banner" role="alert" data-testid="document-upload-lookup-error">
                            <span>{lookupError}</span>
                            <Button
                                type="button"
                                variant="outline"
                                size="sm"
                                onClick={loadLookupOptions}
                                disabled={loadingOptions || isSubmitting}
                                data-testid="retry-document-lookup-btn"
                                style={{ marginLeft: "0.75rem" }}
                            >
                                Retry
                            </Button>
                        </div>
                    )}

                    {error && (
                        <div className="document-upload-dialog__error-banner" role="alert">
                            {error}
                        </div>
                    )}

                    {/* File picker */}
                    <div className="document-upload-dialog__field">
                        <Label htmlFor={fileId}>
                            File <span aria-hidden="true" style={{ color: "var(--color-danger, #b95c5c)" }}>*</span>
                        </Label>
                        <Input
                            id={fileId}
                            type="file"
                            onChange={handleFileChange}
                            required
                            disabled={isSubmitting}
                            accept={accept || (defaultType === "site_photo" ? "image/*,.png,.jpg,.jpeg,.webp" : ".pdf,.doc,.docx,.xls,.xlsx,.png,.jpg,.jpeg,.dwg,.txt,.zip")}
                        />
                        {fileError ? (
                            <span className="document-upload-dialog__field-error" role="alert">
                                {fileError}
                            </span>
                        ) : (
                            <span className="document-upload-dialog__field-help">
                                Maximum file size: 500 MB
                            </span>
                        )}
                    </div>

                    {/* Document Name */}
                    <div className="document-upload-dialog__field">
                        <Label htmlFor={nameId}>
                            Document Name <span aria-hidden="true" style={{ color: "var(--color-danger, #b95c5c)" }}>*</span>
                        </Label>
                        <Input
                            id={nameId}
                            type="text"
                            placeholder="e.g. Interior Contract — Mehta Family"
                            value={name}
                            onChange={(e) => setName(e.target.value)}
                            required
                            disabled={isSubmitting}
                            maxLength={255}
                        />
                    </div>

                    {/* Document Type */}
                    <div className="document-upload-dialog__field">
                        <Label htmlFor={typeId}>Document Type</Label>
                        <Select
                            id={typeId}
                            value={type}
                            onChange={(e) => setType(e.target.value)}
                            disabled={isSubmitting || lockType}
                        >
                            {visibleDocumentTypeOptions.map((opt) => (
                                <option key={opt.value} value={opt.value}>
                                    {opt.label}
                                </option>
                            ))}
                        </Select>
                    </div>

                    {/* Client Selection */}
                    <div className="document-upload-dialog__field">
                        <Label htmlFor={clientIdField}>
                            Client <span aria-hidden="true" style={{ color: "var(--color-danger, #b95c5c)" }}>*</span>
                        </Label>
                        <Select
                            id={clientIdField}
                            value={selectedClientId}
                            onChange={(e) => handleClientChange(e.target.value)}
                            disabled={isSubmitting || Boolean(propClientId) || loadingOptions}
                            required={!selectedProjectId}
                        >
                            <option value="">
                                {loadingOptions
                                    ? "Loading clients..."
                                    : lookupError
                                      ? "Failed to load clients"
                                      : clients.length === 0
                                        ? "No clients available"
                                        : "Select a client..."}
                            </option>
                            {clients.map((c) => (
                                <option key={c.id} value={c.id}>
                                    {c.name || c.company || `Client #${c.id}`}
                                </option>
                            ))}
                        </Select>
                    </div>

                    {/* Project Selection (Optional) */}
                    <div className="document-upload-dialog__field">
                        <Label htmlFor={projectIdField}>
                            Project <span className="document-upload-dialog__field-help">(Optional)</span>
                        </Label>
                        <Select
                            id={projectIdField}
                            value={selectedProjectId}
                            onChange={(e) => handleProjectChange(e.target.value)}
                            disabled={isSubmitting || Boolean(propProjectId) || loadingOptions}
                        >
                            <option value="">No Project (General Portfolio)</option>
                            {availableProjects.map((p) => (
                                <option key={p.id} value={p.id}>
                                    {p.name || `Project #${p.id}`}
                                </option>
                            ))}
                        </Select>
                    </div>

                    {/* Client Portal Visibility */}
                    <div className="document-upload-dialog__field">
                        <Label>Client Portal Visibility</Label>
                        <div
                            className="document-upload-dialog__visibility-options"
                            role="radiogroup"
                            aria-label="Client Portal Visibility"
                        >
                            <label
                                className={`document-upload-dialog__radio-label ${isInternal ? "document-upload-dialog__radio-label--active" : ""}`}
                            >
                                <input
                                    type="radio"
                                    name="documentVisibility"
                                    value="internal"
                                    checked={isInternal === true}
                                    onChange={() => setIsInternal(true)}
                                    disabled={isSubmitting}
                                />
                                <div className="document-upload-dialog__radio-text">
                                    <span className="document-upload-dialog__radio-title">Keep Internal / Private (Default)</span>
                                    <span className="document-upload-dialog__radio-desc">
                                        Private to Founder, Admin, and studio staff. Hidden from the Client Portal.
                                    </span>
                                </div>
                            </label>
                            <label
                                className={`document-upload-dialog__radio-label ${!isInternal ? "document-upload-dialog__radio-label--active" : ""}`}
                            >
                                <input
                                    type="radio"
                                    name="documentVisibility"
                                    value="client"
                                    checked={isInternal === false}
                                    onChange={() => setIsInternal(false)}
                                    disabled={isSubmitting}
                                />
                                <div className="document-upload-dialog__radio-text">
                                    <span className="document-upload-dialog__radio-title">Show in Client Portal</span>
                                    <span className="document-upload-dialog__radio-desc">
                                        Client can view and download this document from their portal.
                                    </span>
                                </div>
                            </label>
                        </div>
                    </div>

                    {/* Action buttons */}
                    <div className="document-upload-dialog__actions">
                        <Button
                            type="button"
                            variant="outline"
                            onClick={handleClose}
                            disabled={isSubmitting}
                        >
                            Cancel
                        </Button>
                        <Button
                            type="submit"
                            disabled={isSubmitting || Boolean(fileError)}
                        >
                            {isSubmitting ? (
                                <>
                                    <Loader2 size={15} className="animate-spin" aria-hidden="true" />
                                    <span>Uploading...</span>
                                </>
                            ) : (
                                <>
                                    <Upload size={15} aria-hidden="true" />
                                    <span>{title || "Upload Document"}</span>
                                </>
                            )}
                        </Button>
                    </div>
                </form>
            </DialogContent>
        </Dialog>
    );
}
