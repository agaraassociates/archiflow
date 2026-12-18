import { useCallback, useEffect, useMemo, useState } from "react";
import {
    mapApprovalQueue,
    mapBusinessAlerts,
    mapDashboardKpis,
    mapClientDashboardKpis,
    mapClientBusinessAlerts,
} from "@/lib/api/mappers/dashboard";
import { getAuthUser, isClientUser } from "@/lib/auth/session";
import { fetchDashboardData } from "@/services/dashboardService";
import { DashboardClient } from "@/components/features/dashboard/dashboard-client";
import { ClientDashboard } from "@/components/features/dashboard/client-dashboard";
import { DashboardSkeleton } from "@/components/ui/route-skeletons";

export function DashboardPage() {
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState(null);
    const [dashboardData, setDashboardData] = useState(null);
    const [authUser, setAuthUser] = useState(() => getAuthUser());

    const isClient = isClientUser(authUser);

    const loadDashboard = useCallback(() => {
        setLoading(true);
        setError(null);
        setAuthUser(getAuthUser());

        let cancelled = false;

        fetchDashboardData()
            .then((data) => {
                if (cancelled) return;
                setDashboardData(data);
                setLoading(false);
            })
            .catch((err) => {
                if (cancelled) return;
                setError(err?.message || "Unable to load dashboard.");
                setLoading(false);
            });

        return () => {
            cancelled = true;
        };
    }, []);

    useEffect(() => {
        const cleanup = loadDashboard();
        return () => {
            if (typeof cleanup === "function") {
                cleanup();
            }
        };
    }, [loadDashboard]);

    // Client Dashboard view data (strictly client-safe)
    const clientDashboardView = useMemo(() => {
        if (!dashboardData || !isClient) return null;
        const { dashboardPayload, studioName, userProfile } = dashboardData;
        const kpis = mapClientDashboardKpis(dashboardPayload ?? {});
        const clientAlerts = mapClientBusinessAlerts(dashboardPayload?.businessAlerts);

        return {
            user: userProfile,
            studio: studioName,
            kpis,
            businessAlerts: clientAlerts,
            isOffline: dashboardData.isOffline,
            offlineMessage: dashboardData.offlineMessage,
        };
    }, [dashboardData, isClient]);

    // Studio Staff Dashboard view data (founder, admin)
    const studioDashboardView = useMemo(() => {
        if (!dashboardData || isClient) return null;
        const { dashboardPayload, studioName, userProfile, weather, progressPlaceholders } = dashboardData;
        const kpis = mapDashboardKpis(dashboardPayload ?? {});

        return {
            user: userProfile,
            studio: studioName,
            weather,
            kpis,
            progressPlaceholders,
            immediateActions: mapApprovalQueue(dashboardPayload?.approvalQueue),
            businessAlerts: mapBusinessAlerts(dashboardPayload?.businessAlerts),
            isOffline: dashboardData.isOffline,
            offlineMessage: dashboardData.offlineMessage,
        };
    }, [dashboardData, isClient]);

    if (loading) {
        return <DashboardSkeleton />;
    }

    // Error state when no cached/payload data exists
    if (error && !clientDashboardView && !studioDashboardView) {
        if (isClient) {
            return (
                <div className="client-dashboard" style={{ padding: "1.5rem" }}>
                    <div
                        className="client-dashboard__welcome-card"
                        style={{ textAlign: "center", padding: "2.5rem 1.5rem" }}
                    >
                        <h2 style={{ fontSize: "1.125rem", fontWeight: 700, marginBottom: "0.5rem" }}>
                            Unable to Load Client Portal
                        </h2>
                        <p style={{ fontSize: "0.875rem", color: "var(--color-muted-foreground)", marginBottom: "1.25rem" }}>
                            {error}
                        </p>
                        <button
                            type="button"
                            onClick={loadDashboard}
                            style={{
                                padding: "0.5rem 1.25rem",
                                borderRadius: "0.5rem",
                                background: "var(--color-primary)",
                                color: "#fff",
                                fontWeight: 600,
                                fontSize: "0.875rem",
                                border: "none",
                                cursor: "pointer",
                            }}
                        >
                            Retry Connection
                        </button>
                    </div>
                </div>
            );
        }

        return (
            <div className="dashboard-client">
                <p>{error}</p>
            </div>
        );
    }

    // Role-based dashboard selection:
    // 1. Client user -> Dedicated ClientDashboard (zero studio metrics, revenue, or approvals)
    if (isClient && clientDashboardView) {
        return (
            <ClientDashboard
                data={clientDashboardView}
                alerts={clientDashboardView.businessAlerts}
                onRetry={loadDashboard}
            />
        );
    }

    // 2. Studio Staff (Founder, Co-Founder, Admin) -> Existing DashboardClient
    return (
        <>
            {studioDashboardView?.isOffline && (
                <div
                    style={{
                        padding: "0.5rem 1rem",
                        marginBottom: "0.75rem",
                        borderRadius: "0.375rem",
                        fontSize: "0.8125rem",
                        background: "rgba(234, 179, 8, 0.12)",
                        border: "1px solid rgba(234, 179, 8, 0.3)",
                        color: "var(--color-warning, #eab308)",
                        display: "flex",
                        alignItems: "center",
                        gap: "0.5rem",
                    }}
                >
                    <span>⚠️</span>
                    <span>{studioDashboardView.offlineMessage || "Offline mode — showing cached studio snapshot."}</span>
                </div>
            )}
            <DashboardClient
                data={studioDashboardView}
                businessAlerts={studioDashboardView.businessAlerts}
                businessAlertsLoading={false}
                businessAlertsError={null}
            />
        </>
    );
}
