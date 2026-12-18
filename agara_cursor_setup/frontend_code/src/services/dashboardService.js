import { formatUserRole, getDashboard, getMe, getSettings, isNetworkError } from "@/lib/api";
import { mapCompanySettings } from "@/lib/api/mappers/dashboard";
import { getAuthUser, isClientUser, isFounder } from "@/lib/auth/session";
import { CURRENT_STUDIO } from "@/lib/constants";
import {
    DASHBOARD_UI_PROGRESS_PLACEHOLDERS,
    DASHBOARD_UI_WEATHER,
} from "@/lib/dashboard/ui-placeholders";
import { getDashboardData as getMockDashboardData } from "@/lib/mock/dashboard";

function resolveStaffRoleLabel(user) {
    if (!user) return "";
    if (isFounder(user) && user.founderSlot) {
        return `Founder #${user.founderSlot}`;
    }
    return formatUserRole(user.rawRole || user.role);
}

function resolveDashboardAvatar(user) {
    if (!isFounder(user)) {
        return null;
    }
    return user?.founderSlot === 1 ? "/adarsh-profile.png" : null;
}

function buildUserProfile(sessionUser, meUser, isClient) {
    if (isClient) {
        const clientObj = meUser?.client || sessionUser?.client || null;
        return {
            id: meUser?.id ?? sessionUser?.id ?? null,
            name: meUser?.name ?? sessionUser?.name ?? "Client",
            firstName: meUser?.firstName ?? sessionUser?.firstName ?? "",
            lastName: meUser?.lastName ?? sessionUser?.lastName ?? "",
            email: meUser?.email ?? sessionUser?.email ?? "",
            role: "Client Portal User",
            avatar: null,
            client: clientObj,
            companyName: clientObj?.companyName ?? "",
            phone: clientObj?.phone ?? "",
            city: clientObj?.city ?? "",
        };
    }

    const activeUser = meUser || sessionUser;
    return {
        id: activeUser?.id ?? null,
        name: activeUser?.name ?? activeUser?.email ?? "Studio Member",
        firstName: activeUser?.firstName ?? "",
        lastName: activeUser?.lastName ?? "",
        email: activeUser?.email ?? "",
        role: resolveStaffRoleLabel(activeUser),
        avatar: resolveDashboardAvatar(activeUser),
    };
}

/**
 * Orchestrates Dashboard data fetching from frozen backend APIs:
 * - GET /api/dashboard/
 * - GET /api/settings/
 * - GET /api/auth/me/
 *
 * For Studio Staff (founder, admin):
 * - Provides graceful offline fallback with cached studio snapshot if network fails.
 *
 * For Client Portal Users (client):
 * - Returns authentic client identity and client-scoped metrics from backend.
 * - Never injects hardcoded Founder roles or mock studio revenue/approvals.
 * - On network failure, returns a clean empty client state or propagates the error without mock leakage.
 */
export async function fetchDashboardData() {
    const sessionUser = getAuthUser();
    const isClient = isClientUser(sessionUser);

    let isOffline = false;
    let offlineMessage = null;
    let dashboardPayload = null;
    let studioName = CURRENT_STUDIO;
    let userProfile = buildUserProfile(sessionUser, null, isClient);

    try {
        dashboardPayload = await getDashboard();
    } catch (err) {
        if (isNetworkError(err)) {
            console.warn("[dashboardService] Backend fetch failed for /api/dashboard/ due to network failure:", err);
            isOffline = true;
            offlineMessage = isClient
                ? "Offline mode — unable to reach server. Please retry."
                : "Offline mode — showing cached studio snapshot.";
        } else {
            throw err;
        }
    }

    if (!isOffline && dashboardPayload) {
        // Fetch settings and current user concurrently/in background
        try {
            const settings = await getSettings();
            const mappedSettings = mapCompanySettings(settings);
            if (mappedSettings?.studioName) {
                studioName = mappedSettings.studioName;
            }
        } catch {
            // Keep CURRENT_STUDIO fallback
        }

        try {
            const me = await getMe();
            if (me) {
                userProfile = buildUserProfile(sessionUser, me, isClient);
            }
        } catch {
            // Keep sessionUser fallback
        }

        return {
            dashboardPayload,
            studioName: isClient && userProfile.companyName ? userProfile.companyName : studioName,
            userProfile,
            weather: isClient ? null : DASHBOARD_UI_WEATHER,
            progressPlaceholders: isClient ? null : DASHBOARD_UI_PROGRESS_PLACEHOLDERS,
            isOffline: false,
            offlineMessage: null,
        };
    }

    // Offline handling
    if (isClient) {
        // CLIENT SAFE FALLBACK: Never expose studio mock revenue, approval queue, or internal projects
        return {
            dashboardPayload: {
                totalProjects: 0,
                activeProjects: 0,
                completedProjects: 0,
                pendingInvoiceCount: 0,
                outstandingInvoiceBalance: 0,
                kpis: {
                    activeProjects: 0,
                    executionPercent: 0,
                },
                approvalQueue: [],
                businessAlerts: [],
            },
            studioName: userProfile.companyName || CURRENT_STUDIO,
            userProfile,
            weather: null,
            progressPlaceholders: null,
            isOffline: true,
            offlineMessage: offlineMessage || "Offline mode — unable to reach server. Please retry.",
        };
    }

    // Studio Staff Offline / Mock fallback
    const mock = getMockDashboardData();
    const fallbackPayload = {
        kpis: {
            activeProjects: mock.kpis.runningProjects,
            pendingApprovals: mock.kpis.pendingApprovals,
            revenue: mock.kpis.revenue,
            executionPercent: 55,
            approvalsPercent: 60,
        },
        approvalQueue: (mock.immediateActions || []).map((action) => ({
            id: action.id,
            title: action.title,
            description: action.description ?? "",
            projectName: action.projectName ?? "",
            priority: action.priority ?? "medium",
            actionLabel: action.actionLabel ?? "Review",
            href: action.href ?? "/dashboard",
        })),
        businessAlerts: (mock.projectAlerts || []).map((alert) => ({
            id: alert.id,
            type: alert.type,
            title: alert.title,
            description: alert.description,
            project: { name: alert.projectName },
            dueAt: alert.dueAt,
            severity: alert.severity,
            href: alert.href,
            sourceType: alert.type,
            sourceId: alert.id,
        })),
    };

    return {
        dashboardPayload: fallbackPayload,
        studioName: mock.studio || CURRENT_STUDIO,
        userProfile: {
            id: sessionUser?.id ?? null,
            name: sessionUser?.name ?? sessionUser?.email ?? "Studio Member",
            email: sessionUser?.email ?? "",
            role: resolveStaffRoleLabel(sessionUser),
            avatar: resolveDashboardAvatar(sessionUser),
        },
        weather: mock.weather || DASHBOARD_UI_WEATHER,
        progressPlaceholders: DASHBOARD_UI_PROGRESS_PLACEHOLDERS,
        isOffline: true,
        offlineMessage: offlineMessage || "Offline mode — showing cached studio snapshot.",
    };
}
