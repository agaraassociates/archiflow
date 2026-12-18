"use client";

import { useSearchParams } from "react-router-dom";
import { PageHeader } from "@/components/templates/page-header";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { SettingsForm } from "@/components/organisms/settings-form";
import { TeamPage } from "@/pages/TeamPage";
import { ReportsPage } from "@/pages/ReportsPage";
import {
    getAuthUser,
    hasPermission,
    isClientUser,
    isFounder,
    isStudioStaff,
} from "@/lib/auth/session";
import { ClientProfileView } from "@/components/organisms/client-profile-view";
import { Sliders, Users, CheckSquare, BarChart3 } from "lucide-react";
import "@/assets/styles/pages/SettingsPage.scss";

export function SettingsPage() {
    const [searchParams, setSearchParams] = useSearchParams();
    const authUser = getAuthUser();
    const isClient = isClientUser(authUser);

    if (isClient) {
        return (
            <div className="settings-page">
                <PageHeader
                    title="My Profile"
                    description="View your client portal account details and profile information."
                />
                <div className="settings-page__client-profile">
                    <ClientProfileView initialUser={authUser} />
                </div>
            </div>
        );
    }

    const canAccessSettings = isStudioStaff(authUser) && hasPermission(authUser, "settings.view");
    if (!canAccessSettings) {
        return (
            <div className="settings-page">
                <PageHeader
                    title="Settings"
                    description="Manage studio settings, team roster, project tasks, and analytical reports"
                />
                <div role="alert" data-testid="settings-access-denied" className="settings-page__access-denied">
                    You do not have permission to access Studio Settings. Requires the <code>settings.view</code> permission.
                </div>
            </div>
        );
    }

    const canViewTeamTab = isFounder(authUser) || hasPermission(authUser, "users.view");
    const canViewTasksTab = hasPermission(authUser, "site_progress.view");
    const canViewReportsTab = hasPermission(authUser, "reports.view");

    const allowedTabs = [
        "general",
        ...(canViewTeamTab ? ["team"] : []),
        ...(canViewTasksTab ? ["tasks"] : []),
        ...(canViewReportsTab ? ["reports"] : []),
    ];

    const tabParam = searchParams.get("tab");
    const activeTab = allowedTabs.includes(tabParam) ? tabParam : "general";

    const handleTabChange = (nextTab) => {
        if (!allowedTabs.includes(nextTab)) {
            return;
        }
        setSearchParams((prev) => {
            const next = new URLSearchParams(prev);
            if (nextTab === "general") {
                next.delete("tab");
            } else {
                next.set("tab", nextTab);
            }
            return next;
        });
    };

    return (
        <div className="settings-page">
            <PageHeader
                title="Settings"
                description="Manage studio settings, team roster, project tasks, and analytical reports"
            />

            <Tabs value={activeTab} onValueChange={handleTabChange} className="settings-page__tabs">
                <TabsList className="settings-page__tabs-list">
                    <TabsTrigger value="general" data-testid="tab-settings-general" className="settings-page__tab-trigger">
                        <Sliders className="settings-page__tab-icon" />
                        General
                    </TabsTrigger>
                    {canViewTeamTab && (
                        <TabsTrigger value="team" data-testid="tab-settings-team" className="settings-page__tab-trigger">
                            <Users className="settings-page__tab-icon" />
                            Team Management
                        </TabsTrigger>
                    )}
                    {canViewTasksTab && (
                        <TabsTrigger value="tasks" data-testid="tab-settings-tasks" className="settings-page__tab-trigger">
                            <CheckSquare className="settings-page__tab-icon" />
                            Tasks
                        </TabsTrigger>
                    )}
                    {canViewReportsTab && (
                        <TabsTrigger value="reports" data-testid="tab-settings-reports" className="settings-page__tab-trigger">
                            <BarChart3 className="settings-page__tab-icon" />
                            Reports
                        </TabsTrigger>
                    )}
                </TabsList>

                <TabsContent value="general" className="settings-page__tab-content settings-page__tab-content--form">
                    <SettingsForm hideHeader onNavigateTab={handleTabChange} />
                </TabsContent>

                {canViewTeamTab && (
                    <TabsContent value="team" className="settings-page__tab-content">
                        <TeamPage view="team" hideHeader />
                    </TabsContent>
                )}

                {canViewTasksTab && (
                    <TabsContent value="tasks" className="settings-page__tab-content">
                        <TeamPage view="tasks" hideHeader />
                    </TabsContent>
                )}

                {canViewReportsTab && (
                    <TabsContent value="reports" className="settings-page__tab-content">
                        <ReportsPage hideHeader />
                    </TabsContent>
                )}
            </Tabs>
        </div>
    );
}
