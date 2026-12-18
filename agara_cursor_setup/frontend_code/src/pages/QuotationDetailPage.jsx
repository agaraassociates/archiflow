import { useCallback, useEffect, useRef, useState } from "react";
import { Link, Navigate, useParams, useNavigate, useSearchParams } from "react-router-dom";
import { ArrowLeft, Plus, Pencil, Trash2, Lock } from "lucide-react";
import { toast } from "sonner";
import { getQuotationById, getQuotationVersions } from "@/lib/api";
import { getAuthUser, hasPermission } from "@/lib/auth/session";
import {
    updateQuotationRecord,
    deleteLineItemRecord,
    deleteQuotationRecord,
} from "@/services/quotationsService";
import { QuotationDetailActions } from "@/components/organisms/quotation-detail-actions";
import { QuotationRevisionDialog } from "@/components/organisms/quotation-revision-dialog";
import { QuotationLineItemDialog } from "@/components/organisms/quotation-line-item-dialog";
import { StatusChip } from "@/components/atoms/status-chip";
import { Badge } from "@/components/common/Badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/common/Card";
import { Button } from "@/components/common/Button";
import { Input } from "@/components/common/Input";
import { Label } from "@/components/common/Label";
import { Separator } from "@/components/ui/separator";
import { formatCurrency } from "@/lib/utils";
import "@/assets/styles/pages/QuotationDetailPage.scss";

export function QuotationDetailPage() {
    const authUser = getAuthUser();
    const canViewQuotations = hasPermission(authUser, "quotations.view");
    const canCreateQuotation = hasPermission(authUser, "quotations.create");
    const canUpdateQuotation = hasPermission(authUser, "quotations.update");
    const canDeleteQuotation = hasPermission(authUser, "quotations.delete");
    const { id } = useParams();
    const navigate = useNavigate();
    const [searchParams] = useSearchParams();
    const [quote, setQuote] = useState(null);
    const [loading, setLoading] = useState(true);
    const [notFound, setNotFound] = useState(false);
    const [error, setError] = useState(null);
    const [refreshKey, setRefreshKey] = useState(0);
    const [deletingQuotation, setDeletingQuotation] = useState(false);

    const [selectedVersionNum, setSelectedVersionNum] = useState(null);
    const [versionDetails, setVersionDetails] = useState([]);
    const [versionsLoading, setVersionsLoading] = useState(false);
    const [versionsError, setVersionsError] = useState(null);
    const [revisionDialogOpen, setRevisionDialogOpen] = useState(false);
    const prevRouteIdRef = useRef(id);

    const [discountInput, setDiscountInput] = useState("");
    const [taxRateInput, setTaxRateInput] = useState("");
    const [saving, setSaving] = useState(false);
    const [errors, setErrors] = useState({});

    const [lineItemDialogOpen, setLineItemDialogOpen] = useState(false);
    const [editingLineItem, setEditingLineItem] = useState(null);
    const [deletingItemId, setDeletingItemId] = useState(null);

    const reload = () => setRefreshKey((k) => k + 1);

    const loadVersionDetails = useCallback(async (quotationId) => {
        if (!quotationId || !/^\d+$/.test(String(quotationId))) {
            setVersionDetails([]);
            setVersionsError(null);
            setVersionsLoading(false);
            return;
        }
        setVersionsLoading(true);
        setVersionsError(null);
        try {
            const fetchedVersions = await getQuotationVersions(quotationId);
            setVersionDetails(Array.isArray(fetchedVersions) ? fetchedVersions : []);
        } catch (err) {
            setVersionDetails([]);
            setVersionsError(err?.message || "Failed to load detailed version history.");
        } finally {
            setVersionsLoading(false);
        }
    }, []);

    const refreshQuotationData = async () => {
        if (quote?.id) {
            try {
                const data = await getQuotationById(quote.id);
                const quotationData = data?.data || data;
                if (quotationData) {
                    setQuote(quotationData);
                    await loadVersionDetails(quotationData.id);
                }
            } catch {
                reload();
            }
        } else {
            reload();
        }
    };

    const handleRevisionCreated = async (newVersion) => {
        const nextVerNum = newVersion?.versionNumber ?? newVersion?.version;
        if (nextVerNum != null) {
            setSelectedVersionNum(nextVerNum);
        }
        if (newVersion) {
            setVersionDetails((prev) => {
                const existing = prev.filter(
                    (v) => (v.versionNumber ?? v.version) !== nextVerNum
                );
                return [...existing, newVersion];
            });
        }
        await refreshQuotationData();
    };

    const handleOpenAddLineItem = () => {
        if (!canCreateQuotation) {
            toast.error("Permission denied", { description: "You do not have permission to add line items." });
            return;
        }
        setEditingLineItem(null);
        setLineItemDialogOpen(true);
    };

    const handleOpenEditLineItem = (item) => {
        if (!canUpdateQuotation) {
            toast.error("Permission denied", { description: "You do not have permission to edit line items." });
            return;
        }
        setEditingLineItem(item);
        setLineItemDialogOpen(true);
    };

    const handleDeleteLineItem = async (item) => {
        if (!canDeleteQuotation) {
            toast.error("Permission denied", { description: "You do not have permission to delete line items." });
            return;
        }
        if (!item?.id || !displayedVersion?.id) return;
        setDeletingItemId(item.id);
        try {
            await deleteLineItemRecord(displayedVersion.id, item.id);
            toast.success("Line item removed", {
                description: `Removed ${item.description || "item"}`,
            });
            await refreshQuotationData();
        } catch (err) {
            toast.error(err?.message || "Failed to remove line item.");
        } finally {
            setDeletingItemId(null);
        }
    };

    const handleDeleteQuotation = async () => {
        if (!canDeleteQuotation) {
            toast.error("Permission denied", { description: "You do not have permission to delete quotations." });
            return;
        }
        if (!quote?.id || deletingQuotation) return;
        setDeletingQuotation(true);
        try {
            await deleteQuotationRecord(quote.id);
            toast.success("Quotation moved to Recycle Bin.", {
                description: `Quotation "${quote.title || "Quotation"}" was moved to the Recycle Bin.`,
            });
            const targetClientId = quote.clientId || quote.client_id || searchParams.get("client");
            if (targetClientId) {
                navigate(`/quotations?client=${encodeURIComponent(targetClientId)}`, { replace: true });
            } else {
                navigate("/quotations", { replace: true });
            }
        } catch (err) {
            toast.error(err?.message || "Failed to delete quotation.");
            throw err;
        } finally {
            setDeletingQuotation(false);
        }
    };

    useEffect(() => {
        if (!canViewQuotations) {
            setLoading(false);
            setQuote(null);
            setVersionDetails([]);
            return () => { };
        }
        let cancelled = false;
        const routeChanged = prevRouteIdRef.current !== id;
        if (routeChanged) {
            prevRouteIdRef.current = id;
            setSelectedVersionNum(null);
            setVersionDetails([]);
            setVersionsError(null);
            setQuote(null);
        }
        setLoading(true);
        setError(null);
        setNotFound(false);

        getQuotationById(id)
            .then(async (data) => {
                if (cancelled) return;
                const quotationData = data?.data || data;
                if (!quotationData || !quotationData.id) {
                    setNotFound(true);
                    setLoading(false);
                    return;
                }
                setQuote(quotationData);

                // Fetch detailed versions if quotation has a numeric backend ID
                if (/^\d+$/.test(String(quotationData.id))) {
                    setVersionsLoading(true);
                    setVersionsError(null);
                    try {
                        const fetchedVersions = await getQuotationVersions(quotationData.id);
                        if (!cancelled) {
                            setVersionDetails(Array.isArray(fetchedVersions) ? fetchedVersions : []);
                        }
                    } catch (err) {
                        if (!cancelled) {
                            setVersionDetails([]);
                            setVersionsError(err?.message || "Failed to load detailed version history.");
                        }
                    } finally {
                        if (!cancelled) {
                            setVersionsLoading(false);
                        }
                    }
                }

                const currentNum =
                    quotationData.currentVersion?.versionNumber ??
                    quotationData.currentVersion?.version ??
                    (quotationData.versions?.length
                        ? quotationData.versions[quotationData.versions.length - 1].version
                        : 1);

                setSelectedVersionNum((prev) => (!routeChanged && prev != null ? prev : currentNum));
                setDiscountInput(String(quotationData.currentVersion?.discount ?? 0));
                setTaxRateInput(String(quotationData.taxRate ?? 0));
                setErrors({});
                setLoading(false);
            })
            .catch((err) => {
                if (cancelled) return;
                if (err?.status === 404 || err?.message?.toLowerCase().includes("not found")) {
                    setNotFound(true);
                } else {
                    setError(err?.message || "Failed to load quotation details.");
                }
                setLoading(false);
            });

        return () => {
            cancelled = true;
        };
    }, [id, refreshKey, canViewQuotations]);

    const versions = quote?.versions || [];
    const currentVersion = quote?.currentVersion;
    const currentVerNum =
        currentVersion?.versionNumber ??
        currentVersion?.version ??
        (versions.length ? versions[versions.length - 1].version : 1);

    const activeVersionNum = selectedVersionNum ?? currentVerNum;
    const isViewingCurrentSummary = activeVersionNum === currentVerNum;

    // Resolve displayed version strictly from real detailed data without fabricating historical fields
    const fromDetails = versionDetails.find(
        (v) => (v.versionNumber ?? v.version) === activeVersionNum
    );
    const displayedVersion = fromDetails
        ? fromDetails
        : isViewingCurrentSummary
            ? currentVersion || null
            : null;
    const isHistoricalDetailsUnavailable = Boolean(
        !isViewingCurrentSummary && !displayedVersion && versions.some((v) => v.version === activeVersionNum)
    );

    const quotationStatus = String(quote?.status || "draft").toLowerCase().trim();
    const isStatusLocked =
        quotationStatus === "sent" ||
        quotationStatus === "approved" ||
        quotationStatus === "accepted";

    const isViewingCurrent = Boolean(
        (activeVersionNum === currentVerNum || (displayedVersion && displayedVersion.isCurrent)) &&
        !displayedVersion?.isSuperseded
    );
    const isViewingHistorical = !isViewingCurrent;
    const isSupersededVersion = isViewingHistorical || Boolean(displayedVersion?.isSuperseded);
    const isFrozenVersion = Boolean(displayedVersion?.isFrozen);
    const isFinancialsLocked = isSupersededVersion || isFrozenVersion || isStatusLocked || isHistoricalDetailsUnavailable || !canUpdateQuotation;
    const isEditable = Boolean(
        isViewingCurrent &&
        displayedVersion &&
        !displayedVersion.isFrozen &&
        !displayedVersion.isSuperseded &&
        !isStatusLocked
    );
    const canAddLineItem = Boolean(isEditable && canCreateQuotation);
    const canEditLineItem = Boolean(isEditable && canUpdateQuotation);
    const canDeleteLineItem = Boolean(isEditable && canDeleteQuotation);
    const showLineItemActions = canEditLineItem || canDeleteLineItem;

    const hasDisplayedVersion = Boolean(displayedVersion);
    const displayedVersionId = displayedVersion?.id;
    const displayedVersionDiscount = displayedVersion?.discount;

    // Sync input fields whenever active version changes
    useEffect(() => {
        if (hasDisplayedVersion) {
            setDiscountInput(String(displayedVersionDiscount ?? 0));
            setTaxRateInput(isViewingHistorical ? "—" : String(quote?.taxRate ?? 0));
            setErrors({});
        } else if (isHistoricalDetailsUnavailable) {
            setDiscountInput("");
            setTaxRateInput("—");
            setErrors({});
        }
    }, [activeVersionNum, hasDisplayedVersion, displayedVersionId, displayedVersionDiscount, isViewingHistorical, isHistoricalDetailsUnavailable, quote?.taxRate]);

const items = Array.isArray(displayedVersion?.lineItems)
    ? displayedVersion.lineItems
    : Array.isArray(quote?.items) && isViewingCurrent
        ? quote.items
        : [];

const subtotal = isHistoricalDetailsUnavailable
    ? null
    : Number(
        displayedVersion?.subtotal ??
        (items.reduce((sum, item) => sum + (Number(item.amount) || 0), 0) || displayedVersion?.grandTotal || quote?.amount || 0)
    );
const discount = isHistoricalDetailsUnavailable ? null : Number(displayedVersion?.discount ?? 0);
const taxRate = Number(quote?.taxRate ?? 0);
const taxAmount = isHistoricalDetailsUnavailable ? null : Number(displayedVersion?.taxAmount ?? 0);
const summaryFallbackAmount = versions.find((v) => v.version === activeVersionNum)?.amount;
const grandTotal = isHistoricalDetailsUnavailable
    ? Number(summaryFallbackAmount ?? 0)
    : Number(displayedVersion?.grandTotal ?? displayedVersion?.amount ?? quote?.amount ?? 0);

const savedDiscount = Number(displayedVersion?.discount ?? quote?.currentVersion?.discount ?? 0);
const savedTaxRate = Number(quote?.taxRate ?? 0);
const isDirty = Boolean(
    isViewingCurrent &&
    !isFinancialsLocked &&
    quote &&
    ((String(discountInput).trim() === "" || Number(discountInput) !== savedDiscount) ||
        (String(taxRateInput).trim() === "" || Number(taxRateInput) !== savedTaxRate))
);

const handleSaveFinancials = async () => {
    if (!canUpdateQuotation) {
        toast.error("Permission denied", { description: "You do not have permission to update quotations." });
        return null;
    }
    if (!quote?.id || !isViewingCurrent || isFinancialsLocked) return null;

    const dStr = String(discountInput ?? "").trim();
    const tStr = String(taxRateInput ?? "").trim();
    const dNum = Number(dStr);
    const tNum = Number(tStr);

    const newErrors = {};

    if (dStr === "" || isNaN(dNum)) {
        newErrors.discount = "Discount must be a valid number.";
    } else if (dNum < 0) {
        newErrors.discount = "Discount must be zero or greater.";
    } else if (dNum > Number(subtotal ?? 0)) {
        newErrors.discount = `Discount cannot exceed the subtotal (${formatCurrency(Number(subtotal ?? 0))}).`;
    }

    if (tStr === "" || isNaN(tNum)) {
        newErrors.tax_rate = "Tax rate must be a valid number.";
    } else if (tNum < 0 || tNum > 100) {
        newErrors.tax_rate = "Tax rate must be between 0 and 100.";
    }

    if (Object.keys(newErrors).length > 0) {
        setErrors(newErrors);
        const firstMsg = newErrors.discount || newErrors.tax_rate;
        toast.error(firstMsg);
        return null;
    }

    setSaving(true);
    setErrors({});

    try {
        const payload = {
            discount: dNum,
            tax_rate: tNum,
        };
        const updated = await updateQuotationRecord(quote.id, payload);
        if (updated) {
            setQuote(updated);
            setDiscountInput(String(updated.currentVersion?.discount ?? dNum));
            setTaxRateInput(String(updated.taxRate ?? tNum));

            if (/^\d+$/.test(String(quote.id))) {
                loadVersionDetails(quote.id);
            }

            toast.success("Changes saved", {
                description: "Quotation discount, tax rate, and totals updated successfully.",
            });
            return updated;
        }
        return quote;
    } catch (err) {
        const backendErrors = {};
        if (err?.errors) {
            if (err.errors.discount) {
                backendErrors.discount = Array.isArray(err.errors.discount)
                    ? err.errors.discount.join(" ")
                    : String(err.errors.discount);
            }
            if (err.errors.tax_rate) {
                backendErrors.tax_rate = Array.isArray(err.errors.tax_rate)
                    ? err.errors.tax_rate.join(" ")
                    : String(err.errors.tax_rate);
            }
            if (err.errors.taxRate) {
                backendErrors.tax_rate = Array.isArray(err.errors.taxRate)
                    ? err.errors.taxRate.join(" ")
                    : String(err.errors.taxRate);
            }
            if (err.errors.non_field_errors) {
                backendErrors.nonField = Array.isArray(err.errors.non_field_errors)
                    ? err.errors.non_field_errors.join(" ")
                    : String(err.errors.non_field_errors);
            }
        }
        if (!backendErrors.discount && !backendErrors.tax_rate && !backendErrors.nonField) {
            backendErrors.nonField = err?.message || "Failed to update quotation.";
        }
        setErrors(backendErrors);
        toast.error(
            backendErrors.discount ||
            backendErrors.tax_rate ||
            backendErrors.nonField ||
            "Failed to save quotation changes."
        );
        return null;
    } finally {
        setSaving(false);
    }
};

if (!canViewQuotations) {
    return (
        <div className="quotation-detail-page" data-testid="quotation-access-denied">
            <Link to="/dashboard" className="quotation-detail-page__back-link">
                <ArrowLeft /> Back to Dashboard
            </Link>
            <div role="alert" style={{ padding: "3rem", textAlign: "center" }}>
                <p>You do not have permission to view quotation details.</p>
            </div>
        </div>
    );
}

if (loading) {
    return (
        <div className="quotation-detail-page">
            <Link to="/quotations" className="quotation-detail-page__back-link">
                <ArrowLeft /> Back to Quotations
            </Link>
            <div style={{ padding: "3rem", textAlign: "center" }}>
                <p>Loading quotation details...</p>
            </div>
        </div>
    );
}

if (notFound) {
    return <Navigate to="/quotations" replace />;
}

if (error || !quote) {
    return (
        <div className="quotation-detail-page">
            <Link to="/quotations" className="quotation-detail-page__back-link">
                <ArrowLeft /> Back to Quotations
            </Link>
            <div role="alert" data-testid="quotation-detail-error" style={{ padding: "3rem", textAlign: "center" }}>
                <p style={{ color: "var(--destructive, #dc2626)", marginBottom: "1rem" }}>
                    {error || "Quotation could not be loaded."}
                </p>
                <Button type="button" variant="outline" size="sm" onClick={reload}>
                    Retry
                </Button>
            </div>
        </div>
    );
}

return (
    <div className="quotation-detail-page">
        <Link to="/quotations" className="quotation-detail-page__back-link">
            <ArrowLeft /> Back to Quotations
        </Link>

        <div className="quotation-detail-page__layout">
            <div className="quotation-detail-page__sidebar">
                <div className="quotation-detail-page__sidebar-header">
                    <h3 className="quotation-detail-page__sidebar-title">Version History</h3>
                    {canCreateQuotation && (
                        <Button
                            type="button"
                            variant="ghost"
                            size="sm"
                            onClick={() => setRevisionDialogOpen(true)}
                            className="quotation-detail-page__sidebar-action"
                            title="Create a new quotation revision"
                        >
                            <Plus className="quotation-detail-page__btn-icon" /> New Revision
                        </Button>
                    )}
                </div>
                {versionsError && (
                    <div
                        role="alert"
                        data-testid="quotation-versions-error"
                        style={{ padding: "0.75rem", marginBottom: "0.75rem", borderRadius: "0.5rem", border: "1px solid var(--destructive, #dc2626)", fontSize: "0.8rem" }}
                    >
                        <p style={{ color: "var(--destructive, #dc2626)", marginBottom: "0.5rem" }}>
                            {versionsError}
                        </p>
                        <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            data-testid="quotation-versions-retry"
                            disabled={versionsLoading}
                            onClick={() => loadVersionDetails(quote.id)}
                        >
                            {versionsLoading ? "Retrying..." : "Retry"}
                        </Button>
                    </div>
                )}
                {versions.map((v) => {
                    const isSelected = v.version === activeVersionNum;
                    const detailed = versionDetails.find(
                        (vd) => (vd.versionNumber ?? vd.version) === v.version
                    );
                    const isFrozen = Boolean(
                        detailed
                            ? detailed.isFrozen
                            : v.version === currentVerNum
                                ? currentVersion?.isFrozen
                                : false
                    );
                    return (
                        <Card
                            key={v.version}
                            role="button"
                            tabIndex={0}
                            aria-pressed={isSelected}
                            onClick={() => setSelectedVersionNum(v.version)}
                            onKeyDown={(e) => {
                                if (e.key === "Enter" || e.key === " ") {
                                    e.preventDefault();
                                    setSelectedVersionNum(v.version);
                                }
                            }}
                            className={
                                isSelected
                                    ? "quotation-detail-page__version-card quotation-detail-page__version-card--active"
                                    : "quotation-detail-page__version-card"
                            }
                        >
                            <CardContent className="quotation-detail-page__version-content">
                                <div className="quotation-detail-page__version-header-row" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                                    <p className="quotation-detail-page__version-label">Version {v.version}</p>
                                    {isFrozen && (
                                        <span className="quotation-detail-page__version-frozen-badge">
                                            <Lock size={10} aria-hidden="true" /> Frozen
                                        </span>
                                    )}
                                </div>
                                <p className="quotation-detail-page__version-amount">{formatCurrency(v.amount)}</p>
                                <p className="quotation-detail-page__version-meta">{v.changes}</p>
                                <p className="quotation-detail-page__version-meta">{v.createdAt}</p>
                            </CardContent>
                        </Card>
                    );
                })}
            </div>

            <Card className="quotation-detail-page__main-card">
                <CardHeader className="quotation-detail-page__main-header">
                    <div className="quotation-detail-page__main-heading">
                        <CardTitle className="quotation-detail-page__main-title">{quote.title}</CardTitle>
                        <p className="quotation-detail-page__main-subtitle">
                            {quote.clientName} · {quote.projectName}
                            {quote.validUntil && (
                                <span data-testid="quotation-valid-until">
                                    {" "}· Valid until {quote.validUntil}
                                </span>
                            )}
                        </p>
                    </div>
                    <div className="quotation-detail-page__main-status">
                        {isViewingHistorical && (
                            <span className="quotation-detail-page__historical-badge">
                                Version {activeVersionNum} (Historical)
                            </span>
                        )}
                        {isFrozenVersion && (
                            <Badge variant="outline" className="quotation-detail-page__frozen-badge">
                                <Lock size={12} aria-hidden="true" /> Frozen Version
                            </Badge>
                        )}
                        <StatusChip status={quote.status} type="quotation" />
                    </div>
                </CardHeader>
                <CardContent className="quotation-detail-page__main-content">
                    <QuotationDetailActions
                        quoteId={quote.id}
                        status={quote.status}
                        currentVersion={displayedVersion}
                        onUpdated={(updated) => {
                            if (updated) {
                                if (updated.status !== undefined && updated.projectName !== undefined) {
                                    setQuote((prev) => ({ ...prev, ...updated }));
                                } else if (updated.versionNumber || updated.version) {
                                    const vNum = updated.versionNumber ?? updated.version;
                                    setVersionDetails((prev) => {
                                        const filtered = prev.filter((v) => (v.versionNumber ?? v.version) !== vNum);
                                        return [...filtered, updated];
                                    });
                                }
                            }
                            refreshQuotationData();
                        }}
                        onSavePending={canUpdateQuotation && isViewingCurrent && !isStatusLocked && !isFrozenVersion ? handleSaveFinancials : null}
                        hasPendingChanges={isDirty}
                        isSaving={saving}
                        onCreateRevision={canCreateQuotation ? () => setRevisionDialogOpen(true) : null}
                        onDeleteQuotation={canDeleteQuotation ? handleDeleteQuotation : null}
                        isDeleting={deletingQuotation}
                    />
                    <Separator />
                    {isHistoricalDetailsUnavailable && (
                        <div
                            role="alert"
                            data-testid="quotation-version-unavailable"
                            className="quotation-detail-page__frozen-alert"
                        >
                            <div>
                                <strong>Detailed data for Version {activeVersionNum} is unavailable.</strong>{" "}
                                {versionsError || "Historical line items, discounts, and freeze state could not be retrieved."}{" "}
                                <Button
                                    type="button"
                                    variant="outline"
                                    size="sm"
                                    disabled={versionsLoading}
                                    onClick={() => loadVersionDetails(quote.id)}
                                    style={{ marginLeft: "0.5rem" }}
                                >
                                    {versionsLoading ? "Retrying..." : "Retry"}
                                </Button>
                            </div>
                        </div>
                    )}
                    {isFrozenVersion && (
                        <div className="quotation-detail-page__frozen-alert" role="status">
                            <Lock size={15} aria-hidden="true" />
                            <div>
                                <strong>Version {activeVersionNum} is frozen.</strong> Line items and financials are locked and immutable. To make changes, click &quot;New Revision&quot;.
                            </div>
                        </div>
                    )}
                    <div className="quotation-detail-page__line-items-section">
                        <div className="quotation-detail-page__line-items-header">
                            <h4 className="quotation-detail-page__line-items-title">
                                Scope of Work & Line Items
                                {isFrozenVersion ? (
                                    <span className="quotation-detail-page__historical-subtitle">
                                        {" "}— Frozen (Read-Only)
                                    </span>
                                ) : !isEditable ? (
                                    <span className="quotation-detail-page__historical-subtitle">
                                        {" "}— Read-Only
                                    </span>
                                ) : null}
                            </h4>
                            {canAddLineItem && (
                                <Button
                                    type="button"
                                    size="sm"
                                    variant="outline"
                                    onClick={handleOpenAddLineItem}
                                    title="Add a new line item"
                                >
                                    <Plus className="quotation-detail-page__btn-icon" /> Add Line Item
                                </Button>
                            )}
                        </div>

                        {items.length === 0 ? (
                            <div className="quotation-detail-page__empty-items">
                                <p>No line items found for this quotation version.</p>
                                {canAddLineItem && (
                                    <Button
                                        type="button"
                                        size="sm"
                                        onClick={handleOpenAddLineItem}
                                    >
                                        <Plus className="quotation-detail-page__btn-icon" /> Add First Item
                                    </Button>
                                )}
                            </div>
                        ) : (
                            <div className="quotation-detail-page__line-items-table-container">
                                <table className="quotation-detail-page__line-items-table">
                                    <thead>
                                        <tr>
                                            <th>Description</th>
                                            <th className="text-right">Qty</th>
                                            <th className="text-center">Unit</th>
                                            <th className="text-right">Rate</th>
                                            <th className="text-right">Amount</th>
                                            {showLineItemActions && <th className="text-center">Actions</th>}
                                        </tr>
                                    </thead>
                                    <tbody>
                                        {items.map((item, i) => (
                                            <tr key={item.id ?? i}>
                                                <td>
                                                    <span className="quotation-detail-page__line-item-desc">
                                                        {item.description}
                                                    </span>
                                                    {item.source === "boq" && (
                                                        <span className="quotation-detail-page__line-item-source-badge">
                                                            BOQ
                                                        </span>
                                                    )}
                                                </td>
                                                <td className="text-right">{item.quantity ?? 1}</td>
                                                <td className="text-center">{item.unit || "item"}</td>
                                                <td className="text-right">{formatCurrency(item.rate ?? item.amount)}</td>
                                                <td className="text-right quotation-detail-page__line-item-amount">
                                                    {formatCurrency(item.amount)}
                                                </td>
                                                {showLineItemActions && (
                                                    <td className="text-center">
                                                        <div className="quotation-detail-page__line-item-actions">
                                                            {canEditLineItem && (
                                                                <button
                                                                    type="button"
                                                                    className="quotation-detail-page__item-btn"
                                                                    onClick={() => handleOpenEditLineItem(item)}
                                                                    title="Edit line item"
                                                                    disabled={deletingItemId === item.id}
                                                                >
                                                                    <Pencil size={14} />
                                                                </button>
                                                            )}
                                                            {canDeleteLineItem && (
                                                                <button
                                                                    type="button"
                                                                    className="quotation-detail-page__item-btn quotation-detail-page__item-btn--delete"
                                                                    onClick={() => handleDeleteLineItem(item)}
                                                                    title="Delete line item"
                                                                    disabled={deletingItemId === item.id}
                                                                >
                                                                    <Trash2 size={14} />
                                                                </button>
                                                            )}
                                                        </div>
                                                    </td>
                                                )}
                                            </tr>
                                        ))}
                                    </tbody>
                                </table>
                            </div>
                        )}
                    </div>


                    <div className="quotation-detail-page__financial-section">
                        <div className="quotation-detail-page__financial-header">
                            <h4 className="quotation-detail-page__financial-title">
                                Financial Terms
                                {isViewingHistorical ? (
                                    <span className="quotation-detail-page__historical-subtitle">
                                        {" "}— Version {activeVersionNum} (Read-Only)
                                    </span>
                                ) : isFrozenVersion ? (
                                    <span className="quotation-detail-page__historical-subtitle">
                                        {" "}— Frozen (Read-Only)
                                    </span>
                                ) : null}
                            </h4>
                            {isDirty && (
                                <span className="quotation-detail-page__dirty-badge">Unsaved changes</span>
                            )}
                        </div>

                        <div className="quotation-detail-page__financial-grid">
                            <div className="quotation-detail-page__field-group">
                                <Label htmlFor="quotation-discount-input">Discount (₹)</Label>
                                <Input
                                    id="quotation-discount-input"
                                    type="number"
                                    step="0.01"
                                    min="0"
                                    placeholder="0.00"
                                    value={isHistoricalDetailsUnavailable ? "—" : discountInput}
                                    onChange={(e) => {
                                        if (isFinancialsLocked) return;
                                        setDiscountInput(e.target.value);
                                        if (errors.discount) {
                                            setErrors((prev) => ({ ...prev, discount: null }));
                                        }
                                    }}
                                    disabled={saving || isFinancialsLocked}
                                    readOnly={isFinancialsLocked}
                                />
                                {errors.discount && (
                                    <p className="quotation-detail-page__field-error" role="alert">
                                        {errors.discount}
                                    </p>
                                )}
                            </div>

                            <div className="quotation-detail-page__field-group">
                                <Label htmlFor="quotation-tax-rate-input">Tax Rate (%)</Label>
                                <Input
                                    id="quotation-tax-rate-input"
                                    type={isViewingHistorical ? "text" : "number"}
                                    step="0.01"
                                    min="0"
                                    max="100"
                                    placeholder={isViewingHistorical ? "—" : "0.00"}
                                    value={isViewingHistorical ? "—" : taxRateInput}
                                    onChange={(e) => {
                                        if (isFinancialsLocked || isViewingHistorical) return;
                                        setTaxRateInput(e.target.value);
                                        if (errors.tax_rate) {
                                            setErrors((prev) => ({ ...prev, tax_rate: null }));
                                        }
                                    }}
                                    disabled={saving || isFinancialsLocked || isViewingHistorical}
                                    readOnly={isFinancialsLocked || isViewingHistorical}
                                />
                                {errors.tax_rate && (
                                    <p className="quotation-detail-page__field-error" role="alert">
                                        {errors.tax_rate}
                                    </p>
                                )}
                            </div>

                            {!isViewingHistorical && canUpdateQuotation && (
                                <div className="quotation-detail-page__field-action">
                                    <Button
                                        type="button"
                                        variant={isDirty ? "default" : "outline"}
                                        onClick={() => handleSaveFinancials()}
                                        disabled={saving || isFinancialsLocked}
                                    >
                                        {saving ? "Saving..." : "Save Changes"}
                                    </Button>
                                </div>
                            )}
                        </div>

                        {errors.nonField && (
                            <div className="quotation-detail-page__error-alert" role="alert">
                                {errors.nonField}
                            </div>
                        )}

                        {isSupersededVersion && (
                            <p className="quotation-detail-page__superseded-note">
                                This quotation version is superseded and cannot be modified.
                            </p>
                        )}

                        {!isSupersededVersion && isFrozenVersion && (
                            <p className="quotation-detail-page__superseded-note">
                                This quotation version is frozen and cannot be modified.
                            </p>
                        )}

                        {!isSupersededVersion && !isFrozenVersion && isStatusLocked && (
                            <p className="quotation-detail-page__superseded-note">
                                Quotations in {quotationStatus} status cannot be modified.
                            </p>
                        )}
                    </div>

                    <div className="quotation-detail-page__breakdown">
                        <div className="quotation-detail-page__breakdown-row">
                            <span>Subtotal</span>
                            <span className="quotation-detail-page__breakdown-value">
                                {subtotal === null ? "Unavailable" : formatCurrency(subtotal)}
                            </span>
                        </div>
                        <div className="quotation-detail-page__breakdown-row">
                            <span>Discount</span>
                            <span className="quotation-detail-page__breakdown-value quotation-detail-page__breakdown-value--discount">
                                {discount === null
                                    ? "Unavailable"
                                    : discount > 0
                                        ? `- ${formatCurrency(discount)}`
                                        : formatCurrency(0)}
                            </span>
                        </div>
                        <div className="quotation-detail-page__breakdown-row">
                            <span>
                                {isViewingHistorical
                                    ? "Tax Amount"
                                    : `Tax Amount ${taxRate > 0 ? `(${taxRate}%)` : `(0%)`}`}
                            </span>
                            <span className="quotation-detail-page__breakdown-value">
                                {taxAmount === null ? "Unavailable" : formatCurrency(taxAmount)}
                            </span>
                        </div>
                        <div className="quotation-detail-page__total-row">
                            <span>Grand Total</span>
                            <span>{formatCurrency(grandTotal)}</span>
                        </div>
                    </div>

                    <Card className="quotation-detail-page__signature-card">
                        <CardContent className="quotation-detail-page__signature-content">
                            Client approval workflow — electronic signature placeholder
                        </CardContent>
                    </Card>
                </CardContent>
            </Card>
        </div>

        <QuotationRevisionDialog
            open={revisionDialogOpen}
            onOpenChange={setRevisionDialogOpen}
            quotationId={quote?.id}
            currentVersionNumber={currentVerNum}
            onRevisionCreated={handleRevisionCreated}
        />

        <QuotationLineItemDialog
            open={lineItemDialogOpen}
            onOpenChange={setLineItemDialogOpen}
            versionId={displayedVersion?.id}
            item={editingLineItem}
            onSaved={refreshQuotationData}
        />
    </div>
);
}
