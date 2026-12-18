"use client";
import { memo } from "react";
import { DashboardWelcomeBar } from "@/components/organisms/dashboard-welcome-bar";
import { DashboardHero } from "@/components/organisms/dashboard-hero";
import { ProjectAlertsPanel } from "@/components/organisms/project-alerts-panel";
import { ImmediateActionsPanel } from "@/components/organisms/immediate-actions-panel";
import { QuickActionsCard } from "@/components/organisms/quick-actions-panel";
import { DASHBOARD_UI_PROGRESS_PLACEHOLDERS } from "@/lib/dashboard/ui-placeholders";
import "@/assets/styles/components/DashboardClient.scss";

export const DashboardClient = memo(function DashboardClient({
    data,
    businessAlerts = [],
    businessAlertsLoading = false,
    businessAlertsError = null,
}) {
    const placeholders = data.progressPlaceholders ?? DASHBOARD_UI_PROGRESS_PLACEHOLDERS;
    const progressPills = [
        { label: "Execution", value: data.kpis.executionPercent, fillVariant: "primary" },
        { label: "Design", value: placeholders.design, fillVariant: "accent" },
        {
            label: "Approvals",
            value: data.kpis.approvalsPercent,
            fillVariant: "secondary",
        },
        { label: "On Budget", value: placeholders.onBudget, fillVariant: "accent" },
    ];

    return (
        <div className="dashboard-client">
            <DashboardWelcomeBar
                userName={data.user.name}
                firstName={data.user.firstName}
                studio={data.studio}
                progressPills={progressPills}
                stats={{
                    runningProjects: data.kpis.runningProjects,
                    pendingApprovals: data.kpis.pendingApprovals,
                    revenue: data.kpis.revenue,
                }}
            />

            <div className="dashboard-client__grid">
                <div className="dashboard-client__hero">
                    <DashboardHero
                        userName={data.user.name}
                        studio={data.studio}
                        userRole={data.user.role}
                        avatar={data.user.avatar ?? null}
                        weather={data.weather}
                        onTrackPercent={placeholders.onTrack}
                    />
                </div>

                <QuickActionsCard className="dashboard-client__quick-actions" />

                <ProjectAlertsPanel
                    alerts={businessAlerts}
                    loading={businessAlertsLoading}
                    error={businessAlertsError}
                    className="dashboard-client__alerts"
                />
                <ImmediateActionsPanel
                    actions={data.immediateActions}
                    className="dashboard-client__actions"
                />
            </div>
        </div>
    );
});
