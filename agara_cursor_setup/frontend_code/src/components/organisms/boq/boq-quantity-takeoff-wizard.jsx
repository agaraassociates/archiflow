"use client";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { toast } from "sonner";
import { ArrowLeft, ArrowRight, Calculator, ClipboardList, Plus, Trash2 } from "lucide-react";
import { createBoq as createBoqApi, getAllProjects, getClientById, getProjectById, mapApiProjects } from "@/lib/api";
import { getAuthUser, hasPermission } from "@/lib/auth/session";
import { PROJECT_TYPE_OPTIONS, DEFAULT_ROOM_ROW, computeRoomAreas, getTakeoffTemplate, } from "@/lib/boq/takeoff-templates";
import { buildTakeoffSnapshot, generateBoqLinesFromTakeoff, } from "@/lib/boq/generate-boq-from-takeoff";
import { calculateBoqEstimate } from "@/lib/boq/estimate-calculator";
import { useMaterialCatalog } from "@/lib/hooks/use-material-catalog";
import { generateQuotationFromBoq } from "@/lib/boq/generate-quotation-from-boq";
import { PageHeader } from "@/components/templates/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/common/Card";
import { Button } from "@/components/common/Button";
import { Input } from "@/components/common/Input";
import { Label } from "@/components/common/Label";
import { Select } from "@/components/common/Select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Badge } from "@/components/common/Badge";
import { formatCurrency } from "@/lib/utils";
import "@/assets/styles/components/BoqQuantityTakeoffWizard.scss";

const STEPS = ["Setup", "Quantities", "Room Schedule", "Review & Estimate"];

export function BoqQuantityTakeoffWizard({ clientId, initialProjectId }) {
    const authUser = getAuthUser();
    const canCreateBoq = hasPermission(authUser, "boq.create");
    const canCreateQuotation = hasPermission(authUser, "quotations.create");
    const navigate = useNavigate();
    const { catalog, loading: catalogLoading, error: catalogError, reload: reloadCatalog } = useMaterialCatalog({ enabled: canCreateBoq });
    const [projects, setProjects] = useState([]);
    const [projectsLoading, setProjectsLoading] = useState(true);
    const [projectsError, setProjectsError] = useState(null);
    const [projectsReloadToken, setProjectsReloadToken] = useState(0);
    const [submitting, setSubmitting] = useState(false);
    const [step, setStep] = useState(0);
    const [projectId, setProjectId] = useState("");
    const [projectType, setProjectType] = useState("residential");
    const [quantities, setQuantities] = useState({});
    const [rooms, setRooms] = useState([DEFAULT_ROOM_ROW()]);
    const [materialOverrides, setMaterialOverrides] = useState({});
    const [rateOverrides, setRateOverrides] = useState({});
    const [unitOverrides, setUnitOverrides] = useState({});

    useEffect(() => {
        if (!canCreateBoq) {
            setProjectsLoading(false);
            setProjects([]);
            return () => {};
        }
        let cancelled = false;
        setProjectsLoading(true);
        setProjectsError(null);

        async function loadWizardProjects() {
            try {
                let targetClientId = clientId;
                if (targetClientId && !/^\d+$/.test(String(targetClientId))) {
                    try {
                        const clientData = await getClientById(targetClientId);
                        if (clientData?.id) {
                            targetClientId = String(clientData.id);
                        }
                    } catch {
                        // Keep targetClientId if resolution fails
                    }
                }

                let targetProjectId = initialProjectId;
                if (targetProjectId && !/^\d+$/.test(String(targetProjectId))) {
                    try {
                        const projData = await getProjectById(targetProjectId);
                        if (projData?.id) {
                            targetProjectId = String(projData.id);
                            if (!targetClientId && projData.clientId) {
                                targetClientId = String(projData.clientId);
                            }
                        }
                    } catch {
                        // Keep targetProjectId
                    }
                }

                const queryParams = targetClientId && /^\d+$/.test(String(targetClientId))
                    ? { clientId: targetClientId }
                    : {};
                const data = await getAllProjects(queryParams);
                if (cancelled) return;

                const mapped = mapApiProjects(data);
                const clientProjects = targetClientId
                    ? mapped.filter((p) => String(p.clientId) === String(targetClientId) || String(p.client?.id) === String(targetClientId))
                    : mapped;

                setProjects(clientProjects);
                if (clientProjects.length > 0) {
                    setProjectId((prev) => {
                        if (targetProjectId && clientProjects.some((p) => String(p.id) === String(targetProjectId))) {
                            const matched = clientProjects.find((p) => String(p.id) === String(targetProjectId));
                            if (matched?.type) setProjectType(matched.type);
                            else if (matched?.projectType) setProjectType(matched.projectType);
                            return String(targetProjectId);
                        }
                        if (prev && clientProjects.some((p) => String(p.id) === String(prev))) {
                            return prev;
                        }
                        const first = clientProjects[0];
                        if (first.type) setProjectType(first.type);
                        else if (first.projectType) setProjectType(first.projectType);
                        return String(first.id);
                    });
                } else {
                    setProjectId("");
                }
            } catch (err) {
                if (cancelled) return;
                console.error("Failed to load projects from API:", err);
                const msg = err?.message || "Failed to load projects for this client from server.";
                setProjectsError(msg);
                toast.error(msg);
                setProjects([]);
                setProjectId("");
            } finally {
                if (!cancelled) {
                    setProjectsLoading(false);
                }
            }
        }

        loadWizardProjects();

        return () => {
            cancelled = true;
        };
    }, [clientId, initialProjectId, projectsReloadToken, canCreateBoq]);

    // Horizontal tab scroll — track edge positions for fade indicators
    const tabsScrollRef = useRef(null);
    const [scrollEdge, setScrollEdge] = useState({ atStart: true, atEnd: false });
    const handleTabsScroll = useCallback(() => {
        const el = tabsScrollRef.current;
        if (!el) return;
        const atStart = el.scrollLeft <= 4;
        const atEnd = el.scrollLeft + el.clientWidth >= el.scrollWidth - 4;
        setScrollEdge({ atStart, atEnd });
    }, []);
    // Measure initial edge state once the list is mounted
    useEffect(() => { handleTabsScroll(); }, [handleTabsScroll]);
    const selectedProject = useMemo(
        () => projects.find((p) => String(p.id) === String(projectId)) || null,
        [projects, projectId],
    );
    const template = useMemo(() => getTakeoffTemplate(projectType), [projectType]);
    const snapshot = useMemo(() => buildTakeoffSnapshot({
        projectType,
        quantities,
        rooms,
        materialOverrides,
        rateOverrides,
        unitOverrides,
    }), [projectType, quantities, rooms, materialOverrides, rateOverrides, unitOverrides]);
    const previewLines = useMemo(() => (catalog ? generateBoqLinesFromTakeoff(snapshot, catalog) : []), [snapshot, catalog]);
    const estimate = useMemo(() => calculateBoqEstimate(previewLines), [previewLines]);

    const setQty = (fieldId, value) => {
        if (typeof value === "string" && value.includes("-")) return;
        setQuantities((prev) => ({
            ...prev,
            [fieldId]: value === "" ? 0 : Number(value),
        }));
    };

    const setRate = (fieldId, value) => {
        if (typeof value === "string" && value.includes("-")) return;
        if (value === "") {
            setRateOverrides((prev) => ({ ...prev, [fieldId]: "" }));
            return;
        }
        const num = Number(value);
        if (!isNaN(num) && num >= 0) {
            setRateOverrides((prev) => ({ ...prev, [fieldId]: value }));
        }
    };

    const setUnit = (fieldId, value) => {
        setUnitOverrides((prev) => ({ ...prev, [fieldId]: value }));
    };

    const handleMaterialChange = (fieldId, field, newMaterialId) => {
        if (!newMaterialId) {
            setMaterialOverrides((prev) => {
                const next = { ...prev };
                delete next[fieldId];
                return next;
            });
            return;
        }
        const resolvedId = /^\d+$/.test(String(newMaterialId)) ? Number(newMaterialId) : newMaterialId;
        setMaterialOverrides((prev) => ({
            ...prev,
            [fieldId]: resolvedId,
        }));
        const newMaterial = catalog?.findMaterialForField(field, resolvedId);
        if (newMaterial && newMaterial.currentPrice !== undefined) {
            setRateOverrides((prev) => ({
                ...prev,
                [fieldId]: String(newMaterial.currentPrice),
            }));
        }
    };

    const updateRoom = (id, patch) => {
        setRooms((prev) => prev.map((r) => {
            if (r.id !== id)
                return r;
            const next = { ...r, ...patch };
            if ("length" in patch || "width" in patch || "height" in patch) {
                const areas = computeRoomAreas(next.length, next.width, next.height);
                next.floorArea = areas.floorArea;
                next.wallArea = areas.wallArea;
                next.ceilingArea = areas.ceilingArea;
                next.flooringQty = areas.floorArea;
                next.paintQty = areas.wallArea;
                next.falseCeilingQty = areas.ceilingArea;
            }
            return next;
        }));
    };
    const handleGenerate = async (alsoQuotation) => {
        if (submitting) return;
        if (!canCreateBoq) {
            toast.error("Permission denied", { description: "You do not have permission to create BOQs." });
            return;
        }
        if (alsoQuotation && !canCreateQuotation) {
            toast.error("Permission denied", { description: "You do not have permission to create quotations." });
            return;
        }

        if (!projectId) {
            toast.error("Please select a project");
            return;
        }

        let numericProjectId = projectId;
        if (!/^\d+$/.test(String(numericProjectId))) {
            const matched = projects.find((p) => String(p.id) === String(projectId));
            if (matched && /^\d+$/.test(String(matched.id))) {
                numericProjectId = matched.id;
            } else {
                toast.error("Cannot create BOQ: Selected project must have a valid backend database ID.");
                return;
            }
        }

        if (previewLines.length === 0) {
            toast.error("Enter at least one quantity to generate estimate");
            return;
        }

        // Validate line items according to business rules
        for (const line of previewLines) {
            if (!line.materialId) {
                toast.error(`Select a Material Library item for "${line.item}" before saving.`);
                return;
            }
            const q = Number(line.quantity);
            const r = Number(line.rate);
            if (isNaN(q) || q <= 0) {
                toast.error(`Invalid quantity for "${line.item}". Quantity must be greater than zero.`);
                return;
            }
            if (isNaN(r) || r < 0) {
                toast.error(`Invalid rate for "${line.item}". Rate must be zero or greater.`);
                return;
            }
        }

        setSubmitting(true);
        let boq;
        try {
            boq = await createBoqApi({
                projectId: Number(numericProjectId),
                items: previewLines,
            });
        } catch (apiErr) {
            console.error("Backend BOQ creation failed:", apiErr);
            toast.error(apiErr?.message || "Failed to create BOQ on the server. Please try again.");
            setSubmitting(false);
            return;
        }

        if (!boq || !boq.id) {
            toast.error("Server did not return a valid BOQ record.");
            setSubmitting(false);
            return;
        }

        if (alsoQuotation) {
            try {
                const quote = await generateQuotationFromBoq(boq, "by_trade");
                toast.success("BOQ and quotation created", {
                    description: `${previewLines.length} line items · ${formatCurrency(boq.total ?? estimate.subtotal)}`,
                });
                navigate(`/quotations/${quote.id}?client=${clientId}`);
            } catch (err) {
                console.error("Failed to generate quotation from BOQ:", err);
                toast.error(err?.message || "BOQ created, but failed to create quotation from BOQ");
                navigate(`/boq/${boq.id}?client=${clientId}`);
            } finally {
                setSubmitting(false);
            }
            return;
        }

        toast.success("BOQ estimate generated", {
            description: `${previewLines.length} line items · Base Total: ${formatCurrency(boq.total ?? estimate.subtotal)} persisted to project #${numericProjectId}`,
        });
        setSubmitting(false);
        navigate(`/boq/${boq.id}?client=${clientId}`);
    };
    const onProjectChange = (id) => {
        setProjectId(id);
        const project = projects.find((p) => String(p.id) === String(id));
        if (project?.type)
            setProjectType(project.type);
        else if (project?.projectType)
            setProjectType(project.projectType);
    };
    if (!canCreateBoq) {
        return (
            <div className="boq-quantity-takeoff-wizard" data-testid="boq-wizard-access-denied">
                <Link to="/boq" className="boq-quantity-takeoff-wizard__back-link">
                    <ArrowLeft className="boq-quantity-takeoff-wizard__back-icon" /> Back to BOQ
                </Link>
                <Card>
                    <CardContent style={{ padding: "2rem", textAlign: "center" }}>
                        <p>You do not have permission to create BOQs.</p>
                    </CardContent>
                </Card>
            </div>
        );
    }

    return (
        <div className="boq-quantity-takeoff-wizard">
            <Link to={`/boq?client=${clientId}`} className="boq-quantity-takeoff-wizard__back-link">
                <ArrowLeft className="boq-quantity-takeoff-wizard__back-icon" /> Back to BOQ
            </Link>

            <PageHeader title="Bill of Quantities — Quantity Takeoff" description="Fill building quantities by trade. Rates are pulled from the Master Material Library to generate your estimate." />

            <div className="boq-quantity-takeoff-wizard__steps">
                {STEPS.map((label, i) => (
                    <Badge key={label} variant={step === i ? "default" : step > i ? "secondary" : "outline"} className="boq-quantity-takeoff-wizard__step-badge">
                        {i + 1}. {label}
                    </Badge>
                ))}
            </div>

            {step === 0 && (
                <Card>
                    <CardHeader><CardTitle>Project Setup</CardTitle></CardHeader>
                    <CardContent className="boq-quantity-takeoff-wizard__setup-grid">
                        <div className="boq-quantity-takeoff-wizard__field boq-quantity-takeoff-wizard__field--full">
                            <Label>Project</Label>
                            {projectsLoading ? (
                                <Select disabled value="" className="boq-quantity-takeoff-wizard__select">
                                    <option value="">Loading client projects...</option>
                                </Select>
                            ) : projectsError ? (
                                <div role="alert" data-testid="boq-wizard-projects-error" style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
                                    <p className="boq-quantity-takeoff-wizard__hint" style={{ color: "var(--destructive, #dc2626)", margin: 0 }}>
                                        {projectsError}
                                    </p>
                                    <Button
                                        type="button"
                                        variant="outline"
                                        size="sm"
                                        data-testid="boq-wizard-projects-retry"
                                        onClick={() => setProjectsReloadToken((n) => n + 1)}
                                    >
                                        Retry
                                    </Button>
                                </div>
                            ) : projects.length === 0 ? (
                                <>
                                    <Select disabled value="" className="boq-quantity-takeoff-wizard__select">
                                        <option value="">No projects found for this client</option>
                                    </Select>
                                    <p className="boq-quantity-takeoff-wizard__hint" style={{ color: "var(--destructive, #dc2626)" }}>
                                        This client has no active projects. Create a project before generating a BOQ.
                                    </p>
                                </>
                            ) : (
                                <Select value={projectId} onChange={(e) => onProjectChange(e.target.value)} className="boq-quantity-takeoff-wizard__select">
                                    {projects.map((p) => (<option key={p.id} value={p.id}>{p.name}</option>))}
                                </Select>
                            )}
                        </div>
                        <div className="boq-quantity-takeoff-wizard__field boq-quantity-takeoff-wizard__field--full">
                            <Label>BOQ Label (Server-Derived)</Label>
                            <Input
                                readOnly
                                value={selectedProject ? `BOQ — ${selectedProject.name}` : "Select a project"}
                                className="boq-quantity-takeoff-wizard__input"
                                aria-label="BOQ Label"
                            />
                            <p className="boq-quantity-takeoff-wizard__hint">
                                BOQ labels are automatically generated from the selected project.
                            </p>
                        </div>
                        <div className="boq-quantity-takeoff-wizard__field">
                            <Label>Takeoff Template</Label>
                            <Select value={template.projectType} onChange={(e) => setProjectType(e.target.value)} className="boq-quantity-takeoff-wizard__select">
                                {PROJECT_TYPE_OPTIONS.map((o) => (<option key={o.value} value={o.value}>{o.label}</option>))}
                            </Select>
                            <p className="boq-quantity-takeoff-wizard__hint">
                                Form fields adapt to {(template.label || "residential").toLowerCase()} templates
                            </p>
                        </div>
                    </CardContent>
                </Card>
            )}

            {step === 1 && (
                <Card>
                    <CardHeader>
                        <CardTitle className="boq-quantity-takeoff-wizard__section-title">
                            <ClipboardList className="boq-quantity-takeoff-wizard__section-icon" /> Trade Quantities
                            {catalogLoading && <span className="text-xs font-normal text-muted-foreground ml-2">(Loading catalog...)</span>}
                        </CardTitle>
                        <p className="boq-quantity-takeoff-wizard__section-desc">
                            Enter measured quantities for civil, flooring, walls, paint, MEP, and fit-out items
                        </p>
                    </CardHeader>
                    <CardContent>
                        {catalogError && (
                            <div
                                role="alert"
                                data-testid="boq-wizard-catalog-error"
                                className="p-3 mb-4 text-sm text-red-600 bg-red-50 border border-red-200 rounded-md"
                                style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.75rem" }}
                            >
                                <span>Failed to load live material catalog from API: {catalogError.message || "Network error"}.</span>
                                <Button
                                    type="button"
                                    variant="outline"
                                    size="sm"
                                    data-testid="boq-wizard-catalog-retry"
                                    onClick={reloadCatalog}
                                >
                                    Retry
                                </Button>
                            </div>
                        )}
                        <Tabs defaultValue={template.sections[0]?.id}>
                            <div
                                className={[
                                    "boq-quantity-takeoff-wizard__tabs-scroll-wrapper",
                                    scrollEdge.atStart ? "boq-quantity-takeoff-wizard__tabs-scroll-wrapper--at-start" : "",
                                    scrollEdge.atEnd ? "boq-quantity-takeoff-wizard__tabs-scroll-wrapper--at-end" : "",
                                ].join(" ")}
                            >
                                <TabsList
                                    ref={tabsScrollRef}
                                    className="boq-quantity-takeoff-wizard__tabs-list"
                                    onScroll={handleTabsScroll}
                                >
                                    {template.sections.map((s) => (
                                        <TabsTrigger key={s.id} value={s.id} className="boq-quantity-takeoff-wizard__tab-trigger">
                                            {s.label}
                                        </TabsTrigger>
                                    ))}
                                </TabsList>
                            </div>
                            {template.sections.map((section) => (
                                <TabsContent key={section.id} value={section.id} className="boq-quantity-takeoff-wizard__tab-content">
                                    {section.description && (
                                        <p className="boq-quantity-takeoff-wizard__section-desc">{section.description}</p>
                                    )}
                                    <div className="boq-quantity-takeoff-wizard__table-wrap">
                                        <table className="boq-quantity-takeoff-wizard__table">
                                            <thead>
                                                <tr className="boq-quantity-takeoff-wizard__thead-row">
                                                    <th className="boq-quantity-takeoff-wizard__th boq-quantity-takeoff-wizard__th--item">Material / Item</th>
                                                    <th className="boq-quantity-takeoff-wizard__th boq-quantity-takeoff-wizard__th--qty">Quantity</th>
                                                    <th className="boq-quantity-takeoff-wizard__th boq-quantity-takeoff-wizard__th--unit">Unit</th>
                                                    <th className="boq-quantity-takeoff-wizard__th boq-quantity-takeoff-wizard__th--material">Material (Library)</th>
                                                    <th className="boq-quantity-takeoff-wizard__th boq-quantity-takeoff-wizard__th--rate">Rate (₹)</th>
                                                    <th className="boq-quantity-takeoff-wizard__th boq-quantity-takeoff-wizard__th--amount">Amount</th>
                                                </tr>
                                            </thead>
                                            <tbody>
                                                {section.fields.map((field) => {
                                                    const qty = quantities[field.id] ?? 0;
                                                    const materials = catalog?.getMaterialsForField(field) ?? [];
                                                    const allCatalogMaterials = catalog?.catalog ?? [];
                                                    const selectedMaterialId = materialOverrides[field.id] ?? (materials[0]?.id ?? "");
                                                    const material = catalog?.findMaterialForField(field, selectedMaterialId);
                                                    const libraryRate = material ? material.currentPrice : 0;
                                                    const hasManualRate = rateOverrides[field.id] !== undefined;
                                                    const displayRate = hasManualRate ? rateOverrides[field.id] : (material ? String(material.currentPrice) : "0");
                                                    const effectiveRate = hasManualRate && rateOverrides[field.id] !== ""
                                                        ? Number(rateOverrides[field.id])
                                                        : libraryRate;
                                                    const lineAmount = (Number(qty) || 0) * (Number(effectiveRate) || 0);
                                                    const desc = material ? material.name : field.label;
                                                    const unit = unitOverrides[field.id] !== undefined ? unitOverrides[field.id] : field.unit;

                                                    return (
                                                        <tr key={field.id} className="boq-quantity-takeoff-wizard__tbody-row">
                                                            <td className="boq-quantity-takeoff-wizard__td">
                                                                <span className="boq-quantity-takeoff-wizard__cell-desc">{desc}</span>
                                                                {field.helpText && (
                                                                    <p className="boq-quantity-takeoff-wizard__field-help">{field.helpText}</p>
                                                                )}
                                                            </td>
                                                            <td className="boq-quantity-takeoff-wizard__td">
                                                                <Input
                                                                    type="number"
                                                                    min={0}
                                                                    step="0.01"
                                                                    value={qty || ""}
                                                                    onChange={(e) => setQty(field.id, e.target.value)}
                                                                    className="boq-quantity-takeoff-wizard__cell-input boq-quantity-takeoff-wizard__cell-input--qty"
                                                                    placeholder={field.placeholder ?? "0"}
                                                                />
                                                            </td>
                                                            <td className="boq-quantity-takeoff-wizard__td">
                                                                <Input
                                                                    value={unit}
                                                                    onChange={(e) => setUnit(field.id, e.target.value)}
                                                                    className="boq-quantity-takeoff-wizard__cell-input boq-quantity-takeoff-wizard__cell-input--unit"
                                                                    placeholder={field.unit}
                                                                />
                                                            </td>
                                                            <td className="boq-quantity-takeoff-wizard__td">
                                                                {materials.length > 0 ? (
                                                                    <Select
                                                                        value={selectedMaterialId}
                                                                        onChange={(e) => handleMaterialChange(field.id, field, e.target.value)}
                                                                        className="boq-quantity-takeoff-wizard__cell-select"
                                                                    >
                                                                        {materials.map((m) => (
                                                                            <option key={m.id} value={m.id}>
                                                                                {m.name}{m.supplier ? ` (${m.supplier})` : ""}{m.currentPrice != null ? ` — ₹${m.currentPrice}/${m.unit || "unit"}` : ""}
                                                                            </option>
                                                                        ))}
                                                                    </Select>
                                                                ) : allCatalogMaterials.length > 0 ? (
                                                                    <Select
                                                                        value={materialOverrides[field.id] ?? ""}
                                                                        onChange={(e) => handleMaterialChange(field.id, field, e.target.value)}
                                                                        className="boq-quantity-takeoff-wizard__cell-select"
                                                                        aria-label={`Select material for ${field.label}`}
                                                                    >
                                                                        <option value="">No catalog match — select material</option>
                                                                        {allCatalogMaterials.map((m) => (
                                                                            <option key={m.id} value={m.id}>
                                                                                {m.name}{m.supplier ? ` (${m.supplier})` : ""}{m.currentPrice != null ? ` — ₹${m.currentPrice}/${m.unit || "unit"}` : ""}
                                                                            </option>
                                                                        ))}
                                                                    </Select>
                                                                ) : (
                                                                    <span className="boq-quantity-takeoff-wizard__no-match">No catalog match</span>
                                                                )}
                                                            </td>
                                                            <td className="boq-quantity-takeoff-wizard__td">
                                                                <Input
                                                                    type="number"
                                                                    min={0}
                                                                    step="0.01"
                                                                    value={displayRate}
                                                                    onChange={(e) => setRate(field.id, e.target.value)}
                                                                    className="boq-quantity-takeoff-wizard__cell-input boq-quantity-takeoff-wizard__cell-input--rate"
                                                                    placeholder="0.00"
                                                                />
                                                            </td>
                                                            <td className="boq-quantity-takeoff-wizard__td boq-quantity-takeoff-wizard__td--right boq-quantity-takeoff-wizard__td--amount">
                                                                {formatCurrency(lineAmount)}
                                                            </td>
                                                        </tr>
                                                    );
                                                })}
                                            </tbody>
                                        </table>
                                    </div>
                                </TabsContent>
                            ))}
                        </Tabs>
                    </CardContent>
                </Card>
            )}

            {step === 2 && (
                <Card>
                    <CardHeader className="boq-quantity-takeoff-wizard__room-header">
                        <div className="boq-quantity-takeoff-wizard__room-header-text">
                            <CardTitle>Room-wise Schedule</CardTitle>
                            <p className="boq-quantity-takeoff-wizard__room-desc">
                                Optional per-room breakdown — floor, wall, and ceiling areas auto-calculate from dimensions
                            </p>
                        </div>
                        <Button variant="outline" size="sm" className="boq-quantity-takeoff-wizard__add-room-btn" onClick={() => setRooms((prev) => [...prev, DEFAULT_ROOM_ROW()])}>
                            <Plus className="boq-quantity-takeoff-wizard__add-room-icon" /> Add Room
                        </Button>
                    </CardHeader>
                    <CardContent className="boq-quantity-takeoff-wizard__room-table-wrap">
                        <table className="boq-quantity-takeoff-wizard__room-table">
                            <thead>
                                <tr className="boq-quantity-takeoff-wizard__room-thead-row">
                                    <th className="boq-quantity-takeoff-wizard__room-th">Room</th>
                                    <th className="boq-quantity-takeoff-wizard__room-th">Floor</th>
                                    <th className="boq-quantity-takeoff-wizard__room-th">L (ft)</th>
                                    <th className="boq-quantity-takeoff-wizard__room-th">W (ft)</th>
                                    <th className="boq-quantity-takeoff-wizard__room-th">H (ft)</th>
                                    <th className="boq-quantity-takeoff-wizard__room-th">Floor Area</th>
                                    <th className="boq-quantity-takeoff-wizard__room-th">Wall Area</th>
                                    <th className="boq-quantity-takeoff-wizard__room-th">Ceiling</th>
                                    <th className="boq-quantity-takeoff-wizard__room-th">Flooring Qty</th>
                                    <th className="boq-quantity-takeoff-wizard__room-th">Paint Qty</th>
                                    <th className="boq-quantity-takeoff-wizard__room-th">False Ceiling</th>
                                    <th className="boq-quantity-takeoff-wizard__room-th">Wall Tiles</th>
                                    <th className="boq-quantity-takeoff-wizard__room-th" />
                                </tr>
                            </thead>
                            <tbody>
                                {rooms.map((room) => (
                                    <tr key={room.id} className="boq-quantity-takeoff-wizard__room-row">
                                        <td className="boq-quantity-takeoff-wizard__room-td">
                                            <Input value={room.name} onChange={(e) => updateRoom(room.id, { name: e.target.value })} placeholder="Living Room" className="boq-quantity-takeoff-wizard__room-input boq-quantity-takeoff-wizard__room-input--name" />
                                        </td>
                                        <td className="boq-quantity-takeoff-wizard__room-td">
                                            <Input value={room.floor} onChange={(e) => updateRoom(room.id, { floor: e.target.value })} className="boq-quantity-takeoff-wizard__room-input boq-quantity-takeoff-wizard__room-input--floor" />
                                        </td>
                                        <td className="boq-quantity-takeoff-wizard__room-td">
                                            <Input type="number" value={room.length || ""} onChange={(e) => updateRoom(room.id, { length: Number(e.target.value) })} className="boq-quantity-takeoff-wizard__room-input boq-quantity-takeoff-wizard__room-input--dim" />
                                        </td>
                                        <td className="boq-quantity-takeoff-wizard__room-td">
                                            <Input type="number" value={room.width || ""} onChange={(e) => updateRoom(room.id, { width: Number(e.target.value) })} className="boq-quantity-takeoff-wizard__room-input boq-quantity-takeoff-wizard__room-input--dim" />
                                        </td>
                                        <td className="boq-quantity-takeoff-wizard__room-td">
                                            <Input type="number" value={room.height || ""} onChange={(e) => updateRoom(room.id, { height: Number(e.target.value) })} className="boq-quantity-takeoff-wizard__room-input boq-quantity-takeoff-wizard__room-input--dim" />
                                        </td>
                                        <td className="boq-quantity-takeoff-wizard__room-td boq-quantity-takeoff-wizard__room-td--readonly">{room.floorArea}</td>
                                        <td className="boq-quantity-takeoff-wizard__room-td boq-quantity-takeoff-wizard__room-td--readonly">{room.wallArea}</td>
                                        <td className="boq-quantity-takeoff-wizard__room-td boq-quantity-takeoff-wizard__room-td--readonly">{room.ceilingArea}</td>
                                        <td className="boq-quantity-takeoff-wizard__room-td">
                                            <Input type="number" value={room.flooringQty || ""} onChange={(e) => updateRoom(room.id, { flooringQty: Number(e.target.value) })} className="boq-quantity-takeoff-wizard__room-input boq-quantity-takeoff-wizard__room-input--qty" />
                                        </td>
                                        <td className="boq-quantity-takeoff-wizard__room-td">
                                            <Input type="number" value={room.paintQty || ""} onChange={(e) => updateRoom(room.id, { paintQty: Number(e.target.value) })} className="boq-quantity-takeoff-wizard__room-input boq-quantity-takeoff-wizard__room-input--qty" />
                                        </td>
                                        <td className="boq-quantity-takeoff-wizard__room-td">
                                            <Input type="number" value={room.falseCeilingQty || ""} onChange={(e) => updateRoom(room.id, { falseCeilingQty: Number(e.target.value) })} className="boq-quantity-takeoff-wizard__room-input boq-quantity-takeoff-wizard__room-input--qty" />
                                        </td>
                                        <td className="boq-quantity-takeoff-wizard__room-td">
                                            <Input type="number" value={room.wallTilesQty || ""} onChange={(e) => updateRoom(room.id, { wallTilesQty: Number(e.target.value) })} className="boq-quantity-takeoff-wizard__room-input boq-quantity-takeoff-wizard__room-input--qty" />
                                        </td>
                                        <td className="boq-quantity-takeoff-wizard__room-td">
                                            <Button variant="ghost" size="icon" className="boq-quantity-takeoff-wizard__delete-btn" onClick={() => setRooms((prev) => prev.filter((r) => r.id !== room.id))} disabled={rooms.length <= 1}>
                                                <Trash2 className="boq-quantity-takeoff-wizard__delete-icon" />
                                            </Button>
                                        </td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </CardContent>
                </Card>
            )}

            {step === 3 && (
                <div className="boq-quantity-takeoff-wizard__review-grid">
                    <div className="boq-quantity-takeoff-wizard__review-main">
                        <Card>
                            <CardHeader>
                                <CardTitle className="boq-quantity-takeoff-wizard__section-title">
                                    <Calculator className="boq-quantity-takeoff-wizard__section-icon" /> Generated Estimate ({previewLines.length} lines)
                                </CardTitle>
                            </CardHeader>
                            <CardContent className="boq-quantity-takeoff-wizard__estimate-table-wrap">
                                <table className="boq-quantity-takeoff-wizard__table">
                                    <thead className="boq-quantity-takeoff-wizard__estimate-thead">
                                        <tr className="boq-quantity-takeoff-wizard__thead-row">
                                            <th className="boq-quantity-takeoff-wizard__th">Room / Area</th>
                                            <th className="boq-quantity-takeoff-wizard__th boq-quantity-takeoff-wizard__th--desc">Material / Item</th>
                                            <th className="boq-quantity-takeoff-wizard__th boq-quantity-takeoff-wizard__th--qty">Qty</th>
                                            <th className="boq-quantity-takeoff-wizard__th boq-quantity-takeoff-wizard__th--unit">Unit</th>
                                            <th className="boq-quantity-takeoff-wizard__th boq-quantity-takeoff-wizard__th--rate">Rate (₹)</th>
                                            <th className="boq-quantity-takeoff-wizard__th boq-quantity-takeoff-wizard__th--amount">Amount</th>
                                        </tr>
                                    </thead>
                                    <tbody>
                                        {previewLines.map((line) => {
                                            const lineAmount = (Number(line.quantity) || 0) * (Number(line.rate) || 0);
                                            const lineKey = line.takeoffFieldId || line.id;
                                            return (
                                                <tr key={line.id} className="boq-quantity-takeoff-wizard__tbody-row">
                                                    <td className="boq-quantity-takeoff-wizard__td">{line.room}</td>
                                                    <td className="boq-quantity-takeoff-wizard__td">
                                                        <span>{line.item}</span>
                                                        {!line.materialId && (
                                                            <p className="boq-quantity-takeoff-wizard__estimate-sku" style={{ color: "var(--destructive, #dc2626)" }}>
                                                                No material selected — assign a catalog material in Step 2 before saving
                                                            </p>
                                                        )}
                                                        {line.sku && <p className="boq-quantity-takeoff-wizard__estimate-sku">{line.sku}</p>}
                                                    </td>
                                                    <td className="boq-quantity-takeoff-wizard__td">
                                                        {line.source === "takeoff" ? (
                                                            <Input
                                                                type="number"
                                                                min={0}
                                                                step="0.01"
                                                                value={line.quantity || ""}
                                                                onChange={(e) => setQty(lineKey, e.target.value)}
                                                                className="boq-quantity-takeoff-wizard__cell-input boq-quantity-takeoff-wizard__cell-input--qty"
                                                            />
                                                        ) : (
                                                            <span className="boq-quantity-takeoff-wizard__readonly-qty">{line.quantity}</span>
                                                        )}
                                                    </td>
                                                    <td className="boq-quantity-takeoff-wizard__td">
                                                        <Input
                                                            value={line.unit}
                                                            onChange={(e) => setUnit(lineKey, e.target.value)}
                                                            className="boq-quantity-takeoff-wizard__cell-input boq-quantity-takeoff-wizard__cell-input--unit"
                                                        />
                                                    </td>
                                                    <td className="boq-quantity-takeoff-wizard__td">
                                                        <Input
                                                            type="number"
                                                            min={0}
                                                            step="0.01"
                                                            value={line.rate !== undefined ? line.rate : ""}
                                                            onChange={(e) => setRate(lineKey, e.target.value)}
                                                            className="boq-quantity-takeoff-wizard__cell-input boq-quantity-takeoff-wizard__cell-input--rate"
                                                            placeholder="0.00"
                                                        />
                                                    </td>
                                                    <td className="boq-quantity-takeoff-wizard__td boq-quantity-takeoff-wizard__td--right boq-quantity-takeoff-wizard__td--amount">
                                                        {formatCurrency(lineAmount)}
                                                    </td>
                                                </tr>
                                            );
                                        })}
                                    </tbody>
                                </table>
                                {previewLines.length === 0 && (
                                    <p className="boq-quantity-takeoff-wizard__estimate-empty">No quantities entered yet.</p>
                                )}
                            </CardContent>
                        </Card>
                    </div>

                    <Card className="boq-quantity-takeoff-wizard__summary-card">
                        <CardHeader><CardTitle>Estimate Summary</CardTitle></CardHeader>
                        <CardContent className="boq-quantity-takeoff-wizard__summary-body">
                            <div className="boq-quantity-takeoff-wizard__summary-total">
                                <span>BOQ Total</span>
                                <span>{formatCurrency(estimate.subtotal)}</span>
                            </div>
                            <p className="boq-quantity-takeoff-wizard__summary-note">
                                BOQ saves strictly as Quantity × Rate ({formatCurrency(estimate.subtotal)}).
                            </p>
                            <div className="boq-quantity-takeoff-wizard__summary-actions">
                                <Button className="boq-quantity-takeoff-wizard__summary-btn" disabled={submitting} onClick={() => handleGenerate(false)}>
                                    {submitting ? "Saving..." : "Save BOQ Estimate"}
                                </Button>
                                {canCreateQuotation && (
                                    <Button variant="outline" className="boq-quantity-takeoff-wizard__summary-btn" disabled={submitting} onClick={() => handleGenerate(true)}>
                                        {submitting ? "Saving..." : "Save BOQ + Create Quotation"}
                                    </Button>
                                )}
                            </div>
                        </CardContent>
                    </Card>
                </div>
            )}

            <div className="boq-quantity-takeoff-wizard__nav">
                <Button variant="outline" className="boq-quantity-takeoff-wizard__nav-btn" disabled={step === 0} onClick={() => setStep((s) => s - 1)}>
                    <ArrowLeft className="boq-quantity-takeoff-wizard__nav-icon" /> Previous
                </Button>
                {step < STEPS.length - 1 && (
                    <Button className="boq-quantity-takeoff-wizard__nav-btn" onClick={() => setStep((s) => s + 1)}>
                        Next <ArrowRight className="boq-quantity-takeoff-wizard__nav-icon" />
                    </Button>
                )}
            </div>
        </div>
    );
}
