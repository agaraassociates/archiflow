"use client";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Button } from "@/components/common/Button";
import { Input } from "@/components/common/Input";
import { Label } from "@/components/common/Label";
import { Select } from "@/components/common/Select";
import { createQuotationRecord } from "@/services/quotationsService";
import { getAllProjects, getClientById as getClientByIdApi, mapApiProjects } from "@/lib/api";
import { getAuthUser, hasPermission } from "@/lib/auth/session";
import "@/assets/styles/components/QuotationCreateDialog.scss";

function getDefaultValidUntil() {
    const d = new Date();
    d.setMonth(d.getMonth() + 1);
    return d.toISOString().split("T")[0];
}

export function QuotationCreateDialog({ open, onOpenChange, clientId }) {
    const authUser = getAuthUser();
    const canCreateQuotation = hasPermission(authUser, "quotations.create");
    const navigate = useNavigate();
    const [projects, setProjects] = useState([]);
    const [projectsLoading, setProjectsLoading] = useState(false);
    const [projectsError, setProjectsError] = useState(null);
    const [reloadToken, setReloadToken] = useState(0);
    const [resolvedClient, setResolvedClient] = useState(null);
    const [projectId, setProjectId] = useState("");
    const [title, setTitle] = useState("");
    const [validUntil, setValidUntil] = useState(getDefaultValidUntil);
    const [line1, setLine1] = useState("");
    const [amount1, setAmount1] = useState("");
    const [submitting, setSubmitting] = useState(false);

    useEffect(() => {
        if (!open || !canCreateQuotation) return;
        let active = true;
        setProjectsLoading(true);
        setProjectsError(null);

        async function loadEligibleProjects() {
            let targetClientId = clientId ? String(clientId) : "";
            let clientObj = null;

            if (targetClientId && !/^\d+$/.test(targetClientId)) {
                try {
                    clientObj = await getClientByIdApi(targetClientId);
                    if (clientObj?.id && /^\d+$/.test(String(clientObj.id))) {
                        targetClientId = String(clientObj.id);
                    } else {
                        targetClientId = "";
                    }
                } catch {
                    targetClientId = "";
                }
            }

            if (clientId && !targetClientId) {
                if (!active) return;
                setResolvedClient(null);
                setProjects([]);
                setProjectId("");
                setProjectsError("Could not resolve the selected client.");
                setProjectsLoading(false);
                return;
            }

            const queryParams = targetClientId ? { clientId: targetClientId } : {};
            const rawProjects = await getAllProjects(queryParams);
            if (!active) return;

            const mapped = mapApiProjects(rawProjects);
            const activeProjects = mapped.filter((p) => {
                if (!p || p.id == null || !/^\d+$/.test(String(p.id))) return false;
                if (p.isDeleted || p.is_deleted) return false;
                if (targetClientId) {
                    const pClientId = String(p.clientId ?? p.client?.id ?? "");
                    return pClientId === targetClientId;
                }
                return true;
            });

            setResolvedClient(clientObj);
            setProjects(activeProjects);
            setProjectId((prev) => {
                if (prev && activeProjects.some((p) => String(p.id) === String(prev))) {
                    return prev;
                }
                return activeProjects[0]?.id ? String(activeProjects[0].id) : "";
            });
            setProjectsLoading(false);
        }

        loadEligibleProjects().catch((err) => {
            if (!active) return;
            setProjects([]);
            setProjectId("");
            setProjectsError(err?.message || "Failed to load active projects for this client.");
            setProjectsLoading(false);
        });

        return () => {
            active = false;
        };
    }, [open, clientId, reloadToken, canCreateQuotation]);

    const handleSubmit = async (e) => {
        e.preventDefault();
        if (!canCreateQuotation) {
            toast.error("Permission denied", { description: "You do not have permission to create quotations." });
            return;
        }
        if (submitting || projectsLoading || projectsError) return;

        const selectedProject = projects.find((p) => String(p.id) === String(projectId));
        if (!selectedProject || !/^\d+$/.test(String(selectedProject.id))) {
            toast.error("Please select an active project for this client.");
            return;
        }
        if (!title.trim() || !line1.trim()) {
            toast.error("Project, title, and at least one line item are required.");
            return;
        }
        const parsedAmount = Number(amount1);
        if (amount1 === "" || Number.isNaN(parsedAmount) || parsedAmount < 0) {
            toast.error("Line item amount must be a valid non-negative number.");
            return;
        }

        setSubmitting(true);
        try {
            const numericProjectId = Number(selectedProject.id);
            const quote = await createQuotationRecord(
                {
                    projectId: numericProjectId,
                    title: title.trim(),
                    validUntil: validUntil || undefined,
                    taxRate: 0,
                    items: [{ description: line1.trim(), amount: parsedAmount }],
                },
                {
                    projectName: selectedProject.name,
                    clientId: selectedProject.clientId || clientId,
                    clientName:
                        selectedProject.clientName ||
                        resolvedClient?.company ||
                        resolvedClient?.name ||
                        "Client",
                }
            );

            toast.success("Quotation created as draft");
            onOpenChange(false);
            const navClient = selectedProject.clientId || resolvedClient?.id || clientId;
            navigate(
                navClient
                    ? `/quotations/${quote.id}?client=${encodeURIComponent(navClient)}`
                    : `/quotations/${quote.id}`
            );
        } catch (err) {
            toast.error(err?.message || "Failed to create quotation");
        } finally {
            setSubmitting(false);
        }
    };

    const cannotSubmit =
        submitting || projectsLoading || Boolean(projectsError) || projects.length === 0 || !projectId;

    return (
        <Dialog open={open} onOpenChange={onOpenChange}>
            <DialogContent className="quotation-create-dialog__content">
                <DialogHeader>
                    <DialogTitle>New Quotation</DialogTitle>
                </DialogHeader>
                <form onSubmit={handleSubmit} className="quotation-create-dialog__form">
                    <div className="quotation-create-dialog__field">
                        <Label htmlFor="quotation-create-project">Project</Label>
                        {projectsLoading ? (
                            <Select id="quotation-create-project" disabled value="">
                                <option value="">Loading client projects...</option>
                            </Select>
                        ) : projectsError ? (
                            <div
                                role="alert"
                                data-testid="quotation-create-projects-error"
                                style={{ display: "flex", alignItems: "center", gap: "0.5rem", flexWrap: "wrap" }}
                            >
                                <span style={{ color: "var(--destructive, #dc2626)", fontSize: "0.875rem" }}>
                                    {projectsError}
                                </span>
                                <Button
                                    type="button"
                                    variant="outline"
                                    size="sm"
                                    data-testid="quotation-create-projects-retry"
                                    onClick={() => setReloadToken((n) => n + 1)}
                                >
                                    Retry
                                </Button>
                            </div>
                        ) : projects.length === 0 ? (
                            <div role="status" data-testid="quotation-create-no-projects">
                                <Select id="quotation-create-project" disabled value="">
                                    <option value="">No active projects found for this client</option>
                                </Select>
                                <p style={{ color: "var(--destructive, #dc2626)", fontSize: "0.8rem", marginTop: "0.35rem" }}>
                                    No eligible active project exists for this client. Create an active project first.
                                </p>
                            </div>
                        ) : (
                            <Select
                                id="quotation-create-project"
                                value={projectId}
                                onChange={(e) => setProjectId(e.target.value)}
                                disabled={submitting}
                            >
                                {projects.map((p) => (
                                    <option key={p.id} value={p.id}>
                                        {p.name}
                                    </option>
                                ))}
                            </Select>
                        )}
                    </div>
                    <div className="quotation-create-dialog__field">
                        <Label htmlFor="quotation-create-title">Title</Label>
                        <Input
                            id="quotation-create-title"
                            value={title}
                            onChange={(e) => setTitle(e.target.value)}
                            placeholder="Interior Finishes Package"
                            disabled={submitting}
                            required
                        />
                    </div>
                    <div className="quotation-create-dialog__field">
                        <Label htmlFor="quotation-create-valid-until">Valid until</Label>
                        <Input
                            id="quotation-create-valid-until"
                            type="date"
                            value={validUntil}
                            onChange={(e) => setValidUntil(e.target.value)}
                            disabled={submitting}
                        />
                    </div>
                    <div className="quotation-create-dialog__grid">
                        <div className="quotation-create-dialog__field quotation-create-dialog__field-span-2">
                            <Label htmlFor="quotation-create-line-item">Line item</Label>
                            <Input
                                id="quotation-create-line-item"
                                value={line1}
                                onChange={(e) => setLine1(e.target.value)}
                                placeholder="Living room finishes"
                                disabled={submitting}
                                required
                            />
                        </div>
                        <div className="quotation-create-dialog__field">
                            <Label htmlFor="quotation-create-amount">Amount (₹)</Label>
                            <Input
                                id="quotation-create-amount"
                                type="number"
                                min="0"
                                step="0.01"
                                value={amount1}
                                onChange={(e) => setAmount1(e.target.value)}
                                disabled={submitting}
                                required
                            />
                        </div>
                    </div>
                    <div className="quotation-create-dialog__actions">
                        <Button
                            type="button"
                            variant="outline"
                            onClick={() => onOpenChange(false)}
                            disabled={submitting}
                        >
                            Cancel
                        </Button>
                        <Button type="submit" disabled={cannotSubmit || !canCreateQuotation}>
                            {submitting ? "Creating..." : "Create Draft"}
                        </Button>
                    </div>
                </form>
            </DialogContent>
        </Dialog>
    );
}
