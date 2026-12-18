"use client";
import { useState } from "react";
import { Link } from "react-router-dom";
import { Badge } from "@/components/common/Badge";
import { GlassCard } from "@/components/ui/glass-card";
import { Calendar, Clock, AlertTriangle, ChevronRight, FileCheck, HardHat, IndianRupee, CircleDot, } from "lucide-react";
import { cx } from "@/lib/utils";
import { format, parseISO, isToday, isTomorrow } from "date-fns";
import "@/assets/styles/components/ProjectAlertsPanel.scss";

const alertTypeStyles = {
  deadline: {
    label: "Deadline",
    short: "Due",
    icon: Clock,
  },
  approval: {
    label: "Approval",
    short: "Approve",
    icon: FileCheck,
  },
  site_visit: {
    label: "Site Visit",
    short: "Site",
    icon: HardHat,
  },
  project_status: {
    label: "Status",
    short: "Status",
    icon: CircleDot,
  },
  payment: {
    label: "Payment",
    short: "Pay",
    icon: IndianRupee,
  },
  calendar: {
    label: "Calendar",
    short: "Meet",
    icon: Calendar,
  },
};

const filterTypes = [
  { id: "urgent", label: "Urgent" },
  { id: "deadline", label: "Due" },
  { id: "approval", label: "Approve" },
  { id: "site_visit", label: "Site" },
];

function formatDueLabel(dueAt) {
  const date = parseISO(dueAt);
  if (isToday(date))
    return `Today · ${format(date, "h:mm a")}`;
  if (isTomorrow(date))
    return `Tomorrow · ${format(date, "h:mm a")}`;
  return format(date, "MMM d · h:mm a");
}

function matchesFilter(alert, filter) {
  if (filter === "urgent") {
    return alert.severity === "critical";
  }
  if (filter === "deadline") {
    return alert.type === "deadline" || alert.type === "calendar";
  }
  return alert.type === filter;
}

function countForFilter(alerts, filter) {
  if (filter === "all") {
    return alerts.length;
  }
  return alerts.filter((alert) => matchesFilter(alert, filter)).length;
}

function AlertItem({ alert }) {
  const style = alertTypeStyles[alert.type];

  if (!style) {
    console.warn("Unknown alert type:", alert.type);
    return null;
  }

  const Icon = style.icon;

  const row = (
    <div
      className={cx(
        "project-alerts-panel__row",
        `project-alerts-panel__row--${alert.type}`,
        alert.href && "project-alerts-panel__row--clickable",
        alert.severity === "critical" &&
        "project-alerts-panel__row--critical"
      )}
    >
      <span
        className={cx(
          "project-alerts-panel__accent-bar",
          `project-alerts-panel__accent-bar--${alert.type}`
        )}
      />

      <div
        className={cx(
          "project-alerts-panel__icon-box",
          `project-alerts-panel__icon-box--${alert.type}`
        )}
      >
        <Icon className="project-alerts-panel__icon" strokeWidth={1.5} />
      </div>

      <div className="project-alerts-panel__body">
        <div className="project-alerts-panel__body-top">
          <p className="project-alerts-panel__alert-title">
            {alert.title}
          </p>

          <div className="project-alerts-panel__due-wrap">
            {alert.severity === "critical" && (
              <AlertTriangle
                className="project-alerts-panel__critical-icon"
                strokeWidth={1.5}
              />
            )}

            <span className="project-alerts-panel__due-label">
              {formatDueLabel(alert.dueAt)}
            </span>
          </div>
        </div>

        <div className="project-alerts-panel__meta">
          <span className="project-alerts-panel__project-name">
            {alert.projectName}
          </span>

          <Badge
            variant="outline"
            className={cx(
              "project-alerts-panel__type-badge",
              `project-alerts-panel__type-badge--${alert.type}`
            )}
          >
            {style.label}
          </Badge>
        </div>

        {alert.description && (
          <p className="project-alerts-panel__description">
            {alert.description}
          </p>
        )}
      </div>

      {alert.href && (
        <ChevronRight
          className="project-alerts-panel__chevron"
          strokeWidth={1.5}
        />
      )}
    </div>
  );

  return alert.href ? (
    <Link
      to={alert.href}
      className="project-alerts-panel__link"
    >
      {row}
    </Link>
  ) : (
    row
  );
}

export function ProjectAlertsPanel({ alerts, loading = false, error = null, className }) {
  const [filter, setFilter] = useState("all");
  const urgentCount = alerts.filter((alert) => alert.severity === "critical").length;
  const todayDeadlines = alerts.filter((alert) => alert.type === "deadline" && isToday(parseISO(alert.dueAt)));
  const filtered = filter === "all" ? alerts : alerts.filter((alert) => matchesFilter(alert, filter));
  const filters = [
    { id: "all", label: "All", count: countForFilter(alerts, "all") },
    ...filterTypes.map((item) => ({
      id: item.id,
      label: item.label,
      count: countForFilter(alerts, item.id),
    })),
  ];

  const subtitle = loading
    ? "Loading business alerts..."
    : error
      ? "Unable to load live alerts"
      : todayDeadlines.length > 0
        ? `${todayDeadlines.length} deadline${todayDeadlines.length > 1 ? "s" : ""} today · ${alerts.length} total`
        : alerts.length > 0
          ? `${alerts.length} active alerts across portfolio`
          : "No active alerts across portfolio";

  return (<GlassCard className={cx("project-alerts-panel", className)}>
    <div className="project-alerts-panel__header">
      <div className="project-alerts-panel__header-text">
        <h2 className="project-alerts-panel__title">Business Alerts</h2>
        <p className="project-alerts-panel__subtitle">{subtitle}</p>
      </div>
      {!loading && !error && urgentCount > 0 && (<Badge className="project-alerts-panel__urgent-badge">
        {urgentCount} urgent
      </Badge>)}
    </div>

    <div className="project-alerts-panel__filters">
      {filters.map((f) => {
        const isActive = filter === f.id;
        return (<button key={f.id} type="button" onClick={() => setFilter(f.id)} disabled={loading || Boolean(error)} className={cx("project-alerts-panel__filter", isActive && f.id === "all" && "project-alerts-panel__filter--active-all", isActive && f.id !== "all" && `project-alerts-panel__filter--active-${f.id}`)}>
          {f.label}
          <span className="project-alerts-panel__filter-count">({f.count})</span>
        </button>);
      })}
    </div>

    <div className="project-alerts-panel__list-wrap">
      <div className="project-alerts-panel__list">
        {loading ? (<p className="project-alerts-panel__status">Loading business alerts...</p>) : error ? (<p className="project-alerts-panel__error">{error}</p>) : filtered.length > 0 ? (filtered.map((alert) => <AlertItem key={alert.id} alert={alert} />)) : (<p className="project-alerts-panel__empty">No alerts in this category</p>)}
      </div>
    </div>
  </GlassCard>);
}
