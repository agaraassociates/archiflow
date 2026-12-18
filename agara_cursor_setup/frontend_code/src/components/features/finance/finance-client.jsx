"use client";
import { memo, useMemo, useState, useEffect, useCallback } from "react";
import { Link } from "react-router-dom";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from "recharts";
import { toast } from "sonner";
import { PageHeader } from "@/components/templates/page-header";
import { StatCard } from "@/components/cards/StatCard";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/common/Card";
import { Badge } from "@/components/common/Badge";
import { Button } from "@/components/common/Button";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  CreditCard,
  FileText,
  IndianRupee,
  Plus,
  Trash2,
  RotateCcw,
  AlertTriangle,
  TrendingDown,
  TrendingUp,
  RefreshCw,
  ArrowLeft,
} from "lucide-react";
import { formatCurrency } from "@/lib/utils";
import { COLORS } from "@/lib/constants";
import {
  deleteInvoiceRecord,
  restoreInvoiceRecord,
  permanentDeleteInvoiceRecord,
  deleteExpenseRecord,
  restoreExpenseRecord,
  permanentDeleteExpenseRecord,
  deletePaymentRecord,
  restorePaymentRecord,
  permanentDeletePaymentRecord,
  fetchDeletedFinanceData,
  fetchFinanceSummary,
  fetchProjectFinanceSummary,
} from "@/services/financeService";
import {
  getAuthUser,
  hasAnyPermission,
  hasPermission,
  isClientUser,
  isFounder,
} from "@/lib/auth/session";
import { ClientFinanceView } from "./client-finance-view";
import { InvoiceCreateDialog } from "@/components/organisms/invoice-create-dialog";
import { ExpenseCreateDialog } from "@/components/organisms/expense-create-dialog";
import { PaymentCreateDialog } from "@/components/organisms/payment-create-dialog";
import "@/assets/styles/components/FinanceClient.scss";

const PAGE_SIZE = 10;

const FounderFinanceDashboard = memo(function FounderFinanceDashboard({
  projects,
  invoices,
  expenses,
  payments,
  selectedProjectId = null,
  financeSummary = null,
  onRefresh,
}) {
  const authUser = getAuthUser();
  const isClient = isClientUser(authUser);
  const canViewFinance = !isClient && hasPermission(authUser, "finance.view");
  const canCreateFinance = !isClient && hasPermission(authUser, "finance.create");
  const canDeleteFinance = !isClient && hasPermission(authUser, "finance.delete");
  const canRestoreFinance = !isClient && hasPermission(authUser, "finance.restore");
  const canViewDeletedFinance = !isClient && hasAnyPermission(authUser, ["finance.restore", "finance.delete"]);
  const canPermanentlyDelete = isFounder(authUser);
  const [activeEntity, setActiveEntity] = useState("invoices"); // "invoices" | "expenses" | "payments"
  const [viewMode, setViewMode] = useState("active"); // "active" | "recycle-bin"
  const [page, setPage] = useState(1);

  // Active records state (synced with incoming props)
  const [activeInvoices, setActiveInvoices] = useState(() => Array.isArray(invoices) ? invoices : []);
  const [activeExpenses, setActiveExpenses] = useState(() => Array.isArray(expenses) ? expenses : []);
  const [activePayments, setActivePayments] = useState(() => Array.isArray(payments) ? payments : []);

  useEffect(() => {
    setActiveInvoices(Array.isArray(invoices) ? invoices : []);
  }, [invoices]);

  useEffect(() => {
    setActiveExpenses(Array.isArray(expenses) ? expenses : []);
  }, [expenses]);

  useEffect(() => {
    setActivePayments(Array.isArray(payments) ? payments : []);
  }, [payments]);

  // Authoritative backend summary state (synced with prop & refreshed on mutations)
  const [summaryState, setSummaryState] = useState(financeSummary || null);

  useEffect(() => {
    setSummaryState(financeSummary || null);
  }, [financeSummary]);

  const refreshSummary = useCallback(async () => {
    if (!canViewFinance) return;
    try {
      const fresh = selectedProjectId
        ? await fetchProjectFinanceSummary(selectedProjectId)
        : await fetchFinanceSummary();
      if (fresh !== undefined) {
        setSummaryState(fresh || null);
      }
    } catch {
      // Preserve current summary on transient background refresh errors
    }
  }, [selectedProjectId, canViewFinance]);

  // Deleted records state (Recycle Bin)
  const [deletedInvoices, setDeletedInvoices] = useState([]);
  const [deletedExpenses, setDeletedExpenses] = useState([]);
  const [deletedPayments, setDeletedPayments] = useState([]);
  const [deletedLoading, setDeletedLoading] = useState(false);
  const [deletedError, setDeletedError] = useState(null);

  const loadDeleted = useCallback(async () => {
    if (!canViewFinance || !canViewDeletedFinance) {
      setDeletedInvoices([]);
      setDeletedExpenses([]);
      setDeletedPayments([]);
      setDeletedError(null);
      setDeletedLoading(false);
      return;
    }
    setDeletedLoading(true);
    setDeletedError(null);
    try {
      const params = selectedProjectId ? { project_id: selectedProjectId } : {};
      const res = await fetchDeletedFinanceData(params);
      setDeletedInvoices(res.deletedInvoices || []);
      setDeletedExpenses(res.deletedExpenses || []);
      setDeletedPayments(res.deletedPayments || []);
    } catch (err) {
      setDeletedError(err?.message || "Failed to load recycle bin data.");
    } finally {
      setDeletedLoading(false);
    }
  }, [selectedProjectId, canViewFinance, canViewDeletedFinance]);

  useEffect(() => {
    loadDeleted();
  }, [loadDeleted]);

  // Dialog triggers for record creation
  const [invoiceDialogOpen, setInvoiceDialogOpen] = useState(false);
  const [expenseDialogOpen, setExpenseDialogOpen] = useState(false);
  const [paymentDialogOpen, setPaymentDialogOpen] = useState(false);
  const [selectedInvoiceForPayment, setSelectedInvoiceForPayment] = useState(null);

  // Lifecycle Dialog states
  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleteType, setDeleteType] = useState(null); // "invoice" | "expense" | "payment"
  const [isDeleting, setIsDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState(null);

  const [restoreDialogOpen, setRestoreDialogOpen] = useState(false);
  const [restoreTarget, setRestoreTarget] = useState(null);
  const [restoreType, setRestoreType] = useState(null);
  const [isRestoring, setIsRestoring] = useState(false);
  const [restoreError, setRestoreError] = useState(null);

  const [permanentDeleteDialogOpen, setPermanentDeleteDialogOpen] = useState(false);
  const [permanentDeleteTarget, setPermanentDeleteTarget] = useState(null);
  const [permanentDeleteType, setPermanentDeleteType] = useState(null);
  const [isPermanentDeleting, setIsPermanentDeleting] = useState(false);
  const [permanentDeleteError, setPermanentDeleteError] = useState(null);

  const safeProjects = useMemo(() => (Array.isArray(projects) ? projects : []), [projects]);

  const selectedProject = useMemo(() => {
    if (!selectedProjectId) return null;
    return (
      safeProjects.find(
        (p) => String(p?.id) === String(selectedProjectId) || String(p?.seedMockId) === String(selectedProjectId)
      ) || null
    );
  }, [safeProjects, selectedProjectId]);

  // Summary stats (authoritative backend summary first; clean local fallback)
  const totalRevenue = useMemo(() => {
    if (summaryState?.paidAmount != null) {
      return Number(summaryState.paidAmount) || 0;
    }
    return activeInvoices
      .filter((i) => String(i?.status || "").toLowerCase() === "paid")
      .reduce((s, i) => s + (Number(i?.amount) || 0), 0);
  }, [summaryState, activeInvoices]);

  const totalExpenses = useMemo(() => {
    if (summaryState?.expenseTotal != null) {
      return Number(summaryState.expenseTotal) || 0;
    }
    return activeExpenses.reduce((s, e) => s + (Number(e?.amount) || 0), 0);
  }, [summaryState, activeExpenses]);

  const totalProfit = useMemo(() => {
    return totalRevenue - totalExpenses;
  }, [totalRevenue, totalExpenses]);

  const profitMargin = totalRevenue > 0 ? Math.round((totalProfit / totalRevenue) * 100) : 0;

  const budgetData = useMemo(() => {
    if (selectedProjectId) {
      const projName = selectedProject?.name || `Project #${selectedProjectId}`;
      return [{
        name: String(projName).slice(0, 15),
        budget: (Number(selectedProject?.budget) || 0) / 100000,
        spent: totalExpenses / 100000,
        profit: totalProfit / 100000,
      }];
    }

    const summaryByProjectId = new Map();
    if (Array.isArray(summaryState?.projects)) {
      for (const sp of summaryState.projects) {
        if (sp?.projectId != null) {
          summaryByProjectId.set(String(sp.projectId), sp);
        }
      }
    }

    const chartProjects = safeProjects.length > 0
      ? safeProjects.slice(0, 6)
      : (Array.isArray(summaryState?.projects) ? summaryState.projects.slice(0, 6) : []);

    return chartProjects.map((p) => {
      const pid = p?.id ?? p?.projectId;
      const projName = p?.name ?? p?.projectName ?? `Project #${pid ?? ""}`;
      const sp = pid != null ? summaryByProjectId.get(String(pid)) : null;

      const spentVal = sp?.expenseTotal != null
        ? Number(sp.expenseTotal) || 0
        : activeExpenses
          .filter((e) => String(e?.projectId) === String(pid))
          .reduce((s, e) => s + (Number(e?.amount) || 0), 0);

      const paidVal = sp?.paidAmount != null
        ? Number(sp.paidAmount) || 0
        : activeInvoices
          .filter((i) => String(i?.projectId) === String(pid) && String(i?.status || "").toLowerCase() === "paid")
          .reduce((s, i) => s + (Number(i?.amount) || 0), 0);

      const profitVal = paidVal - spentVal;

      return {
        name: String(projName || "Project").split(" ")[0],
        budget: (Number(p?.budget) || 0) / 100000,
        spent: spentVal / 100000,
        profit: profitVal / 100000,
      };
    });
  }, [safeProjects, selectedProjectId, selectedProject, summaryState, totalExpenses, totalProfit, activeExpenses, activeInvoices]);

  const pendingTotal = useMemo(() => {
    if (summaryState?.outstandingAmount != null) {
      return Number(summaryState.outstandingAmount) || 0;
    }
    if (summaryState?.pendingInvoiceTotal != null) {
      return Number(summaryState.pendingInvoiceTotal) || 0;
    }
    return activeInvoices
      .filter((i) => {
        const st = String(i?.status || "").toLowerCase();
        return st !== "paid" && st !== "cancelled";
      })
      .reduce((s, i) => s + (Number(i?.amount) || 0), 0);
  }, [summaryState, activeInvoices]);

  const overdueCount = useMemo(() => {
    if (summaryState?.overdueInvoiceCount != null) {
      return Number(summaryState.overdueInvoiceCount) || 0;
    }
    return activeInvoices.filter((i) => {
      const st = String(i?.status || "").toLowerCase();
      if (st === "paid" || st === "cancelled") return false;
      return st === "overdue" || Boolean(i?.isOverdue);
    }).length;
  }, [summaryState, activeInvoices]);

  const handleOpenInvoiceDialog = () => {
    if (!canCreateFinance) return;
    setInvoiceDialogOpen(true);
  };

  const handleOpenExpenseDialog = () => {
    if (!canCreateFinance) return;
    setExpenseDialogOpen(true);
  };

  const handleOpenPaymentDialog = (invoice = null) => {
    if (!canCreateFinance) return;
    setSelectedInvoiceForPayment(invoice);
    setPaymentDialogOpen(true);
  };

  // Switch entity tab or mode and reset pagination
  const handleEntityChange = (val) => {
    setActiveEntity(val);
    setPage(1);
  };

  const handleModeChange = (val) => {
    if (!canViewDeletedFinance && val === "recycle-bin") return;
    setViewMode(val);
    setPage(1);
  };

  // Refresh both active, summary, and deleted lists without resetting user tab/page
  const handleFullRefresh = useCallback(() => {
    refreshSummary();
    onRefresh?.({ silent: true });
    loadDeleted();
  }, [refreshSummary, onRefresh, loadDeleted]);

  // Determine current active list and pagination
  const currentList = useMemo(() => {
    if (activeEntity === "invoices") {
      return viewMode === "active" ? activeInvoices : deletedInvoices;
    }
    if (activeEntity === "expenses") {
      return viewMode === "active" ? activeExpenses : deletedExpenses;
    }
    if (activeEntity === "payments") {
      return viewMode === "active" ? activePayments : deletedPayments;
    }
    return [];
  }, [
    activeEntity,
    viewMode,
    activeInvoices,
    deletedInvoices,
    activeExpenses,
    deletedExpenses,
    activePayments,
    deletedPayments,
  ]);

  const totalPages = Math.max(1, Math.ceil(currentList.length / PAGE_SIZE));
  const pagedItems = currentList.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);

  // Total recycle bin count
  const totalDeletedCount = deletedInvoices.length + deletedExpenses.length + deletedPayments.length;

  // Lifecycle Action Handlers
  const handleOpenDelete = (e, item, type) => {
    e?.preventDefault?.();
    e?.stopPropagation?.();
    if (!canDeleteFinance) return;
    setDeleteTarget(item);
    setDeleteType(type);
    setDeleteError(null);
    setDeleteDialogOpen(true);
  };

  const handleConfirmDelete = async () => {
    if (!canDeleteFinance || !deleteTarget?.id || isDeleting) return;
    setIsDeleting(true);
    setDeleteError(null);

    try {
      if (deleteType === "invoice") {
        await deleteInvoiceRecord(deleteTarget.id);
        toast.success(`Invoice "${deleteTarget.invoiceNumber || deleteTarget.id}" moved to Recycle Bin.`);
        setActiveInvoices((prev) => prev.filter((i) => String(i.id) !== String(deleteTarget.id)));
        setDeletedInvoices((prev) => [
          { ...deleteTarget, isDeleted: true, deletedAt: new Date().toISOString() },
          ...prev,
        ]);
      } else if (deleteType === "expense") {
        await deleteExpenseRecord(deleteTarget.id);
        toast.success(`Expense "${deleteTarget.description || deleteTarget.id}" moved to Recycle Bin.`);
        setActiveExpenses((prev) => prev.filter((e) => String(e.id) !== String(deleteTarget.id)));
        setDeletedExpenses((prev) => [
          { ...deleteTarget, isDeleted: true, deletedAt: new Date().toISOString() },
          ...prev,
        ]);
      } else if (deleteType === "payment") {
        await deletePaymentRecord(deleteTarget.id);
        toast.success(`Payment "${deleteTarget.reference || deleteTarget.id}" moved to Recycle Bin.`);
        setActivePayments((prev) => prev.filter((p) => String(p.id) !== String(deleteTarget.id)));
        setDeletedPayments((prev) => [
          { ...deleteTarget, isDeleted: true, deletedAt: new Date().toISOString() },
          ...prev,
        ]);
      }
      setDeleteDialogOpen(false);
      setDeleteTarget(null);
      refreshSummary();
      onRefresh?.({ silent: true });
    } catch (err) {
      const msg = err?.message || "Failed to move record to Recycle Bin.";
      setDeleteError(msg);
      toast.error(msg);
    } finally {
      setIsDeleting(false);
    }
  };

  const handleOpenRestore = (e, item, type) => {
    e?.preventDefault?.();
    e?.stopPropagation?.();
    if (!canRestoreFinance) return;
    setRestoreTarget(item);
    setRestoreType(type);
    setRestoreError(null);
    setRestoreDialogOpen(true);
  };

  const handleConfirmRestore = async () => {
    if (!canRestoreFinance || !restoreTarget?.id || isRestoring) return;
    setIsRestoring(true);
    setRestoreError(null);

    try {
      if (restoreType === "invoice") {
        const res = await restoreInvoiceRecord(restoreTarget.id);
        const candidate = res?.data ?? res;
        const restored = (candidate && typeof candidate === "object" && candidate.id != null)
          ? candidate
          : { ...restoreTarget, isDeleted: false, deletedAt: null };
        toast.success(`Invoice "${restored.invoiceNumber || restored.id}" restored.`);
        setDeletedInvoices((prev) => prev.filter((i) => String(i.id) !== String(restoreTarget.id)));
        setActiveInvoices((prev) => [restored, ...prev.filter((i) => String(i.id) !== String(restoreTarget.id))]);
      } else if (restoreType === "expense") {
        const res = await restoreExpenseRecord(restoreTarget.id);
        const candidate = res?.data ?? res;
        const restored = (candidate && typeof candidate === "object" && candidate.id != null)
          ? candidate
          : { ...restoreTarget, isDeleted: false, deletedAt: null };
        toast.success(`Expense "${restored.description || restored.id}" restored.`);
        setDeletedExpenses((prev) => prev.filter((e) => String(e.id) !== String(restoreTarget.id)));
        setActiveExpenses((prev) => [restored, ...prev.filter((e) => String(e.id) !== String(restoreTarget.id))]);
      } else if (restoreType === "payment") {
        const res = await restorePaymentRecord(restoreTarget.id);
        const candidate = res?.data ?? res;
        const restored = (candidate && typeof candidate === "object" && candidate.id != null)
          ? candidate
          : { ...restoreTarget, isDeleted: false, deletedAt: null };
        toast.success(`Payment "${restored.reference || restored.id}" restored.`);
        setDeletedPayments((prev) => prev.filter((p) => String(p.id) !== String(restoreTarget.id)));
        setActivePayments((prev) => [restored, ...prev.filter((p) => String(p.id) !== String(restoreTarget.id))]);
      }
      setRestoreDialogOpen(false);
      setRestoreTarget(null);
      refreshSummary();
      onRefresh?.({ silent: true });
    } catch (err) {
      const msg = err?.message || "Failed to restore record.";
      setRestoreError(msg);
      toast.error(msg);
    } finally {
      setIsRestoring(false);
    }
  };

  const handleOpenPermanentDelete = (e, item, type) => {
    e?.preventDefault?.();
    e?.stopPropagation?.();
    if (!canPermanentlyDelete) return;
    setPermanentDeleteTarget(item);
    setPermanentDeleteType(type);
    setPermanentDeleteError(null);
    setPermanentDeleteDialogOpen(true);
  };

  const handleConfirmPermanentDelete = async () => {
    const actor = getAuthUser();
    if (!isFounder(actor) || !permanentDeleteTarget?.id || isPermanentDeleting) return;
    setIsPermanentDeleting(true);
    setPermanentDeleteError(null);

    try {
      if (permanentDeleteType === "invoice") {
        await permanentDeleteInvoiceRecord(permanentDeleteTarget.id, { actor });
        toast.success(`Invoice "${permanentDeleteTarget.invoiceNumber || permanentDeleteTarget.id}" permanently deleted.`);
        setDeletedInvoices((prev) => prev.filter((i) => String(i.id) !== String(permanentDeleteTarget.id)));
      } else if (permanentDeleteType === "expense") {
        await permanentDeleteExpenseRecord(permanentDeleteTarget.id, { actor });
        toast.success(`Expense "${permanentDeleteTarget.description || permanentDeleteTarget.id}" permanently deleted.`);
        setDeletedExpenses((prev) => prev.filter((e) => String(e.id) !== String(permanentDeleteTarget.id)));
      } else if (permanentDeleteType === "payment") {
        await permanentDeletePaymentRecord(permanentDeleteTarget.id, { actor });
        toast.success(`Payment "${permanentDeleteTarget.reference || permanentDeleteTarget.id}" permanently deleted.`);
        setDeletedPayments((prev) => prev.filter((p) => String(p.id) !== String(permanentDeleteTarget.id)));
      }
      setPermanentDeleteDialogOpen(false);
      setPermanentDeleteTarget(null);
    } catch (err) {
      const msg = err?.message || "Failed to permanently delete record.";
      setPermanentDeleteError(msg);
      toast.error(msg);
    } finally {
      setIsPermanentDeleting(false);
    }
  };

  if (!canViewFinance) {
    return (
      <div className="finance-client" style={{ padding: "3rem 1rem", textAlign: "center" }} data-testid="finance-restricted-state">
        <Card style={{ maxWidth: 480, margin: "0 auto", padding: "1.5rem" }}>
          <CardContent style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: "0.75rem" }}>
            <AlertTriangle style={{ width: 32, height: 32, color: "var(--color-danger, #ef4444)" }} />
            <h3 style={{ margin: 0, fontSize: "1.125rem", fontWeight: 600 }}>Access Restricted</h3>
            <p style={{ margin: 0, color: "var(--color-muted-foreground, #6b7280)", fontSize: "0.875rem" }}>
              You do not have permission to view Finance records or summaries.
            </p>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="finance-client">
      <PageHeader
        title={selectedProject ? `Finance — ${selectedProject.name}` : "Finance"}
        description={
          selectedProject
            ? `Revenue, expenses, invoices, and payments scoped to ${selectedProject.name}`
            : "Revenue, expenses, invoices, and budget analytics"
        }
      >
        <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", alignItems: "center" }}>
          {selectedProjectId && (
            <>
              <Button
                variant="outline"
                size="sm"
                asChild
                data-testid="back-to-project-btn"
              >
                <Link to={`/app/projects/${selectedProjectId}`}>
                  <ArrowLeft size={14} style={{ marginRight: "0.375rem" }} />
                  Back to Project
                </Link>
              </Button>
              <Button
                variant="ghost"
                size="sm"
                asChild
                data-testid="all-projects-finance-btn"
              >
                <Link to="/finance">
                  View All Projects
                </Link>
              </Button>
            </>
          )}
          {canCreateFinance && (
            <>
              <Button
                variant="outline"
                size="sm"
                onClick={handleOpenExpenseDialog}
                data-testid="log-expense-btn"
              >
                <Plus size={14} style={{ marginRight: "0.375rem" }} />
                Log Expense
              </Button>
              <Button
                variant="outline"
                size="sm"
                onClick={() => handleOpenPaymentDialog(null)}
                data-testid="record-payment-btn"
              >
                <CreditCard size={14} style={{ marginRight: "0.375rem" }} />
                Record Payment
              </Button>
              <Button
                size="sm"
                onClick={handleOpenInvoiceDialog}
                data-testid="create-invoice-btn"
              >
                <FileText size={14} style={{ marginRight: "0.375rem" }} />
                Create Invoice
              </Button>
            </>
          )}
        </div>
      </PageHeader>

      {selectedProjectId && (
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            padding: "0.75rem 1rem",
            borderRadius: "0.5rem",
            backgroundColor: "var(--color-accent-subtle, rgba(99, 102, 241, 0.08))",
            border: "1px solid var(--color-border, #e5e7eb)",
            marginBottom: "1rem",
            fontSize: "0.875rem",
          }}
          data-testid="project-finance-scope-banner"
        >
          <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
            <Badge variant="outline">Project Scoped</Badge>
            <span>
              Showing financial data for <strong>{selectedProject?.name || `Project #${selectedProjectId}`}</strong>
            </span>
          </div>
          <Button variant="ghost" size="sm" asChild style={{ padding: "0 0.5rem", height: "auto" }}>
            <Link to="/finance">
              Clear project filter &rarr;
            </Link>
          </Button>
        </div>
      )}

      <div className="finance-client__stats">
        <StatCard
          title="Revenue"
          value={formatCurrency(totalRevenue)}
          icon={IndianRupee}
        />
        <StatCard title="Expenses" value={formatCurrency(totalExpenses)} icon={TrendingDown} />
        <StatCard
          title="Profit"
          value={formatCurrency(totalProfit)}
          icon={TrendingUp}
          trend={{ value: `${profitMargin}% margin`, positive: profitMargin >= 0 }}
        />
      </div>

      <Card>
        <CardHeader>
          <CardTitle>
            {selectedProject ? `Budget Analytics — ${selectedProject.name}` : "Budget Analytics by Project"}
          </CardTitle>
        </CardHeader>
        <CardContent>
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={budgetData}>
              <CartesianGrid strokeDasharray="3 3" stroke={COLORS.divider} />
              <XAxis dataKey="name" tick={{ fontSize: 12 }} />
              <YAxis
                tick={{ fontSize: 12 }}
                label={{ value: "₹ Lakhs", angle: -90, position: "insideLeft" }}
              />
              <Tooltip formatter={(v) => `₹${Number(v ?? 0)}L`} />
              <Legend />
              <Bar dataKey="budget" fill={COLORS.accent} radius={[4, 4, 0, 0]} />
              <Bar dataKey="spent" fill={COLORS.info} radius={[4, 4, 0, 0]} />
              <Bar dataKey="profit" fill={COLORS.success} radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </CardContent>
      </Card>

      {/* ── Finance Records & Lifecycle Navigation ── */}
      <section className="finance-client__section">
        <div className="finance-client__nav-bar">
          <Tabs value={activeEntity} onValueChange={handleEntityChange} className="finance-client__entity-tabs">
            <TabsList>
              <TabsTrigger value="invoices" data-testid="tab-invoices">
                <FileText size={14} style={{ marginRight: "0.375rem" }} />
                Invoices
                <span className="finance-client__badge-count">
                  {viewMode === "active" ? activeInvoices.length : deletedInvoices.length}
                </span>
              </TabsTrigger>
              <TabsTrigger value="expenses" data-testid="tab-expenses">
                <TrendingDown size={14} style={{ marginRight: "0.375rem" }} />
                Expenses
                <span className="finance-client__badge-count">
                  {viewMode === "active" ? activeExpenses.length : deletedExpenses.length}
                </span>
              </TabsTrigger>
              <TabsTrigger value="payments" data-testid="tab-payments">
                <CreditCard size={14} style={{ marginRight: "0.375rem" }} />
                Payments
                <span className="finance-client__badge-count">
                  {viewMode === "active" ? activePayments.length : deletedPayments.length}
                </span>
              </TabsTrigger>
            </TabsList>
          </Tabs>

          <Tabs value={canViewDeletedFinance ? viewMode : "active"} onValueChange={handleModeChange} className="finance-client__mode-tabs">
            <TabsList>
              <TabsTrigger value="active" data-testid="tab-mode-active">
                Active
              </TabsTrigger>
              {canViewDeletedFinance && (
                <TabsTrigger value="recycle-bin" data-testid="tab-mode-recycle-bin">
                  <Trash2 size={13} style={{ marginRight: "0.375rem" }} />
                  Recycle Bin
                  {totalDeletedCount > 0 && (
                    <span className="finance-client__badge-count finance-client__badge-count--alert">
                      {totalDeletedCount}
                    </span>
                  )}
                </TabsTrigger>
              )}
            </TabsList>
          </Tabs>
        </div>

        {/* Section Action Bar */}
        <div className="finance-client__section-header">
          <div>
            <h2 className="finance-client__section-title">
              {viewMode === "recycle-bin" ? "Deleted " : "Active "}
              {activeEntity === "invoices" ? "Invoices" : activeEntity === "expenses" ? "Expenses" : "Payments"}
            </h2>
            <p className="finance-client__section-subtitle">
              {viewMode === "recycle-bin"
                ? "Soft-deleted records can be restored or permanently removed."
                : selectedProject
                ? `Manage active ${activeEntity} for ${selectedProject.name}.`
                : `Manage active ${activeEntity} across all client projects.`}
            </p>
          </div>
          {viewMode === "active" && canCreateFinance && (
            <div>
              {activeEntity === "invoices" && (
                <Button
                  variant="outline"
                  size="sm"
                  onClick={handleOpenInvoiceDialog}
                  data-testid="section-create-invoice-btn"
                >
                  <Plus size={14} style={{ marginRight: "0.375rem" }} />
                  New Invoice
                </Button>
              )}
              {activeEntity === "expenses" && (
                <Button
                  variant="outline"
                  size="sm"
                  onClick={handleOpenExpenseDialog}
                  data-testid="section-log-expense-btn"
                >
                  <Plus size={14} style={{ marginRight: "0.375rem" }} />
                  Log Expense
                </Button>
              )}
              {activeEntity === "payments" && (
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => handleOpenPaymentDialog(null)}
                  data-testid="section-record-payment-btn"
                >
                  <CreditCard size={14} style={{ marginRight: "0.375rem" }} />
                  Record Payment
                </Button>
              )}
            </div>
          )}
        </div>

        {/* ── INVOICES TABLE ── */}
        {activeEntity === "invoices" && (
          <Card>
            <CardContent className="finance-client__table-wrap">
              <table className="finance-client__table">
                <thead>
                  <tr className="finance-client__thead-row">
                    <th className="finance-client__th">Invoice #</th>
                    <th className="finance-client__th">Project</th>
                    <th className="finance-client__th">Client</th>
                    <th className="finance-client__th">Amount</th>
                    <th className="finance-client__th">
                      {viewMode === "recycle-bin" ? "Deleted At" : "Due Date"}
                    </th>
                    <th className="finance-client__th">Status</th>
                    <th className="finance-client__th" style={{ textAlign: "right" }}>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {deletedLoading && viewMode === "recycle-bin" ? (
                    <tr className="finance-client__row">
                      <td colSpan={7} className="finance-client__td" style={{ textAlign: "center", padding: "2.5rem" }}>
                        <RefreshCw className="animate-spin" style={{ display: "inline-block", width: 20, height: 20, marginRight: "0.5rem" }} />
                        Loading deleted invoices...
                      </td>
                    </tr>
                  ) : deletedError && viewMode === "recycle-bin" ? (
                    <tr className="finance-client__row" data-testid="finance-recycle-bin-error">
                      <td colSpan={7} className="finance-client__td" style={{ textAlign: "center", padding: "2.5rem" }}>
                        <p style={{ color: "var(--color-danger, #b95c5c)", margin: "0 0 0.75rem" }}>{deletedError}</p>
                        <Button variant="outline" size="sm" onClick={loadDeleted} data-testid="retry-recycle-bin-btn">
                          <RefreshCw size={13} style={{ marginRight: "0.375rem" }} />
                          Retry
                        </Button>
                      </td>
                    </tr>
                  ) : pagedItems.length > 0 ? (
                    pagedItems.map((inv) => {
                      const hasLinked = [...activePayments, ...deletedPayments].some(
                        (p) => String(p.invoiceId) === String(inv.id)
                      );
                      const hasActive = activePayments.some(
                        (p) => String(p.invoiceId) === String(inv.id)
                      );

                      return (
                        <tr key={inv.id} className="finance-client__row">
                          <td className="finance-client__td finance-client__td--bold">
                            {inv.invoiceNumber || `INV-${inv.id}`}
                          </td>
                          <td className="finance-client__td">{inv.projectName || "—"}</td>
                          <td className="finance-client__td">{inv.clientName || "—"}</td>
                          <td className="finance-client__td">{formatCurrency(inv.amount || 0)}</td>
                          <td className="finance-client__td">
                            {viewMode === "recycle-bin"
                              ? (inv.deletedAt ? new Date(inv.deletedAt).toLocaleDateString() : "—")
                              : (inv.dueDate || "—")}
                          </td>
                          <td className="finance-client__td">
                            {viewMode === "recycle-bin" ? (
                              <Badge variant="destructive">Deleted</Badge>
                            ) : (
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
                                  : (inv.status || "pending")}
                              </Badge>
                            )}
                          </td>
                          <td className="finance-client__td" style={{ textAlign: "right" }}>
                            {viewMode === "active" ? (
                              <div style={{ display: "inline-flex", gap: "0.375rem", alignItems: "center" }}>
                                {!["paid", "cancelled"].includes(String(inv.status || "").toLowerCase()) ? (
                                  canCreateFinance && (
                                    <Button
                                      variant="outline"
                                      size="sm"
                                      onClick={() => handleOpenPaymentDialog(inv)}
                                      title="Record payment for this invoice"
                                      data-testid={`pay-invoice-${inv.id}-btn`}
                                    >
                                      <CreditCard size={12} style={{ marginRight: "0.25rem" }} />
                                      Pay
                                    </Button>
                                  )
                                ) : (
                                  <span style={{ fontSize: "0.8125rem", color: "var(--color-muted-foreground, #6b7280)", marginRight: "0.5rem" }}>
                                    {String(inv.status || "").toLowerCase() === "cancelled" ? "Cancelled" : "Paid"}
                                  </span>
                                )}
                                {canDeleteFinance && (
                                  <Button
                                    variant="ghost"
                                    size="sm"
                                    className="finance-client__delete-btn"
                                    onClick={(e) => handleOpenDelete(e, inv, "invoice")}
                                    title={hasActive ? "Cannot delete: active payments exist" : "Move to Recycle Bin"}
                                    data-testid={`delete-invoice-${inv.id}-btn`}
                                  >
                                    <Trash2 size={13} className="text-destructive" />
                                  </Button>
                                )}
                              </div>
                            ) : (
                              <div style={{ display: "inline-flex", gap: "0.375rem", alignItems: "center" }}>
                                {canRestoreFinance && (
                                  <Button
                                    variant="outline"
                                    size="sm"
                                    onClick={(e) => handleOpenRestore(e, inv, "invoice")}
                                    title="Restore invoice"
                                    data-testid={`restore-invoice-${inv.id}-btn`}
                                  >
                                    <RotateCcw size={12} style={{ marginRight: "0.25rem" }} />
                                    Restore
                                  </Button>
                                )}
                                {canPermanentlyDelete && (
                                  <Button
                                    variant="ghost"
                                    size="sm"
                                    className="finance-client__perm-delete-btn"
                                    onClick={(e) => handleOpenPermanentDelete(e, inv, "invoice")}
                                    title={hasLinked ? "Blocked: all linked payments must be deleted first" : "Delete Permanently"}
                                    data-testid={`perm-delete-invoice-${inv.id}-btn`}
                                  >
                                    <Trash2 size={13} className="text-destructive" />
                                  </Button>
                                )}
                              </div>
                            )}
                          </td>
                        </tr>
                      );
                    })
                  ) : (
                    <tr className="finance-client__row">
                      <td colSpan={7} className="finance-client__td" style={{ textAlign: "center", padding: "2.5rem", color: "var(--color-muted-foreground, #6b7280)" }}>
                        {viewMode === "recycle-bin"
                          ? "Recycle Bin is empty. No deleted invoices."
                          : "No active invoices found."}
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </CardContent>
          </Card>
        )}

        {/* ── EXPENSES TABLE ── */}
        {activeEntity === "expenses" && (
          <Card>
            <CardContent className="finance-client__table-wrap">
              <table className="finance-client__table">
                <thead>
                  <tr className="finance-client__thead-row">
                    <th className="finance-client__th">Description</th>
                    <th className="finance-client__th">Project</th>
                    <th className="finance-client__th">Category</th>
                    <th className="finance-client__th">Amount</th>
                    <th className="finance-client__th">
                      {viewMode === "recycle-bin" ? "Deleted At" : "Expense Date"}
                    </th>
                    <th className="finance-client__th" style={{ textAlign: "right" }}>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {deletedLoading && viewMode === "recycle-bin" ? (
                    <tr className="finance-client__row">
                      <td colSpan={6} className="finance-client__td" style={{ textAlign: "center", padding: "2.5rem" }}>
                        <RefreshCw className="animate-spin" style={{ display: "inline-block", width: 20, height: 20, marginRight: "0.5rem" }} />
                        Loading deleted expenses...
                      </td>
                    </tr>
                  ) : deletedError && viewMode === "recycle-bin" ? (
                    <tr className="finance-client__row" data-testid="finance-recycle-bin-error">
                      <td colSpan={6} className="finance-client__td" style={{ textAlign: "center", padding: "2.5rem" }}>
                        <p style={{ color: "var(--color-danger, #b95c5c)", margin: "0 0 0.75rem" }}>{deletedError}</p>
                        <Button variant="outline" size="sm" onClick={loadDeleted} data-testid="retry-recycle-bin-btn">
                          <RefreshCw size={13} style={{ marginRight: "0.375rem" }} />
                          Retry
                        </Button>
                      </td>
                    </tr>
                  ) : pagedItems.length > 0 ? (
                    pagedItems.map((exp) => (
                      <tr key={exp.id} className="finance-client__row">
                        <td className="finance-client__td finance-client__td--bold">
                          {exp.description || `Expense #${exp.id}`}
                        </td>
                        <td className="finance-client__td">{exp.projectName || "—"}</td>
                        <td className="finance-client__td">
                          <span className="finance-client__category-tag">
                            {exp.category || "General"}
                          </span>
                        </td>
                        <td className="finance-client__td">{formatCurrency(exp.amount || 0)}</td>
                        <td className="finance-client__td">
                          {viewMode === "recycle-bin"
                            ? (exp.deletedAt ? new Date(exp.deletedAt).toLocaleDateString() : "—")
                            : (exp.expenseDate || "—")}
                        </td>
                        <td className="finance-client__td" style={{ textAlign: "right" }}>
                          {viewMode === "active" ? (
                            canDeleteFinance && (
                              <Button
                                variant="ghost"
                                size="sm"
                                className="finance-client__delete-btn"
                                onClick={(e) => handleOpenDelete(e, exp, "expense")}
                                title="Move to Recycle Bin"
                                data-testid={`delete-expense-${exp.id}-btn`}
                              >
                                <Trash2 size={13} className="text-destructive" />
                              </Button>
                            )
                          ) : (
                            <div style={{ display: "inline-flex", gap: "0.375rem", alignItems: "center" }}>
                              {canRestoreFinance && (
                                <Button
                                  variant="outline"
                                  size="sm"
                                  onClick={(e) => handleOpenRestore(e, exp, "expense")}
                                  title="Restore expense"
                                  data-testid={`restore-expense-${exp.id}-btn`}
                                >
                                  <RotateCcw size={12} style={{ marginRight: "0.25rem" }} />
                                  Restore
                                </Button>
                              )}
                              {canPermanentlyDelete && (
                                <Button
                                  variant="ghost"
                                  size="sm"
                                  className="finance-client__perm-delete-btn"
                                  onClick={(e) => handleOpenPermanentDelete(e, exp, "expense")}
                                  title="Delete Permanently"
                                  data-testid={`perm-delete-expense-${exp.id}-btn`}
                                >
                                  <Trash2 size={13} className="text-destructive" />
                                </Button>
                              )}
                            </div>
                          )}
                        </td>
                      </tr>
                    ))
                  ) : (
                    <tr className="finance-client__row">
                      <td colSpan={6} className="finance-client__td" style={{ textAlign: "center", padding: "2.5rem", color: "var(--color-muted-foreground, #6b7280)" }}>
                        {viewMode === "recycle-bin"
                          ? "Recycle Bin is empty. No deleted expenses."
                          : "No active expenses recorded."}
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </CardContent>
          </Card>
        )}

        {/* ── PAYMENTS TABLE ── */}
        {activeEntity === "payments" && (
          <Card>
            <CardContent className="finance-client__table-wrap">
              <table className="finance-client__table">
                <thead>
                  <tr className="finance-client__thead-row">
                    <th className="finance-client__th">Reference</th>
                    <th className="finance-client__th">Project</th>
                    <th className="finance-client__th">Linked Invoice</th>
                    <th className="finance-client__th">Amount</th>
                    <th className="finance-client__th">
                      {viewMode === "recycle-bin" ? "Deleted At" : "Payment Date"}
                    </th>
                    <th className="finance-client__th" style={{ textAlign: "right" }}>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {deletedLoading && viewMode === "recycle-bin" ? (
                    <tr className="finance-client__row">
                      <td colSpan={6} className="finance-client__td" style={{ textAlign: "center", padding: "2.5rem" }}>
                        <RefreshCw className="animate-spin" style={{ display: "inline-block", width: 20, height: 20, marginRight: "0.5rem" }} />
                        Loading deleted payments...
                      </td>
                    </tr>
                  ) : deletedError && viewMode === "recycle-bin" ? (
                    <tr className="finance-client__row" data-testid="finance-recycle-bin-error">
                      <td colSpan={6} className="finance-client__td" style={{ textAlign: "center", padding: "2.5rem" }}>
                        <p style={{ color: "var(--color-danger, #b95c5c)", margin: "0 0 0.75rem" }}>{deletedError}</p>
                        <Button variant="outline" size="sm" onClick={loadDeleted} data-testid="retry-recycle-bin-btn">
                          <RefreshCw size={13} style={{ marginRight: "0.375rem" }} />
                          Retry
                        </Button>
                      </td>
                    </tr>
                  ) : pagedItems.length > 0 ? (
                    pagedItems.map((pmt) => {
                      const isInvoiceDeleted = pmt.invoiceId
                        ? deletedInvoices.some((inv) => String(inv.id) === String(pmt.invoiceId))
                        : false;

                      return (
                        <tr key={pmt.id} className="finance-client__row">
                          <td className="finance-client__td finance-client__td--bold">
                            {pmt.reference || `Payment #${pmt.id}`}
                          </td>
                          <td className="finance-client__td">{pmt.projectName || "—"}</td>
                          <td className="finance-client__td">
                            {pmt.invoiceId ? (
                              <span style={{ display: "inline-flex", alignItems: "center", gap: "0.25rem" }}>
                                {`Invoice #${pmt.invoiceId}`}
                                {isInvoiceDeleted && (
                                  <Badge variant="destructive" style={{ fontSize: "0.6875rem", padding: "0.1rem 0.35rem" }}>
                                    Invoice in Bin
                                  </Badge>
                                )}
                              </span>
                            ) : (
                              <span style={{ color: "var(--color-muted-foreground, #6b7280)", fontStyle: "italic" }}>
                                General Payment
                              </span>
                            )}
                          </td>
                          <td className="finance-client__td">{formatCurrency(pmt.amount || 0)}</td>
                          <td className="finance-client__td">
                            {viewMode === "recycle-bin"
                              ? (pmt.deletedAt ? new Date(pmt.deletedAt).toLocaleDateString() : "—")
                              : (pmt.paymentDate || "—")}
                          </td>
                          <td className="finance-client__td" style={{ textAlign: "right" }}>
                            {viewMode === "active" ? (
                              canDeleteFinance && (
                                <Button
                                  variant="ghost"
                                  size="sm"
                                  className="finance-client__delete-btn"
                                  onClick={(e) => handleOpenDelete(e, pmt, "payment")}
                                  title="Move to Recycle Bin"
                                  data-testid={`delete-payment-${pmt.id}-btn`}
                                >
                                  <Trash2 size={13} className="text-destructive" />
                                </Button>
                              )
                            ) : (
                              <div style={{ display: "inline-flex", gap: "0.375rem", alignItems: "center" }}>
                                {canRestoreFinance && (
                                  <Button
                                    variant="outline"
                                    size="sm"
                                    onClick={(e) => handleOpenRestore(e, pmt, "payment")}
                                    title={isInvoiceDeleted ? "Blocked: restore linked invoice first" : "Restore payment"}
                                    data-testid={`restore-payment-${pmt.id}-btn`}
                                  >
                                    <RotateCcw size={12} style={{ marginRight: "0.25rem" }} />
                                    Restore
                                  </Button>
                                )}
                                {canPermanentlyDelete && (
                                  <Button
                                    variant="ghost"
                                    size="sm"
                                    className="finance-client__perm-delete-btn"
                                    onClick={(e) => handleOpenPermanentDelete(e, pmt, "payment")}
                                    title="Delete Permanently"
                                    data-testid={`perm-delete-payment-${pmt.id}-btn`}
                                  >
                                    <Trash2 size={13} className="text-destructive" />
                                  </Button>
                                )}
                              </div>
                            )}
                          </td>
                        </tr>
                      );
                    })
                  ) : (
                    <tr className="finance-client__row">
                      <td colSpan={6} className="finance-client__td" style={{ textAlign: "center", padding: "2.5rem", color: "var(--color-muted-foreground, #6b7280)" }}>
                        {viewMode === "recycle-bin"
                          ? "Recycle Bin is empty. No deleted payments."
                          : "No active payments recorded."}
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </CardContent>
          </Card>
        )}

        {/* Pagination */}
        {totalPages > 1 && (
          <div className="finance-client__pagination">
            <Button
              variant="outline"
              size="sm"
              disabled={page <= 1}
              onClick={() => setPage((p) => p - 1)}
            >
              Previous
            </Button>
            <span className="finance-client__pagination-text">
              Page {page} of {totalPages}
            </span>
            <Button
              variant="outline"
              size="sm"
              disabled={page >= totalPages}
              onClick={() => setPage((p) => p + 1)}
            >
              Next
            </Button>
          </div>
        )}
      </section>

      {/* Pending Collections Card */}
      <Card>
        <CardHeader>
          <CardTitle>Pending Collections</CardTitle>
        </CardHeader>
        <CardContent>
          <p className="finance-client__pending-value">{formatCurrency(pendingTotal)}</p>
          <p className="finance-client__pending-meta">{overdueCount} overdue invoices</p>
        </CardContent>
      </Card>

      {/* Creation Dialogs */}
      {canCreateFinance && (
        <>
          <InvoiceCreateDialog
            open={invoiceDialogOpen}
            onOpenChange={setInvoiceDialogOpen}
            projectId={selectedProjectId}
            projects={safeProjects}
            onSuccess={handleFullRefresh}
          />

          <ExpenseCreateDialog
            open={expenseDialogOpen}
            onOpenChange={setExpenseDialogOpen}
            projectId={selectedProjectId}
            projects={safeProjects}
            onSuccess={handleFullRefresh}
          />

          <PaymentCreateDialog
            open={paymentDialogOpen}
            onOpenChange={(open) => {
              setPaymentDialogOpen(open);
              if (!open) setSelectedInvoiceForPayment(null);
            }}
            projects={safeProjects}
            invoices={activeInvoices}
            projectId={selectedInvoiceForPayment?.projectId || selectedProjectId}
            invoiceId={selectedInvoiceForPayment?.id}
            defaultAmount={selectedInvoiceForPayment?.amount}
            onSuccess={handleFullRefresh}
          />
        </>
      )}

      {/* ── LIFECYCLE CONFIRMATION DIALOGS ── */}

      {/* 1. SOFT DELETE DIALOG */}
      <Dialog open={deleteDialogOpen} onOpenChange={setDeleteDialogOpen}>
        <DialogContent className="finance-client__dialog">
          <DialogHeader>
            <DialogTitle>
              Move {deleteType === "invoice" ? "Invoice" : deleteType === "expense" ? "Expense" : "Payment"} to Recycle Bin
            </DialogTitle>
          </DialogHeader>
          <div className="finance-client__dialog-body">
            <p>
              Are you sure you want to move{" "}
              <strong>
                {deleteType === "invoice"
                  ? deleteTarget?.invoiceNumber || `Invoice #${deleteTarget?.id}`
                  : deleteType === "expense"
                  ? deleteTarget?.description || `Expense #${deleteTarget?.id}`
                  : deleteTarget?.reference || `Payment #${deleteTarget?.id}`}
              </strong>{" "}
              to the Recycle Bin?
            </p>
            <p className="finance-client__dialog-subtext">
              The item will be hidden from active lists but can be restored from the Recycle Bin at any time.
            </p>

            {deleteType === "invoice" && activePayments.some((p) => String(p.invoiceId) === String(deleteTarget?.id)) && (
              <div className="finance-client__dialog-alert">
                <AlertTriangle size={15} style={{ marginRight: "0.375rem", flexShrink: 0 }} />
                <span>Active payments reference this invoice. Soft-delete may be rejected by the server.</span>
              </div>
            )}

            {deleteError && (
              <div className="finance-client__dialog-error">
                {deleteError}
              </div>
            )}

            <div className="finance-client__dialog-actions">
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
                onClick={handleConfirmDelete}
                disabled={isDeleting}
                data-testid="confirm-delete-btn"
              >
                {isDeleting ? "Moving..." : "Move to Recycle Bin"}
              </Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>

      {/* 2. RESTORE DIALOG */}
      <Dialog open={restoreDialogOpen} onOpenChange={setRestoreDialogOpen}>
        <DialogContent className="finance-client__dialog">
          <DialogHeader>
            <DialogTitle>
              Restore {restoreType === "invoice" ? "Invoice" : restoreType === "expense" ? "Expense" : "Payment"}
            </DialogTitle>
          </DialogHeader>
          <div className="finance-client__dialog-body">
            <p>
              Restore{" "}
              <strong>
                {restoreType === "invoice"
                  ? restoreTarget?.invoiceNumber || `Invoice #${restoreTarget?.id}`
                  : restoreType === "expense"
                  ? restoreTarget?.description || `Expense #${restoreTarget?.id}`
                  : restoreTarget?.reference || `Payment #${restoreTarget?.id}`}
              </strong>{" "}
              to active finance records?
            </p>

            {restoreType === "payment" && restoreTarget?.invoiceId && deletedInvoices.some((i) => String(i.id) === String(restoreTarget.invoiceId)) && (
              <div className="finance-client__dialog-alert">
                <AlertTriangle size={15} style={{ marginRight: "0.375rem", flexShrink: 0 }} />
                <span>
                  The linked Invoice #{restoreTarget.invoiceId} is in the Recycle Bin. You must restore the invoice before this payment can be restored.
                </span>
              </div>
            )}

            {restoreError && (
              <div className="finance-client__dialog-error">
                {restoreError}
              </div>
            )}

            <div className="finance-client__dialog-actions">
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
                {isRestoring ? "Restoring..." : "Restore Record"}
              </Button>
            </div>
          </div>
        </DialogContent>
      </Dialog>

      {/* 3. PERMANENT DELETE DIALOG */}
      <Dialog open={permanentDeleteDialogOpen} onOpenChange={setPermanentDeleteDialogOpen}>
        <DialogContent className="finance-client__dialog">
          <DialogHeader>
            <DialogTitle>
              Permanently Delete {permanentDeleteType === "invoice" ? "Invoice" : permanentDeleteType === "expense" ? "Expense" : "Payment"}
            </DialogTitle>
          </DialogHeader>
          <div className="finance-client__dialog-body">
            <p>
              Are you sure you want to permanently delete{" "}
              <strong>
                {permanentDeleteType === "invoice"
                  ? permanentDeleteTarget?.invoiceNumber || `Invoice #${permanentDeleteTarget?.id}`
                  : permanentDeleteType === "expense"
                  ? permanentDeleteTarget?.description || `Expense #${permanentDeleteTarget?.id}`
                  : permanentDeleteTarget?.reference || `Payment #${permanentDeleteTarget?.id}`}
              </strong>?
            </p>
            <div className="finance-client__dialog-alert finance-client__dialog-alert--danger">
              <AlertTriangle size={15} style={{ marginRight: "0.375rem", flexShrink: 0 }} />
              <span>
                <strong>Warning:</strong> This action is permanent and cannot be undone. The database record will be destroyed and an audit log recorded.
              </span>
            </div>

            {permanentDeleteType === "invoice" && [...activePayments, ...deletedPayments].some((p) => String(p.invoiceId) === String(permanentDeleteTarget?.id)) && (
              <div className="finance-client__dialog-alert">
                <AlertTriangle size={15} style={{ marginRight: "0.375rem", flexShrink: 0 }} />
                <span>
                  This invoice has linked payments. The server will reject permanent deletion until all linked payments (active and soft-deleted) are permanently deleted first.
                </span>
              </div>
            )}

            {permanentDeleteError && (
              <div className="finance-client__dialog-error">
                {permanentDeleteError}
              </div>
            )}

            <div className="finance-client__dialog-actions">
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
});

export const FinanceClient = memo(function FinanceClient(props) {
  const authUser = getAuthUser();
  const isClient = isClientUser(authUser);

  if (isClient) {
    return <ClientFinanceView {...props} />;
  }
  return <FounderFinanceDashboard {...props} />;
});
