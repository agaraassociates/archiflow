import { Badge } from "@/components/common/Badge";
import {
  PROJECT_STATUS_LABELS,
  QUOTATION_STATUS_LABELS,
  QUERY_STATUS_LABELS,
} from "@/lib/constants";
import "@/assets/styles/components/StatusChip.scss";

const statusVariants = {
  // Backend ProjectStatus contract (Agara/apps/projects/constants.py)
  planning: "outline",
  in_progress: "default",
  on_hold: "warning",
  completed: "success",
  cancelled: "destructive",

  // Legacy mockup project keys
  active: "default",
  concept: "outline",
  design_dev: "default",
  execution: "secondary",
  handover: "warning",

  // Quotation status contract (Agara/apps/quotations/constants.py)
  draft: "outline",
  sent: "default",
  approved: "success",
  rejected: "destructive",

  // Client Query status contract (Agara/apps/projects/constants.py)
  open: "default",
  resolved: "success",
  closed: "secondary",
};

export function StatusChip({ status, type = "project", className, ...props }) {
  const labels =
    type === "quotation"
      ? QUOTATION_STATUS_LABELS
      : type === "query"
      ? QUERY_STATUS_LABELS
      : PROJECT_STATUS_LABELS;
  const normalizedKey = status ? String(status).toLowerCase().replace(/-/g, "_") : "";
  const rootClassName = ["status-chip", className].filter(Boolean).join(" ");

  const label =
    labels[status] ||
    labels[normalizedKey] ||
    (status ? String(status) : (type === "project" ? "Planning" : "—"));
  const variant = statusVariants[status] || statusVariants[normalizedKey] || "outline";

  return (
    <Badge variant={variant} className={rootClassName} {...props}>
      {label}
    </Badge>
  );
}
