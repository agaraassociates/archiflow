import { useCallback, useEffect, useState } from "react";
import { useSearchParams, Link } from "react-router-dom";
import { FinanceClient } from "@/components/features/finance/finance-client";
import { ClientFinanceView } from "@/components/features/finance/client-finance-view";
import { fetchFinanceDashboardData } from "@/services/financeService";
import { getAuthUser, hasPermission, isClientUser } from "@/lib/auth/session";
import { Button } from "@/components/common/Button";
import { Card, CardContent } from "@/components/common/Card";
import { AlertCircle, RefreshCw, ArrowLeft } from "lucide-react";

export function FinancePage() {
    const [searchParams] = useSearchParams();
    const projectId = searchParams.get("projectId") || searchParams.get("project") || null;
    const authUser = getAuthUser();
    const isClient = isClientUser(authUser);
    const canViewFinance = isClient || hasPermission(authUser, "finance.view");

    const [projects, setProjects] = useState([]);
    const [invoices, setInvoices] = useState([]);
    const [expenses, setExpenses] = useState([]);
    const [payments, setPayments] = useState([]);
    const [financeSummary, setFinanceSummary] = useState(null);
    const [loading, setLoading] = useState(canViewFinance);
    const [error, setError] = useState(null);

    const loadData = useCallback((options = {}) => {
        if (!canViewFinance) {
            setProjects([]);
            setInvoices([]);
            setExpenses([]);
            setPayments([]);
            setFinanceSummary(null);
            setError(null);
            setLoading(false);
            return () => {};
        }
        const silent = Boolean(options?.silent);
        let cancelled = false;
        if (!silent) {
            setLoading(true);
        }
        setError(null);

        fetchFinanceDashboardData(projectId, { isClient })
            .then((data) => {
                if (!cancelled) {
                    setProjects(data.projects || []);
                    setInvoices(data.invoices || []);
                    setExpenses(data.expenses || []);
                    setPayments(data.payments || []);
                    setFinanceSummary(data.financeSummary || null);
                    setLoading(false);
                }
            })
            .catch((err) => {
                if (!cancelled) {
                    let errorMessage = err?.message || "Unable to load finance data. Please try again.";
                    if (isClient && projectId && (err?.status === 404 || err?.status === 403 || String(err?.message).toLowerCase().includes("not found"))) {
                        errorMessage = "Selected project was not found or is not associated with your account.";
                    }
                    setError(errorMessage);
                    setProjects([]);
                    setInvoices([]);
                    setExpenses([]);
                    setPayments([]);
                    setFinanceSummary(null);
                    setLoading(false);
                }
            });

        return () => {
            cancelled = true;
        };
    }, [projectId, isClient, canViewFinance]);

    useEffect(() => {
        const cleanup = loadData();
        return cleanup;
    }, [loadData]);

    if (!canViewFinance) {
        return (
            <div className="finance-client" style={{ padding: "3rem 1rem", textAlign: "center" }} data-testid="finance-restricted-state">
                <Card style={{ maxWidth: 480, margin: "0 auto", padding: "1.5rem" }}>
                    <CardContent style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: "0.75rem" }}>
                        <AlertCircle style={{ width: 32, height: 32, color: "var(--color-danger, #ef4444)" }} />
                        <h3 style={{ margin: 0, fontSize: "1.125rem", fontWeight: 600 }}>Access Restricted</h3>
                        <p style={{ margin: 0, color: "var(--color-muted-foreground, #6b7280)", fontSize: "0.875rem" }}>
                            You do not have permission to view Finance records or summaries.
                        </p>
                    </CardContent>
                </Card>
            </div>
        );
    }

    if (loading) {
        return (
            <div className="finance-client" style={{ padding: "3rem 1rem", textAlign: "center" }}>
                <Card style={{ maxWidth: 440, margin: "0 auto", padding: "1.5rem" }}>
                    <CardContent style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: "1rem" }}>
                        <RefreshCw className="animate-spin" style={{ width: 28, height: 28, color: "var(--color-primary, #6366f1)" }} />
                        <p style={{ margin: 0, fontWeight: 500, color: "var(--color-muted-foreground, #6b7280)" }}>
                            {isClient ? "Loading your invoices and payments..." : "Loading finance data..."}
                        </p>
                    </CardContent>
                </Card>
            </div>
        );
    }

    if (error) {
        return (
            <div className="finance-client" style={{ padding: "3rem 1rem", textAlign: "center" }}>
                <Card style={{ maxWidth: 480, margin: "0 auto", padding: "1.5rem", borderColor: "var(--color-danger, #ef4444)" }}>
                    <CardContent style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: "1rem" }}>
                        <AlertCircle style={{ width: 32, height: 32, color: "var(--color-danger, #ef4444)" }} />
                        <h3 style={{ margin: 0, fontSize: "1.125rem", fontWeight: 600 }}>Unable to Load Finance Data</h3>
                        <p style={{ margin: 0, color: "var(--color-muted-foreground, #6b7280)", fontSize: "0.875rem" }}>{error}</p>
                        <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap", justifyContent: "center", marginTop: "0.5rem" }}>
                            {projectId && (
                                <Button variant="default" size="sm" asChild>
                                    <Link to="/finance">
                                        <ArrowLeft style={{ width: 14, height: 14, marginRight: "0.375rem" }} />
                                        {isClient ? "View All Invoices & Payments" : "View All Projects"}
                                    </Link>
                                </Button>
                            )}
                            <Button variant="outline" size="sm" onClick={loadData}>
                                <RefreshCw style={{ width: 14, height: 14, marginRight: "0.5rem" }} />
                                Retry
                            </Button>
                        </div>
                    </CardContent>
                </Card>
            </div>
        );
    }

    if (isClient) {
        return (
            <ClientFinanceView
                projects={projects}
                invoices={invoices}
                payments={payments}
                selectedProjectId={projectId}
                financeSummary={financeSummary}
                onRefresh={loadData}
            />
        );
    }

    return (
        <FinanceClient
            projects={projects}
            invoices={invoices}
            expenses={expenses}
            payments={payments}
            selectedProjectId={projectId}
            financeSummary={financeSummary}
            onRefresh={loadData}
        />
    );
}
