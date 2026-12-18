import { useCallback, useEffect, useState } from "react";
import { Link, Navigate, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { ArrowLeft, Calculator, FileText } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/common/Card";
import { Button } from "@/components/common/Button";
import { Badge } from "@/components/common/Badge";
import { formatCurrency } from "@/lib/utils";
import { calculateBoqEstimate } from "@/lib/boq/estimate-calculator";
import { useMaterialCatalog } from "@/lib/hooks/use-material-catalog";
import { generateQuotationFromBoq } from "@/lib/boq/generate-quotation-from-boq";
import { getBoqById, updateBoqItem } from "@/lib/api";
import { getAuthUser, hasPermission } from "@/lib/auth/session";
import "@/assets/styles/pages/BoqDetailPage.scss";

export function BoqDetailPage() {
    const authUser = getAuthUser();
    const canViewBoq = hasPermission(authUser, "boq.view");
    const canUpdateBoq = hasPermission(authUser, "boq.update");
    const canCreateQuotation = hasPermission(authUser, "quotations.create");
    const { id = "" } = useParams();
    const navigate = useNavigate();
    const [searchParams] = useSearchParams();
    const clientId = searchParams.get("client") ?? "";
    const [boq, setBoq] = useState(undefined);
    const [error, setError] = useState(null);
    const [notFound, setNotFound] = useState(false);
    const [isRecalculating, setIsRecalculating] = useState(false);
    const [reloadToken, setReloadToken] = useState(0);
    const { catalog } = useMaterialCatalog({ enabled: canViewBoq && canUpdateBoq });

    const retryLoad = useCallback(() => {
        setReloadToken((n) => n + 1);
    }, []);

    useEffect(() => {
        if (!canViewBoq) {
            setBoq(null);
            setError(null);
            setNotFound(false);
            return () => {};
        }
        let active = true;
        setBoq(undefined);
        setError(null);
        setNotFound(false);

        (async () => {
            try {
                const data = await getBoqById(id);
                if (!active) return;
                if (!data) {
                    setNotFound(true);
                    setBoq(null);
                } else {
                    setBoq(data);
                }
            } catch (err) {
                if (!active) return;
                console.error("Failed to load BOQ details from API", err);
                if (err?.status === 404) {
                    setNotFound(true);
                    setBoq(null);
                } else {
                    setError(err?.message || "Failed to load BOQ details.");
                    setBoq(null);
                }
            }
        })();
        return () => {
            active = false;
        };
    }, [id, reloadToken, canViewBoq]);

    if (!canViewBoq) {
        return (
            <div className="boq-detail-page" data-testid="boq-detail-access-denied">
                <Link to="/dashboard" className="boq-detail-page__back-link">
                    <ArrowLeft /> Back to Dashboard
                </Link>
                <div role="alert" style={{ padding: "2rem", textAlign: "center" }}>
                    <p>You do not have permission to view BOQ details.</p>
                </div>
            </div>
        );
    }

    if (boq === undefined) {
        return <div className="boq-detail-page__loading">Loading...</div>;
    }

    if (notFound) {
        return <Navigate to="/boq" replace />;
    }

    if (error || !boq) {
        return (
            <div className="boq-detail-page">
                <Link to={clientId ? `/boq?client=${clientId}` : "/boq"} className="boq-detail-page__back-link">
                    <ArrowLeft /> Back to BOQ
                </Link>
                <div role="alert" data-testid="boq-detail-error" style={{ padding: "2rem", textAlign: "center" }}>
                    <p style={{ color: "var(--color-danger, #ef4444)", marginBottom: "1rem" }}>
                        {error || "BOQ could not be loaded."}
                    </p>
                    <Button type="button" variant="outline" size="sm" onClick={retryLoad}>
                        Retry
                    </Button>
                </div>
            </div>
        );
    }

    const summary = calculateBoqEstimate(boq.items || []);

    const handleRecalculate = async () => {
        if (!canUpdateBoq) {
            toast.error("Permission denied", { description: "You do not have permission to update BOQs." });
            return;
        }
        if (!catalog || isRecalculating)
            return;
        setIsRecalculating(true);
        try {
            const refreshed = boq.items.map((item) => catalog.refreshLineItemRates(item));
            const changedItems = refreshed.filter((line, index) => line.rate !== boq.items[index]?.rate);

            if (changedItems.length === 0) {
                toast.info("Rates are already up to date with Material Library");
                setIsRecalculating(false);
                return;
            }

            const itemsToUpdate = changedItems.filter((item) => /^\d+$/.test(String(item.id)));
            if (itemsToUpdate.length > 0) {
                await Promise.all(
                    itemsToUpdate.map((item) => updateBoqItem(item.id, { rate: item.rate })),
                );
            }
            const updatedBoq = await getBoqById(boq.id);
            if (updatedBoq) {
                setBoq(updatedBoq);
            }
            toast.success("Estimate recalculated from Material Library", {
                description: `${itemsToUpdate.length} rate change${itemsToUpdate.length === 1 ? "" : "s"} saved to server`,
            });
        } catch (err) {
            console.error("Failed to persist recalculated BOQ rates:", err);
            toast.error(err?.message || "Failed to persist recalculated rates to server");
        } finally {
            setIsRecalculating(false);
        }
    };

    const handleCreateQuotation = async () => {
        if (!canCreateQuotation) {
            toast.error("Permission denied", { description: "You do not have permission to create quotations." });
            return;
        }
        try {
            const quote = await generateQuotationFromBoq(boq, "by_trade");
            toast.success("Quotation created from BOQ");
            navigate(`/quotations/${quote.id}${clientId ? `?client=${clientId}` : ""}`);
        } catch (err) {
            toast.error(err?.message || "Failed to create quotation from BOQ");
        }
    };

    const displayTotal = boq.total ?? summary.subtotal;

    return (<div className="boq-detail-page">
      <Link to={clientId ? `/boq?client=${clientId}` : "/boq"} className="boq-detail-page__back-link">
        <ArrowLeft /> Back to BOQ
      </Link>

      <div className="boq-detail-page__layout">
        <div className="boq-detail-page__main">
          <div className="boq-detail-page__header">
            <div>
              <h1 className="boq-detail-page__title">{boq.title}</h1>
              <p className="boq-detail-page__subtitle">{boq.projectName}</p>
              {boq.projectType && (<Badge variant="outline" className="boq-detail-page__type-badge">
                  {boq.projectType}
                </Badge>)}
            </div>
            <div className="boq-detail-page__actions">
              {canUpdateBoq && (
                <Button variant="outline" className="boq-detail-page__action-btn" onClick={handleRecalculate} disabled={isRecalculating}>
                  <Calculator className="boq-detail-page__action-icon"/> {isRecalculating ? "Recalculating..." : "Recalculate from Library"}
                </Button>
              )}
              {canCreateQuotation && (
                <Button className="boq-detail-page__action-btn" onClick={handleCreateQuotation}>
                  <FileText className="boq-detail-page__action-icon"/> Create Quotation
                </Button>
              )}
            </div>
          </div>

          <Card>
            <CardContent className="boq-detail-page__table-content">
              <table className="boq-detail-page__table">
                <thead>
                  <tr>
                    <th>Room</th>
                    <th>Material / Item</th>
                    <th>Qty</th>
                    <th>Rate</th>
                    <th>Amount</th>
                  </tr>
                </thead>
                <tbody>
                  {(boq.items || []).map((item) => {
                      const lineAmount = item.amount ?? (Number(item.quantity || 0) * Number(item.rate || 0));
                      return (<tr key={item.id}>
                          <td>{item.room}</td>
                          <td>
                            <p className="boq-detail-page__item-name">{item.item}</p>
                            {item.sku && <p className="boq-detail-page__item-sku">{item.sku}</p>}
                          </td>
                          <td>
                            {item.quantity} {item.unit}
                          </td>
                          <td>₹{item.rate}</td>
                          <td className="boq-detail-page__total-cell">{formatCurrency(lineAmount)}</td>
                        </tr>);
                  })}
                </tbody>
              </table>
            </CardContent>
          </Card>
        </div>

        <Card className="boq-detail-page__summary-card">
          <CardHeader>
            <CardTitle>Estimate Summary</CardTitle>
          </CardHeader>
          <CardContent className="boq-detail-page__summary-content">
            <div className="boq-detail-page__summary-total">
              <span>BOQ Total</span>
              <span>{formatCurrency(displayTotal)}</span>
            </div>
            <p className="boq-detail-page__summary-note">
              Calculated strictly as Quantity × Rate · {(boq.items || []).length} line items
            </p>
          </CardContent>
        </Card>
      </div>
    </div>);
}
