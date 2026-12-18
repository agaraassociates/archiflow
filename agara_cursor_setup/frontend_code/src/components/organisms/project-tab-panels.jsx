"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Card, CardContent } from "@/components/common/Card";
import { Button } from "@/components/common/Button";
import { Badge } from "@/components/common/Badge";
import { formatCurrency, formatRelativeTime, formatExactDateTime } from "@/lib/utils";
import { getCategoryLabel } from "@/lib/materials/categories";
import { getProjectPurchaseOrders, getProjectInvoices, getProjectPayments, getProjectApprovals, getProjectDocuments, getProjectActivities, getProjectSitePhotos, } from "@/lib/project-modules";
import { Plus, Package2, ShoppingCart, HardHat, ExternalLink, Trash2, CreditCard, Coins, Download, Loader2 } from "lucide-react";
import { toast } from "sonner";
import { deleteDocumentRecord, downloadDocumentFile } from "@/services/documentsService";
import { deleteInvoiceRecord, deletePaymentRecord } from "@/services/financeService";
import { getAuthUser, hasPermission, isClientUser } from "@/lib/auth/session";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { InvoiceCreateDialog } from "@/components/organisms/invoice-create-dialog";
import { PaymentCreateDialog } from "@/components/organisms/payment-create-dialog";
import "@/assets/styles/components/ProjectTabPanels.scss";

function normalizeMaterialStatus(value) {
  const normalized = (value || "").toString().toLowerCase().replace(/\s+/g, "_");
  if (normalized === "approved" || normalized === "ordered" || normalized === "delivered" || normalized === "pending" || normalized === "partially_delivered" || normalized === "cancelled") {
    return normalized;
  }
  return null;
}

function getMaterialPresentation(material, _index) {
  const category = getCategoryLabel(material.categoryId) || material.category || "General";
  const brand = material.brand || material.manufacturer || "Studio Selected";
  const vendor = material.supplier || material.vendors?.[0]?.name || "Pending vendor";
  const requiredQty = Number(material.requiredQuantity ?? material.quantity ?? material.stockQuantity ?? material.usageCount ?? 0) || 0;
  const approvedQty = material.approvedQuantity != null ? Number(material.approvedQuantity) : null;
  const purchasedQty = material.purchasedQuantity != null ? Number(material.purchasedQuantity) : null;
  const consumedQty = material.consumedQuantity != null ? Number(material.consumedQuantity) : null;
  const remainingQty = material.remainingQuantity != null
    ? Number(material.remainingQuantity)
    : (purchasedQty != null && consumedQty != null ? Math.max(0, purchasedQty - consumedQty) : null);
  const unitRate = Number(material.currentPrice ?? material.unitRate ?? material.vendors?.[0]?.price ?? 0) || 0;
  const estimatedCost = Number(material.estimatedCost ?? requiredQty * unitRate) || 0;
  const purchasedCost = material.purchasedCost != null ? Number(material.purchasedCost) : (purchasedQty != null ? purchasedQty * unitRate : null);
  const consumedCost = material.consumedCost != null ? Number(material.consumedCost) : (consumedQty != null ? consumedQty * unitRate : null);
  const procurementStatus = normalizeMaterialStatus(material.procurementStatus || material.status);
  const deliveryDate = material.deliveryDate || material.expectedDeliveryDate || null;
  const remarks = material.remarks || null;

  return {
    category,
    brand,
    vendor,
    requiredQty,
    approvedQty,
    purchasedQty,
    consumedQty,
    remainingQty,
    unitRate,
    estimatedCost,
    purchasedCost,
    consumedCost,
    procurementStatus,
    deliveryDate,
    remarks,
  };
}

function getAvailabilityTone(availableQty, requiredQty) {
  if (availableQty == null) return "neutral";
  if (availableQty <= 0) return "critical";
  if (availableQty <= Math.max(1, Math.round(requiredQty * 0.2))) return "warning";
  return "success";
}

function getAvailabilityLabel(availableQty, requiredQty) {
  if (availableQty == null) return "Not tracked";
  if (availableQty <= 0) return "Out of Stock";
  if (availableQty <= Math.max(1, Math.round(requiredQty * 0.2))) return "Low Stock";
  return "Normal";
}

function EmptyMaterials({ message, href, linkLabel }) {
  return (
    <Card>
      <CardContent className="project-tab-panels__empty-content project-materials__empty-state">
        <p className="project-materials__empty-title">{message}</p>
        <p className="project-materials__empty-text">Import materials from the BOQ or add them manually to build a purchase-ready workspace.</p>
        <div className="project-materials__empty-actions">
          <Button asChild variant="outline" size="sm">
            <Link to={href}>{linkLabel}</Link>
          </Button>
          <Button asChild variant="default" size="sm">
            <Link to="/materials">
              <Plus className="project-materials__toolbar-icon" /> Add Material
            </Link>
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}

export function ProjectMaterialsTab({ materials = [] }) {
  const materialStats = useMemo(() => {
    const items = materials.map((material, index) => getMaterialPresentation(material, index));
    const total = items.length;
    const estimatedCost = items.reduce((sum, item) => sum + item.estimatedCost, 0);
    const hasTrackedPurchases = items.some((item) => item.purchasedQty != null);
    const hasTrackedConsumption = items.some((item) => item.consumedQty != null);
    const purchasedCount = items.filter((item) => item.purchasedQty != null && item.purchasedQty > 0).length;
    const purchasedCost = items.reduce((sum, item) => sum + (item.purchasedCost ?? 0), 0);
    const consumedCount = items.filter((item) => item.consumedQty != null && item.consumedQty > 0).length;
    const consumedCost = items.reduce((sum, item) => sum + (item.consumedCost ?? 0), 0);

    return {
      total,
      estimatedCost,
      hasTrackedPurchases,
      hasTrackedConsumption,
      purchasedCount,
      purchasedCost,
      consumedCount,
      consumedCost,
    };
  }, [materials]);

  const displayMaterials = useMemo(() => {
    return materials
      .map((material, index) => ({ ...material, ...getMaterialPresentation(material, index), index }))
      .sort((a, b) => String(a.name).localeCompare(String(b.name)));
  }, [materials]);

  if (!materials || materials.length === 0) {
    return <EmptyMaterials message="No materials added yet." href="/materials" linkLabel="Import from BOQ" />;
  }

  return (
    <div className="project-materials__root">
      <div className="project-materials__summary-grid">
        <Card className="project-materials__summary-card">
          <CardContent>
            <div className="project-materials__summary-top">
              <Package2 className="project-materials__summary-icon" />
              <span className="project-materials__summary-label">Total Materials</span>
            </div>
            <p className="project-materials__summary-value">{materialStats.total} Materials</p>
            <p className="project-materials__summary-note">{formatCurrency(materialStats.estimatedCost)}</p>
          </CardContent>
        </Card>
        <Card className="project-materials__summary-card">
          <CardContent>
            <div className="project-materials__summary-top">
              <ShoppingCart className="project-materials__summary-icon" />
              <span className="project-materials__summary-label">Purchased</span>
            </div>
            <p className="project-materials__summary-value">
              {materialStats.hasTrackedPurchases ? `${materialStats.purchasedCount} Materials` : "Not tracked"}
            </p>
            <p className="project-materials__summary-note">
              {materialStats.hasTrackedPurchases ? formatCurrency(materialStats.purchasedCost) : "—"}
            </p>
          </CardContent>
        </Card>
        <Card className="project-materials__summary-card">
          <CardContent>
            <div className="project-materials__summary-top">
              <HardHat className="project-materials__summary-icon" />
              <span className="project-materials__summary-label">Consumed</span>
            </div>
            <p className="project-materials__summary-value">
              {materialStats.hasTrackedConsumption ? `${materialStats.consumedCount} Materials` : "Not tracked"}
            </p>
            <p className="project-materials__summary-note">
              {materialStats.hasTrackedConsumption ? formatCurrency(materialStats.consumedCost) : "—"}
            </p>
          </CardContent>
        </Card>
      </div>

      <div className="project-materials__content">
        <p className="project-materials__help-text">
          Materials are derived from project BOQ items. Site purchase and consumption transactions are not tracked.
        </p>
        <div className="project-materials__table-wrap">
          <table className="project-materials__table">
            <thead>
              <tr>
                <th>Material Name</th>
                <th className="project-materials__table-cell--numeric">BOQ Qty</th>
                <th className="project-materials__table-cell--numeric">Purchased</th>
                <th className="project-materials__table-cell--numeric">Consumed</th>
                <th className="project-materials__table-cell--numeric">Available</th>
                <th>Unit</th>
                <th className="project-materials__table-cell--numeric">Unit Rate</th>
                <th className="project-materials__table-cell--numeric">Estimated Cost</th>
              </tr>
            </thead>
            <tbody>
              {displayMaterials.map((material) => {
                const availabilityTone = getAvailabilityTone(material.remainingQty, material.requiredQty);
                const availabilityLabel = getAvailabilityLabel(material.remainingQty, material.requiredQty);

                return (
                  <tr key={material.id}>
                    <td>
                      <div className="project-materials__table-name">
                        <strong>{material.name}</strong>
                        <span>{material.sku}</span>
                      </div>
                    </td>
                    <td className="project-materials__table-cell--numeric">{material.requiredQty}</td>
                    <td className="project-materials__table-cell--numeric">
                      {material.purchasedQty != null ? material.purchasedQty : "—"}
                    </td>
                    <td className="project-materials__table-cell--numeric">
                      {material.consumedQty != null ? material.consumedQty : "—"}
                    </td>
                    <td className="project-materials__table-cell--numeric">
                      <span className={`project-materials__table-availability project-materials__table-availability--${availabilityTone}`}>
                        {availabilityLabel}
                      </span>
                    </td>
                    <td>{material.unit}</td>
                    <td className="project-materials__table-cell--numeric">{formatCurrency(material.unitRate)}</td>
                    <td className="project-materials__table-cell--numeric">{formatCurrency(material.estimatedCost)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

export function ProjectProcurementTab({ projectId }) {
  const orders = getProjectPurchaseOrders(projectId);
  if (orders.length === 0) {
    return <EmptyTab message="No purchase orders yet." href="/procurement" linkLabel="Open Procurement" />;
  }
  return (<div className="project-tab-panels__list">
    {orders.map((po) => (<Card key={po.id}>
      <CardContent className="project-tab-panels__card-content project-tab-panels__card-content--row">
        <div>
          <p className="project-tab-panels__card-title">{po.vendor}</p>
          <p className="project-tab-panels__card-meta">{po.items} items · Delivery {po.deliveryDate}</p>
        </div>
        <div className="project-tab-panels__actions">
          <span className="project-tab-panels__amount">{formatCurrency(po.amount)}</span>
          <Badge variant={po.status === "delivered" ? "success" : po.status === "cancelled" ? "destructive" : "outline"}>{po.status}</Badge>
        </div>
      </CardContent>
    </Card>))}
  </div>);
}

export function ProjectPaymentsTab({ projectId, onFinanceMutated }) {
  const authUser = getAuthUser();
  const isClient = isClientUser(authUser);
  const canViewFinance = isClient || hasPermission(authUser, "finance.view");
  const canCreateFinance = !isClient && hasPermission(authUser, "finance.create");
  const canDeleteFinance = !isClient && hasPermission(authUser, "finance.delete");
  const [invoices, setInvoices] = useState([]);
  const [invoicesLoading, setInvoicesLoading] = useState(canViewFinance);
  const [invoicesError, setInvoicesError] = useState(null);

  const [payments, setPayments] = useState([]);
  const [paymentsLoading, setPaymentsLoading] = useState(canViewFinance);
  const [paymentsError, setPaymentsError] = useState(null);

  const [invoiceDialogOpen, setInvoiceDialogOpen] = useState(false);
  const [paymentDialogOpen, setPaymentDialogOpen] = useState(false);
  const [selectedInvoiceForPayment, setSelectedInvoiceForPayment] = useState(null);

  const loadInvoices = useCallback(() => {
    if (!canViewFinance) {
      setInvoices([]);
      setInvoicesError(null);
      setInvoicesLoading(false);
      return () => {};
    }
    let cancelled = false;
    setInvoicesLoading(true);
    setInvoicesError(null);

    Promise.resolve(getProjectInvoices(projectId))
      .then((data) => {
        if (!cancelled) {
          setInvoices(Array.isArray(data) ? data : []);
          setInvoicesLoading(false);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setInvoices([]);
          setInvoicesError(err?.message || "Failed to load invoices.");
          setInvoicesLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [projectId, canViewFinance]);

  const loadPayments = useCallback(() => {
    if (!canViewFinance) {
      setPayments([]);
      setPaymentsError(null);
      setPaymentsLoading(false);
      return () => {};
    }
    let cancelled = false;
    setPaymentsLoading(true);
    setPaymentsError(null);

    Promise.resolve(getProjectPayments(projectId))
      .then((data) => {
        if (!cancelled) {
          setPayments(Array.isArray(data) ? data : []);
          setPaymentsLoading(false);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setPayments([]);
          setPaymentsError(err?.message || "Failed to load payments.");
          setPaymentsLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [projectId, canViewFinance]);

  useEffect(() => {
    const cleanup = loadInvoices();
    return cleanup;
  }, [loadInvoices]);

  useEffect(() => {
    const cleanup = loadPayments();
    return cleanup;
  }, [loadPayments]);

  const handleOpenInvoiceDialog = () => {
    if (!canCreateFinance) return;
    setInvoiceDialogOpen(true);
  };

  const handleOpenPaymentDialog = (inv = null) => {
    if (!canCreateFinance) return;
    setSelectedInvoiceForPayment(inv);
    setPaymentDialogOpen(true);
  };

  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleteType, setDeleteType] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const handleOpenDelete = (e, item, type) => {
    e?.preventDefault?.();
    e?.stopPropagation?.();
    if (!canDeleteFinance) return;
    setDeleteTarget(item);
    setDeleteType(type);
    setDeleteDialogOpen(true);
  };

  const handleConfirmDelete = async () => {
    if (!canDeleteFinance || !deleteTarget?.id || deleting) return;
    setDeleting(true);
    try {
      if (deleteType === "invoice") {
        await deleteInvoiceRecord(deleteTarget.id);
        toast.success(`Invoice "${deleteTarget.invoiceNumber || deleteTarget.id}" moved to Recycle Bin.`);
        setInvoices((prev) => prev.filter((i) => String(i.id) !== String(deleteTarget.id)));
      } else if (deleteType === "payment") {
        await deletePaymentRecord(deleteTarget.id);
        toast.success(`Payment "${deleteTarget.reference || deleteTarget.id}" moved to Recycle Bin.`);
        setPayments((prev) => prev.filter((p) => String(p.id) !== String(deleteTarget.id)));
      }
      setDeleteDialogOpen(false);
      setDeleteTarget(null);
      onFinanceMutated?.();
    } catch (err) {
      toast.error(err?.message || "Failed to move item to Recycle Bin.");
    } finally {
      setDeleting(false);
    }
  };

  if (!canViewFinance) {
    return (
      <Card data-testid="project-payments-restricted">
        <CardContent className="project-tab-panels__card-content">
          <div className="project-tab-panels__card-main">
            <p className="project-tab-panels__card-title">Restricted Access</p>
            <p className="project-tab-panels__card-meta">
              You do not have permission to view project invoices or payments.
            </p>
          </div>
        </CardContent>
      </Card>
    );
  }

  if (invoicesLoading && paymentsLoading) {
    return (
      <div className="project-tab-panels__list" style={{ minHeight: "100px", display: "flex", alignItems: "center", justifyContent: "center" }}>
        <p className="project-tab-panels__card-meta">Loading payments...</p>
      </div>
    );
  }

  return (
    <div className="project-tab-panels__stack">
      {/* ── Payments Received Section ── */}
      <div className="project-tab-panels__section">
        <div className="project-tab-panels__section-header">
          <div style={{ display: "flex", alignItems: "center", gap: "0.625rem", flexWrap: "wrap" }}>
            <h4 className="project-tab-panels__section-title">Payments Received</h4>
            {payments.length > 0 && (
              <span className="project-tab-panels__section-count">
                {payments.length} {payments.length === 1 ? "payment" : "payments"}
              </span>
            )}
            <Button
              size="sm"
              variant="outline"
              asChild
              data-testid="project-payments-finance-btn"
            >
              <Link to={`/finance?projectId=${encodeURIComponent(projectId)}`}>
                <Coins size={13} style={{ marginRight: "0.375rem" }} />
                Finance
              </Link>
            </Button>
          </div>
          {canCreateFinance && (
            <Button
              size="sm"
              variant="outline"
              onClick={() => handleOpenPaymentDialog(null)}
              data-testid="record-payment-tab-btn"
            >
              <CreditCard size={13} style={{ marginRight: "0.375rem" }} />
              Record Payment
            </Button>
          )}
        </div>

        {paymentsLoading ? (
          <p className="project-tab-panels__card-meta">Loading payments...</p>
        ) : paymentsError ? (
          <p className="project-tab-panels__error-message">{paymentsError}</p>
        ) : payments.length === 0 ? (
          <Card>
            <CardContent className="project-tab-panels__empty-content">
              <p>No payments recorded yet for this project.</p>
            </CardContent>
          </Card>
        ) : (
          <div className="project-tab-panels__list">
            {payments.map((pmt) => (
              <Card key={pmt.id}>
                <CardContent className="project-tab-panels__card-content project-tab-panels__card-content--row">
                  <div>
                    <p className="project-tab-panels__card-title">
                      {pmt.reference ? pmt.reference : `Payment #${pmt.id}`}
                    </p>
                    <p className="project-tab-panels__card-meta">
                      {pmt.paymentDate ? `Received ${pmt.paymentDate}` : "Payment recorded"}
                      {pmt.invoiceId ? ` · Invoice #${pmt.invoiceId}` : ""}
                      {pmt.notes ? ` · ${pmt.notes}` : ""}
                    </p>
                  </div>
                  <div className="project-tab-panels__actions">
                    <span className="project-tab-panels__amount">{formatCurrency(pmt.amount)}</span>
                    <Badge variant="success">Received</Badge>
                    {canDeleteFinance && (
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={(e) => handleOpenDelete(e, pmt, "payment")}
                        title="Move payment to Recycle Bin"
                        data-testid={`delete-payment-${pmt.id}-btn`}
                        style={{ padding: "0.25rem 0.5rem", color: "var(--color-muted-foreground, #6b7280)" }}
                      >
                        <Trash2 size={13} className="text-destructive" />
                      </Button>
                    )}
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        )}
      </div>

      {/* ── Invoices Section ── */}
      <div className="project-tab-panels__section">
        <div className="project-tab-panels__section-header">
          <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
            <h4 className="project-tab-panels__section-title">Invoices</h4>
            {invoices.length > 0 && (
              <span className="project-tab-panels__section-count">
                {invoices.length} {invoices.length === 1 ? "invoice" : "invoices"}
              </span>
            )}
          </div>
          {canCreateFinance && (
            <Button
              size="sm"
              variant="outline"
              onClick={handleOpenInvoiceDialog}
              data-testid="create-invoice-tab-btn"
            >
              <Plus size={13} style={{ marginRight: "0.375rem" }} />
              Create Invoice
            </Button>
          )}
        </div>

        {invoicesLoading ? (
          <p className="project-tab-panels__card-meta">Loading invoices...</p>
        ) : invoicesError ? (
          <p className="project-tab-panels__error-message">{invoicesError}</p>
        ) : invoices.length === 0 ? (
          <EmptyTab message="No invoices for this project." href={`/finance?projectId=${encodeURIComponent(projectId)}`} linkLabel="Open Finance" />
        ) : (
          <div className="project-tab-panels__list">
            {invoices.map((inv) => (
              <Card key={inv.id}>
                <CardContent className="project-tab-panels__card-content project-tab-panels__card-content--row">
                  <div>
                    <p className="project-tab-panels__card-title">{inv.clientName || inv.invoiceNumber || `Invoice #${inv.id}`}</p>
                    <p className="project-tab-panels__card-meta">Issued {inv.issuedDate} · Due {inv.dueDate}</p>
                  </div>
                  <div className="project-tab-panels__actions">
                    <span className="project-tab-panels__amount">{formatCurrency(inv.amount)}</span>
                    <Badge
                      variant={
                        String(inv.status || "").toLowerCase() === "paid"
                          ? "success"
                          : String(inv.status || "").toLowerCase() === "cancelled"
                          ? "secondary"
                          : (String(inv.status || "").toLowerCase() === "overdue" || inv.isOverdue)
                          ? "destructive"
                          : "warning"
                      }
                    >
                      {String(inv.status || "").toLowerCase() === "pending" && inv.isOverdue
                        ? "overdue"
                        : inv.status}
                    </Badge>
                    {canCreateFinance && !["paid", "cancelled"].includes(String(inv.status || "").toLowerCase()) && (
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => handleOpenPaymentDialog(inv)}
                        title="Record payment for this invoice"
                        data-testid={`pay-invoice-${inv.id}-btn`}
                      >
                        <CreditCard size={12} style={{ marginRight: "0.25rem" }} />
                        Pay
                      </Button>
                    )}
                    {canDeleteFinance && (
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={(e) => handleOpenDelete(e, inv, "invoice")}
                        title="Move invoice to Recycle Bin"
                        data-testid={`delete-invoice-${inv.id}-btn`}
                        style={{ padding: "0.25rem 0.5rem", color: "var(--color-muted-foreground, #6b7280)" }}
                      >
                        <Trash2 size={13} className="text-destructive" />
                      </Button>
                    )}
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        )}
      </div>

      {/* Creation Dialogs */}
      {canCreateFinance && (
        <>
          <InvoiceCreateDialog
            open={invoiceDialogOpen}
            onOpenChange={setInvoiceDialogOpen}
            projectId={projectId}
            onSuccess={() => {
              loadInvoices();
              onFinanceMutated?.();
            }}
          />

          <PaymentCreateDialog
            open={paymentDialogOpen}
            onOpenChange={(open) => {
              setPaymentDialogOpen(open);
              if (!open) setSelectedInvoiceForPayment(null);
            }}
            projectId={projectId}
            invoiceId={selectedInvoiceForPayment?.id}
            defaultAmount={selectedInvoiceForPayment?.amount}
            invoices={invoices}
            onSuccess={() => {
              loadPayments();
              loadInvoices();
              onFinanceMutated?.();
            }}
          />
        </>
      )}

      {/* Soft Delete Confirmation Dialog */}
      {canDeleteFinance && (
        <Dialog open={deleteDialogOpen} onOpenChange={setDeleteDialogOpen}>
          <DialogContent style={{ maxWidth: 460 }}>
            <DialogHeader>
              <DialogTitle>Move {deleteType === "invoice" ? "Invoice" : "Payment"} to Recycle Bin</DialogTitle>
            </DialogHeader>
            <div style={{ display: "flex", flexDirection: "column", gap: "1rem", fontSize: "0.875rem" }}>
              <p>
                Are you sure you want to move{" "}
                <strong>
                  {deleteType === "invoice"
                    ? deleteTarget?.invoiceNumber || `Invoice #${deleteTarget?.id}`
                    : deleteTarget?.reference || `Payment #${deleteTarget?.id}`}
                </strong>{" "}
                to the Recycle Bin?
              </p>
              <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.5rem" }}>
                <Button variant="outline" size="sm" onClick={() => setDeleteDialogOpen(false)} disabled={deleting}>
                  Cancel
                </Button>
                <Button variant="destructive" size="sm" onClick={handleConfirmDelete} disabled={deleting}>
                  {deleting ? "Moving..." : "Move to Recycle Bin"}
                </Button>
              </div>
            </div>
          </DialogContent>
        </Dialog>
      )}
    </div>
  );
}


export function ProjectApprovalsTab({ projectId }) {
  const approvals = getProjectApprovals(projectId);
  if (approvals.length === 0) {
    return <EmptyTab message="No approvals tracked." href="/approvals" linkLabel="Open Approvals" />;
  }
  return (<div className="project-tab-panels__list">
    {approvals.map((a) => (<Card key={a.id}>
      <CardContent className="project-tab-panels__card-content project-tab-panels__card-content--row">
        <div>
          <p className="project-tab-panels__card-title">{a.title}</p>
          <p className="project-tab-panels__card-meta">{a.description}</p>
        </div>
        <div className="project-tab-panels__actions project-tab-panels__actions--badges">
          <Badge variant={a.priority === "high" ? "destructive" : a.priority === "medium" ? "warning" : "outline"}>{a.priority}</Badge>
          <Badge variant={a.status === "approved" ? "success" : a.status === "rejected" ? "destructive" : "secondary"}>{a.status}</Badge>
        </div>
      </CardContent>
    </Card>))}
  </div>);
}

export function ProjectDocumentsTab({ projectId, constructionDetails = null }) {
  const authUser = getAuthUser();
  const isClient = isClientUser(authUser);
  const canViewDocuments = isClient || hasPermission(authUser, "documents.view");
  const canDeleteDocuments = !isClient && hasPermission(authUser, "documents.delete");
  const canAccessReports = !isClient && hasPermission(authUser, "finance.view");
  const mountedRef = useRef(true);

  const canAccessDoc = useCallback(
    (doc) => String(doc?.type || "").toLowerCase() !== "report" || canAccessReports,
    [canAccessReports],
  );

  const [docs, setDocs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [deleteConfirmOpen, setDeleteConfirmOpen] = useState(false);
  const [selectedDoc, setSelectedDoc] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const [downloadingDocId, setDownloadingDocId] = useState(null);

  const loadDocuments = useCallback(() => {
    if (!canViewDocuments) {
      setDocs([]);
      setError(null);
      setLoading(false);
      return Promise.resolve();
    }
    setLoading(true);
    setError(null);

    return getProjectDocuments(projectId)
      .then((data) => {
        if (!mountedRef.current) return;
        const list = Array.isArray(data) ? data : [];
        setDocs(list.filter(canAccessDoc));
        setError(null);
        setLoading(false);
      })
      .catch((err) => {
        if (!mountedRef.current) return;
        setDocs([]);
        setError(err?.message || "Failed to load project documents.");
        setLoading(false);
      });
  }, [projectId, canViewDocuments, canAccessDoc]);

  useEffect(() => {
    mountedRef.current = true;
    loadDocuments();
    return () => {
      mountedRef.current = false;
    };
  }, [loadDocuments]);

  const handleConfirmDelete = async () => {
    if (!canDeleteDocuments || !selectedDoc?.id || !canAccessDoc(selectedDoc)) return;
    setDeleting(true);
    try {
      await deleteDocumentRecord(selectedDoc.id);
      toast.success(`Document "${selectedDoc.name}" deleted.`);
      setDocs((prev) => prev.filter((d) => d.id !== selectedDoc.id));
      setDeleteConfirmOpen(false);
      setSelectedDoc(null);
    } catch (err) {
      toast.error(err?.message || "Failed to delete document.");
    } finally {
      setDeleting(false);
    }
  };

  const handleDownloadDocument = async (doc) => {
    if (!doc || !canViewDocuments || !canAccessDoc(doc)) return;
    setDownloadingDocId(doc.id);
    try {
      await downloadDocumentFile(doc);
    } finally {
      setDownloadingDocId(null);
    }
  };

  const agreementDocs = useMemo(
    () => docs.filter((d) => (d.type || "").toLowerCase() === "agreement"),
    [docs],
  );
  const hasAgreementMetadata = Boolean(
    !isClient && (constructionDetails?.agreementNumber || constructionDetails?.agreementDate),
  );

  if (!canViewDocuments) {
    return (
      <Card data-testid="project-documents-restricted">
        <CardContent className="project-tab-panels__card-content">
          <div className="project-tab-panels__card-main">
            <p className="project-tab-panels__card-title">Restricted Access</p>
            <p className="project-tab-panels__card-meta">
              You do not have permission to view documents for this project.
            </p>
          </div>
        </CardContent>
      </Card>
    );
  }

  if (loading) {
    return <p className="project-tab-panels__empty-message">Loading documents...</p>;
  }

  if (error) {
    return (
      <Card data-testid="project-documents-error">
        <CardContent className="project-tab-panels__card-content">
          <div className="project-tab-panels__card-main">
            <p className="project-tab-panels__card-title" style={{ color: "var(--color-danger, #b95c5c)" }}>
              Failed to load documents
            </p>
            <p className="project-tab-panels__card-meta">{error}</p>
          </div>
          <Button variant="outline" size="sm" onClick={loadDocuments} data-testid="retry-project-documents-btn">
            Retry
          </Button>
        </CardContent>
      </Card>
    );
  }

  const agreementSummary = (agreementDocs.length > 0 || hasAgreementMetadata) ? (
    <Card data-testid="project-agreement-summary" style={{ marginBottom: "1rem" }}>
      <CardContent className="project-tab-panels__card-content">
        <div className="project-tab-panels__card-main">
          <p className="project-tab-panels__card-title">
            Construction Agreement ({agreementDocs.length})
          </p>
          <p className="project-tab-panels__card-meta">
            {hasAgreementMetadata
              ? [
                  constructionDetails?.agreementNumber ? `No: ${constructionDetails.agreementNumber}` : null,
                  constructionDetails?.agreementDate ? `Date: ${constructionDetails.agreementDate}` : null,
                ]
                  .filter(Boolean)
                  .join(" · ")
              : `${agreementDocs.length} uploaded agreement ${agreementDocs.length === 1 ? "document" : "documents"}`}
          </p>
        </div>
        {agreementDocs[0]?.fileUrl && (
          <div className="project-tab-panels__doc-side">
            <Button variant="outline" size="sm" className="project-tab-panels__doc-btn" asChild>
              <a
                href={agreementDocs[0].fileUrl}
                target="_blank"
                rel="noopener noreferrer"
                aria-label={`Open ${agreementDocs[0].name}`}
              >
                <ExternalLink size={13} aria-hidden="true" />
                <span>Open</span>
              </a>
            </Button>
          </div>
        )}
      </CardContent>
    </Card>
  ) : null;

  if (docs.length === 0) {
    return (
      <>
        {agreementSummary}
        <EmptyTab message="No documents uploaded." href="/documents" linkLabel="Open Documents" />
      </>
    );
  }
  return (
    <>
      {agreementSummary}
      <div className="project-tab-panels__list">
        {docs.map((d) => (<Card key={d.id}>
          <CardContent className="project-tab-panels__card-content">
            <div className="project-tab-panels__card-main">
              <p className="project-tab-panels__card-title">{d.name}</p>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginTop: '0.25rem', flexWrap: 'wrap' }}>
                <span className="project-tab-panels__card-meta">{d.type} · {d.updatedAt}</span>
                {!isClient && (
                  <Badge
                    variant="outline"
                    className={`project-tab-panels__visibility-badge ${d.isInternal ? 'project-tab-panels__visibility-badge--internal' : 'project-tab-panels__visibility-badge--client'}`}
                    title={d.isInternal ? 'Internal document — hidden from Client Portal' : 'Visible in Client Portal'}
                  >
                    {d.isInternal ? 'Internal Only' : 'Client Portal'}
                  </Badge>
                )}
              </div>
            </div>
            <div className="project-tab-panels__doc-side">
              {d.size && <span className="project-tab-panels__card-meta">{d.size}</span>}
              {d.fileUrl ? (
                <>
                  <Button variant="outline" size="sm" className="project-tab-panels__doc-btn" asChild>
                    <a
                      href={d.fileUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      aria-label={`Open ${d.name}`}
                      title={`Open ${d.name}`}
                    >
                      <ExternalLink size={13} aria-hidden="true" />
                      <span>Open</span>
                    </a>
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    className="project-tab-panels__doc-btn"
                    onClick={() => handleDownloadDocument(d)}
                    disabled={downloadingDocId === d.id}
                    aria-label={`Download ${d.name}`}
                    title={`Download ${d.name}`}
                    data-testid={`download-doc-${d.id}`}
                  >
                    {downloadingDocId === d.id ? (
                      <Loader2 size={13} className="animate-spin" aria-hidden="true" />
                    ) : (
                      <Download size={13} aria-hidden="true" />
                    )}
                    <span>Download</span>
                  </Button>
                </>
              ) : (
                <>
                  <span className="project-tab-panels__doc-unavailable" title="Document file not available">
                    No file
                  </span>
                  <Button
                    variant="outline"
                    size="sm"
                    className="project-tab-panels__doc-btn"
                    onClick={() => handleDownloadDocument(d)}
                    disabled={downloadingDocId === d.id}
                    aria-label={`Download ${d.name}`}
                    title="Document file not available"
                    data-testid={`download-doc-${d.id}`}
                  >
                    <Download size={13} aria-hidden="true" />
                    <span>Download</span>
                  </Button>
                </>
              )}
              {canDeleteDocuments && (
                <Button
                  variant="outline"
                  size="sm"
                  className="project-tab-panels__doc-btn project-tab-panels__doc-btn--delete"
                  onClick={() => {
                    if (!canDeleteDocuments || !canAccessDoc(d)) return;
                    setSelectedDoc(d);
                    setDeleteConfirmOpen(true);
                  }}
                  aria-label={`Delete ${d.name}`}
                  title={`Delete ${d.name}`}
                  data-testid={`delete-doc-${d.id}`}
                >
                  <Trash2 size={13} aria-hidden="true" />
                  <span>Delete</span>
                </Button>
              )}
            </div>
          </CardContent>
        </Card>))}
      </div>

      {!isClient && (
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
              Are you sure you want to delete <strong>"{selectedDoc?.name}"</strong>? This will remove the document from this project.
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
      )}
    </>
  );
}

export function ProjectActivityTab({ projectId }) {
  const [acts, setActs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);

    getProjectActivities(projectId)
      .then((data) => {
        if (active) {
          setActs(Array.isArray(data) ? data : []);
          setLoading(false);
        }
      })
      .catch((err) => {
        if (active) {
          setError(err?.message || "Failed to load project activity.");
          setActs([]);
          setLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, [projectId]);

  if (loading) {
    return <p className="project-tab-panels__empty-message">Loading activity...</p>;
  }

  if (error) {
    return <p className="project-tab-panels__empty-message">{error}</p>;
  }

  if (acts.length === 0) {
    return <p className="project-tab-panels__empty-message">No activity recorded yet.</p>;
  }

  return (
    <div className="project-tab-panels__list">
      {acts.map((a) => (
        <Card key={a.id}>
          <CardContent className="project-tab-panels__activity-content">
            <div className="project-tab-panels__activity-header">
              <p className="project-tab-panels__activity-title">{a.title || a.action}</p>
              <span
                className="project-tab-panels__activity-date"
                title={a.timestamp ? formatExactDateTime(a.timestamp) : undefined}
                aria-label={a.timestamp ? formatExactDateTime(a.timestamp) : undefined}
              >
                {a.timestamp ? formatRelativeTime(a.timestamp) : "—"}
              </span>
            </div>
            {(a.description || a.details) && (
              <p className="project-tab-panels__activity-desc">{a.description || a.details}</p>
            )}
            <p className="project-tab-panels__activity-user">{a.userName || a.user}</p>
          </CardContent>
        </Card>
      ))}
    </div>
  );
}

export function ProjectSitePhotosTab({ projectId }) {
  const photos = getProjectSitePhotos(projectId);
  if (photos.length === 0) {
    return <EmptyTab message="No site photos yet." href="/site-progress" linkLabel="Open Site Execution" />;
  }
  return (<div className="project-tab-panels__grid-photos">
    {photos.map((photo) => (<Card key={photo.id} className="project-tab-panels__photo-card">
      <div className="project-tab-panels__photo-preview" />
      <CardContent className="project-tab-panels__photo-body">
        <p className="project-tab-panels__photo-caption">{photo.caption}</p>
        <p className="project-tab-panels__photo-date">{photo.date}</p>
      </CardContent>
    </Card>))}
  </div>);
}

export { ProjectQueriesTab } from "./project-queries-tab";

function EmptyTab({ message, href, linkLabel }) {
  return (<Card>
    <CardContent className="project-tab-panels__empty-content">
      <p>{message}</p>
      <Link to={href} className="project-tab-panels__empty-link">{linkLabel} →</Link>
    </CardContent>
  </Card>);
}
