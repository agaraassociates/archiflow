"use client";
import { memo, useEffect, useMemo, useState } from "react";
import { AreaChart, Area, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Legend } from "recharts";
import { PageHeader } from "@/components/templates/page-header";
import { Button } from "@/components/common/Button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/common/Card";
import { Download, Loader2, ShieldAlert } from "lucide-react";
import { formatCurrency } from "@/lib/utils";
import { COLORS } from "@/lib/constants";
import { getAuthUser, hasPermission } from "@/lib/auth/session";
import { toast } from "sonner";
import "@/assets/styles/components/ReportsClient.scss";

export const ReportsClient = memo(function ReportsClient({
    dashboard,
    projects = [],
    materialCostByCategory = [],
    sectionErrors = {},
    canViewFinance: canViewFinanceProp,
    canViewMaterials: canViewMaterialsProp,
    canExport: canExportProp,
    onExport,
    hideHeader = false,
}) {
    const authUser = getAuthUser();
    const canViewReports = hasPermission(authUser, "reports.view");
    const canViewFinance = canViewReports
        && hasPermission(authUser, "finance.view")
        && (canViewFinanceProp === undefined ? true : Boolean(canViewFinanceProp));
    const canViewMaterials = canViewReports
        && hasPermission(authUser, "materials.view")
        && (canViewMaterialsProp === undefined ? true : Boolean(canViewMaterialsProp));
    const canExportReports = canViewReports
        && hasPermission(authUser, "reports.export")
        && (canExportProp === undefined ? true : Boolean(canExportProp));

    const availableTabs = useMemo(() => [
        ...(canViewFinance ? [{ value: "revenue", label: "Revenue" }] : []),
        { value: "projects", label: "Projects" },
        ...(canViewMaterials ? [{ value: "materials", label: "Material Costs" }] : []),
        ...(canViewFinance ? [{ value: "profit", label: "Profit Trends" }] : []),
    ], [canViewFinance, canViewMaterials]);

    const [range, setRange] = useState("6m");
    const [activeTab, setActiveTab] = useState(() => (canViewFinance ? "revenue" : "projects"));
    const [isExporting, setIsExporting] = useState(false);

    useEffect(() => {
        if (availableTabs.length > 0 && !availableTabs.some((t) => t.value === activeTab)) {
            setActiveTab(availableTabs[0].value);
        }
    }, [availableTabs, activeTab]);

    const sliceCount = range === "3m" ? 3 : range === "6m" ? 6 : 12;
    const visibleRevenueChart = useMemo(() => {
        if (!canViewFinance) return [];
        const fullChart = dashboard?.revenueChart || [];
        return fullChart.slice(-sliceCount);
    }, [canViewFinance, dashboard?.revenueChart, sliceCount]);

    const profitTrend = useMemo(() => visibleRevenueChart.map((r) => ({
        month: r.month,
        profit: (r.revenue - r.expenses) / 100000,
    })), [visibleRevenueChart]);

    if (!canViewReports) {
        return (
            <div className="reports-page__access-denied" role="alert" data-testid="reports-access-denied">
                <ShieldAlert className="reports-page__access-denied-icon" />
                <h2 className="reports-page__access-denied-title">Access Restricted</h2>
                <p className="reports-page__access-denied-desc">
                    Studio reports require an authorized studio account with the <code>reports.view</code> permission.
                </p>
            </div>
        );
    }

    const effectiveTab = availableTabs.some((t) => t.value === activeTab)
        ? activeTab
        : (availableTabs[0]?.value || "projects");

    const handleExport = async () => {
        if (isExporting) return;

        if (!canViewReports || !canExportReports) {
            toast.error("Permission denied", {
                description: "You do not have permission to export report PDFs.",
            });
            return;
        }

        let reportType = canViewFinance ? "financial-summary" : "project-summary";
        if (effectiveTab === "projects") {
            reportType = "project-summary";
        } else if (effectiveTab === "materials") {
            reportType = "boq-summary";
        } else if (effectiveTab === "profit" || effectiveTab === "revenue") {
            if (!canViewFinance) {
                toast.error("Permission denied", {
                    description: "Financial report export requires the finance.view permission.",
                });
                return;
            }
            reportType = "financial-summary";
        }

        if (!onExport) {
            toast.error("Report export failed", {
                description: "Report export handler is unavailable.",
            });
            return;
        }

        setIsExporting(true);

        try {
            await onExport({ reportType, range });
        } catch (err) {
            toast.error("Report export failed", {
                description: err?.message || "Failed to generate report PDF.",
            });
        } finally {
            setIsExporting(false);
        }
    };

    const toolbarActions = (
        <div className="reports-client__header-actions">
            {["3m", "6m", "1y"].map((r) => (
                <Button
                    key={r}
                    variant={range === r ? "default" : "outline"}
                    size="sm"
                    onClick={() => setRange(r)}
                >
                    {r}
                </Button>
            ))}
            {canExportReports && (
                <Button
                    variant="outline"
                    data-testid="reports-export-btn"
                    onClick={handleExport}
                    disabled={isExporting}
                    title="Export Report PDF"
                >
                    {isExporting ? (
                        <Loader2 className="reports-client__export-icon animate-spin" />
                    ) : (
                        <Download className="reports-client__export-icon" />
                    )}
                    {isExporting ? "Exporting..." : "Export"}
                </Button>
            )}
        </div>
    );

    return (
        <div className="reports-client">
            {hideHeader ? (
                <div className="reports-client__toolbar">
                    {toolbarActions}
                </div>
            ) : (
                <PageHeader title="Reports" description="Analytics and business intelligence">
                    {toolbarActions}
                </PageHeader>
            )}

            <Tabs defaultValue={effectiveTab} value={effectiveTab} onValueChange={setActiveTab}>
                <TabsList>
                    {availableTabs.map((tab) => (
                        <TabsTrigger
                            key={tab.value}
                            value={tab.value}
                            data-testid={`reports-tab-${tab.value}`}
                        >
                            {tab.label}
                        </TabsTrigger>
                    ))}
                </TabsList>

                {canViewFinance && (
                    <TabsContent value="revenue" className="reports-client__tab-content">
                        <Card>
                            <CardHeader>
                                <CardTitle>Revenue vs Expenses</CardTitle>
                            </CardHeader>
                            <CardContent>
                                {sectionErrors?.finance ? (
                                    <div
                                        role="alert"
                                        data-testid="reports-finance-error"
                                        style={{ padding: "2rem", textAlign: "center", color: "var(--color-danger, #ef4444)" }}
                                    >
                                        {sectionErrors.finance}
                                    </div>
                                ) : visibleRevenueChart.length === 0 ? (
                                    <div
                                        data-testid="reports-finance-empty"
                                        style={{ padding: "2rem", textAlign: "center", color: "var(--color-muted-foreground, #6b7280)" }}
                                    >
                                        No financial data available for this period.
                                    </div>
                                ) : (
                                    <ResponsiveContainer width="100%" height={350}>
                                        <AreaChart data={visibleRevenueChart}>
                                            <CartesianGrid strokeDasharray="3 3" />
                                            <XAxis dataKey="month" />
                                            <YAxis tickFormatter={(v) => `₹${v / 100000}L`} />
                                            <Tooltip formatter={(v) => formatCurrency(Number(v ?? 0))} />
                                            <Legend />
                                            <Area type="monotone" dataKey="revenue" stroke={COLORS.accent} fill={COLORS.accent} fillOpacity={0.1} />
                                            <Area type="monotone" dataKey="expenses" stroke={COLORS.danger} fill={COLORS.danger} fillOpacity={0.1} />
                                        </AreaChart>
                                    </ResponsiveContainer>
                                )}
                            </CardContent>
                        </Card>
                    </TabsContent>
                )}

                <TabsContent value="projects" className="reports-client__tab-content">
                    {sectionErrors?.projects ? (
                        <Card>
                            <CardContent
                                role="alert"
                                data-testid="reports-projects-error"
                                style={{ padding: "2rem", textAlign: "center", color: "var(--color-danger, #ef4444)" }}
                            >
                                {sectionErrors.projects}
                            </CardContent>
                        </Card>
                    ) : projects.length === 0 ? (
                        <Card>
                            <CardContent
                                data-testid="reports-projects-empty"
                                style={{ padding: "2rem", textAlign: "center", color: "var(--color-muted-foreground, #6b7280)" }}
                            >
                                No project report data available.
                            </CardContent>
                        </Card>
                    ) : (
                        <div className="reports-client__projects-grid">
                            {projects.map((p) => (
                                <Card key={p.id} data-testid={`report-project-card-${p.id}`}>
                                    <CardContent className="reports-client__project-card-content">
                                        <p className="reports-client__project-name">{p.name}</p>
                                        {canViewFinance ? (
                                            <div className="reports-client__project-stats">
                                                <div>
                                                    <p className="reports-client__stat-label">Budget</p>
                                                    <p className="reports-client__stat-value">
                                                        {p.budget !== null && p.budget !== undefined ? formatCurrency(p.budget) : "—"}
                                                    </p>
                                                </div>
                                                <div>
                                                    <p className="reports-client__stat-label">Profit</p>
                                                    <p className="reports-client__stat-value reports-client__stat-value--success">
                                                        {p.profit !== null && p.profit !== undefined ? formatCurrency(p.profit) : "—"}
                                                    </p>
                                                </div>
                                            </div>
                                        ) : (
                                            <div className="reports-client__project-stats">
                                                <div>
                                                    <p className="reports-client__stat-label">Status</p>
                                                    <p className="reports-client__stat-value">
                                                        {p.status ? String(p.status).replace(/_/g, " ") : "—"}
                                                    </p>
                                                </div>
                                                <div>
                                                    <p className="reports-client__stat-label">Progress</p>
                                                    <p className="reports-client__stat-value">
                                                        {p.progressPercent !== null && p.progressPercent !== undefined ? `${p.progressPercent}%` : "—"}
                                                    </p>
                                                </div>
                                            </div>
                                        )}
                                    </CardContent>
                                </Card>
                            ))}
                        </div>
                    )}
                </TabsContent>

                {canViewMaterials && (
                    <TabsContent value="materials" className="reports-client__tab-content">
                        <Card>
                            <CardContent className="reports-client__chart-content">
                                {sectionErrors?.materials ? (
                                    <div
                                        role="alert"
                                        data-testid="reports-materials-error"
                                        style={{ padding: "2rem", textAlign: "center", color: "var(--color-danger, #ef4444)" }}
                                    >
                                        {sectionErrors.materials}
                                    </div>
                                ) : materialCostByCategory.length === 0 ? (
                                    <div
                                        data-testid="reports-materials-empty"
                                        style={{ padding: "2rem", textAlign: "center", color: "var(--color-muted-foreground, #6b7280)" }}
                                    >
                                        No material cost data available.
                                    </div>
                                ) : (
                                    <ResponsiveContainer width="100%" height={350}>
                                        <BarChart data={materialCostByCategory}>
                                            <CartesianGrid strokeDasharray="3 3" />
                                            <XAxis dataKey="category" />
                                            <YAxis />
                                            <Tooltip />
                                            <Bar dataKey="cost" fill={COLORS.info} radius={[4, 4, 0, 0]} />
                                        </BarChart>
                                    </ResponsiveContainer>
                                )}
                            </CardContent>
                        </Card>
                    </TabsContent>
                )}

                {canViewFinance && (
                    <TabsContent value="profit" className="reports-client__tab-content">
                        <Card>
                            <CardContent className="reports-client__chart-content">
                                {sectionErrors?.finance ? (
                                    <div
                                        role="alert"
                                        data-testid="reports-profit-error"
                                        style={{ padding: "2rem", textAlign: "center", color: "var(--color-danger, #ef4444)" }}
                                    >
                                        {sectionErrors.finance}
                                    </div>
                                ) : profitTrend.length === 0 ? (
                                    <div
                                        data-testid="reports-profit-empty"
                                        style={{ padding: "2rem", textAlign: "center", color: "var(--color-muted-foreground, #6b7280)" }}
                                    >
                                        No profit trend data available for this period.
                                    </div>
                                ) : (
                                    <ResponsiveContainer width="100%" height={350}>
                                        <AreaChart data={profitTrend}>
                                            <CartesianGrid strokeDasharray="3 3" />
                                            <XAxis dataKey="month" />
                                            <YAxis tickFormatter={(v) => `₹${v}L`} />
                                            <Tooltip formatter={(v) => `₹${Number(v ?? 0)}L`} />
                                            <Area type="monotone" dataKey="profit" stroke={COLORS.success} fill={COLORS.success} fillOpacity={0.15} />
                                        </AreaChart>
                                    </ResponsiveContainer>
                                )}
                            </CardContent>
                        </Card>
                    </TabsContent>
                )}
            </Tabs>
        </div>
    );
});
