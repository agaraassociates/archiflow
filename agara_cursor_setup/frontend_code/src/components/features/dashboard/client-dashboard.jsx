"use client";

import { memo } from "react";
import { Link } from "react-router-dom";
import { Badge } from "@/components/common/Badge";
import { cx, formatCurrency, getInitials } from "@/lib/utils";
import {
  FolderKanban,
  TrendingUp,
  Receipt,
  IndianRupee,
  HardHat,
  FileText,
  MessageSquare,
  ArrowRight,
  Bell,
  ShieldCheck,
  CircleDot,
  Clock,
  Calendar,
  User,
  Mail,
  Building2,
  Phone,
  MapPin,
  AlertTriangle,
} from "lucide-react";
import { format, parseISO, isToday, isTomorrow } from "date-fns";
import "@/assets/styles/components/ClientDashboard.scss";

/**
 * Formats an alert due date into a human-readable client label.
 */
function formatDueLabel(dueAt) {
  if (!dueAt) return null;
  try {
    const date = parseISO(dueAt);
    if (isToday(date)) return `Today · ${format(date, "h:mm a")}`;
    if (isTomorrow(date)) return `Tomorrow · ${format(date, "h:mm a")}`;
    return format(date, "MMM d, yyyy");
  } catch {
    return dueAt;
  }
}

/**
 * Returns icon and CSS modifier for client-safe alert types.
 */
function getAlertMeta(type) {
  switch (type) {
    case "deadline":
      return { icon: Clock, modifier: "deadline", label: "Deadline" };
    case "payment":
      return { icon: IndianRupee, modifier: "payment", label: "Payment Due" };
    case "project_status":
      return { icon: CircleDot, modifier: "project_status", label: "Status Update" };
    case "site_visit":
      return { icon: HardHat, modifier: "site_visit", label: "Site Visit" };
    case "calendar":
      return { icon: Calendar, modifier: "calendar", label: "Meeting" };
    default:
      return { icon: Bell, modifier: "default", label: "Update" };
  }
}

/**
 * Exactly 5 approved Client Quick Actions.
 * Directs clients ONLY to client-approved routes.
 */
const CLIENT_QUICK_ACTIONS = [
  {
    label: "My Projects",
    href: "/app/projects",
    icon: FolderKanban,
    description: "View ongoing and completed projects",
  },
  {
    label: "Track Progress",
    href: "/site-progress",
    icon: HardHat,
    description: "Check site milestones, logs, and timeline updates",
  },
  {
    label: "Documents & Photos",
    href: "/documents",
    icon: FileText,
    description: "Access approved drawings, specs, and site media",
  },
  {
    label: "Invoices & Payments",
    href: "/finance",
    icon: IndianRupee,
    description: "Review billing statements, receipts, and dues",
  },
  {
    label: "Queries & Communication",
    href: "/client/queries",
    icon: MessageSquare,
    description: "Ask questions and communicate with the studio",
  },
];

export const ClientDashboard = memo(function ClientDashboard({
  data,
  alerts = [],
  onRetry,
}) {
  const user = data?.user ?? {};
  const kpis = data?.kpis ?? {
    totalProjects: 0,
    activeProjects: 0,
    completedProjects: 0,
    executionPercent: 0,
    pendingInvoiceCount: 0,
    outstandingInvoiceBalance: 0,
  };
  const activeAlerts = alerts.length > 0 ? alerts : (data?.businessAlerts ?? []);
  const companyName = user.companyName || user.client?.companyName || "";
  const clientName = user.name || "Client";
  const firstName = user.firstName || clientName.split(/\s+/)[0];

  return (
    <div className="client-dashboard">
      {/* Offline Warning Banner */}
      {data?.isOffline && (
        <div className="client-dashboard__offline-banner">
          <div className="client-dashboard__offline-banner-left">
            <AlertTriangle className="h-4 w-4" />
            <span>{data.offlineMessage || "Offline mode — unable to reach server. Please retry."}</span>
          </div>
          {onRetry && (
            <button
              type="button"
              onClick={onRetry}
              className="client-dashboard__offline-banner-btn"
            >
              Retry
            </button>
          )}
        </div>
      )}

      {/* 1. Welcome Section */}
      <section className="client-dashboard__welcome-card" aria-label="Client Welcome">
        <div className="client-dashboard__welcome-header">
          <div className="client-dashboard__welcome-info">
            <p className="client-dashboard__welcome-tag">
              ArchiFlow Client Portal{companyName ? ` · ${companyName}` : ""}
            </p>
            <h1 className="client-dashboard__welcome-title">
              Welcome, {firstName}
            </h1>
            <p className="client-dashboard__welcome-desc">
              Track your project milestones, review site execution progress, inspect approved project
              documents, and monitor your invoices in one unified portal.
            </p>
          </div>

          <div className="client-dashboard__welcome-badges">
            <div className="client-dashboard__pill">
              <FolderKanban className="h-4 w-4 text-primary" />
              <span>{kpis.activeProjects} Active {kpis.activeProjects === 1 ? "Project" : "Projects"}</span>
            </div>
            <Badge variant="outline" className="px-3 py-1 font-medium">
              Verified Client Account
            </Badge>
          </div>
        </div>
      </section>

      {/* 2. Client KPI Cards */}
      <section className="client-dashboard__kpis" aria-label="Client KPIs">
        {/* Active Projects */}
        <div className="client-dashboard__kpi-card">
          <div className="client-dashboard__kpi-top">
            <span className="client-dashboard__kpi-label">Active Projects</span>
            <div className="client-dashboard__kpi-icon-wrap client-dashboard__kpi-icon-wrap--info">
              <FolderKanban className="h-4 w-4" />
            </div>
          </div>
          <p className="client-dashboard__kpi-value">{kpis.activeProjects}</p>
          <p className="client-dashboard__kpi-subtext">
            {kpis.completedProjects} Completed · {kpis.totalProjects} Total
          </p>
        </div>

        {/* Execution Progress */}
        <div className="client-dashboard__kpi-card">
          <div className="client-dashboard__kpi-top">
            <span className="client-dashboard__kpi-label">Execution Progress</span>
            <div className="client-dashboard__kpi-icon-wrap client-dashboard__kpi-icon-wrap--success">
              <TrendingUp className="h-4 w-4" />
            </div>
          </div>
          <p className="client-dashboard__kpi-value">{kpis.executionPercent}%</p>
          <div className="client-dashboard__kpi-progress-bar">
            <div
              className="client-dashboard__kpi-progress-fill"
              style={{ width: `${Math.min(Math.max(kpis.executionPercent, 0), 100)}%` }}
            />
          </div>
          <p className="client-dashboard__kpi-subtext">Average site completion</p>
        </div>

        {/* Pending Invoices */}
        <div className="client-dashboard__kpi-card">
          <div className="client-dashboard__kpi-top">
            <span className="client-dashboard__kpi-label">Pending Invoices</span>
            <div className="client-dashboard__kpi-icon-wrap client-dashboard__kpi-icon-wrap--warning">
              <Receipt className="h-4 w-4" />
            </div>
          </div>
          <p className="client-dashboard__kpi-value">{kpis.pendingInvoiceCount}</p>
          <p className="client-dashboard__kpi-subtext">
            {kpis.pendingInvoiceCount === 1
              ? "1 invoice awaiting payment"
              : `${kpis.pendingInvoiceCount} invoices awaiting payment`}
          </p>
        </div>

        {/* Outstanding Balance */}
        <div className="client-dashboard__kpi-card">
          <div className="client-dashboard__kpi-top">
            <span className="client-dashboard__kpi-label">Outstanding Balance</span>
            <div className="client-dashboard__kpi-icon-wrap">
              <IndianRupee className="h-4 w-4" />
            </div>
          </div>
          <p className="client-dashboard__kpi-value">
            {formatCurrency(kpis.outstandingInvoiceBalance)}
          </p>
          <p className="client-dashboard__kpi-subtext">Total unpaid balance</p>
        </div>
      </section>

      {/* 3. Client Quick Actions (Exactly 5, no studio-only routes) */}
      <section aria-label="Client Quick Actions">
        <h2 className="client-dashboard__section-title">Quick Actions</h2>
        <div className="client-dashboard__quick-actions-grid">
          {CLIENT_QUICK_ACTIONS.map((action) => {
            const Icon = action.icon;
            return (
              <Link
                key={action.href}
                to={action.href}
                className="client-dashboard__quick-action-item"
              >
                <div className="client-dashboard__quick-action-header">
                  <div className="client-dashboard__quick-action-icon">
                    <Icon className="h-4 w-4" />
                  </div>
                  <ArrowRight className="client-dashboard__quick-action-arrow h-4 w-4" />
                </div>
                <div>
                  <p className="client-dashboard__quick-action-title">{action.label}</p>
                  <p className="client-dashboard__quick-action-desc">{action.description}</p>
                </div>
              </Link>
            );
          })}
        </div>
      </section>

      {/* 4. Bottom Grid: Client Alerts & Updates + Profile Section */}
      <div className="client-dashboard__bottom-grid">
        {/* Left: Client Alerts & Updates */}
        <section className="client-dashboard__alerts-card" aria-label="Project Updates and Alerts">
          <div className="client-dashboard__alerts-header">
            <div className="flex items-center gap-2">
              <Bell className="h-4 w-4 text-primary" />
              <h2 className="text-sm font-semibold text-heading">Project Updates & Alerts</h2>
            </div>
            {activeAlerts.length > 0 && (
              <Badge variant="secondary" className="text-xs">
                {activeAlerts.length} Active
              </Badge>
            )}
          </div>

          {activeAlerts.length === 0 ? (
            <div className="client-dashboard__alert-empty">
              <ShieldCheck className="client-dashboard__alert-empty-icon" />
              <p className="client-dashboard__alert-empty-title">All projects are on schedule</p>
              <p className="client-dashboard__alert-empty-desc">
                No urgent alerts or pending actions for your projects at this time.
              </p>
            </div>
          ) : (
            <div className="client-dashboard__alerts-list">
              {activeAlerts.map((alert) => {
                const meta = getAlertMeta(alert.type);
                const Icon = meta.icon;
                const dueLabel = formatDueLabel(alert.dueAt);

                return (
                  <Link
                    key={alert.id || alert.title}
                    to={alert.href || "/app/projects"}
                    className="client-dashboard__alert-item"
                  >
                    <div
                      className={cx(
                        "client-dashboard__alert-icon-wrap",
                        `client-dashboard__alert-icon-wrap--${meta.modifier}`
                      )}
                    >
                      <Icon className="h-4 w-4" />
                    </div>
                    <div className="client-dashboard__alert-content">
                      <div className="client-dashboard__alert-row">
                        <p className="client-dashboard__alert-title">{alert.title}</p>
                        <Badge variant="outline" className="text-[10px] uppercase font-semibold">
                          {meta.label}
                        </Badge>
                      </div>
                      {alert.description && (
                        <p className="client-dashboard__alert-desc">{alert.description}</p>
                      )}
                      <div className="client-dashboard__alert-footer">
                        {alert.projectName && (
                          <span className="font-medium text-foreground">
                            {alert.projectName}
                          </span>
                        )}
                        {dueLabel && (
                          <>
                            <span>•</span>
                            <span>{dueLabel}</span>
                          </>
                        )}
                      </div>
                    </div>
                  </Link>
                );
              })}
            </div>
          )}
        </section>

        {/* Right: Authenticated Client Profile (Zero founder photo/persona) */}
        <section className="client-dashboard__profile-card" aria-label="Client Account Profile">
          <div className="client-dashboard__profile-header">
            <div className="flex items-center gap-2">
              <User className="h-4 w-4 text-primary" />
              <h2 className="text-sm font-semibold text-heading">Client Account</h2>
            </div>
            <Badge variant="outline" className="text-xs">
              Portal Access
            </Badge>
          </div>

          <div className="client-dashboard__profile-user">
            <div className="client-dashboard__profile-avatar">
              {getInitials(user.name || "Client")}
            </div>
            <div className="client-dashboard__profile-meta">
              <p className="client-dashboard__profile-name">{user.name || "Client Portal User"}</p>
              <p className="client-dashboard__profile-company">
                {companyName || "Client Account"}
              </p>
            </div>
          </div>

          <div className="client-dashboard__profile-rows">
            <div className="client-dashboard__profile-row">
              <Mail className="h-3.5 w-3.5" />
              <span className="truncate">{user.email || "—"}</span>
            </div>
            {user.phone && (
              <div className="client-dashboard__profile-row">
                <Phone className="h-3.5 w-3.5" />
                <span>{user.phone}</span>
              </div>
            )}
            {user.city && (
              <div className="client-dashboard__profile-row">
                <MapPin className="h-3.5 w-3.5" />
                <span>{user.city}</span>
              </div>
            )}
            <div className="client-dashboard__profile-row">
              <Building2 className="h-3.5 w-3.5" />
              <span>{companyName || "Individual Client"}</span>
            </div>

            <p className="client-dashboard__profile-notice">
              Your account permissions and project assignments are managed by ArchiFlow studio
              administrators.
            </p>
          </div>

          <Link to="/settings" className="client-dashboard__profile-link">
            <span>View Full Profile</span>
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </section>
      </div>
    </div>
  );
});
