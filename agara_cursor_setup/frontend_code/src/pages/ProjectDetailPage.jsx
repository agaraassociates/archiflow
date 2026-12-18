import { useEffect, useState, useCallback, useMemo } from "react";
import { Link, Navigate, useParams, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import {
  ArrowLeft,
  ArrowRight,
  BriefcaseBusiness,
  Calendar,
  CheckCircle2,
  Clock3,
  ExternalLink,
  FileCheck2,
  FolderKanban,
  HardHat,
  Layers3,
  MapPin,
  MoreHorizontal,
  NotebookPen,
  Package2,
  PencilLine,
  ReceiptText,
  TrendingUp,
  UploadCloud,
  Coins,
} from "lucide-react";
import { getBoqsByProjectId, getProjectById, getProjectMilestones, getProjectDesigns, mapApiProject, updateProject, getProjectFinanceSummary } from "@/lib/api";
import { PageHeader } from "@/components/templates/page-header";
import { StatusChip } from "@/components/atoms/status-chip";
import { ProgressRing } from "@/components/atoms/progress-ring";
import { ConstructionDetailsPanel } from "@/components/organisms/construction-details-panel";
import { EditProjectDialog } from "@/components/organisms/edit-project-dialog";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/common/Card";
import { Button } from "@/components/common/Button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Progress } from "@/components/ui/progress";
import { Badge } from "@/components/common/Badge";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { SERVICE_TYPE_LABELS } from "@/lib/constants/onboarding";
import { formatCurrency } from "@/lib/utils";
import { getAuthUser, hasPermission, isClientUser } from "@/lib/auth/session";
import { completeProjectRecord } from "@/services/projectsService";
import { fetchQuotationsForProject } from "@/services/quotationsService";
import { ProjectMaterialsTab, ProjectPaymentsTab, ProjectDocumentsTab, ProjectActivityTab, ProjectQueriesTab } from "@/components/organisms/project-tab-panels";
import { ProjectProgressTracking } from "@/components/organisms/project-progress-tracking";
import { fetchProjectProgress, updateProjectProgress } from "@/services/siteProgressService";
import { DrawingUploadDialog } from "@/components/organisms/drawing-upload-dialog";
import "@/assets/styles/pages/ProjectDetailPage.scss";

const STAFF_TAB_ITEMS = [
  "Overview", "Planning", "Requirements", "Design Files", "BOQ", "Materials", "Quotation",
  "Payments", "Progress Tracking", "Documents", "Activity", "Queries",
];

const CLIENT_TAB_ITEMS = [
  "Overview", "Design Files", "Payments", "Progress Tracking", "Documents", "Queries",
];

const CLIENT_RESTRICTED_TABS = new Set([
  "planning",
  "requirements",
  "boq",
  "materials",
  "quotation",
  "activity",
]);

const TAB_ITEMS = STAFF_TAB_ITEMS;

const MILESTONE_DOT_CLASS = {
  completed: "project-detail-page__milestone-dot--completed",
  in_progress: "project-detail-page__milestone-dot--in-progress",
  delayed: "project-detail-page__milestone-dot--delayed",
  upcoming: "project-detail-page__milestone-dot--pending",
  pending: "project-detail-page__milestone-dot--pending",
};

function getMilestoneBadgeVariant(status) {
  const s = String(status || "").toLowerCase().replace(/[- ]/g, "_");
  if (s === "completed") return "success";
  if (s === "in_progress") return "info";
  if (s === "delayed") return "destructive";
  if (s === "on_hold") return "warning";
  return "outline";
}

function formatDate(dateValue) {
  if (!dateValue) return "—";
  const date = new Date(dateValue);
  if (Number.isNaN(date.getTime())) return dateValue;
  return new Intl.DateTimeFormat("en", {
    day: "numeric",
    month: "short",
    year: "numeric",
  }).format(date);
}

function toTitleCase(value) {
  if (!value) return "—";
  return String(value)
    .replace(/[_-]+/g, " ")
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

function getTabValue(label) {
  return label.toLowerCase().replace(/\s+/g, "-");
}

function getDesignAssetUrl(design) {
  const url = design?.secureUrl || design?.fileUrl || "";
  if (!url || typeof url !== "string") return null;
  const trimmed = url.trim();
  if (trimmed.startsWith("https://") || trimmed.startsWith("http://") || trimmed.startsWith("/")) {
    return trimmed;
  }
  return null;
}

const DEFAULT_SCHEDULE_PHASES = [
  { id: "planning", name: "Planning" },
  { id: "site-preparation", name: "Site Preparation" },
  { id: "foundation", name: "Foundation" },
  { id: "columns-plinth", name: "Columns & Plinth" },
  { id: "roof-slab", name: "Roof Slab" },
  { id: "brick-work", name: "Brick Work" },
  { id: "plumbing-electrical", name: "Plumbing & Electrical" },
  { id: "plastering", name: "Plastering" },
  { id: "flooring", name: "Flooring" },
  { id: "painting", name: "Painting" },
  { id: "fixtures-finishing", name: "Fixtures & Finishing" },
  { id: "final-handover", name: "Final Handover" },
];

function buildConstructionSchedule(project) {
  return DEFAULT_SCHEDULE_PHASES.map(({ id, name }) => ({
    id,
    name,
    plannedStartDate: "",
    plannedEndDate: "",
    status: project?.status === "in_progress" ? "in_progress" : "planned",
  }));
}

function parseDate(value) {
  if (!value) return null;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? null : date;
}

function calculateDuration(start, end) {
  const startDate = parseDate(start);
  const endDate = parseDate(end);
  if (!startDate || !endDate) return "—";
  const diff = Math.ceil((endDate - startDate) / (1000 * 60 * 60 * 24)) + 1;
  if (diff < 0) return "Invalid";
  return diff === 1 ? "1 day" : `${diff} days`;
}

function getProjectDuration(start, end) {
  const startDate = parseDate(start);
  const endDate = parseDate(end);
  if (!startDate || !endDate) return "—";
  const months = Math.max(1, Math.round((endDate - startDate) / (1000 * 60 * 60 * 24 * 30)));
  return `${months} months`;
}

function getCurrentSchedulePhase(schedule) {
  const inProgress = schedule.find((item) => item.status === "in_progress");
  if (inProgress) return inProgress.name;
  const nextPlanned = schedule.find((item) => item.status === "planned");
  return nextPlanned ? nextPlanned.name : "Final Handover";
}

function countPhaseStatuses(schedule) {
  return schedule.reduce(
    (acc, item) => {
      if (item.status === "completed") acc.completed += 1;
      else if (item.status === "in_progress") acc.inProgress += 1;
      else acc.pending += 1;
      return acc;
    },
    { completed: 0, inProgress: 0, pending: 0 }
  );
}

export function ProjectDetailPage() {
  const { id } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const urlTab = searchParams.get("tab");
  const authUser = getAuthUser();
  const isClient = isClientUser(authUser);
  const canCompleteProjects = !isClient;
  const canViewDesigns = isClient || hasPermission(authUser, "designs.view");
  const canUploadDesigns = !isClient && hasPermission(authUser, "designs.upload");
  const canViewFinance = isClient || hasPermission(authUser, "finance.view");
  const canViewBoq = !isClient && hasPermission(authUser, "boq.view");
  const canViewQuotations = !isClient && hasPermission(authUser, "quotations.view");
  const visibleTabs = useMemo(() => {
    if (isClient) return CLIENT_TAB_ITEMS;
    return STAFF_TAB_ITEMS.filter((t) => {
      if (t === "Payments" && !canViewFinance) return false;
      if (t === "BOQ" && !canViewBoq) return false;
      if (t === "Quotation" && !canViewQuotations) return false;
      return true;
    });
  }, [isClient, canViewFinance, canViewBoq, canViewQuotations]);

  const isTabRestricted = useCallback(
    (tabKey) => {
      if (isClient && CLIENT_RESTRICTED_TABS.has(tabKey)) return true;
      if (!canViewFinance && tabKey === "payments") return true;
      if (!canViewBoq && tabKey === "boq") return true;
      if (!canViewQuotations && tabKey === "quotation") return true;
      return false;
    },
    [isClient, canViewFinance, canViewBoq, canViewQuotations],
  );

  const initialActiveTab = useMemo(() => {
    const raw = (urlTab || "overview").toLowerCase();
    if (isTabRestricted(raw)) {
      return "overview";
    }
    return raw;
  }, [urlTab, isTabRestricted]);

  const [activeTab, setActiveTab] = useState(initialActiveTab);

  useEffect(() => {
    const targetTab = (urlTab || "overview").toLowerCase();
    if (isTabRestricted(targetTab)) {
      setActiveTab("overview");
      setSearchParams((prev) => {
        const next = new URLSearchParams(prev);
        next.set("tab", "overview");
        return next;
      }, { replace: true });
    } else if (urlTab && urlTab.toLowerCase() !== activeTab) {
      setActiveTab(urlTab.toLowerCase());
    }
  }, [urlTab, activeTab, isTabRestricted, setSearchParams]);

  const handleTabChange = (newTab) => {
    const safeTab = isTabRestricted(newTab) ? "overview" : newTab;
    setActiveTab(safeTab);
    setSearchParams((prev) => {
      const next = new URLSearchParams(prev);
      next.set("tab", safeTab);
      return next;
    }, { replace: true });
  };
  const [project, setProject] = useState(null);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [error, setError] = useState(null);
  const [projectStatus, setProjectStatus] = useState("planning");
  const [completeConfirmOpen, setCompleteConfirmOpen] = useState(false);
  const [editDialogOpen, setEditDialogOpen] = useState(false);
  const [completing, setCompleting] = useState(false);
  const [schedule, setSchedule] = useState([]);
  const [planningNotes, setPlanningNotes] = useState("");
  const [projectMilestones, setProjectMilestones] = useState([]);
  const [milestonesLoading, setMilestonesLoading] = useState(true);
  const [projectBOQs, setProjectBOQs] = useState([]);
  const [boqsLoading, setBoqsLoading] = useState(false);
  const [boqsError, setBoqsError] = useState(null);
  const [projectDrawings, setProjectDrawings] = useState([]);
  const [drawingsLoading, setDrawingsLoading] = useState(false);
  const [isUploadDialogOpen, setIsUploadDialogOpen] = useState(false);
  const [projectFinanceSummary, setProjectFinanceSummary] = useState(null);
  const [projectProgressData, setProjectProgressData] = useState(null);
  const [progressLoading, setProgressLoading] = useState(true);
  const [projectQuotes, setProjectQuotes] = useState([]);
  const [quotesLoading, setQuotesLoading] = useState(false);
  const [quotesError, setQuotesError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    setNotFound(false);

    getProjectById(id)
      .then((data) => {
        if (cancelled) return;
        const mapped = mapApiProject(data);
        if (!mapped) {
          setNotFound(true);
          setLoading(false);
          return;
        }
        setProject(mapped);
        setProjectStatus(mapped.status || "planning");
        setSchedule(buildConstructionSchedule(mapped));
        setLoading(false);
      })
      .catch((err) => {
        if (cancelled) return;
        if (err?.status === 404 || err?.message?.toLowerCase().includes("not found")) {
          setNotFound(true);
        } else {
          setError(err?.message || "Failed to load project details.");
        }
        setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [id]);

  useEffect(() => {
    let cancelled = false;
    setMilestonesLoading(true);

    getProjectMilestones(id)
      .then((data) => {
        if (!cancelled) {
          setProjectMilestones(Array.isArray(data) ? data : []);
          setMilestonesLoading(false);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          console.error("Failed to load project milestones from API", err);
          setProjectMilestones([]);
          setMilestonesLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [id]);

  useEffect(() => {
    let cancelled = false;
    setProgressLoading(true);

    fetchProjectProgress(id)
      .then((data) => {
        if (!cancelled) {
          setProjectProgressData(data);
          setProgressLoading(false);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          console.error("Failed to load project progress from API", err);
          setProjectProgressData(null);
          setProgressLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [id]);

  const loadProjectBoqs = useCallback(() => {
    if (isClient || !canViewBoq) {
      setBoqsLoading(false);
      setProjectBOQs([]);
      setBoqsError(null);
      return () => {};
    }
    let cancelled = false;
    setBoqsLoading(true);
    setBoqsError(null);

    getBoqsByProjectId(id)
      .then((data) => {
        if (!cancelled) {
          setProjectBOQs(Array.isArray(data) ? data : []);
          setBoqsLoading(false);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          console.error("Failed to load project BOQs from API", err);
          setBoqsError(err?.message || "Failed to load BOQ");
          setProjectBOQs([]);
          setBoqsLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [id, isClient, canViewBoq]);

  useEffect(() => {
    return loadProjectBoqs();
  }, [loadProjectBoqs]);

  const reloadDrawings = useCallback(() => {
    if (!id) return;
    if (!canViewDesigns) {
      setProjectDrawings([]);
      setDrawingsLoading(false);
      return;
    }
    setDrawingsLoading(true);
    getProjectDesigns(id)
      .then((data) => {
        setProjectDrawings(Array.isArray(data) ? data : []);
      })
      .catch((err) => {
        console.error("Failed to reload project designs from API", err);
        setProjectDrawings([]);
      })
      .finally(() => {
        setDrawingsLoading(false);
      });
  }, [id, canViewDesigns]);

  useEffect(() => {
    reloadDrawings();
  }, [reloadDrawings]);

  const reloadFinanceSummary = useCallback(() => {
    if (!id || !canViewFinance) return Promise.resolve();
    return getProjectFinanceSummary(id)
      .then((data) => {
        setProjectFinanceSummary(data || null);
      })
      .catch(() => {
        // Keep prior summary state if transient refresh fails
      });
  }, [id, canViewFinance]);

  useEffect(() => {
    if (!canViewFinance) {
      setProjectFinanceSummary(null);
      return () => {};
    }
    let cancelled = false;
    getProjectFinanceSummary(id)
      .then((data) => {
        if (!cancelled && data) {
          setProjectFinanceSummary(data);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setProjectFinanceSummary(null);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [id, canViewFinance]);

  const loadProjectQuotations = useCallback(() => {
    if (isClient || !canViewQuotations) {
      setQuotesLoading(false);
      setProjectQuotes([]);
      setQuotesError(null);
      return () => {};
    }
    let cancelled = false;
    setQuotesLoading(true);
    setQuotesError(null);

    fetchQuotationsForProject(id)
      .then((data) => {
        if (!cancelled) {
          setProjectQuotes(Array.isArray(data) ? data : []);
          setQuotesLoading(false);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          console.error("Failed to load project quotations from API", err);
          setQuotesError(err?.message || "Failed to load quotations");
          setProjectQuotes([]);
          setQuotesLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [id, isClient, canViewQuotations]);

  useEffect(() => {
    return loadProjectQuotations();
  }, [loadProjectQuotations]);

  const projectMaterials = useMemo(() => {
    if (Array.isArray(project?.materials) && project.materials.length > 0) {
      return project.materials;
    }

    if (!Array.isArray(projectBOQs) || projectBOQs.length === 0) {
      return [];
    }

    const seenItemIds = new Set();
    const items = [];

    for (const boq of projectBOQs) {
      if (!Array.isArray(boq?.items)) continue;
      for (const item of boq.items) {
        if (!item) continue;
        if (item.id != null) {
          if (seenItemIds.has(item.id)) continue;
          seenItemIds.add(item.id);
        }

        const name = item.item || item.material?.name || "Unnamed Material";
        const sku = item.sku || (item.materialId ? `MAT-${String(item.materialId).padStart(4, "0")}` : (item.material?.sku || ""));
        const unit = item.unit || item.material?.unit || "unit";
        const quantity = Number(item.quantity ?? 0);
        const rate = Number(item.rate ?? item.material?.rate ?? item.material?.currentPrice ?? 0);
        const amount = Number(item.amount ?? item.total ?? (quantity * rate));
        const category = item.categoryName || item.material?.category?.name || item.material?.category || "General";
        const categoryId = item.categoryId ?? item.material?.categoryId ?? item.material?.category?.id;
        const brand = item.material?.brand || item.material?.manufacturer;
        const supplier = item.material?.supplier;

        items.push({
          id: item.id,
          name,
          sku,
          unit,
          requiredQuantity: quantity,
          quantity,
          unitRate: rate,
          currentPrice: rate,
          estimatedCost: amount,
          category,
          categoryId,
          ...(brand ? { brand } : {}),
          ...(supplier ? { supplier } : {}),
          ...(item.purchasedQuantity != null ? { purchasedQuantity: item.purchasedQuantity } : {}),
          ...(item.consumedQuantity != null ? { consumedQuantity: item.consumedQuantity } : {}),
          ...(item.approvedQuantity != null ? { approvedQuantity: item.approvedQuantity } : {}),
        });
      }
    }

    return items;
  }, [project?.materials, projectBOQs]);

  if (loading) {
    return (
      <div className="project-detail-page">
        <Link to="/app/projects" className="project-detail-page__back-link">
          <ArrowLeft /> Back to Projects
        </Link>
        <div style={{ padding: "3rem", textAlign: "center" }}>
          <p>Loading project details...</p>
        </div>
      </div>
    );
  }

  if (notFound) {
    return (
      <div className="project-detail-page" data-testid="project-not-found">
        <Link to="/app/projects" className="project-detail-page__back-link">
          <ArrowLeft /> Back to Projects
        </Link>
        <div className="project-detail-page__not-found-card" style={{ padding: "4rem 2rem", textAlign: "center", maxWidth: "600px", margin: "2rem auto" }}>
          <FolderKanban size={48} style={{ margin: "0 auto 1.25rem", color: "var(--color-muted-foreground, #64748b)", opacity: 0.7 }} />
          <h2 style={{ fontSize: "1.5rem", fontWeight: 700, marginBottom: "0.5rem" }}>Project Not Found</h2>
          <p style={{ color: "var(--color-muted-foreground, #64748b)", marginBottom: "1.5rem", lineHeight: 1.5 }}>
            The requested project could not be found, does not exist, or may have been deleted.
          </p>
          <Button variant="default" asChild>
            <Link to="/app/projects">
              <ArrowLeft size={16} style={{ marginRight: "0.5rem" }} />
              Return to Projects
            </Link>
          </Button>
        </div>
      </div>
    );
  }

  if (error || !project) {
    return (
      <div className="project-detail-page">
        <Link to="/app/projects" className="project-detail-page__back-link">
          <ArrowLeft /> Back to Projects
        </Link>
        <div style={{ padding: "3rem", textAlign: "center" }}>
          <p>{error || "Project could not be loaded."}</p>
        </div>
      </div>
    );
  }
  const projectBOQ = projectBOQs[0];
  const serviceLabels = (project.serviceTypes || []).map((service) => SERVICE_TYPE_LABELS[service] || toTitleCase(service));
  const projectCode =
    project.projectCode ||
    String(project.id ?? "").toUpperCase() ||
    "PRJ-001";
  const projectTypeLabel = toTitleCase(project.type || project.projectType || "Residential");
  const currentStage = project.currentStage || project.status || "planning";
  const projectProgress = projectProgressData?.progress != null
    ? Math.max(0, Math.min(100, projectProgressData.progress))
    : Math.max(0, Math.min(100, project.progress || 0));
  const completedMilestones = projectProgressData?.milestoneSummary?.completed != null
    ? projectProgressData.milestoneSummary.completed
    : projectMilestones.filter((item) => item.status === "completed").length;
  const pendingMilestones = projectProgressData?.milestoneSummary != null
    ? ((projectProgressData.milestoneSummary.upcoming || 0) + (projectProgressData.milestoneSummary.pending || 0))
    : projectMilestones.filter((item) => item.status === "upcoming" || item.status === "pending").length;
  const delayedMilestones = projectProgressData?.milestoneSummary?.delayed != null
    ? projectProgressData.milestoneSummary.delayed
    : projectMilestones.filter((item) => item.status === "delayed").length;
  const currentPhase = projectMilestones.find((item) => item.status === "in_progress")?.title || projectMilestones[0]?.title || "Planning";
  const upcomingMilestone = projectMilestones.find((item) => item.status === "upcoming") || projectMilestones.find((item) => item.status === "pending") || projectMilestones[0];
  const hasConstruction = (project.serviceTypes || []).includes("construction");
  const hasInterior = (project.serviceTypes || []).some((service) => ["interior_design", "interior_consultancy", "renovation"].includes(service));
  const constructionDetails = project.constructionDetails;
  const estimatedBuiltUpArea = constructionDetails?.builtUpArea || 0;
  const currentBuiltUpArea = estimatedBuiltUpArea ? Math.round(estimatedBuiltUpArea * (projectProgress / 100)) : 0;
  const roomsPlanned = project.roomsPlanned || (project.type === "residential" ? 8 : 6);
  const boqStatus = projectBOQ ? "Ready" : "Pending";
  const quotationStatus = projectQuotes.length > 0 ? "Issued" : "Pending";
  const projectStartDate = project.startDate || project.createdAt;
  const projectCompletionDate = project.expectedCompletion;
  const projectDuration = getProjectDuration(projectStartDate, projectCompletionDate);
  const schedulePhaseCount = schedule.length;
  const scheduleStatusCounts = countPhaseStatuses(schedule);
  const currentSchedulePhase = getCurrentSchedulePhase(schedule);

  const handleScheduleChange = (phaseId, patch) => {
    setSchedule((prev) => prev.map((item) => item.id === phaseId ? { ...item, ...patch } : item));
  };

  const handleSaveSchedule = () => {
    toast.info("Schedule changes are local only", {
      description: "Schedule edits are not saved to the server and will reset when leaving or refreshing this page.",
    });
  };

  const handleUpdateProjectProgress = async (newPercent) => {
    try {
      const res = await updateProjectProgress(id, newPercent);
      if (res && (res.progress != null || res.progress_percent != null)) {
        setProjectProgressData(res);
      } else {
        setProjectProgressData((prev) => ({
          ...(prev || {}),
          progress: newPercent,
          progressPercent: newPercent,
        }));
      }
      setProject((prev) => (prev ? { ...prev, progress: newPercent } : prev));
      return res;
    } catch (err) {
      console.error("Failed to update project progress", err);
      throw err;
    }
  };

  const handleStartProject = async () => {
    try {
      if (/^\d+$/.test(String(id))) {
        await updateProject(id, { status: "in_progress" });
      }
      setProjectStatus("in_progress");
      setSchedule((prev) => {
        const hasInProgress = prev.some((item) => item.status === "in_progress");
        if (hasInProgress) return prev;
        return prev.map((item, index) => (index === 0 ? { ...item, status: "in_progress" } : item));
      });
      toast.success("Project started", {
        description: "Project status changed to In Progress.",
      });
    } catch (err) {
      toast.error(err?.message || "Failed to update project status");
    }
  };

  const handleConfirmComplete = async () => {
    if (!project?.id || completing) return;
    setCompleting(true);
    try {
      await completeProjectRecord(project.id);
      toast.success(`Project "${project.name}" moved to Completed.`);
      setProjectStatus("completed");
      setProject((prev) => (prev ? { ...prev, status: "completed" } : prev));
      setCompleteConfirmOpen(false);
    } catch (err) {
      toast.error(err?.message || "Failed to mark project as completed.");
    } finally {
      setCompleting(false);
    }
  };

  const handleProjectUpdated = async (updatedData) => {
    try {
      const fresh = await getProjectById(id);
      const mapped = mapApiProject(fresh);
      if (mapped) {
        setProject(mapped);
        setProjectStatus(mapped.status || "planning");
        setSchedule(buildConstructionSchedule(mapped));
      }
    } catch (err) {
      console.error("Failed to re-fetch project after update", err);
      if (updatedData) {
        const mapped = mapApiProject(updatedData);
        if (mapped) {
          setProject(mapped);
          setProjectStatus(mapped.status || "planning");
        }
      }
    }
  };

  const overviewActionCards = [
    { label: "Continue Planning", icon: BriefcaseBusiness, tab: "design-files" },
    { label: "Update Progress", icon: TrendingUp, tab: "progress-tracking" },
    { label: "View BOQ", icon: ReceiptText, tab: "boq" },
    { label: "View Materials", icon: Package2, tab: "materials" },
    { label: "View Payments", icon: ReceiptText, tab: "payments" },
    { label: "Upload Documents", icon: FileCheck2, tab: "documents" },
    { label: "Add Project Note", icon: NotebookPen, tab: "overview" },
  ];

  return (
    <div className="project-detail-page">
      <Link to="/app/projects" className="project-detail-page__back-link">
        <ArrowLeft /> Back to Projects
      </Link>

      <PageHeader title={project.name} description={project.description}>
        <StatusChip status={projectStatus} />
        {!isClient && (
          <Button
            variant="outline"
            size="sm"
            className="project-detail-page__edit-btn"
            data-testid="edit-project-btn"
            onClick={() => setEditDialogOpen(true)}
          >
            <PencilLine className="w-4 h-4 mr-1.5" />
            Edit Project
          </Button>
        )}
        {canCompleteProjects && projectStatus !== "completed" && (
          <Button
            variant="outline"
            size="sm"
            className="project-detail-page__complete-btn"
            data-testid="complete-project-detail-btn"
            onClick={() => setCompleteConfirmOpen(true)}
            disabled={completing}
          >
            <CheckCircle2 className="w-4 h-4 mr-1.5 text-emerald-600" />
            Move to Completed
          </Button>
        )}
      </PageHeader>

      <div className="project-detail-page__meta-row">
        <span><MapPin />{project.location}, {project.city}</span>
        <span><Calendar />Due {project.expectedCompletion}</span>
        <span>{project.clientName}</span>
      </div>


      {project.constructionDetails && <ConstructionDetailsPanel details={project.constructionDetails} />}

      <Tabs value={activeTab} onValueChange={handleTabChange}>
        <TabsList className="project-detail-page__tabs-list">
          {visibleTabs.map((tab) => (
            <TabsTrigger key={tab} value={getTabValue(tab)} className="project-detail-page__tab-trigger">
              {tab}
            </TabsTrigger>
          ))}
        </TabsList>

        <TabsContent value="overview" className="project-detail-page__tab-panel project-detail-page__tab-panel--stack">




          <section className="project-detail-page__section project-detail-page__section--split">
            {canViewFinance && (
              <Card className="project-detail-page__summary-card" data-testid="project-financial-snapshot">
                <div className="project-detail-page__section-heading">
                  <div>
                    <p className="project-detail-page__section-kicker">Finance</p>
                    <h3 className="project-detail-page__section-title">Financial Snapshot</h3>
                  </div>
                  <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                    <Button variant="outline" size="sm" asChild data-testid="overview-finance-btn">
                      <Link to={`/finance?projectId=${encodeURIComponent(id)}`}>
                        <Coins size={13} style={{ marginRight: "0.375rem" }} />
                        Finance
                      </Link>
                    </Button>
                    <Button variant="outline" size="sm" onClick={() => setActiveTab("payments")}>View Payments</Button>
                  </div>
                </div>
                <div className="project-detail-page__metric-grid">
                  <div className="project-detail-page__metric-card">
                    <span className="project-detail-page__metric-label">Estimated Cost</span>
                    <strong>{formatCurrency(projectFinanceSummary?.invoiceTotal ? projectFinanceSummary.invoiceTotal : project.budget)}</strong>
                  </div>
                  <div className="project-detail-page__metric-card">
                    <span className="project-detail-page__metric-label">Amount Received</span>
                    <strong>{formatCurrency(projectFinanceSummary != null ? projectFinanceSummary.paidAmount : project.spent)}</strong>
                  </div>
                  <div className="project-detail-page__metric-card">
                    <span className="project-detail-page__metric-label">Pending Amount</span>
                    <strong>{formatCurrency(projectFinanceSummary != null ? projectFinanceSummary.outstandingAmount : Math.max(0, project.budget - project.spent))}</strong>
                  </div>
                  <div className="project-detail-page__metric-card">
                    <span className="project-detail-page__metric-label">Total Payments</span>
                    <strong>{projectFinanceSummary != null && projectFinanceSummary.paymentTotal > 0 ? formatCurrency(projectFinanceSummary.paymentTotal) : "—"}</strong>
                  </div>
                </div>
              </Card>
            )}

            <Card className="project-detail-page__summary-card project-detail-page__summary-card--accent">
              <div className="project-detail-page__section-heading">
                <div>
                  <p className="project-detail-page__section-kicker">Delivery Pulse</p>
                  <h3 className="project-detail-page__section-title">Progress Summary</h3>
                </div>
                <Button variant="outline" size="sm" onClick={() => setActiveTab("progress-tracking")}>View Progress Tracking</Button>
              </div>
              <div className="project-detail-page__progress-summary-grid">
                <div className="project-detail-page__progress-pill"><span>Current Phase</span><strong>{currentPhase}</strong></div>
                <div className="project-detail-page__progress-pill"><span>Upcoming Milestone</span><strong>{upcomingMilestone?.title || "—"}</strong></div>
                <div className="project-detail-page__progress-pill"><span>Completed Activities</span><strong>{completedMilestones}</strong></div>
                <div className="project-detail-page__progress-pill"><span>Pending Activities</span><strong>{pendingMilestones}</strong></div>
                <div className="project-detail-page__progress-pill"><span>Delayed Activities</span><strong>{delayedMilestones}</strong></div>
              </div>
            </Card>
          </section>






        </TabsContent>

        {!isClient && (
          <TabsContent value="planning" className="project-detail-page__tab-panel project-detail-page__tab-panel--stack">
          <section className="project-detail-page__section project-detail-page__section--split">
            <Card className="project-detail-page__timeline-card">
              <div className="project-detail-page__section-heading">
                <div>
                  <p className="project-detail-page__section-kicker">Project Timeline</p>
                  <h3 className="project-detail-page__section-title">Construction Project Schedule</h3>
                </div>
              </div>
              <div className="project-detail-page__timeline-grid">
                <div className="project-detail-page__timeline-metric">
                  <span>Project Start Date</span>
                  <strong>{formatDate(projectStartDate)}</strong>
                </div>
                <div className="project-detail-page__timeline-metric">
                  <span>Expected Completion</span>
                  <strong>{formatDate(projectCompletionDate)}</strong>
                </div>
                <div className="project-detail-page__timeline-metric">
                  <span>Total Duration</span>
                  <strong>{projectDuration}</strong>
                </div>
                <div className="project-detail-page__timeline-metric">
                  <span>Current Phase</span>
                  <strong>{currentSchedulePhase}</strong>
                </div>
                <div className="project-detail-page__timeline-metric">
                  <span>Project Status</span>
                  <strong>{toTitleCase(projectStatus)}</strong>
                </div>
              </div>
            </Card>

            <Card className="project-detail-page__summary-card project-detail-page__schedule-summary-card">
              <div className="project-detail-page__section-heading">
                <div>
                  <p className="project-detail-page__section-kicker">Schedule Summary</p>
                  <h3 className="project-detail-page__section-title">Phase KPIs</h3>
                </div>
              </div>
              <div className="project-detail-page__schedule-kpi-grid">
                <div className="project-detail-page__schedule-kpi-card">
                  <span>Total Phases</span>
                  <strong>{schedulePhaseCount}</strong>
                </div>
                <div className="project-detail-page__schedule-kpi-card">
                  <span>Completed Phases</span>
                  <strong>{scheduleStatusCounts.completed}</strong>
                </div>
                <div className="project-detail-page__schedule-kpi-card">
                  <span>In Progress Phases</span>
                  <strong>{scheduleStatusCounts.inProgress}</strong>
                </div>
                <div className="project-detail-page__schedule-kpi-card">
                  <span>Pending Phases</span>
                  <strong>{scheduleStatusCounts.pending}</strong>
                </div>
              </div>
            </Card>
          </section>

          <section className="project-detail-page__section" data-testid="project-milestones-section">
            <Card className="project-detail-page__timeline-card">
              <div className="project-detail-page__section-heading">
                <div>
                  <p className="project-detail-page__section-kicker">Project Milestones</p>
                  <h3 className="project-detail-page__section-title">Milestones Timeline</h3>
                </div>
                <Button variant="outline" size="sm" asChild>
                  <Link to={`/site-progress?projectId=${id}&tab=milestones`}>Manage in Site Progress</Link>
                </Button>
              </div>
              {milestonesLoading ? (
                <p className="project-detail-page__action-help">Loading milestones...</p>
              ) : projectMilestones.length === 0 ? (
                <p className="project-detail-page__action-help">No milestones configured yet for this project.</p>
              ) : (
                <div className="project-detail-page__timeline-content">
                  {projectMilestones.map((m) => {
                    const statusKey = String(m.status || "upcoming").toLowerCase().replace(/[- ]/g, "_");
                    const dotClass = MILESTONE_DOT_CLASS[statusKey] || "project-detail-page__milestone-dot--pending";
                    return (
                      <div key={m.id} className="project-detail-page__milestone" data-testid={`milestone-item-${m.id}`}>
                        <span className={`project-detail-page__milestone-dot ${dotClass}`} aria-hidden="true" />
                        <div className="project-detail-page__milestone-info">
                          <p className="project-detail-page__milestone-title">{m.title || `Milestone #${m.id}`}</p>
                          <p className="project-detail-page__milestone-date">
                            Target: {formatDate(m.date || m.milestoneDate)}
                          </p>
                        </div>
                        <Badge variant={getMilestoneBadgeVariant(statusKey)}>
                          {(m.status || "upcoming").replace(/_/g, " ").toUpperCase()}
                        </Badge>
                      </div>
                    );
                  })}
                </div>
              )}
            </Card>
          </section>

          <section className="project-detail-page__section">
            <Card className="project-detail-page__schedule-card">
              <div className="project-detail-page__section-heading">
                <div>
                  <p className="project-detail-page__section-kicker">Construction Schedule</p>
                  <h3 className="project-detail-page__section-title">Phase timeline</h3>
                </div>
              </div>
              <div className="project-detail-page__table-wrap">
                <table className="project-detail-page__schedule-table">
                  <thead>
                    <tr>
                      <th>Phase Name</th>
                      <th>Planned Start</th>
                      <th>Planned End</th>
                      <th>Duration</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {schedule.map((item) => (
                      <tr key={item.id}>
                        <td>{item.name}</td>
                        <td>
                          <input
                            type="date"
                            value={item.plannedStartDate}
                            onChange={(e) => handleScheduleChange(item.id, { plannedStartDate: e.target.value })}
                            className="project-detail-page__schedule-input"
                          />
                        </td>
                        <td>
                          <input
                            type="date"
                            value={item.plannedEndDate}
                            onChange={(e) => handleScheduleChange(item.id, { plannedEndDate: e.target.value })}
                            className="project-detail-page__schedule-input"
                          />
                        </td>
                        <td>{calculateDuration(item.plannedStartDate, item.plannedEndDate)}</td>
                        <td>
                          <select
                            value={item.status}
                            onChange={(e) => handleScheduleChange(item.id, { status: e.target.value })}
                            className="project-detail-page__schedule-select"
                          >
                            <option value="planned">Planned</option>
                            <option value="in_progress">In Progress</option>
                            <option value="completed">Completed</option>
                          </select>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          </section>

          <section className="project-detail-page__section project-detail-page__section--split">
            <Card className="project-detail-page__summary-card">
              <div className="project-detail-page__section-heading">
                <div>
                  <p className="project-detail-page__section-kicker">Planning Notes</p>
                  <h3 className="project-detail-page__section-title">Project planning notes</h3>
                </div>
              </div>
              <textarea
                value={planningNotes}
                onChange={(e) => setPlanningNotes(e.target.value)}
                placeholder="Add temporary planning notes for this session..."
                className="project-detail-page__planning-notes"
                rows={8}
              />
              <p className="project-detail-page__action-help">Planning notes are local to this session and are not saved to the server.</p>
            </Card>

            <Card className="project-detail-page__summary-card project-detail-page__actions-card">
              <div className="project-detail-page__section-heading">
                <div>
                  <p className="project-detail-page__section-kicker">Actions</p>
                  <h3 className="project-detail-page__section-title">Manage schedule</h3>
                </div>
              </div>
              <div className="project-detail-page__action-buttons">
                <Button variant="default" onClick={handleSaveSchedule}>Save Schedule</Button>
                <Button variant="secondary" onClick={handleStartProject}>Start Project</Button>
              </div>
              <p className="project-detail-page__action-help">Starting project will change status to In Progress and enable progress tracking updates.</p>
            </Card>
          </section>
        </TabsContent>
        )}

        {!isClient && (
          <TabsContent value="requirements" className="project-detail-page__tab-panel project-detail-page__tab-panel--stack">
            <section className="project-detail-page__section project-detail-page__section--split">
              <Card className="project-detail-page__summary-card">
                <div className="project-detail-page__section-heading">
                  <div>
                    <p className="project-detail-page__section-kicker">Project Requirements</p>
                    <h3 className="project-detail-page__section-title">Requirements Overview</h3>
                  </div>
                </div>
                <p className="project-detail-page__empty-text">
                  {project.description || "The project requirements are captured from the client brief and scope documents."}
                </p>
              </Card>

              <Card className="project-detail-page__summary-card">
                <div className="project-detail-page__section-heading">
                  <div>
                    <p className="project-detail-page__section-kicker">Scope Summary</p>
                    <h3 className="project-detail-page__section-title">Key Requirements</h3>
                  </div>
                </div>
                <div className="project-detail-page__metric-grid">
                  <div className="project-detail-page__metric-card">
                    <span className="project-detail-page__metric-label">Service Type</span>
                    <strong>{serviceLabels.join(" · ") || "Not specified"}</strong>
                  </div>
                  <div className="project-detail-page__metric-card">
                    <span className="project-detail-page__metric-label">Expected Completion</span>
                    <strong>{formatDate(project.expectedCompletion)}</strong>
                  </div>
                  <div className="project-detail-page__metric-card">
                    <span className="project-detail-page__metric-label">Budget</span>
                    <strong>{formatCurrency(project.budget)}</strong>
                  </div>
                  <div className="project-detail-page__metric-card">
                    <span className="project-detail-page__metric-label">Location</span>
                    <strong>{project.location || "TBD"}</strong>
                  </div>
                </div>
              </Card>
            </section>
          </TabsContent>
        )}

        <TabsContent value="design-files" className="project-detail-page__tab-panel">
          <div className="project-detail-page__designs-toolbar">
            <div>
              <h3 className="project-detail-page__section-title">Design Files</h3>
              <p className="project-detail-page__section-kicker">
                {isClient
                  ? "View architectural, structural, and interior design drawings for your project"
                  : "Manage architectural, structural, and interior design drawings"}
              </p>
            </div>
            {!isClient && (canViewDesigns || canUploadDesigns) && (
              <div className="project-detail-page__designs-actions">
                {canViewDesigns && (
                  <Button
                    variant="outline"
                    size="sm"
                    asChild
                  >
                    <Link to={`/app/projects/${id}/designs`}>
                      <FolderKanban size={14} style={{ marginRight: "0.375rem" }} />
                      Open Design Library
                    </Link>
                  </Button>
                )}
                {canUploadDesigns && (
                  <Button
                    size="sm"
                    onClick={() => {
                      if (!canUploadDesigns) return;
                      setIsUploadDialogOpen(true);
                    }}
                    data-testid="project-upload-drawing-btn"
                  >
                    <UploadCloud size={14} style={{ marginRight: "0.375rem" }} />
                    Upload Drawing
                  </Button>
                )}
              </div>
            )}
          </div>

          {!canViewDesigns ? (
            <div className="project-detail-page__designs-empty" data-testid="project-designs-restricted">
              <FolderKanban size={40} style={{ color: "var(--color-muted, #94a3b8)" }} />
              <p className="project-detail-page__empty-text">
                You do not have permission to view design files for this project.
              </p>
            </div>
          ) : drawingsLoading ? (
            <p className="project-detail-page__empty-text">Loading design files...</p>
          ) : projectDrawings.length > 0 ? (
            <div className="project-detail-page__drawings-grid">
              {projectDrawings.map((d) => {
                const assetUrl = getDesignAssetUrl(d);
                return (
                  <Card key={d.id} className="project-detail-page__drawing-card">
                    <CardContent className="project-detail-page__drawing-content">
                      <div className="project-detail-page__drawing-preview">
                        <span className="project-detail-page__drawing-type">{(d.type || "").replace("_", " ")}</span>
                      </div>
                      <div>
                        <p className="project-detail-page__drawing-name">{d.name}</p>
                        <p className="project-detail-page__drawing-meta">{d.version} · {formatDate(d.updatedAt || d.createdAt)}</p>
                      </div>
                      <div className="project-detail-page__drawing-footer">
                        <Badge variant={d.status === "approved" || d.status === "reviewed" ? "success" : "warning"}>
                          {(d.status || "").replace("_", " ")}
                        </Badge>
                        {assetUrl ? (
                          <Button variant="outline" size="sm" className="project-detail-page__drawing-btn" asChild>
                            <a
                              href={assetUrl}
                              target="_blank"
                              rel="noopener noreferrer"
                              aria-label={`Open ${d.name}`}
                              title={`Open ${d.name}`}
                            >
                              <ExternalLink size={13} aria-hidden="true" />
                              <span>Open</span>
                            </a>
                          </Button>
                        ) : (
                          <span className="project-detail-page__drawing-unavailable" title="Design file not available">
                            No file
                          </span>
                        )}
                      </div>
                    </CardContent>
                  </Card>
                );
              })}
            </div>
          ) : (
            <div className="project-detail-page__designs-empty">
              <FolderKanban size={40} style={{ color: "var(--color-muted, #94a3b8)" }} />
              <p className="project-detail-page__empty-text">No design files uploaded yet.</p>
              {!isClient && (canViewDesigns || canUploadDesigns) && (
                <div style={{ display: "flex", gap: "0.5rem" }}>
                  {canViewDesigns && (
                    <Button
                      variant="outline"
                      size="sm"
                      asChild
                    >
                      <Link to={`/app/projects/${id}/designs`}>
                        <FolderKanban size={14} style={{ marginRight: "0.375rem" }} />
                        Open Design Library
                      </Link>
                    </Button>
                  )}
                  {canUploadDesigns && (
                    <Button
                      size="sm"
                      onClick={() => {
                        if (!canUploadDesigns) return;
                        setIsUploadDialogOpen(true);
                      }}
                      data-testid="empty-upload-drawing-btn"
                    >
                      <UploadCloud size={14} style={{ marginRight: "0.375rem" }} />
                      Upload Drawing
                    </Button>
                  )}
                </div>
              )}
            </div>
          )}

          {canUploadDesigns && (
            <DrawingUploadDialog
              open={isUploadDialogOpen}
              onOpenChange={setIsUploadDialogOpen}
              projectId={id}
              onUploaded={reloadDrawings}
            />
          )}
        </TabsContent>

        {canViewBoq && (
          <TabsContent value="boq" className="project-detail-page__tab-panel">
            {boqsLoading ? (
              <p className="project-detail-page__empty-text">Loading BOQ...</p>
            ) : boqsError && !projectBOQ ? (
              <div style={{ textAlign: "center", padding: "1.5rem" }}>
                <p className="project-detail-page__empty-text">{boqsError}</p>
                <Button variant="outline" size="sm" onClick={loadProjectBoqs} style={{ marginTop: "0.5rem" }}>
                  Retry
                </Button>
              </div>
            ) : projectBOQ ? (<Card>
              <CardHeader>
                <CardTitle>{projectBOQ.title}</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="project-detail-page__boq-table-wrap">
                  <table className="project-detail-page__boq-table">
                    <thead>
                      <tr>
                        <th>Room</th>
                        <th>Item</th>
                        <th>Qty</th>
                        <th>Rate</th>
                        <th>Total</th>
                      </tr>
                    </thead>
                    <tbody>
                      {projectBOQ.items.map((item) => {
                        const total = item.amount ?? (Number(item.quantity || 0) * Number(item.rate || 0));
                        return (<tr key={item.id}>
                          <td>{item.room}</td>
                          <td>{item.item}</td>
                          <td>{item.quantity} {item.unit}</td>
                          <td>₹{item.rate}</td>
                          <td>{formatCurrency(total)}</td>
                        </tr>);
                      })}
                    </tbody>
                  </table>
                </div>
                <ButtonLink to={`/boq/${projectBOQ.id}`} />
              </CardContent>
            </Card>) : (<p className="project-detail-page__empty-text">No BOQ created yet.</p>)}
          </TabsContent>
        )}

        {canViewQuotations && (
          <TabsContent value="quotation" className="project-detail-page__tab-panel">
            {quotesLoading ? (
              <p className="project-detail-page__empty-text">Loading quotations...</p>
            ) : quotesError && projectQuotes.length === 0 ? (
              <div style={{ textAlign: "center", padding: "1.5rem" }}>
                <p className="project-detail-page__empty-text">{quotesError}</p>
                <Button variant="outline" size="sm" onClick={loadProjectQuotations} style={{ marginTop: "0.5rem" }}>
                  Retry
                </Button>
              </div>
            ) : projectQuotes.length === 0 ? (
              <p className="project-detail-page__empty-text">No quotations created for this project yet.</p>
            ) : (
              <div className="project-detail-page__quotes-list">
                {projectQuotes.map((q) => (
                  <Link
                    key={q.id}
                    to={`/quotations/${q.id}`}
                    className="project-detail-page__quote-card-link"
                    aria-label={`View quotation ${q.title || q.id}`}
                  >
                    <Card className="project-detail-page__quote-card">
                      <CardContent className="project-detail-page__quote-content">
                        <div>
                          <p className="project-detail-page__quote-title">{q.title}</p>
                          <p className="project-detail-page__quote-meta">{(q.versions || []).length} versions</p>
                        </div>
                        <div className="project-detail-page__quote-right">
                          <p className="project-detail-page__quote-amount">{formatCurrency(q.amount)}</p>
                          <StatusChip status={q.status} type="quotation" />
                        </div>
                      </CardContent>
                    </Card>
                  </Link>
                ))}
              </div>
            )}
          </TabsContent>
        )}

        <TabsContent value="progress-tracking" className="project-detail-page__tab-panel">
          <ProjectProgressTracking
            project={{ ...project, progress: projectProgress }}
            milestones={projectMilestones}
            projectProgress={projectProgressData}
            onUpdateProjectProgress={isClient ? undefined : handleUpdateProjectProgress}
            readOnly={isClient}
          />
        </TabsContent>

        {!isClient && (
          <TabsContent value="materials" className="project-detail-page__tab-panel">
            <ProjectMaterialsTab materials={projectMaterials} />
          </TabsContent>
        )}

        {canViewFinance && (
          <TabsContent value="payments" className="project-detail-page__tab-panel">
            <ProjectPaymentsTab projectId={id} onFinanceMutated={reloadFinanceSummary} />
          </TabsContent>
        )}

        <TabsContent value="documents" className="project-detail-page__tab-panel">
          <ProjectDocumentsTab projectId={id} constructionDetails={project.constructionDetails} />
        </TabsContent>

        {!isClient && (
          <TabsContent value="activity" className="project-detail-page__tab-panel">
            <ProjectActivityTab projectId={id} />
          </TabsContent>
        )}

        <TabsContent value="queries" className="project-detail-page__tab-panel">
          <ProjectQueriesTab projectId={id} />
        </TabsContent>
      </Tabs>

      {/* Move to Completed Confirmation Dialog */}
      <Dialog
        open={completeConfirmOpen}
        onOpenChange={(open) => {
          if (!completing) setCompleteConfirmOpen(open);
        }}
      >
        <DialogContent className="project-complete-dialog" data-testid="complete-confirm-dialog">
          <DialogHeader>
            <DialogTitle>Move Project to Completed</DialogTitle>
          </DialogHeader>
          <p className="project-complete-dialog__message">
            Are you sure you want to mark <strong>"{project.name}"</strong> as completed? It will be moved to the Completed section.
          </p>
          <div className="project-complete-dialog__actions">
            <Button
              variant="outline"
              size="sm"
              onClick={() => setCompleteConfirmOpen(false)}
              disabled={completing}
            >
              Cancel
            </Button>
            <Button
              variant="default"
              size="sm"
              onClick={handleConfirmComplete}
              disabled={completing}
              data-testid="confirm-complete-btn"
            >
              {completing ? "Moving..." : "Confirm Move to Completed"}
            </Button>
          </div>
        </DialogContent>
      </Dialog>

      <EditProjectDialog
        project={project}
        open={editDialogOpen}
        onOpenChange={setEditDialogOpen}
        onProjectUpdated={handleProjectUpdated}
      />
    </div>
  );
}
function ButtonLink({ to }) {
  return (<Link to={to} className="project-detail-page__boq-link">
    Open full BOQ builder →
  </Link>);
}

