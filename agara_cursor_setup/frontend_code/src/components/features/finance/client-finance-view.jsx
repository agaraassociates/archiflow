"use client";

import { memo, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { PageHeader } from "@/components/templates/page-header";
import { StatCard } from "@/components/cards/StatCard/StatCard";
import { Card, CardContent } from "@/components/common/Card";
import { Badge } from "@/components/common/Badge";
import { Button } from "@/components/common/Button";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  FileText,
  CreditCard,
  IndianRupee,
  ArrowLeft,
  RefreshCw,
  CheckCircle2,
} from "lucide-react";
import { formatCurrency } from "@/lib/utils";
import "@/assets/styles/components/FinanceClient.scss";

const PAGE_SIZE = 10;

/**
 * Formats ISO or date string to human-friendly format.
 */
function formatDate(dateStr) {
  if (!dateStr) return "—";
  try {
    const d = new Date(dateStr);
    if (isNaN(d.getTime())) return dateStr;
    return d.toLocaleDateString("en-IN", {
      year: "numeric",
      month: "short",
      day: "numeric",
    });
  } catch {
    return dateStr;
  }
}

/**
 * Maps invoice status to visual badge.
 */
function getInvoiceStatusBadge(status, isOverdue) {
  const norm = String(status || "").toLowerCase();
  if (norm === "paid") {
    return <Badge variant="success">Paid</Badge>;
  }
  if (norm === "cancelled") {
    return <Badge variant="secondary">Cancelled</Badge>;
  }
  if (isOverdue || norm === "overdue") {
    return <Badge variant="destructive">Overdue</Badge>;
  }
  return <Badge variant="warning">Pending</Badge>;
}

/**
 * Dedicated, strictly read-only Finance view for CLIENT users.
 * Displays only client-owned invoices, payments, and billing totals.
 * Never exposes raw expenses, company revenue/profit, or staff mutation actions.
 */
export const ClientFinanceView = memo(function ClientFinanceView({
  projects = [],
  invoices = [],
  payments = [],
  selectedProjectId = null,
  financeSummary = null,
  onRefresh,
}) {
  const [activeTab, setActiveTab] = useState("invoices"); // "invoices" | "payments"
  const [page, setPage] = useState(1);

  const safeProjects = useMemo(() => (Array.isArray(projects) ? projects : []), [projects]);
  const safeInvoices = useMemo(() => (Array.isArray(invoices) ? invoices : []), [invoices]);
  const safePayments = useMemo(() => (Array.isArray(payments) ? payments : []), [payments]);

  const selectedProject = useMemo(() => {
    if (!selectedProjectId) return null;
    return (
      safeProjects.find(
        (p) =>
          String(p?.id) === String(selectedProjectId) ||
          String(p?.seedMockId) === String(selectedProjectId)
      ) || null
    );
  }, [safeProjects, selectedProjectId]);

  // Client-safe KPI calculations (authoritative backend summary first, else matching fallback rules)
  const totalInvoiced = useMemo(() => {
    if (financeSummary?.invoiceTotal != null) {
      return Number(financeSummary.invoiceTotal);
    }
    return safeInvoices.reduce((sum, inv) => sum + (Number(inv?.amount) || 0), 0);
  }, [financeSummary, safeInvoices]);

  const amountPaid = useMemo(() => {
    if (financeSummary?.paidAmount != null) {
      return Number(financeSummary.paidAmount);
    }
    return safeInvoices
      .filter((inv) => String(inv?.status || "").toLowerCase() === "paid")
      .reduce((sum, inv) => sum + (Number(inv?.amount) || 0), 0);
  }, [financeSummary, safeInvoices]);

  const outstandingBalance = useMemo(() => {
    if (financeSummary?.outstandingAmount != null) {
      return Number(financeSummary.outstandingAmount);
    }
    if (financeSummary?.pendingInvoiceTotal != null) {
      return Number(financeSummary.pendingInvoiceTotal);
    }
    return safeInvoices
      .filter((inv) => {
        const st = String(inv?.status || "").toLowerCase();
        return st !== "paid" && st !== "cancelled";
      })
      .reduce((sum, inv) => sum + (Number(inv?.amount) || 0), 0);
  }, [financeSummary, safeInvoices]);

  const currentList = activeTab === "invoices" ? safeInvoices : safePayments;
  const totalPages = Math.max(1, Math.ceil(currentList.length / PAGE_SIZE));
  const pagedItems = currentList.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);

  const handleTabChange = (val) => {
    setActiveTab(val);
    setPage(1);
  };

  return (
    <div className="finance-client" data-testid="client-finance-view">
      <PageHeader
        title={selectedProject ? `Invoices & Payments — ${selectedProject.name}` : "Invoices & Payments"}
        description={
          selectedProject
            ? `Billing statements, payment receipts, and balance for ${selectedProject.name}`
            : "Review all issued invoices, payment history, and account balances"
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
          {onRefresh && (
            <Button
              variant="outline"
              size="sm"
              onClick={onRefresh}
              data-testid="refresh-finance-btn"
            >
              <RefreshCw size={14} style={{ marginRight: "0.375rem" }} />
              Refresh
            </Button>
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
              Showing financial records for <strong>{selectedProject?.name || `Project #${selectedProjectId}`}</strong>
            </span>
          </div>
          <Button variant="ghost" size="sm" asChild style={{ padding: "0 0.5rem", height: "auto" }}>
            <Link to="/finance">
              Clear project filter &rarr;
            </Link>
          </Button>
        </div>
      )}

      {/* ── CLIENT-SAFE KPI CARDS (NO REVENUE / PROFIT / EXPENSES) ── */}
      <div className="finance-client__stats" data-testid="client-finance-stats">
        <StatCard
          title="Total Invoiced"
          value={formatCurrency(totalInvoiced)}
          icon={FileText}
          subtitle={`${safeInvoices.length} ${safeInvoices.length === 1 ? "invoice" : "invoices"} issued`}
          data-testid="stat-total-invoiced"
        />
        <StatCard
          title="Amount Paid"
          value={formatCurrency(amountPaid)}
          icon={CreditCard}
          accentColor="success"
          subtitle={`${safePayments.length} ${safePayments.length === 1 ? "payment" : "payments"} recorded`}
          data-testid="stat-amount-paid"
        />
        <StatCard
          title="Outstanding Balance"
          value={formatCurrency(outstandingBalance)}
          icon={IndianRupee}
          accentColor={outstandingBalance > 0 ? "warning" : "default"}
          badge={outstandingBalance > 0 ? "Payment Due" : "Settled"}
          badgeVariant={outstandingBalance > 0 ? "warning" : "secondary"}
          subtitle={outstandingBalance > 0 ? "Remaining balance to settle" : "All invoices settled"}
          data-testid="stat-outstanding-balance"
        />
      </div>

      {/* ── CLIENT ENTITY NAVIGATION (NO EXPENSES, NO RECYCLE BIN) ── */}
      <section className="finance-client__section">
        <div className="finance-client__nav-bar">
          <Tabs value={activeTab} onValueChange={handleTabChange} className="finance-client__entity-tabs">
            <TabsList>
              <TabsTrigger value="invoices" data-testid="tab-invoices">
                <FileText size={14} style={{ marginRight: "0.375rem" }} />
                Invoices
                <span className="finance-client__badge-count">{safeInvoices.length}</span>
              </TabsTrigger>
              <TabsTrigger value="payments" data-testid="tab-payments">
                <CreditCard size={14} style={{ marginRight: "0.375rem" }} />
                Payments
                <span className="finance-client__badge-count">{safePayments.length}</span>
              </TabsTrigger>
            </TabsList>
          </Tabs>
        </div>

        {/* Section Header */}
        <div className="finance-client__section-header">
          <div>
            <h2 className="finance-client__section-title">
              {activeTab === "invoices" ? "Invoices" : "Payment Receipts"}
            </h2>
            <p className="finance-client__section-subtitle">
              {activeTab === "invoices"
                ? selectedProject
                  ? `Invoices issued for ${selectedProject.name}.`
                  : "All invoices issued across your projects."
                : selectedProject
                  ? `Payment receipts recorded for ${selectedProject.name}.`
                  : "All payment receipts recorded across your projects."}
            </p>
          </div>
        </div>

        {/* ── INVOICES TABLE (READ-ONLY) ── */}
        {activeTab === "invoices" && (
          <Card data-testid="client-invoices-card">
            <CardContent className="finance-client__table-wrap">
              <table className="finance-client__table" data-testid="client-invoices-table">
                <thead>
                  <tr className="finance-client__thead-row">
                    <th className="finance-client__th">Invoice #</th>
                    <th className="finance-client__th">Project</th>
                    <th className="finance-client__th">Issued Date</th>
                    <th className="finance-client__th">Due Date</th>
                    <th className="finance-client__th">Amount</th>
                    <th className="finance-client__th" style={{ textAlign: "right" }}>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {pagedItems.length > 0 ? (
                    pagedItems.map((inv) => (
                      <tr key={inv.id} className="finance-client__row" data-testid={`invoice-row-${inv.id}`}>
                        <td className="finance-client__td finance-client__td--bold">
                          {inv.invoiceNumber || `INV-${inv.id}`}
                        </td>
                        <td className="finance-client__td">{inv.projectName || selectedProject?.name || "—"}</td>
                        <td className="finance-client__td">{formatDate(inv.issuedDate)}</td>
                        <td className="finance-client__td">{formatDate(inv.dueDate)}</td>
                        <td className="finance-client__td finance-client__td--bold">
                          {formatCurrency(inv.amount || 0)}
                        </td>
                        <td className="finance-client__td" style={{ textAlign: "right" }}>
                          {getInvoiceStatusBadge(inv.status, inv.isOverdue)}
                        </td>
                      </tr>
                    ))
                  ) : (
                    <tr className="finance-client__row">
                      <td
                        colSpan={6}
                        className="finance-client__td"
                        style={{
                          textAlign: "center",
                          padding: "3rem 1rem",
                          color: "var(--color-muted-foreground, #6b7280)",
                        }}
                      >
                        <FileText size={32} style={{ margin: "0 auto 0.75rem", opacity: 0.5 }} />
                        <p style={{ margin: 0, fontWeight: 500 }}>No invoices found</p>
                        <p style={{ margin: "0.25rem 0 0", fontSize: "0.8125rem" }}>
                          {selectedProjectId
                            ? "No invoices have been issued for this project yet."
                            : "No invoices have been issued for your account."}
                        </p>
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </CardContent>
          </Card>
        )}

        {/* ── PAYMENTS TABLE (READ-ONLY) ── */}
        {activeTab === "payments" && (
          <Card data-testid="client-payments-card">
            <CardContent className="finance-client__table-wrap">
              <table className="finance-client__table" data-testid="client-payments-table">
                <thead>
                  <tr className="finance-client__thead-row">
                    <th className="finance-client__th">Receipt / Reference</th>
                    <th className="finance-client__th">Project</th>
                    <th className="finance-client__th">Linked Invoice</th>
                    <th className="finance-client__th">Payment Date</th>
                    <th className="finance-client__th">Amount</th>
                    <th className="finance-client__th" style={{ textAlign: "right" }}>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {pagedItems.length > 0 ? (
                    pagedItems.map((pmt) => (
                      <tr key={pmt.id} className="finance-client__row" data-testid={`payment-row-${pmt.id}`}>
                        <td className="finance-client__td finance-client__td--bold">
                          {pmt.reference || `PAY-${pmt.id}`}
                        </td>
                        <td className="finance-client__td">{pmt.projectName || selectedProject?.name || "—"}</td>
                        <td className="finance-client__td">
                          {pmt.invoiceId ? (
                            <span style={{ fontSize: "0.875rem" }}>
                              Invoice #{pmt.invoiceId}
                            </span>
                          ) : (
                            <span style={{ color: "var(--color-muted-foreground, #6b7280)", fontStyle: "italic", fontSize: "0.8125rem" }}>
                              Direct Payment
                            </span>
                          )}
                        </td>
                        <td className="finance-client__td">{formatDate(pmt.paymentDate)}</td>
                        <td className="finance-client__td finance-client__td--bold">
                          {formatCurrency(pmt.amount || 0)}
                        </td>
                        <td className="finance-client__td" style={{ textAlign: "right" }}>
                          <Badge variant="success" style={{ display: "inline-flex", alignItems: "center", gap: "0.25rem" }}>
                            <CheckCircle2 size={11} /> Confirmed
                          </Badge>
                        </td>
                      </tr>
                    ))
                  ) : (
                    <tr className="finance-client__row">
                      <td
                        colSpan={6}
                        className="finance-client__td"
                        style={{
                          textAlign: "center",
                          padding: "3rem 1rem",
                          color: "var(--color-muted-foreground, #6b7280)",
                        }}
                      >
                        <CreditCard size={32} style={{ margin: "0 auto 0.75rem", opacity: 0.5 }} />
                        <p style={{ margin: 0, fontWeight: 500 }}>No payments recorded</p>
                        <p style={{ margin: "0.25rem 0 0", fontSize: "0.8125rem" }}>
                          {selectedProjectId
                            ? "No payments have been recorded for this project yet."
                            : "No payments have been recorded for your account."}
                        </p>
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </CardContent>
          </Card>
        )}

        {/* ── PAGINATION (IF NEEDED) ── */}
        {totalPages > 1 && (
          <div className="finance-client__pagination" style={{ marginTop: "1rem" }}>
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
    </div>
  );
});
