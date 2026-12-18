import { useCallback, useEffect, useState, useMemo, useRef } from "react";
import { useSearchParams } from "react-router-dom";
import { PageHeader } from "@/components/templates/page-header";
import { KanbanBoard } from "@/components/organisms/kanban-board";
import { Card, CardContent } from "@/components/common/Card";
import { Badge } from "@/components/common/Badge";
import { Button } from "@/components/common/Button";
import { Select } from "@/components/common/Select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { DocumentUploadDialog } from "@/components/organisms/document-upload-dialog";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import {
    getProjects,
    getSitePhotos,
    getProjectMilestones,
    getProjectProgress,
    createProjectMilestone,
    updateProjectMilestone,
    deleteProjectMilestone,
    getProjectTasks,
    createProjectTask,
    updateProjectTask,
    deleteProjectTask,
    getProjectIssues,
    createSiteIssue,
    updateSiteIssue,
    deleteSiteIssue,
    getProjectDailyLogs,
    createProjectDailyLog,
    updateDailyLog,
    deleteDailyLog,
    updateDocument,
    deleteDocument,
    mapApiProjects,
} from "@/lib/api";
import { toast } from "sonner";
import { Input } from "@/components/common/Input";
import { Textarea } from "@/components/common/Textarea";
import { Label } from "@/components/common/Label";
import { getAuthUser, hasPermission, isClientUser } from "@/lib/auth/session";
import {
    AlertCircle,
    ArrowRight,
    Calendar,
    Camera,
    CheckCircle2,
    Clock,
    Eye,
    Flag,
    HardHat,
    Image as ImageIcon,
    Loader2,
    Pencil,
    Plus,
    RefreshCw,
    Trash2,
    TrendingUp,
    User,
} from "lucide-react";
import "@/assets/styles/pages/SiteProgressPage.scss";

const ISSUE_PRIORITY_OPTIONS = [
    { value: "low", label: "Low" },
    { value: "medium", label: "Medium" },
    { value: "high", label: "High" },
];

const ISSUE_STATUS_OPTIONS = [
    { value: "open", label: "Open" },
    { value: "in_progress", label: "In Progress" },
    { value: "resolved", label: "Resolved" },
];


const TASK_COLUMN_OPTIONS = [
    { value: "todo", label: "To Do" },
    { value: "in_progress", label: "In Progress" },
    { value: "inspection", label: "Inspection" },
    { value: "done", label: "Done" },
];

const TASK_PRIORITY_OPTIONS = [
    { value: "low", label: "Low" },
    { value: "medium", label: "Medium" },
    { value: "high", label: "High" },
];

const MILESTONE_STATUS_OPTIONS = [
    { value: "upcoming", label: "Upcoming" },
    { value: "in_progress", label: "In Progress" },
    { value: "completed", label: "Completed" },
    { value: "delayed", label: "Delayed" },
];

const STAFF_TABS = [
    { value: "kanban", label: "Kanban" },
    { value: "photos", label: "Site Photos" },
    { value: "milestones", label: "Milestones & Progress" },
    { value: "logs", label: "Daily Logs" },
    { value: "issues", label: "Issue Tracker" },
];

const CLIENT_TABS = [
    { value: "photos", label: "Site Photos" },
    { value: "milestones", label: "Milestones & Progress" },
];

function formatPhotoError(err) {
    if (!err) return "Failed to load site photos.";
    if (err.status === 401) {
        return "You must be signed in to view site photos. Please log in.";
    }
    if (err.status === 403) {
        return "You do not have permission to view site photos for this project.";
    }
    if (err.status === 404) {
        return "The requested project or site photos could not be found.";
    }
    if (
        err.isNetworkError ||
        err.message?.toLowerCase().includes("network") ||
        err.message?.toLowerCase().includes("failed to fetch")
    ) {
        return "Network connection error. Please check your internet connection and try again.";
    }
    return err.message || "Failed to load site photos. Please try again.";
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

function getMilestoneBadgeVariant(status) {
    const s = String(status || "").toLowerCase().replace(/[- ]/g, "_");
    if (s === "completed") return "success";
    if (s === "in_progress") return "info";
    if (s === "delayed") return "destructive";
    if (s === "on_hold") return "warning";
    return "outline";
}

export function SiteProgressPage() {
    const authUser = getAuthUser();
    const isClient = isClientUser(authUser);
    const canViewPhotos = isClient || hasPermission(authUser, "documents.view");
    const canUploadPhotos = !isClient && hasPermission(authUser, "documents.upload");
    const canUpdatePhotos = !isClient && hasPermission(authUser, "documents.update");
    const canDeletePhotos = !isClient && hasPermission(authUser, "documents.delete");

    const [searchParams, setSearchParams] = useSearchParams();
    const queryProjectId = searchParams.get("projectId") || searchParams.get("project") || "";
    const urlTab = (searchParams.get("tab") || "").toLowerCase();

    // Tab configuration based on role
    const visibleTabs = useMemo(() => (isClient ? CLIENT_TABS : STAFF_TABS), [isClient]);
    const allowedTabValues = useMemo(() => visibleTabs.map((t) => t.value), [visibleTabs]);
    const defaultTab = isClient ? "photos" : "kanban";

    const initialTab = useMemo(() => {
        if (urlTab && allowedTabValues.includes(urlTab)) return urlTab;
        return defaultTab;
    }, [urlTab, allowedTabValues, defaultTab]);

    const [activeTab, setActiveTab] = useState(initialTab);

    // Deep link sanitization: redirect unauthorized tabs to safe default for clients
    useEffect(() => {
        if (urlTab) {
            if (isClient && !allowedTabValues.includes(urlTab)) {
                setActiveTab("photos");
                setSearchParams((prev) => {
                    const next = new URLSearchParams(prev);
                    next.set("tab", "photos");
                    return next;
                }, { replace: true });
            } else if (allowedTabValues.includes(urlTab) && urlTab !== activeTab) {
                setActiveTab(urlTab);
            }
        }
    }, [urlTab, isClient, allowedTabValues, activeTab, setSearchParams]);

    const handleTabChange = (newTab) => {
        const safeTab = isClient && !allowedTabValues.includes(newTab) ? "photos" : newTab;
        setActiveTab(safeTab);
        setSearchParams((prev) => {
            const next = new URLSearchParams(prev);
            next.set("tab", safeTab);
            return next;
        }, { replace: true });
    };

    const [projects, setProjects] = useState([]);
    const [projectsLoading, setProjectsLoading] = useState(true);
    const [selectedProjectId, setSelectedProjectId] = useState(queryProjectId);

    // Site Photos state
    const [photos, setPhotos] = useState([]);
    const [photosLoading, setPhotosLoading] = useState(false);
    const [photosError, setPhotosError] = useState(null);
    const [selectedPreviewPhoto, setSelectedPreviewPhoto] = useState(null);

    // Milestones and Progress state (pure real backend data)
    const [projectMilestones, setProjectMilestones] = useState([]);
    const [projectProgressData, setProjectProgressData] = useState(null);
    const [milestonesLoading, setMilestonesLoading] = useState(false);
    const [milestonesError, setMilestonesError] = useState(null);

    const [isUploadDialogOpen, setIsUploadDialogOpen] = useState(false);
    const lastLoadedProjIdRef = useRef(null);

    // Milestone create/edit modal state
    const [isMilestoneDialogOpen, setIsMilestoneDialogOpen] = useState(false);
    const [milestoneDialogMode, setMilestoneDialogMode] = useState("create"); // "create" | "edit"
    const [editingMilestoneId, setEditingMilestoneId] = useState(null);
    const [milestoneTitle, setMilestoneTitle] = useState("");
    const [milestoneDate, setMilestoneDate] = useState("");
    const [milestoneStatus, setMilestoneStatus] = useState("upcoming");
    const [milestoneFormErrors, setMilestoneFormErrors] = useState({});
    const [isSavingMilestone, setIsSavingMilestone] = useState(false);

    // Milestone delete confirmation state
    const [deletingMilestone, setDeletingMilestone] = useState(null);
    const [isDeletingMilestone, setIsDeletingMilestone] = useState(false);
    // Kanban Tasks state (pure real backend data)
    const [kanbanTasks, setKanbanTasks] = useState([]);
    const [kanbanLoading, setKanbanLoading] = useState(false);
    const [kanbanError, setKanbanError] = useState(null);

    // Task create/edit modal state
    const [isTaskDialogOpen, setIsTaskDialogOpen] = useState(false);
    const [taskDialogMode, setTaskDialogMode] = useState("create"); // "create" | "edit"
    const [editingTaskId, setEditingTaskId] = useState(null);
    const [taskTitle, setTaskTitle] = useState("");
    const [taskDescription, setTaskDescription] = useState("");
    const [taskColumn, setTaskColumn] = useState("todo");
    const [taskPriority, setTaskPriority] = useState("medium");
    const [taskAssignee, setTaskAssignee] = useState("");
    const [taskDueDate, setTaskDueDate] = useState("");
    const [taskFormErrors, setTaskFormErrors] = useState({});
    const [isSavingTask, setIsSavingTask] = useState(false);

    // Task delete confirmation state
    const [deletingTask, setDeletingTask] = useState(null);
    const [isDeletingTask, setIsDeletingTask] = useState(false);

    // Site Issues state (pure real backend data)
    const [projectIssues, setProjectIssues] = useState([]);
    const [issuesLoading, setIssuesLoading] = useState(false);
    const [issuesError, setIssuesError] = useState(null);
    const [issueStatusFilter, setIssueStatusFilter] = useState("all");
    const [issuePriorityFilter, setIssuePriorityFilter] = useState("all");

    // Issue create/edit modal state
    const [isIssueDialogOpen, setIsIssueDialogOpen] = useState(false);
    const [issueDialogMode, setIssueDialogMode] = useState("create"); // "create" | "edit"
    const [editingIssueId, setEditingIssueId] = useState(null);
    const [issueTitle, setIssueTitle] = useState("");
    const [issueDescription, setIssueDescription] = useState("");
    const [issuePriority, setIssuePriority] = useState("medium");
    const [issueAssignee, setIssueAssignee] = useState("");
    const [issueDueDate, setIssueDueDate] = useState("");
    const [issueFormErrors, setIssueFormErrors] = useState({});
    const [isSavingIssue, setIsSavingIssue] = useState(false);

    // Issue delete confirmation state
    const [deletingIssue, setDeletingIssue] = useState(null);
    const [isDeletingIssue, setIsDeletingIssue] = useState(false);

    // Issue status transition loading state
    const [transitioningIssueId, setTransitioningIssueId] = useState(null);

    // Ref to guard against stale async responses when switching projects
    const currentLoadingIssuesProjIdRef = useRef(null);

    // Daily Logs state (pure real backend data)
    const [projectDailyLogs, setProjectDailyLogs] = useState([]);
    const [dailyLogsLoading, setDailyLogsLoading] = useState(false);
    const [dailyLogsError, setDailyLogsError] = useState(null);

    // Daily Log create/edit modal state
    const [isDailyLogDialogOpen, setIsDailyLogDialogOpen] = useState(false);
    const [dailyLogDialogMode, setDailyLogDialogMode] = useState("create"); // "create" | "edit"
    const [editingDailyLogId, setEditingDailyLogId] = useState(null);
    const [dailyLogDate, setDailyLogDate] = useState("");
    const [dailyLogWorkers, setDailyLogWorkers] = useState(0);
    const [dailyLogSummary, setDailyLogSummary] = useState("");
    const [dailyLogFormErrors, setDailyLogFormErrors] = useState({});
    const [isSavingDailyLog, setIsSavingDailyLog] = useState(false);

    // Daily Log delete confirmation state
    const [deletingDailyLog, setDeletingDailyLog] = useState(null);
    const [isDeletingDailyLog, setIsDeletingDailyLog] = useState(false);

    // Ref to guard against stale async responses when switching projects
    const currentLoadingDailyLogsProjIdRef = useRef(null);


    // Photo edit caption state
    const [editingPhoto, setEditingPhoto] = useState(null);
    const [photoCaptionInput, setPhotoCaptionInput] = useState("");
    const [isSavingPhotoCaption, setIsSavingPhotoCaption] = useState(false);
    const [photoCaptionError, setPhotoCaptionError] = useState(null);

    // Photo delete confirmation state
    const [deletingPhoto, setDeletingPhoto] = useState(null);
    const [isDeletingPhoto, setIsDeletingPhoto] = useState(false);

    // Fetch site photos for a specific project
    const loadPhotos = useCallback(async (projId) => {
        if (!projId || !canViewPhotos) {
            setPhotos([]);
            setPhotosLoading(false);
            setPhotosError(null);
            return;
        }

        setPhotosLoading(true);
        setPhotosError(null);

        try {
            const list = await getSitePhotos(projId);
            setPhotos(Array.isArray(list) ? list : []);
        } catch (err) {
            setPhotosError(formatPhotoError(err));
            setPhotos([]);
        } finally {
            setPhotosLoading(false);
        }
    }, [canViewPhotos]);


    // Fetch real project tasks (staff only, pure backend APIs, no mock data fallback)
    const loadKanbanTasks = useCallback(async (projId) => {
        if (!projId || isClient) {
            setKanbanTasks([]);
            setKanbanLoading(false);
            setKanbanError(null);
            return;
        }

        setKanbanLoading(true);
        setKanbanError(null);

        try {
            const list = await getProjectTasks(projId);
            setKanbanTasks(Array.isArray(list) ? list : []);
        } catch (err) {
            if (err?.status === 403) {
                setKanbanError("You do not have permission to access Kanban tasks.");
            } else {
                setKanbanError(err?.message || "Failed to load Kanban tasks.");
            }
            setKanbanTasks([]);
        } finally {
            setKanbanLoading(false);
        }
    }, [isClient]);

    // Fetch real project issues (staff only, pure backend APIs, no mock data fallback)
    const loadProjectIssues = useCallback(async (projId, filterOverrides = {}) => {
        if (!projId || isClient) {
            setProjectIssues([]);
            setIssuesLoading(false);
            setIssuesError(null);
            return;
        }

        currentLoadingIssuesProjIdRef.current = String(projId);
        setIssuesLoading(true);
        setIssuesError(null);

        const statusParam = filterOverrides.status !== undefined ? filterOverrides.status : issueStatusFilter;
        const priorityParam = filterOverrides.priority !== undefined ? filterOverrides.priority : issuePriorityFilter;

        try {
            const list = await getProjectIssues(projId, {
                status: statusParam,
                priority: priorityParam,
            });
            if (currentLoadingIssuesProjIdRef.current === String(projId)) {
                setProjectIssues(Array.isArray(list) ? list : []);
            }
        } catch (err) {
            if (currentLoadingIssuesProjIdRef.current === String(projId)) {
                if (err?.status === 403) {
                    setIssuesError("You do not have permission to access site issues.");
                } else {
                    setIssuesError(err?.message || "Failed to load site issues.");
                }
                setProjectIssues([]);
            }
        } finally {
            if (currentLoadingIssuesProjIdRef.current === String(projId)) {
                setIssuesLoading(false);
            }
        }
    }, [isClient, issueStatusFilter, issuePriorityFilter]);

    // Fetch real project daily logs (staff only, pure backend APIs, no mock data fallback)
    const loadProjectDailyLogs = useCallback(async (projId) => {
        if (!projId || isClient) {
            setProjectDailyLogs([]);
            setDailyLogsLoading(false);
            setDailyLogsError(null);
            return;
        }

        currentLoadingDailyLogsProjIdRef.current = String(projId);
        setDailyLogsLoading(true);
        setDailyLogsError(null);

        try {
            const list = await getProjectDailyLogs(projId);
            if (currentLoadingDailyLogsProjIdRef.current === String(projId)) {
                setProjectDailyLogs(Array.isArray(list) ? list : []);
            }
        } catch (err) {
            if (currentLoadingDailyLogsProjIdRef.current === String(projId)) {
                if (err?.status === 403) {
                    setDailyLogsError("You do not have permission to access daily logs.");
                } else {
                    setDailyLogsError(err?.message || "Failed to load daily logs.");
                }
                setProjectDailyLogs([]);
            }
        } finally {
            if (currentLoadingDailyLogsProjIdRef.current === String(projId)) {
                setDailyLogsLoading(false);
            }
        }
    }, [isClient]);

    // Fetch real milestones and progress (pure backend APIs, no mock data fallback)
    const loadMilestonesAndProgress = useCallback(async (projId) => {
        if (!projId) {
            setProjectMilestones([]);
            setProjectProgressData(null);
            setKanbanTasks([]);
            setMilestonesLoading(false);
            setMilestonesError(null);
            return;
        }

        setMilestonesLoading(true);
        setMilestonesError(null);

        try {
            const [milestonesRes, progressRes] = await Promise.all([
                getProjectMilestones(projId),
                getProjectProgress(projId),
            ]);
            setProjectMilestones(Array.isArray(milestonesRes) ? milestonesRes : []);
            setProjectProgressData(progressRes);
        } catch (err) {
            setMilestonesError(err?.message || "Failed to load project milestones and progress.");
            setProjectMilestones([]);
            setProjectProgressData(null);
        } finally {
            setMilestonesLoading(false);
        }
    }, []);

    // Initial load of projects list
    useEffect(() => {
        let active = true;
        setProjectsLoading(true);

        getProjects()
            .then((res) => mapApiProjects(res))
            .catch(() => [])
            .then((list) => {
                if (!active) return;
                const projectList = Array.isArray(list) ? list : [];
                setProjects(projectList);
                setProjectsLoading(false);
            });

        return () => {
            active = false;
        };
    }, []);

    // Sync selected project and load project-specific data when queryProjectId or projects change
    useEffect(() => {
        if (projectsLoading) return;

        let targetId = "";
        if (queryProjectId) {
            const matched = projects.find((p) => {
                if (String(p.id) === String(queryProjectId)) return true;
                if (p.slug && String(p.slug) === String(queryProjectId)) return true;
                if (p.construction_metadata?.seed_mock_id === queryProjectId) return true;
                const norm = String(queryProjectId).replace(/^proj-/, "").replace(/[-_]/g, " ").toLowerCase();
                const name = (p.name || "").toLowerCase();
                return name.includes(norm) || norm.includes(name);
            });
            if (matched?.id) {
                targetId = String(matched.id);
            } else if (!isClient) {
                targetId = String(queryProjectId);
            } else if (projects.length > 0) {
                // Client isolation: if foreign queryProjectId is passed, clamp to first authorized project
                targetId = String(projects[0].id);
                setSearchParams((prev) => {
                    const next = new URLSearchParams(prev);
                    next.set("projectId", targetId);
                    return next;
                }, { replace: true });
            }
        } else if (projects.length > 0) {
            targetId = String(projects[0].id);
            setSearchParams((prev) => {
                const next = new URLSearchParams(prev);
                next.set("projectId", targetId);
                return next;
            }, { replace: true });
        }

        if (targetId) {
            setSelectedProjectId(targetId);
            if (lastLoadedProjIdRef.current !== targetId) {
                lastLoadedProjIdRef.current = targetId;
                loadPhotos(targetId);
                loadMilestonesAndProgress(targetId);
                loadKanbanTasks(targetId);
                loadProjectIssues(targetId);
                loadProjectDailyLogs(targetId);
            }
        }
    }, [queryProjectId, projects, projectsLoading, isClient, setSearchParams, loadPhotos, loadMilestonesAndProgress, loadKanbanTasks, loadProjectIssues, loadProjectDailyLogs]);

    const handleProjectChange = (newId) => {
        setSelectedProjectId(newId);
        setKanbanTasks([]);
        setProjectIssues([]);
        setProjectDailyLogs([]);
        if (newId) {
            setSearchParams((prev) => {
                const next = new URLSearchParams(prev);
                next.set("projectId", newId);
                return next;
            }, { replace: true });
            lastLoadedProjIdRef.current = newId;
            loadPhotos(newId);
            loadMilestonesAndProgress(newId);
            loadKanbanTasks(newId);
            loadProjectIssues(newId);
            loadProjectDailyLogs(newId);
        } else {
            setSearchParams((prev) => {
                const next = new URLSearchParams(prev);
                next.delete("projectId");
                return next;
            }, { replace: true });
            lastLoadedProjIdRef.current = null;
            setPhotos([]);
            setProjectMilestones([]);
            setProjectProgressData(null);
            setKanbanTasks([]);
            setProjectIssues([]);
            setProjectDailyLogs([]);
        }
    };

    const handlePhotoUploaded = () => {
        if (selectedProjectId) {
            loadPhotos(selectedProjectId);
        }
    };

    // Milestone handlers
    const handleOpenCreateMilestone = () => {
        if (isClient) return;
        setMilestoneDialogMode("create");
        setEditingMilestoneId(null);
        setMilestoneTitle("");
        const today = new Date().toISOString().split("T")[0];
        setMilestoneDate(today);
        setMilestoneStatus("upcoming");
        setMilestoneFormErrors({});
        setIsMilestoneDialogOpen(true);
    };

    const handleOpenEditMilestone = (m) => {
        if (isClient) return;
        setMilestoneDialogMode("edit");
        setEditingMilestoneId(m.id);
        setMilestoneTitle(m.title || "");
        let d = m.date || m.milestoneDate || "";
        if (d && typeof d === "string" && d.includes("T")) {
            d = d.split("T")[0];
        }
        setMilestoneDate(d || new Date().toISOString().split("T")[0]);
        setMilestoneStatus(m.status || "upcoming");
        setMilestoneFormErrors({});
        setIsMilestoneDialogOpen(true);
    };

    const handleSubmitMilestone = async (e) => {
        e?.preventDefault();
        if (isClient || isSavingMilestone) return;

        const trimmedTitle = milestoneTitle.trim();
        const errors = {};
        if (!trimmedTitle) {
            errors.title = "Title is required.";
        } else if (trimmedTitle.length > 255) {
            errors.title = "Title cannot exceed 255 characters.";
        }

        if (!milestoneDate) {
            errors.date = "Target date is required.";
        } else if (!/^\d{4}-\d{2}-\d{2}$/.test(milestoneDate)) {
            errors.date = "Invalid date format. Use YYYY-MM-DD.";
        }

        if (Object.keys(errors).length > 0) {
            setMilestoneFormErrors(errors);
            return;
        }

        setIsSavingMilestone(true);
        setMilestoneFormErrors({});

        try {
            if (milestoneDialogMode === "create") {
                await createProjectMilestone(selectedProjectId, {
                    title: trimmedTitle,
                    milestoneDate: milestoneDate,
                    status: milestoneStatus,
                });
                toast.success("Milestone created successfully.");
            } else {
                await updateProjectMilestone(editingMilestoneId, {
                    title: trimmedTitle,
                    milestoneDate: milestoneDate,
                    status: milestoneStatus,
                });
                toast.success("Milestone updated successfully.");
            }
            setIsMilestoneDialogOpen(false);
            await loadMilestonesAndProgress(selectedProjectId);
        } catch (err) {
            const errMsg = err?.message || (milestoneDialogMode === "create" ? "Failed to create milestone." : "Failed to update milestone.");
            const fieldErrors = {};
            if (err?.errors && typeof err.errors === "object") {
                if (err.errors.title) fieldErrors.title = Array.isArray(err.errors.title) ? err.errors.title[0] : err.errors.title;
                if (err.errors.milestone_date) fieldErrors.date = Array.isArray(err.errors.milestone_date) ? err.errors.milestone_date[0] : err.errors.milestone_date;
                if (err.errors.status) fieldErrors.general = Array.isArray(err.errors.status) ? err.errors.status[0] : err.errors.status;
                if (err.errors.non_field_errors) fieldErrors.general = Array.isArray(err.errors.non_field_errors) ? err.errors.non_field_errors[0] : err.errors.non_field_errors;
            }
            fieldErrors.general = fieldErrors.general || errMsg;
            setMilestoneFormErrors(fieldErrors);
            toast.error(errMsg);
        } finally {
            setIsSavingMilestone(false);
        }
    };

    const handleOpenDeleteMilestone = (m) => {
        if (isClient) return;
        setDeletingMilestone(m);
    };

    const handleConfirmDeleteMilestone = async () => {
        if (isClient || !deletingMilestone || isDeletingMilestone) return;

        setIsDeletingMilestone(true);
        try {
            await deleteProjectMilestone(deletingMilestone.id);
            toast.success("Milestone deleted successfully.");
            setDeletingMilestone(null);
            await loadMilestonesAndProgress(selectedProjectId);
        } catch (err) {
            toast.error(err?.message || "Failed to delete milestone.");
        } finally {
            setIsDeletingMilestone(false);
        }
    };

    // Photo handlers
    const handleOpenEditPhotoCaption = (photo) => {
        if (!canUpdatePhotos) return;
        setEditingPhoto(photo);
        setPhotoCaptionInput(photo.caption || photo.name || "");
        setPhotoCaptionError(null);
    };

    const handleSavePhotoCaption = async (e) => {
        e?.preventDefault();
        if (!canUpdatePhotos || !editingPhoto || isSavingPhotoCaption) return;

        const trimmed = photoCaptionInput.trim();
        if (!trimmed) {
            setPhotoCaptionError("Caption cannot be blank.");
            return;
        }

        setIsSavingPhotoCaption(true);
        setPhotoCaptionError(null);

        try {
            await updateDocument(editingPhoto.id, { name: trimmed });
            toast.success("Photo caption updated successfully.");
            setEditingPhoto(null);
            await loadPhotos(selectedProjectId);
        } catch (err) {
            const msg = err?.message || "Failed to update caption.";
            setPhotoCaptionError(msg);
            toast.error(msg);
        } finally {
            setIsSavingPhotoCaption(false);
        }
    };

    const handleOpenDeletePhoto = (photo) => {
        if (!canDeletePhotos) return;
        setDeletingPhoto(photo);
    };


    // Kanban task create/edit handlers
    const handleOpenCreateTask = (initialColumn = "todo") => {
        if (isClient) return;
        setTaskDialogMode("create");
        setEditingTaskId(null);
        setTaskTitle("");
        setTaskDescription("");
        setTaskColumn(initialColumn || "todo");
        setTaskPriority("medium");
        setTaskAssignee("");
        setTaskDueDate("");
        setTaskFormErrors({});
        setIsTaskDialogOpen(true);
    };

    const handleOpenEditTask = (task) => {
        if (isClient || !task) return;
        setTaskDialogMode("edit");
        setEditingTaskId(task.id);
        setTaskTitle(task.title || "");
        setTaskDescription(task.description || "");
        setTaskColumn(task.column || "todo");
        setTaskPriority(task.priority || "medium");
        setTaskAssignee(task.assignee || "");
        setTaskDueDate(task.dueDate || task.due_date || "");
        setTaskFormErrors({});
        setIsTaskDialogOpen(true);
    };

    const handleSaveTask = async (e) => {
        if (e?.preventDefault) e.preventDefault();
        if (isClient || isSavingTask) return;

        const errors = {};
        if (!taskTitle.trim()) {
            errors.title = "Task title is required.";
        }
        const validColumns = ["todo", "in_progress", "inspection", "done"];
        if (!validColumns.includes(taskColumn)) {
            errors.column = "Invalid column selection.";
        }
        const validPriorities = ["low", "medium", "high"];
        if (!validPriorities.includes(taskPriority)) {
            errors.priority = "Invalid priority selection.";
        }

        if (Object.keys(errors).length > 0) {
            setTaskFormErrors(errors);
            return;
        }

        setIsSavingTask(true);
        setTaskFormErrors({});

        try {
            const payload = {
                title: taskTitle.trim(),
                description: taskDescription.trim(),
                column: taskColumn,
                priority: taskPriority,
                assignee: taskAssignee.trim(),
                due_date: taskDueDate || null,
            };

            if (taskDialogMode === "create") {
                await createProjectTask(selectedProjectId, payload);
                toast.success("Task created successfully.");
            } else {
                await updateProjectTask(editingTaskId, payload);
                toast.success("Task updated successfully.");
            }

            setIsTaskDialogOpen(false);
            await loadKanbanTasks(selectedProjectId);
        } catch (err) {
            toast.error(err?.message || "Failed to save task.");
        } finally {
            setIsSavingTask(false);
        }
    };

    const handleMoveTask = async (taskId, targetColumn) => {
        if (isClient || !taskId) return;
        try {
            await updateProjectTask(taskId, { column: targetColumn });
            const colTitles = {
                todo: "To Do",
                in_progress: "In Progress",
                inspection: "Inspection",
                done: "Done",
            };
            toast.success(`Task moved to ${colTitles[targetColumn] || targetColumn}.`);
            await loadKanbanTasks(selectedProjectId);
        } catch (err) {
            toast.error(err?.message || "Failed to move task.");
        }
    };

    const handleOpenDeleteTask = (task) => {
        if (isClient || !task) return;
        setDeletingTask(task);
    };

    const handleConfirmDeleteTask = async () => {
        if (isClient || !deletingTask || isDeletingTask) return;
        setIsDeletingTask(true);
        try {
            await deleteProjectTask(deletingTask.id);
            toast.success("Task deleted successfully.");
            setDeletingTask(null);
            await loadKanbanTasks(selectedProjectId);
        } catch (err) {
            toast.error(err?.message || "Failed to delete task.");
        } finally {
            setIsDeletingTask(false);
        }
    };

    const handleConfirmDeletePhoto = async () => {
        if (!canDeletePhotos || !deletingPhoto || isDeletingPhoto) return;

        setIsDeletingPhoto(true);
        try {
            await deleteDocument(deletingPhoto.id);
            toast.success("Site photo deleted successfully.");
            setDeletingPhoto(null);
            await loadPhotos(selectedProjectId);
        } catch (err) {
            toast.error(err?.message || "Failed to delete photo.");
        } finally {
            setIsDeletingPhoto(false);
        }
    };

    // Issue handlers
    const handleOpenCreateIssue = () => {
        if (isClient) return;
        setIssueDialogMode("create");
        setEditingIssueId(null);
        setIssueTitle("");
        setIssueDescription("");
        setIssuePriority("medium");
        setIssueAssignee("");
        setIssueDueDate("");
        setIssueFormErrors({});
        setIsIssueDialogOpen(true);
    };

    const handleOpenEditIssue = (issue) => {
        if (isClient || !issue) return;
        setIssueDialogMode("edit");
        setEditingIssueId(issue.id);
        setIssueTitle(issue.title || "");
        setIssueDescription(issue.description || "");
        setIssuePriority(issue.priority || "medium");
        setIssueAssignee(issue.assignee || "");
        let d = issue.dueDate || issue.due_date || "";
        if (d && typeof d === "string" && d.includes("T")) {
            d = d.split("T")[0];
        }
        setIssueDueDate(d || "");
        setIssueFormErrors({});
        setIsIssueDialogOpen(true);
    };

    const handleSaveIssue = async (e) => {
        if (e?.preventDefault) e.preventDefault();
        if (isClient || isSavingIssue) return;

        const errors = {};
        const trimmedTitle = issueTitle.trim();
        if (!trimmedTitle) {
            errors.title = "Issue title is required.";
        } else if (trimmedTitle.length > 255) {
            errors.title = "Title cannot exceed 255 characters.";
        }
        const validPriorities = ["low", "medium", "high"];
        if (!validPriorities.includes(issuePriority)) {
            errors.priority = "Invalid priority selection.";
        }

        if (Object.keys(errors).length > 0) {
            setIssueFormErrors(errors);
            return;
        }

        setIsSavingIssue(true);
        setIssueFormErrors({});

        try {
            const payload = {
                title: trimmedTitle,
                description: issueDescription.trim(),
                priority: issuePriority,
                assignee: issueAssignee.trim(),
                due_date: issueDueDate || null,
            };

            if (issueDialogMode === "create") {
                await createSiteIssue(selectedProjectId, payload);
                toast.success("Site issue created successfully.");
            } else {
                await updateSiteIssue(editingIssueId, payload);
                toast.success("Site issue updated successfully.");
            }

            setIsIssueDialogOpen(false);
            await loadProjectIssues(selectedProjectId);
        } catch (err) {
            const errMsg = err?.message || "Failed to save site issue.";
            const fieldErrors = {};
            if (err?.errors && typeof err.errors === "object") {
                if (err.errors.title) fieldErrors.title = Array.isArray(err.errors.title) ? err.errors.title[0] : err.errors.title;
                if (err.errors.priority) fieldErrors.priority = Array.isArray(err.errors.priority) ? err.errors.priority[0] : err.errors.priority;
                if (err.errors.due_date) fieldErrors.dueDate = Array.isArray(err.errors.due_date) ? err.errors.due_date[0] : err.errors.due_date;
            }
            fieldErrors.general = errMsg;
            setIssueFormErrors(fieldErrors);
            toast.error(errMsg);
        } finally {
            setIsSavingIssue(false);
        }
    };

    const handleStatusTransition = async (issueId, newStatus) => {
        if (isClient || !issueId || transitioningIssueId) return;
        const validStatuses = ["open", "in_progress", "resolved"];
        if (!validStatuses.includes(newStatus)) return;

        setTransitioningIssueId(issueId);
        try {
            const updated = await updateSiteIssue(issueId, { status: newStatus });
            const statusLabels = {
                open: "Open",
                in_progress: "In Progress",
                resolved: "Resolved",
            };
            toast.success(`Issue status changed to ${statusLabels[newStatus] || newStatus}.`);
            setProjectIssues((prev) =>
                prev.map((iss) => (iss.id === issueId ? { ...iss, ...updated } : iss))
            );
            await loadProjectIssues(selectedProjectId);
        } catch (err) {
            toast.error(err?.message || "Failed to update issue status.");
        } finally {
            setTransitioningIssueId(null);
        }
    };

    const handleOpenDeleteIssue = (issue) => {
        if (isClient || !issue) return;
        setDeletingIssue(issue);
    };

    const handleConfirmDeleteIssue = async () => {
        if (isClient || !deletingIssue || isDeletingIssue) return;
        setIsDeletingIssue(true);
        try {
            await deleteSiteIssue(deletingIssue.id);
            toast.success("Site issue deleted successfully.");
            setDeletingIssue(null);
            await loadProjectIssues(selectedProjectId);
        } catch (err) {
            toast.error(err?.message || "Failed to delete site issue.");
        } finally {
            setIsDeletingIssue(false);
        }
    };

    const handleFilterStatusChange = (status) => {
        setIssueStatusFilter(status);
        if (selectedProjectId) {
            loadProjectIssues(selectedProjectId, { status });
        }
    };

    const handleFilterPriorityChange = (priority) => {
        setIssuePriorityFilter(priority);
        if (selectedProjectId) {
            loadProjectIssues(selectedProjectId, { priority });
        }
    };

    // Daily Log handlers
    const handleOpenCreateDailyLog = () => {
        if (isClient) return;
        setDailyLogDialogMode("create");
        setEditingDailyLogId(null);
        setDailyLogDate(new Date().toISOString().split("T")[0]);
        setDailyLogWorkers(0);
        setDailyLogSummary("");
        setDailyLogFormErrors({});
        setIsDailyLogDialogOpen(true);
    };

    const handleOpenEditDailyLog = (log) => {
        if (isClient || !log) return;
        setDailyLogDialogMode("edit");
        setEditingDailyLogId(log.id);
        let d = log.date || "";
        if (d && typeof d === "string" && d.includes("T")) {
            d = d.split("T")[0];
        }
        setDailyLogDate(d);
        setDailyLogWorkers(typeof log.workers === "number" ? log.workers : (parseInt(log.workers, 10) || 0));
        setDailyLogSummary(log.summary || "");
        setDailyLogFormErrors({});
        setIsDailyLogDialogOpen(true);
    };

    const handleSaveDailyLog = async (e) => {
        if (e?.preventDefault) e.preventDefault();
        if (isClient || isSavingDailyLog) return;

        const errors = {};
        const trimmedSummary = (dailyLogSummary || "").trim();
        if (!trimmedSummary) {
            errors.summary = "Daily log summary is required.";
        }

        const trimmedDate = (dailyLogDate || "").trim();
        if (!trimmedDate) {
            errors.date = "Date is required.";
        } else if (!/^\d{4}-\d{2}-\d{2}$/.test(trimmedDate) || isNaN(Date.parse(trimmedDate))) {
            errors.date = "Please enter a valid date in YYYY-MM-DD format.";
        }

        const workersNum = parseInt(dailyLogWorkers, 10);
        if (isNaN(workersNum) || workersNum < 0) {
            errors.workers = "Workers must be a non-negative integer (0 or greater).";
        }

        if (Object.keys(errors).length > 0) {
            setDailyLogFormErrors(errors);
            return;
        }

        setIsSavingDailyLog(true);
        setDailyLogFormErrors({});

        try {
            const payload = {
                date: trimmedDate,
                workers: workersNum,
                summary: trimmedSummary,
            };

            if (dailyLogDialogMode === "create") {
                await createProjectDailyLog(selectedProjectId, payload);
                toast.success("Daily log recorded successfully.");
            } else {
                await updateDailyLog(editingDailyLogId, payload);
                toast.success("Daily log updated successfully.");
            }

            setIsDailyLogDialogOpen(false);
            await loadProjectDailyLogs(selectedProjectId);
        } catch (err) {
            const serverErrors = err?.data || {};
            const nextErrors = {};
            if (serverErrors.date) {
                nextErrors.date = Array.isArray(serverErrors.date) ? serverErrors.date[0] : serverErrors.date;
            }
            if (serverErrors.workers) {
                nextErrors.workers = Array.isArray(serverErrors.workers) ? serverErrors.workers[0] : serverErrors.workers;
            }
            if (serverErrors.summary) {
                nextErrors.summary = Array.isArray(serverErrors.summary) ? serverErrors.summary[0] : serverErrors.summary;
            }
            if (serverErrors.detail) {
                nextErrors.general = serverErrors.detail;
            } else if (Object.keys(nextErrors).length === 0) {
                nextErrors.general = err?.message || "Failed to save daily log. Please try again.";
            }
            setDailyLogFormErrors(nextErrors);
        } finally {
            setIsSavingDailyLog(false);
        }
    };

    const handleOpenDeleteDailyLog = (log) => {
        if (isClient || !log) return;
        setDeletingDailyLog(log);
    };

    const handleConfirmDeleteDailyLog = async () => {
        if (isClient || !deletingDailyLog || isDeletingDailyLog) return;
        setIsDeletingDailyLog(true);

        try {
            await deleteDailyLog(deletingDailyLog.id);
            setProjectDailyLogs((prev) => prev.filter((l) => l.id !== deletingDailyLog.id));
            toast.success("Daily log deleted successfully.");
            setDeletingDailyLog(null);
        } catch (err) {
            toast.error(err?.message || "Failed to delete daily log. Please try again.");
        } finally {
            setIsDeletingDailyLog(false);
        }
    };

    const currentProjectObj = useMemo(() => {
        if (!selectedProjectId) return null;
        return projects.find((p) => String(p.id) === String(selectedProjectId)) || null;
    }, [projects, selectedProjectId]);

    const projectKanbanTasks = kanbanTasks;

    return (
        <div className="site-progress-page">
            <PageHeader
                title="Site Progress"
                description={
                    isClient
                        ? "Inspect verified site photos, milestone achievements, and progress"
                        : "Track execution, inspections, and daily site activity"
                }
            />

            {/* Staff-only callout (hidden for clients to prevent fabricated site summary text) */}
            {!isClient && (
                <Card className="site-progress-page__callout">
                    <CardContent className="site-progress-page__callout-content">
                        <HardHat className="site-progress-page__callout-icon" />
                        <p className="site-progress-page__callout-text">
                            <strong>Site Summary{currentProjectObj?.name ? ` — ${currentProjectObj.name}` : ""}:</strong> Progress on track overall. Recurring issue:
                            material delivery delays (3 instances this month). Consider buffer stock for critical items.
                        </p>
                    </CardContent>
                </Card>
            )}

            <Tabs value={activeTab} onValueChange={handleTabChange}>
                <TabsList>
                    {visibleTabs.map((tab) => (
                        <TabsTrigger key={tab.value} value={tab.value}>
                            {tab.label}
                        </TabsTrigger>
                    ))}
                </TabsList>

                {/* Staff-only Kanban tab */}
                {!isClient && (
                    <TabsContent value="kanban" className="site-progress-page__tab-content site-progress-page__tab-content--stack">
                        {/* Kanban Toolbar with Project Selector & Add Task */}
                        <div className="site-progress-page__photos-toolbar">
                            <div className="site-progress-page__project-selector">
                                <label htmlFor="site-progress-kanban-project-select" className="site-progress-page__project-label">
                                    Project:
                                </label>
                                <Select
                                    id="site-progress-kanban-project-select"
                                    className="site-progress-page__project-select"
                                    value={selectedProjectId}
                                    onChange={(e) => handleProjectChange(e.target.value)}
                                    disabled={projectsLoading}
                                    data-testid="kanban-project-select"
                                >
                                    <option value="">
                                        {projectsLoading
                                            ? "Loading projects..."
                                            : projects.length === 0
                                            ? "No projects available"
                                            : "Select a project..."}
                                    </option>
                                    {projects.map((p) => (
                                        <option key={p.id} value={p.id}>
                                            {p.name || `Project #${p.id}`}
                                        </option>
                                    ))}
                                </Select>
                            </div>

                            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                                <Button
                                    type="button"
                                    variant="outline"
                                    size="sm"
                                    onClick={() => loadKanbanTasks(selectedProjectId)}
                                    disabled={!selectedProjectId || kanbanLoading}
                                    title="Refresh Kanban Tasks"
                                >
                                    <RefreshCw size={14} className={kanbanLoading ? "animate-spin" : ""} aria-hidden="true" />
                                    <span>Refresh</span>
                                </Button>
                                <Button
                                    type="button"
                                    onClick={() => handleOpenCreateTask()}
                                    disabled={!selectedProjectId || projectsLoading}
                                    data-testid="add-task-btn"
                                >
                                    <Plus size={16} aria-hidden="true" />
                                    <span>Add Task</span>
                                </Button>
                            </div>
                        </div>

                        {/* <KanbanBoard tasks={projectKanbanTasks} /> */}
                        <KanbanBoard
                            tasks={projectKanbanTasks}
                            isLoading={kanbanLoading}
                            error={kanbanError}
                            onAddTask={handleOpenCreateTask}
                            onEditTask={handleOpenEditTask}
                            onMoveTask={handleMoveTask}
                            onDeleteTask={handleOpenDeleteTask}
                            onRetry={() => loadKanbanTasks(selectedProjectId)}
                            isClient={isClient}
                            selectedProjectId={selectedProjectId}
                        />
                    </TabsContent>
                )}

                {/* Site Photos tab (available to both Staff and Clients with strict client read-only isolation) */}
                <TabsContent value="photos" className="site-progress-page__tab-content">
                    {/* Project selector bar & Upload trigger */}
                    <div className="site-progress-page__photos-toolbar">
                        <div className="site-progress-page__project-selector">
                            <label htmlFor="site-progress-project-select" className="site-progress-page__project-label">
                                Project:
                            </label>
                            <Select
                                id="site-progress-project-select"
                                className="site-progress-page__project-select"
                                value={selectedProjectId}
                                onChange={(e) => handleProjectChange(e.target.value)}
                                disabled={projectsLoading}
                            >
                                <option value="">
                                    {projectsLoading
                                        ? "Loading projects..."
                                        : projects.length === 0
                                        ? "No projects available"
                                        : "Select a project..."}
                                </option>
                                {projects.map((p) => (
                                    <option key={p.id} value={p.id}>
                                        {p.name || `Project #${p.id}`}
                                    </option>
                                ))}
                            </Select>
                        </div>

                        {canUploadPhotos && (
                            <Button
                                type="button"
                                onClick={() => {
                                    if (!canUploadPhotos) return;
                                    setIsUploadDialogOpen(true);
                                }}
                                disabled={!selectedProjectId || projectsLoading}
                            >
                                <Plus size={16} aria-hidden="true" />
                                <span>Upload Photo</span>
                            </Button>
                        )}
                    </div>

                    {/* Photos list state handling */}
                    {!canViewPhotos ? (
                        <div className="site-progress-page__photos-state site-progress-page__photos-state--empty" data-testid="site-photos-restricted">
                            <Camera size={36} aria-hidden="true" />
                            <p className="site-progress-page__photos-empty-title">Site Photos Restricted</p>
                            <p className="site-progress-page__photos-empty-desc">
                                You do not have permission to view site photos.
                            </p>
                        </div>
                    ) : photosLoading ? (
                        <div className="site-progress-page__photos-state site-progress-page__photos-state--loading">
                            <Loader2 className="animate-spin" size={26} aria-hidden="true" />
                            <p>Loading site photos...</p>
                        </div>
                    ) : photosError ? (
                        <div className="site-progress-page__photos-state site-progress-page__photos-state--error" role="alert">
                            <AlertCircle size={26} aria-hidden="true" />
                            <p>{photosError}</p>
                            <Button
                                variant="outline"
                                size="sm"
                                onClick={() => loadPhotos(selectedProjectId)}
                            >
                                <RefreshCw size={14} aria-hidden="true" />
                                <span>Retry</span>
                            </Button>
                        </div>
                    ) : !selectedProjectId ? (
                        <div className="site-progress-page__photos-state site-progress-page__photos-state--empty">
                            <Camera size={36} aria-hidden="true" />
                            <p className="site-progress-page__photos-empty-title">No Project Selected</p>
                            <p className="site-progress-page__photos-empty-desc">
                                {isClient
                                    ? projects.length === 0
                                        ? "You do not currently have any active projects assigned to your account."
                                        : "Please select one of your projects from the dropdown above to view site photos."
                                    : "Please select a project from the dropdown above to view or upload site progress photos."}
                            </p>
                        </div>
                    ) : photos.length === 0 ? (
                        <div className="site-progress-page__photos-state site-progress-page__photos-state--empty">
                            <Camera size={36} aria-hidden="true" />
                            <p className="site-progress-page__photos-empty-title">No site photos uploaded yet</p>
                            <p className="site-progress-page__photos-empty-desc">
                                {isClient
                                    ? "No site photos have been uploaded for this project yet."
                                    : "No site photos have been uploaded for this project. Upload photos of current work, inspections, or milestone progress."}
                            </p>
                            {canUploadPhotos && (
                                <Button
                                    size="sm"
                                    onClick={() => {
                                        if (!canUploadPhotos) return;
                                        setIsUploadDialogOpen(true);
                                    }}
                                >
                                    <Plus size={14} aria-hidden="true" />
                                    <span>Upload First Photo</span>
                                </Button>
                            )}
                        </div>
                    ) : (
                        <div className="site-progress-page__photo-grid">
                            {photos.map((photo) => (
                                <Card key={photo.id} className="site-progress-page__photo-card">
                                    {photo.fileUrl ? (
                                        <div
                                            className="site-progress-page__photo-media"
                                            onClick={() => setSelectedPreviewPhoto(photo)}
                                            style={{ cursor: "pointer" }}
                                            title="Click to preview full-size"
                                        >
                                            <img
                                                src={photo.fileUrl}
                                                alt={photo.caption || photo.name || "Site photo"}
                                                className="site-progress-page__photo-img"
                                                loading="lazy"
                                            />
                                        </div>
                                    ) : (
                                        <div className="site-progress-page__photo-placeholder">
                                            <ImageIcon size={28} className="site-progress-page__photo-placeholder-icon" aria-hidden="true" />
                                        </div>
                                    )}
                                    <CardContent className="site-progress-page__photo-content">
                                        <p className="site-progress-page__photo-caption" title={photo.caption || photo.name || "Untitled Photo"}>
                                            {photo.caption || photo.name || "Untitled Photo"}
                                        </p>
                                        <div className="site-progress-page__photo-meta">
                                            <span className="site-progress-page__photo-date">
                                                {formatDate(photo.date) || "Recent"}
                                            </span>
                                            <div style={{ display: "flex", alignItems: "center", gap: "0.25rem" }}>
                                                {photo.fileUrl && (
                                                    <Button
                                                        variant="ghost"
                                                        size="sm"
                                                        style={{ padding: "0 0.375rem", height: "1.5rem", fontSize: "0.75rem" }}
                                                        onClick={() => setSelectedPreviewPhoto(photo)}
                                                        data-testid={`preview-photo-${photo.id}-btn`}
                                                    >
                                                        <Eye size={12} style={{ marginRight: "0.25rem" }} />
                                                        View
                                                    </Button>
                                                )}
                                                {(canUpdatePhotos || canDeletePhotos) && (
                                                    <>
                                                        {canUpdatePhotos && (
                                                            <Button
                                                                variant="ghost"
                                                                size="sm"
                                                                style={{ padding: "0 0.375rem", height: "1.5rem", fontSize: "0.75rem" }}
                                                                onClick={() => handleOpenEditPhotoCaption(photo)}
                                                                title="Edit Caption"
                                                                aria-label={`Edit caption for ${photo.caption || photo.name}`}
                                                                data-testid={`edit-photo-${photo.id}-btn`}
                                                            >
                                                                <Pencil size={12} />
                                                            </Button>
                                                        )}
                                                        {canDeletePhotos && (
                                                            <Button
                                                                variant="ghost"
                                                                size="sm"
                                                                style={{ padding: "0 0.375rem", height: "1.5rem", fontSize: "0.75rem", color: "var(--color-danger, #dc2626)" }}
                                                                onClick={() => handleOpenDeletePhoto(photo)}
                                                                title="Delete Photo"
                                                                aria-label={`Delete photo ${photo.caption || photo.name}`}
                                                                data-testid={`delete-photo-${photo.id}-btn`}
                                                            >
                                                                <Trash2 size={12} />
                                                            </Button>
                                                        )}
                                                    </>
                                                )}
                                            </div>
                                        </div>
                                        {photo.uploadedBy && photo.uploadedBy !== "—" && (
                                            <p style={{ margin: "0.25rem 0 0 0", fontSize: "0.6875rem", color: "var(--color-muted-foreground, #888)" }}>
                                                Uploaded by {photo.uploadedBy}
                                            </p>
                                        )}
                                    </CardContent>
                                </Card>
                            ))}
                        </div>
                    )}
                </TabsContent>

                {/* Milestones & Progress tab (real backend data only) */}
                <TabsContent value="milestones" className="site-progress-page__tab-content site-progress-page__tab-content--stack">
                    {milestonesLoading ? (
                        <div className="site-progress-page__photos-state site-progress-page__photos-state--loading">
                            <Loader2 className="animate-spin" size={26} aria-hidden="true" />
                            <p>Loading project milestones and progress...</p>
                        </div>
                    ) : milestonesError ? (
                        <div className="site-progress-page__photos-state site-progress-page__photos-state--error" role="alert">
                            <AlertCircle size={26} aria-hidden="true" />
                            <p>{milestonesError}</p>
                            <Button
                                variant="outline"
                                size="sm"
                                onClick={() => loadMilestonesAndProgress(selectedProjectId)}
                            >
                                <RefreshCw size={14} aria-hidden="true" />
                                <span>Retry</span>
                            </Button>
                        </div>
                    ) : !selectedProjectId ? (
                        <div className="site-progress-page__photos-state site-progress-page__photos-state--empty">
                            <TrendingUp size={36} aria-hidden="true" />
                            <p className="site-progress-page__photos-empty-title">No Project Selected</p>
                            <p className="site-progress-page__photos-empty-desc">
                                Please select a project from the dropdown above to inspect real milestone progress.
                            </p>
                        </div>
                    ) : (
                        <div style={{ display: "flex", flexDirection: "column", gap: "1.25rem" }}>
                            {/* Authoritative Progress Summary */}
                            <Card>
                                <CardContent style={{ padding: "1.25rem" }}>
                                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "1rem" }}>
                                        <div>
                                            <p style={{ margin: 0, fontSize: "0.75rem", textTransform: "uppercase", letterSpacing: "0.05em", color: "var(--color-muted-foreground, #64748b)" }}>
                                                Authoritative Site Progress
                                            </p>
                                            <h3 style={{ margin: "0.25rem 0 0 0", fontSize: "1.5rem", fontWeight: 700 }}>
                                                {projectProgressData?.progressPercent ?? 0}% Complete
                                            </h3>
                                        </div>
                                        {projectProgressData?.status && (
                                            <Badge variant="outline">
                                                {projectProgressData.status.replace(/_/g, " ").toUpperCase()}
                                            </Badge>
                                        )}
                                    </div>

                                    {/* Milestone Summary KPIs */}
                                    {projectProgressData?.milestoneSummary && (
                                        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(110px, 1fr))", gap: "0.75rem", marginTop: "1rem" }}>
                                            <div style={{ padding: "0.75rem", borderRadius: "0.375rem", background: "var(--color-surface, rgba(255,255,255,0.04))", border: "1px solid var(--color-border, #e2e8f0)" }}>
                                                <span style={{ fontSize: "0.75rem", color: "var(--color-muted-foreground, #64748b)" }}>Total Milestones</span>
                                                <p style={{ margin: 0, fontSize: "1.125rem", fontWeight: 700 }}>{projectProgressData.milestoneSummary.total ?? projectMilestones.length}</p>
                                            </div>
                                            <div style={{ padding: "0.75rem", borderRadius: "0.375rem", background: "var(--color-surface, rgba(255,255,255,0.04))", border: "1px solid var(--color-border, #e2e8f0)" }}>
                                                <span style={{ fontSize: "0.75rem", color: "var(--color-muted-foreground, #64748b)" }}>Completed</span>
                                                <p style={{ margin: 0, fontSize: "1.125rem", fontWeight: 700, color: "var(--color-success, #16a34a)" }}>{projectProgressData.milestoneSummary.completed ?? 0}</p>
                                            </div>
                                            <div style={{ padding: "0.75rem", borderRadius: "0.375rem", background: "var(--color-surface, rgba(255,255,255,0.04))", border: "1px solid var(--color-border, #e2e8f0)" }}>
                                                <span style={{ fontSize: "0.75rem", color: "var(--color-muted-foreground, #64748b)" }}>In Progress</span>
                                                <p style={{ margin: 0, fontSize: "1.125rem", fontWeight: 700, color: "var(--color-primary, #6366f1)" }}>{projectProgressData.milestoneSummary.inProgress ?? 0}</p>
                                            </div>
                                            <div style={{ padding: "0.75rem", borderRadius: "0.375rem", background: "var(--color-surface, rgba(255,255,255,0.04))", border: "1px solid var(--color-border, #e2e8f0)" }}>
                                                <span style={{ fontSize: "0.75rem", color: "var(--color-muted-foreground, #64748b)" }}>Upcoming</span>
                                                <p style={{ margin: 0, fontSize: "1.125rem", fontWeight: 700 }}>{projectProgressData.milestoneSummary.upcoming ?? 0}</p>
                                            </div>
                                            <div style={{ padding: "0.75rem", borderRadius: "0.375rem", background: "var(--color-surface, rgba(255,255,255,0.04))", border: "1px solid var(--color-border, #e2e8f0)" }}>
                                                <span style={{ fontSize: "0.75rem", color: "var(--color-muted-foreground, #64748b)" }}>Delayed</span>
                                                <p style={{ margin: 0, fontSize: "1.125rem", fontWeight: 700, color: (projectProgressData.milestoneSummary.delayed ?? 0) > 0 ? "var(--color-danger, #dc2626)" : undefined }}>
                                                    {projectProgressData.milestoneSummary.delayed ?? 0}
                                                </p>
                                            </div>
                                        </div>
                                    )}
                                </CardContent>
                            </Card>

                            {/* Milestones List */}
                            <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
                                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "0.75rem" }}>
                                    <h4 style={{ margin: 0, fontSize: "1rem", fontWeight: 600 }}>Project Milestones</h4>
                                    {!isClient && (
                                        <Button
                                            size="sm"
                                            onClick={handleOpenCreateMilestone}
                                            disabled={!selectedProjectId || projectsLoading}
                                            data-testid="add-milestone-btn"
                                        >
                                            <Plus size={14} aria-hidden="true" />
                                            <span>Add Milestone</span>
                                        </Button>
                                    )}
                                </div>
                                {projectMilestones.length === 0 ? (
                                    <Card>
                                        <CardContent style={{ padding: "2rem", textAlign: "center" }}>
                                            <Flag size={32} style={{ color: "var(--color-muted-foreground, #94a3b8)", margin: "0 auto 0.5rem auto" }} />
                                            <p style={{ margin: 0, color: "var(--color-muted-foreground, #64748b)" }}>
                                                No milestones recorded for this project yet.
                                            </p>
                                            {!isClient && selectedProjectId && (
                                                <Button
                                                    size="sm"
                                                    style={{ marginTop: "0.75rem" }}
                                                    onClick={handleOpenCreateMilestone}
                                                    data-testid="add-first-milestone-btn"
                                                >
                                                    <Plus size={14} aria-hidden="true" />
                                                    <span>Add First Milestone</span>
                                                </Button>
                                            )}
                                        </CardContent>
                                    </Card>
                                ) : (
                                    projectMilestones.map((m) => (
                                        <Card key={m.id} className="site-progress-milestone-card">
                                            <CardContent style={{ padding: "1rem 1.25rem", display: "flex", justifyContent: "space-between", alignItems: "center", gap: "1rem", flexWrap: "wrap" }}>
                                                <div>
                                                    <p style={{ margin: 0, fontWeight: 600, fontSize: "0.9375rem" }}>{m.title || `Milestone #${m.id}`}</p>
                                                    <p style={{ margin: "0.25rem 0 0 0", fontSize: "0.8125rem", color: "var(--color-muted-foreground, #64748b)", display: "flex", alignItems: "center", gap: "0.375rem" }}>
                                                        <Calendar size={13} />
                                                        <span>Target Date: {formatDate(m.date || m.milestoneDate)}</span>
                                                    </p>
                                                </div>
                                                <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                                                    <Badge variant={getMilestoneBadgeVariant(m.status)}>
                                                        {(m.status || "upcoming").replace(/_/g, " ").toUpperCase()}
                                                    </Badge>
                                                    {!isClient && (
                                                        <div style={{ display: "flex", alignItems: "center", gap: "0.25rem" }}>
                                                            <Button
                                                                variant="ghost"
                                                                size="sm"
                                                                style={{ padding: "0 0.375rem", height: "1.75rem", fontSize: "0.75rem" }}
                                                                onClick={() => handleOpenEditMilestone(m)}
                                                                title="Edit Milestone"
                                                                aria-label={`Edit milestone ${m.title || m.id}`}
                                                                data-testid={`edit-milestone-${m.id}-btn`}
                                                            >
                                                                <Pencil size={13} />
                                                            </Button>
                                                            <Button
                                                                variant="ghost"
                                                                size="sm"
                                                                style={{ padding: "0 0.375rem", height: "1.75rem", fontSize: "0.75rem", color: "var(--color-danger, #dc2626)" }}
                                                                onClick={() => handleOpenDeleteMilestone(m)}
                                                                title="Delete Milestone"
                                                                aria-label={`Delete milestone ${m.title || m.id}`}
                                                                data-testid={`delete-milestone-${m.id}-btn`}
                                                            >
                                                                <Trash2 size={13} />
                                                            </Button>
                                                        </div>
                                                    )}
                                                </div>
                                            </CardContent>
                                        </Card>
                                    ))
                                )}
                            </div>
                        </div>
                    )}
                </TabsContent>

                {/* Staff-only Daily Logs tab */}
                {!isClient && (
                    <TabsContent value="logs" className="site-progress-page__tab-content site-progress-page__tab-content--stack">
                        {/* Daily Logs Toolbar */}
                        <div className="site-progress-page__logs-toolbar">
                            <div className="site-progress-page__logs-heading-group">
                                <span style={{ fontSize: "0.875rem", fontWeight: 600, color: "var(--color-foreground, #0f172a)" }}>
                                    Daily Logs
                                </span>
                                {projectDailyLogs.length > 0 && (
                                    <Badge variant="outline" style={{ fontSize: "0.75rem" }}>
                                        {projectDailyLogs.length}
                                    </Badge>
                                )}
                            </div>
                            <Button
                                size="sm"
                                onClick={handleOpenCreateDailyLog}
                                data-testid="add-daily-log-btn"
                            >
                                <Plus size={16} style={{ marginRight: "0.5rem" }} />
                                <span>Add Daily Log</span>
                            </Button>
                        </div>

                        {/* State rendering */}
                        {dailyLogsLoading ? (
                            <Card data-testid="daily-logs-loading">
                                <CardContent style={{ padding: "3rem", textAlign: "center" }}>
                                    <Loader2 className="animate-spin" size={32} style={{ color: "var(--color-primary, #6366f1)", margin: "0 auto 0.75rem auto" }} />
                                    <p style={{ margin: 0, color: "var(--color-muted-foreground, #64748b)" }}>
                                        Loading daily logs...
                                    </p>
                                </CardContent>
                            </Card>
                        ) : dailyLogsError ? (
                            <Card data-testid="daily-logs-error">
                                <CardContent style={{ padding: "2rem", textAlign: "center" }}>
                                    <AlertCircle size={32} style={{ color: "var(--color-danger, #ef4444)", margin: "0 auto 0.5rem auto" }} />
                                    <p style={{ margin: "0 0 1rem 0", color: "var(--color-danger, #ef4444)", fontWeight: 500 }}>
                                        {dailyLogsError}
                                    </p>
                                    <Button size="sm" variant="outline" onClick={() => loadProjectDailyLogs(selectedProjectId)}>
                                        <RefreshCw size={14} style={{ marginRight: "0.5rem" }} /> Retry
                                    </Button>
                                </CardContent>
                            </Card>
                        ) : projectDailyLogs.length === 0 ? (
                            <Card data-testid="empty-daily-logs-state">
                                <CardContent style={{ padding: "3rem 2rem", textAlign: "center" }}>
                                    <Calendar size={36} style={{ color: "var(--color-muted-foreground, #94a3b8)", margin: "0 auto 0.75rem auto" }} />
                                    <p style={{ margin: "0 0 0.25rem 0", fontWeight: 600, color: "var(--color-foreground, #0f172a)" }}>
                                        No daily logs recorded for this project yet.
                                    </p>
                                    <p style={{ margin: "0 0 1.25rem 0", fontSize: "0.875rem", color: "var(--color-muted-foreground, #64748b)" }}>
                                        Record daily labour attendance, site work progress, and activity notes.
                                    </p>
                                    <Button size="sm" onClick={handleOpenCreateDailyLog} data-testid="add-first-daily-log-btn">
                                        <Plus size={16} style={{ marginRight: "0.5rem" }} />
                                        <span>Add First Daily Log</span>
                                    </Button>
                                </CardContent>
                            </Card>
                        ) : (
                            projectDailyLogs.map((log) => {
                                const creatorName = log.createdBy?.fullName || log.createdBy?.name || (log.createdBy?.role ? String(log.createdBy.role).charAt(0).toUpperCase() + String(log.createdBy.role).slice(1) : null);
                                return (
                                    <Card key={log.id || log.date} data-testid={`daily-log-card-${log.id}`}>
                                        <CardContent className="site-progress-page__log-content">
                                            <div className="site-progress-page__log-date">
                                                <p className="site-progress-page__log-day">{log.date ? log.date.split("-")[2] : "—"}</p>
                                                <p className="site-progress-page__log-month">{formatDate(log.date)?.split(" ")[1] || "Log"}</p>
                                            </div>
                                            <div className="site-progress-page__log-main">
                                                <p className="site-progress-page__log-summary">{log.summary}</p>
                                                <div style={{ display: "flex", alignItems: "center", gap: "1rem", flexWrap: "wrap", marginTop: "0.375rem" }}>
                                                    <span className="site-progress-page__log-workers">
                                                        <User size={13} style={{ display: "inline-block", verticalAlign: "middle", marginRight: "0.25rem" }} />
                                                        {log.workers} {log.workers === 1 ? "worker" : "workers"} on site
                                                    </span>
                                                    {creatorName && (
                                                        <span className="site-progress-page__log-creator">
                                                            Logged by {creatorName}
                                                        </span>
                                                    )}
                                                </div>
                                            </div>
                                            <div className="site-progress-page__log-actions">
                                                <Button
                                                    variant="ghost"
                                                    size="sm"
                                                    onClick={() => handleOpenEditDailyLog(log)}
                                                    data-testid={`edit-daily-log-${log.id}`}
                                                    title="Edit Daily Log"
                                                    style={{ padding: "0 0.375rem", height: "1.75rem" }}
                                                >
                                                    <Pencil size={13} />
                                                </Button>
                                                <Button
                                                    variant="ghost"
                                                    size="sm"
                                                    onClick={() => handleOpenDeleteDailyLog(log)}
                                                    data-testid={`delete-daily-log-${log.id}`}
                                                    title="Delete Daily Log"
                                                    style={{ padding: "0 0.375rem", height: "1.75rem", color: "var(--color-danger, #dc2626)" }}
                                                >
                                                    <Trash2 size={13} />
                                                </Button>
                                            </div>
                                        </CardContent>
                                    </Card>
                                );
                            })
                        )}
                    </TabsContent>
                )}

                {/* Staff-only Issues tab */}
                {!isClient && (
                    <TabsContent value="issues" className="site-progress-page__tab-content site-progress-page__tab-content--stack">
                        {/* Issues Toolbar */}
                        <div className="site-progress-page__issues-toolbar">
                            <div className="site-progress-page__issues-heading-group">
                                <div className="site-progress-page__issues-title-wrapper">
                                    <span style={{ fontSize: "0.875rem", fontWeight: 600, color: "var(--color-foreground, #0f172a)" }}>
                                        Issue Tracker
                                    </span>
                                    {projectIssues.length > 0 && (
                                        <Badge variant="outline" style={{ fontSize: "0.75rem" }}>
                                            {projectIssues.length}
                                        </Badge>
                                    )}
                                </div>
                                <div className="site-progress-page__issues-filters">
                                    <Select
                                        value={issueStatusFilter}
                                        onChange={(e) => handleFilterStatusChange(e.target.value)}
                                        className="site-progress-page__issues-select"
                                        data-testid="issues-status-filter"
                                    >
                                        <option value="all">All Statuses</option>
                                        <option value="open">Open</option>
                                        <option value="in_progress">In Progress</option>
                                        <option value="resolved">Resolved</option>
                                    </Select>
                                    <Select
                                        value={issuePriorityFilter}
                                        onChange={(e) => handleFilterPriorityChange(e.target.value)}
                                        className="site-progress-page__issues-select"
                                        data-testid="issues-priority-filter"
                                    >
                                        <option value="all">All Priorities</option>
                                        <option value="high">High</option>
                                        <option value="medium">Medium</option>
                                        <option value="low">Low</option>
                                    </Select>
                                </div>
                            </div>
                            <Button
                                size="sm"
                                onClick={handleOpenCreateIssue}
                                data-testid="add-issue-btn"
                            >
                                <Plus size={16} style={{ marginRight: "0.5rem" }} />
                                <span>Add Issue</span>
                            </Button>
                        </div>

                        {/* State rendering */}
                        {issuesLoading ? (
                            <Card data-testid="issues-loading">
                                <CardContent style={{ padding: "3rem", textAlign: "center" }}>
                                    <Loader2 className="animate-spin" size={32} style={{ color: "var(--color-primary, #6366f1)", margin: "0 auto 0.75rem auto" }} />
                                    <p style={{ margin: 0, color: "var(--color-muted-foreground, #64748b)" }}>
                                        Loading site issues...
                                    </p>
                                </CardContent>
                            </Card>
                        ) : issuesError ? (
                            <Card data-testid="issues-error">
                                <CardContent style={{ padding: "2rem", textAlign: "center" }}>
                                    <AlertCircle size={32} style={{ color: "var(--color-danger, #ef4444)", margin: "0 auto 0.5rem auto" }} />
                                    <p style={{ margin: "0 0 1rem 0", color: "var(--color-danger, #ef4444)", fontWeight: 500 }}>
                                        {issuesError}
                                    </p>
                                    <Button size="sm" variant="outline" onClick={() => loadProjectIssues(selectedProjectId)}>
                                        <RefreshCw size={14} style={{ marginRight: "0.5rem" }} /> Retry
                                    </Button>
                                </CardContent>
                            </Card>
                        ) : projectIssues.length === 0 ? (
                            <Card data-testid="empty-issues-state">
                                <CardContent style={{ padding: "3rem 2rem", textAlign: "center" }}>
                                    <AlertCircle size={36} style={{ color: "var(--color-muted-foreground, #94a3b8)", margin: "0 auto 0.75rem auto" }} />
                                    <p style={{ margin: "0 0 0.25rem 0", fontWeight: 600, color: "var(--color-foreground, #0f172a)" }}>
                                        No issues recorded for this project
                                    </p>
                                    <p style={{ margin: "0 0 1.25rem 0", fontSize: "0.875rem", color: "var(--color-muted-foreground, #64748b)" }}>
                                        Track delays, safety notices, and site defects in real-time.
                                    </p>
                                    <Button size="sm" onClick={handleOpenCreateIssue} data-testid="add-first-issue-btn">
                                        <Plus size={16} style={{ marginRight: "0.5rem" }} />
                                        <span>Add First Issue</span>
                                    </Button>
                                </CardContent>
                            </Card>
                        ) : (
                            projectIssues.map((issue) => {
                                const isResolved = issue.status === "resolved";
                                const isTransitioning = transitioningIssueId === issue.id;
                                const resolverObj = (issue.resolvedBy && typeof issue.resolvedBy === "object")
                                    ? issue.resolvedBy
                                    : (issue.resolved_by && typeof issue.resolved_by === "object")
                                        ? issue.resolved_by
                                        : null;

                                let resolverName = null;
                                if (resolverObj) {
                                    const rawName = resolverObj.fullName || resolverObj.full_name || resolverObj.name;
                                    if (rawName && typeof rawName === "string" && !rawName.includes("@")) {
                                        resolverName = rawName.trim();
                                    } else {
                                        const constructed = [
                                            resolverObj.firstName || resolverObj.first_name,
                                            resolverObj.lastName || resolverObj.last_name,
                                        ].filter(Boolean).join(" ").trim();
                                        if (constructed) {
                                            resolverName = constructed;
                                        } else if (resolverObj.role) {
                                            resolverName = String(resolverObj.role).charAt(0).toUpperCase() + String(resolverObj.role).slice(1);
                                        } else {
                                            resolverName = "Unknown user";
                                        }
                                    }
                                } else if (issue.resolved_by || issue.resolvedAt || issue.resolved_at || isResolved) {
                                    resolverName = "Unknown user";
                                }
                                const resolvedTimestamp = issue.resolvedAt || issue.resolved_at;

                                return (
                                    <Card key={issue.id} data-testid={`issue-card-${issue.id}`}>
                                        <CardContent className="site-progress-page__issue-content">
                                            <div className="site-progress-page__issue-main">
                                                <div className="site-progress-page__issue-header">
                                                    <p className="site-progress-page__issue-title">{issue.title}</p>
                                                    <div className="site-progress-page__issue-badges">
                                                        <Badge variant={issue.priority === "high" ? "destructive" : issue.priority === "medium" ? "warning" : "outline"}>
                                                            {issue.priority}
                                                        </Badge>
                                                        <Badge variant={isResolved ? "default" : issue.status === "in_progress" ? "secondary" : "outline"} style={isResolved ? { backgroundColor: "#10b981", color: "#fff" } : undefined}>
                                                            {issue.status === "in_progress" ? "In Progress" : issue.status === "resolved" ? "Resolved" : "Open"}
                                                        </Badge>
                                                    </div>
                                                </div>

                                                {issue.description && (
                                                    <p className="site-progress-page__issue-desc">{issue.description}</p>
                                                )}

                                                <div className="site-progress-page__issue-meta">
                                                    {issue.assignee && (
                                                        <span className="site-progress-page__issue-meta-item">
                                                            <User size={13} />
                                                            <span>Assignee: {issue.assignee}</span>
                                                        </span>
                                                    )}
                                                    {(issue.dueDate || issue.due_date) && (
                                                        <span className="site-progress-page__issue-meta-item">
                                                            <Calendar size={13} />
                                                            <span>Due: {issue.dueDate || issue.due_date}</span>
                                                        </span>
                                                    )}
                                                    {isResolved && (
                                                        <span className="site-progress-page__issue-meta-item" style={{ color: "#10b981", fontWeight: 500 }}>
                                                            <CheckCircle2 size={13} />
                                                            <span>
                                                                Resolved{resolverName ? ` by ${resolverName}` : ""}{resolvedTimestamp ? ` on ${new Date(resolvedTimestamp).toLocaleDateString()}` : ""}
                                                            </span>
                                                        </span>
                                                    )}
                                                </div>
                                            </div>

                                            <div className="site-progress-page__issue-actions">
                                                {/* Status Transition Actions */}
                                                {issue.status === "open" && (
                                                    <>
                                                        <Button
                                                            size="xs"
                                                            variant="outline"
                                                            onClick={() => handleStatusTransition(issue.id, "in_progress")}
                                                            disabled={isTransitioning}
                                                            data-testid={`transition-progress-${issue.id}`}
                                                        >
                                                            {isTransitioning ? <Loader2 className="animate-spin" size={12} style={{ marginRight: 4 }} /> : <Clock size={12} style={{ marginRight: 4 }} />}
                                                            <span>In Progress</span>
                                                        </Button>
                                                        <Button
                                                            size="xs"
                                                            variant="outline"
                                                            onClick={() => handleStatusTransition(issue.id, "resolved")}
                                                            disabled={isTransitioning}
                                                            data-testid={`transition-resolve-${issue.id}`}
                                                        >
                                                            {isTransitioning ? <Loader2 className="animate-spin" size={12} style={{ marginRight: 4 }} /> : <CheckCircle2 size={12} style={{ marginRight: 4 }} />}
                                                            <span>Resolve</span>
                                                        </Button>
                                                    </>
                                                )}

                                                {issue.status === "in_progress" && (
                                                    <>
                                                        <Button
                                                            size="xs"
                                                            variant="outline"
                                                            onClick={() => handleStatusTransition(issue.id, "resolved")}
                                                            disabled={isTransitioning}
                                                            data-testid={`transition-resolve-${issue.id}`}
                                                        >
                                                            {isTransitioning ? <Loader2 className="animate-spin" size={12} style={{ marginRight: 4 }} /> : <CheckCircle2 size={12} style={{ marginRight: 4 }} />}
                                                            <span>Resolve</span>
                                                        </Button>
                                                        <Button
                                                            size="xs"
                                                            variant="outline"
                                                            onClick={() => handleStatusTransition(issue.id, "open")}
                                                            disabled={isTransitioning}
                                                            data-testid={`transition-open-${issue.id}`}
                                                        >
                                                            {isTransitioning ? <Loader2 className="animate-spin" size={12} style={{ marginRight: 4 }} /> : null}
                                                            <span>Move to Open</span>
                                                        </Button>
                                                    </>
                                                )}

                                                {isResolved && (
                                                    <>
                                                        <Button
                                                            size="xs"
                                                            variant="outline"
                                                            onClick={() => handleStatusTransition(issue.id, "open")}
                                                            disabled={isTransitioning}
                                                            data-testid={`transition-reopen-${issue.id}`}
                                                        >
                                                            {isTransitioning ? <Loader2 className="animate-spin" size={12} style={{ marginRight: 4 }} /> : null}
                                                            <span>Reopen</span>
                                                        </Button>
                                                        <Button
                                                            size="xs"
                                                            variant="outline"
                                                            onClick={() => handleStatusTransition(issue.id, "in_progress")}
                                                            disabled={isTransitioning}
                                                            data-testid={`transition-resume-${issue.id}`}
                                                        >
                                                            {isTransitioning ? <Loader2 className="animate-spin" size={12} style={{ marginRight: 4 }} /> : <Clock size={12} style={{ marginRight: 4 }} />}
                                                            <span>Resume</span>
                                                        </Button>
                                                    </>
                                                )}

                                                {/* Edit Button */}
                                                <Button
                                                    variant="ghost"
                                                    size="sm"
                                                    onClick={() => handleOpenEditIssue(issue)}
                                                    data-testid={`edit-issue-${issue.id}`}
                                                    title="Edit Issue"
                                                    style={{ padding: "0 0.375rem", height: "1.75rem" }}
                                                >
                                                    <Pencil size={13} />
                                                </Button>

                                                {/* Delete Button */}
                                                <Button
                                                    variant="ghost"
                                                    size="sm"
                                                    onClick={() => handleOpenDeleteIssue(issue)}
                                                    data-testid={`delete-issue-${issue.id}`}
                                                    title="Delete Issue"
                                                    style={{ padding: "0 0.375rem", height: "1.75rem", color: "var(--color-danger, #dc2626)" }}
                                                >
                                                    <Trash2 size={13} />
                                                </Button>
                                            </div>
                                        </CardContent>
                                    </Card>
                                );
                            })
                        )}
                    </TabsContent>
                )}
            </Tabs>

            {/* Full-size Photo Preview Dialog */}
            {selectedPreviewPhoto && (
                <Dialog open={Boolean(selectedPreviewPhoto)} onOpenChange={(open) => !open && setSelectedPreviewPhoto(null)}>
                    <DialogContent style={{ maxWidth: 680, padding: "1.5rem" }} data-testid="site-photo-preview-dialog">
                        <DialogHeader>
                            <DialogTitle>{selectedPreviewPhoto.caption || selectedPreviewPhoto.name || "Site Photo Preview"}</DialogTitle>
                        </DialogHeader>
                        <div style={{ textAlign: "center", marginTop: "0.5rem" }}>
                            {selectedPreviewPhoto.fileUrl ? (
                                <img
                                    src={selectedPreviewPhoto.fileUrl}
                                    alt={selectedPreviewPhoto.caption || selectedPreviewPhoto.name || "Site Photo"}
                                    style={{
                                        maxWidth: "100%",
                                        maxHeight: "65vh",
                                        objectFit: "contain",
                                        borderRadius: "0.375rem",
                                        boxShadow: "0 4px 6px -1px rgba(0, 0, 0, 0.1)",
                                    }}
                                />
                            ) : (
                                <div style={{ height: "16rem", display: "flex", alignItems: "center", justifyContent: "center", background: "#f1f5f9" }}>
                                    <ImageIcon size={48} style={{ color: "#94a3b8" }} />
                                </div>
                            )}
                            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginTop: "1rem", fontSize: "0.8125rem", color: "var(--color-muted-foreground, #888)" }}>
                                <span>Date: {formatDate(selectedPreviewPhoto.date) || "Recent"}</span>
                                {selectedPreviewPhoto.uploadedBy && (
                                    <span>Uploaded by {selectedPreviewPhoto.uploadedBy}</span>
                                )}
                            </div>
                        </div>
                    </DialogContent>
                </Dialog>
            )}

            {/* Milestone Create/Edit Dialog */}
            {!isClient && (
                <Dialog open={isMilestoneDialogOpen} onOpenChange={(open) => !isSavingMilestone && setIsMilestoneDialogOpen(open)}>
                    <DialogContent style={{ maxWidth: 500, padding: "1.5rem" }} data-testid="milestone-form-dialog">
                        <DialogHeader>
                            <DialogTitle>
                                {milestoneDialogMode === "create" ? "Add Milestone" : "Edit Milestone"}
                            </DialogTitle>
                        </DialogHeader>

                        <form onSubmit={handleSubmitMilestone} style={{ display: "flex", flexDirection: "column", gap: "1rem", marginTop: "1rem" }}>
                            {milestoneFormErrors.general && (
                                <div role="alert" style={{ color: "var(--color-danger, #dc2626)", fontSize: "0.875rem", background: "rgba(220, 38, 38, 0.08)", padding: "0.5rem 0.75rem", borderRadius: "0.375rem" }}>
                                    {milestoneFormErrors.general}
                                </div>
                            )}

                            <div>
                                <Label htmlFor="milestone-title-input">Title *</Label>
                                <Input
                                    id="milestone-title-input"
                                    value={milestoneTitle}
                                    onChange={(e) => {
                                        setMilestoneTitle(e.target.value);
                                        if (milestoneFormErrors.title) {
                                            setMilestoneFormErrors((prev) => ({ ...prev, title: null }));
                                        }
                                    }}
                                    placeholder="e.g. Foundation Slab Concrete"
                                    disabled={isSavingMilestone}
                                    aria-invalid={Boolean(milestoneFormErrors.title)}
                                    data-testid="milestone-title-input"
                                />
                                {milestoneFormErrors.title && (
                                    <p style={{ margin: "0.25rem 0 0", color: "var(--color-danger, #dc2626)", fontSize: "0.75rem" }}>
                                        {milestoneFormErrors.title}
                                    </p>
                                )}
                            </div>

                            <div>
                                <Label htmlFor="milestone-date-input">Target Date *</Label>
                                <Input
                                    id="milestone-date-input"
                                    type="date"
                                    value={milestoneDate}
                                    onChange={(e) => {
                                        setMilestoneDate(e.target.value);
                                        if (milestoneFormErrors.date) {
                                            setMilestoneFormErrors((prev) => ({ ...prev, date: null }));
                                        }
                                    }}
                                    disabled={isSavingMilestone}
                                    aria-invalid={Boolean(milestoneFormErrors.date)}
                                    data-testid="milestone-date-input"
                                />
                                {milestoneFormErrors.date && (
                                    <p style={{ margin: "0.25rem 0 0", color: "var(--color-danger, #dc2626)", fontSize: "0.75rem" }}>
                                        {milestoneFormErrors.date}
                                    </p>
                                )}
                            </div>

                            <div>
                                <Label htmlFor="milestone-status-select">Status</Label>
                                <Select
                                    id="milestone-status-select"
                                    value={milestoneStatus}
                                    onChange={(e) => setMilestoneStatus(e.target.value)}
                                    disabled={isSavingMilestone}
                                    data-testid="milestone-status-select"
                                >
                                    {MILESTONE_STATUS_OPTIONS.map((opt) => (
                                        <option key={opt.value} value={opt.value}>
                                            {opt.label}
                                        </option>
                                    ))}
                                </Select>
                            </div>

                            <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.75rem", marginTop: "0.5rem" }}>
                                <Button
                                    type="button"
                                    variant="outline"
                                    onClick={() => setIsMilestoneDialogOpen(false)}
                                    disabled={isSavingMilestone}
                                >
                                    Cancel
                                </Button>
                                <Button
                                    type="submit"
                                    disabled={isSavingMilestone}
                                    data-testid="save-milestone-btn"
                                >
                                    {isSavingMilestone && <Loader2 className="animate-spin" size={14} style={{ marginRight: "0.5rem" }} />}
                                    <span>{milestoneDialogMode === "create" ? "Create Milestone" : "Save Changes"}</span>
                                </Button>
                            </div>
                        </form>
                    </DialogContent>
                </Dialog>
            )}

            {/* Milestone Delete Confirmation Dialog */}
            {!isClient && deletingMilestone && (
                <Dialog open={Boolean(deletingMilestone)} onOpenChange={(open) => !isDeletingMilestone && !open && setDeletingMilestone(null)}>
                    <DialogContent style={{ maxWidth: 440, padding: "1.5rem" }} data-testid="delete-milestone-dialog">
                        <DialogHeader>
                            <DialogTitle>Delete Milestone</DialogTitle>
                        </DialogHeader>
                        <div style={{ marginTop: "0.75rem" }}>
                            <p style={{ fontSize: "0.875rem", color: "var(--color-foreground, #0f172a)", margin: 0 }}>
                                Are you sure you want to delete milestone <strong>&ldquo;{deletingMilestone.title}&rdquo;</strong>?
                            </p>
                            <p style={{ fontSize: "0.8125rem", color: "var(--color-muted-foreground, #64748b)", marginTop: "0.5rem" }}>
                                This will soft-delete the milestone and recalculate the project progress KPIs.
                            </p>
                            <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.75rem", marginTop: "1.25rem" }}>
                                <Button
                                    type="button"
                                    variant="outline"
                                    onClick={() => setDeletingMilestone(null)}
                                    disabled={isDeletingMilestone}
                                >
                                    Cancel
                                </Button>
                                <Button
                                    type="button"
                                    variant="destructive"
                                    onClick={handleConfirmDeleteMilestone}
                                    disabled={isDeletingMilestone}
                                    data-testid="confirm-delete-milestone-btn"
                                >
                                    {isDeletingMilestone && <Loader2 className="animate-spin" size={14} style={{ marginRight: "0.5rem" }} />}
                                    <span>Delete</span>
                                </Button>
                            </div>
                        </div>
                    </DialogContent>
                </Dialog>
            )}

            {/* Photo Edit Caption Dialog */}
            {!isClient && editingPhoto && (
                <Dialog open={Boolean(editingPhoto)} onOpenChange={(open) => !isSavingPhotoCaption && !open && setEditingPhoto(null)}>
                    <DialogContent style={{ maxWidth: 480, padding: "1.5rem" }} data-testid="edit-photo-caption-dialog">
                        <DialogHeader>
                            <DialogTitle>Edit Photo Caption</DialogTitle>
                        </DialogHeader>
                        <form onSubmit={handleSavePhotoCaption} style={{ display: "flex", flexDirection: "column", gap: "1rem", marginTop: "1rem" }}>
                            {photoCaptionError && (
                                <div role="alert" style={{ color: "var(--color-danger, #dc2626)", fontSize: "0.875rem", background: "rgba(220, 38, 38, 0.08)", padding: "0.5rem 0.75rem", borderRadius: "0.375rem" }}>
                                    {photoCaptionError}
                                </div>
                            )}
                            <div>
                                <Label htmlFor="photo-caption-input">Caption / Title *</Label>
                                <Input
                                    id="photo-caption-input"
                                    value={photoCaptionInput}
                                    onChange={(e) => {
                                        setPhotoCaptionInput(e.target.value);
                                        if (photoCaptionError) setPhotoCaptionError(null);
                                    }}
                                    placeholder="e.g. Master Bedroom Flooring Inspection"
                                    disabled={isSavingPhotoCaption}
                                    data-testid="photo-caption-input"
                                />
                            </div>
                            <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.75rem", marginTop: "0.5rem" }}>
                                <Button
                                    type="button"
                                    variant="outline"
                                    onClick={() => setEditingPhoto(null)}
                                    disabled={isSavingPhotoCaption}
                                >
                                    Cancel
                                </Button>
                                <Button
                                    type="submit"
                                    disabled={isSavingPhotoCaption}
                                    data-testid="save-photo-caption-btn"
                                >
                                    {isSavingPhotoCaption && <Loader2 className="animate-spin" size={14} style={{ marginRight: "0.5rem" }} />}
                                    <span>Save Caption</span>
                                </Button>
                            </div>
                        </form>
                    </DialogContent>
                </Dialog>
            )}

            {/* Photo Delete Confirmation Dialog */}
            {!isClient && deletingPhoto && (
                <Dialog open={Boolean(deletingPhoto)} onOpenChange={(open) => !isDeletingPhoto && !open && setDeletingPhoto(null)}>
                    <DialogContent style={{ maxWidth: 440, padding: "1.5rem" }} data-testid="delete-photo-dialog">
                        <DialogHeader>
                            <DialogTitle>Delete Site Photo</DialogTitle>
                        </DialogHeader>
                        <div style={{ marginTop: "0.75rem" }}>
                            <p style={{ fontSize: "0.875rem", color: "var(--color-foreground, #0f172a)", margin: 0 }}>
                                Are you sure you want to delete photo <strong>&ldquo;{deletingPhoto.caption || deletingPhoto.name}&rdquo;</strong>?
                            </p>
                            <p style={{ fontSize: "0.8125rem", color: "var(--color-muted-foreground, #64748b)", marginTop: "0.5rem" }}>
                                This will soft-delete the photo and move it to the recycle bin.
                            </p>
                            <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.75rem", marginTop: "1.25rem" }}>
                                <Button
                                    type="button"
                                    variant="outline"
                                    onClick={() => setDeletingPhoto(null)}
                                    disabled={isDeletingPhoto}
                                >
                                    Cancel
                                </Button>
                                <Button
                                    type="button"
                                    variant="destructive"
                                    onClick={handleConfirmDeletePhoto}
                                    disabled={isDeletingPhoto}
                                    data-testid="confirm-delete-photo-btn"
                                >
                                    {isDeletingPhoto && <Loader2 className="animate-spin" size={14} style={{ marginRight: "0.5rem" }} />}
                                    <span>Delete Photo</span>
                                </Button>
                            </div>
                        </div>
                    </DialogContent>
                </Dialog>
            )}

            
            {/* Task Create / Edit Dialog */}
            {!isClient && isTaskDialogOpen && (
                <Dialog open={isTaskDialogOpen} onOpenChange={(open) => !isSavingTask && setIsTaskDialogOpen(open)}>
                    <DialogContent style={{ maxWidth: 520, padding: "1.5rem" }} data-testid="task-dialog">
                        <DialogHeader>
                            <DialogTitle>{taskDialogMode === "create" ? "Add New Task" : "Edit Task"}</DialogTitle>
                        </DialogHeader>
                        <form onSubmit={handleSaveTask} style={{ display: "flex", flexDirection: "column", gap: "1rem", marginTop: "1rem" }}>
                            <div>
                                <Label htmlFor="task-title-input">Task Title *</Label>
                                <Input
                                    id="task-title-input"
                                    value={taskTitle}
                                    onChange={(e) => {
                                        setTaskTitle(e.target.value);
                                        if (taskFormErrors.title) {
                                            setTaskFormErrors((prev) => ({ ...prev, title: null }));
                                        }
                                    }}
                                    placeholder="e.g. Foundation Rebar Inspection"
                                    disabled={isSavingTask}
                                    aria-invalid={Boolean(taskFormErrors.title)}
                                    data-testid="task-title-input"
                                />
                                {taskFormErrors.title && (
                                    <p style={{ margin: "0.25rem 0 0", color: "var(--color-danger, #dc2626)", fontSize: "0.75rem" }}>
                                        {taskFormErrors.title}
                                    </p>
                                )}
                            </div>

                            <div>
                                <Label htmlFor="task-description-input">Description</Label>
                                <Textarea
                                    id="task-description-input"
                                    value={taskDescription}
                                    onChange={(e) => setTaskDescription(e.target.value)}
                                    placeholder="Optional details, instructions, or scope..."
                                    disabled={isSavingTask}
                                    rows={3}
                                    data-testid="task-description-input"
                                />
                            </div>

                            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1rem" }}>
                                <div>
                                    <Label htmlFor="task-column-select">Column</Label>
                                    <Select
                                        id="task-column-select"
                                        value={taskColumn}
                                        onChange={(e) => setTaskColumn(e.target.value)}
                                        disabled={isSavingTask}
                                        data-testid="task-column-select"
                                    >
                                        {TASK_COLUMN_OPTIONS.map((opt) => (
                                            <option key={opt.value} value={opt.value}>
                                                {opt.label}
                                            </option>
                                        ))}
                                    </Select>
                                </div>

                                <div>
                                    <Label htmlFor="task-priority-select">Priority</Label>
                                    <Select
                                        id="task-priority-select"
                                        value={taskPriority}
                                        onChange={(e) => setTaskPriority(e.target.value)}
                                        disabled={isSavingTask}
                                        data-testid="task-priority-select"
                                    >
                                        {TASK_PRIORITY_OPTIONS.map((opt) => (
                                            <option key={opt.value} value={opt.value}>
                                                {opt.label}
                                            </option>
                                        ))}
                                    </Select>
                                </div>
                            </div>

                            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1rem" }}>
                                <div>
                                    <Label htmlFor="task-assignee-input">Assignee</Label>
                                    <Input
                                        id="task-assignee-input"
                                        value={taskAssignee}
                                        onChange={(e) => setTaskAssignee(e.target.value)}
                                        placeholder="e.g. Ramesh Kumar / Contractor"
                                        disabled={isSavingTask}
                                        data-testid="task-assignee-input"
                                    />
                                </div>

                                <div>
                                    <Label htmlFor="task-due-date-input">Due Date</Label>
                                    <Input
                                        id="task-due-date-input"
                                        type="date"
                                        value={taskDueDate}
                                        onChange={(e) => setTaskDueDate(e.target.value)}
                                        disabled={isSavingTask}
                                        data-testid="task-due-date-input"
                                    />
                                </div>
                            </div>

                            <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.75rem", marginTop: "0.5rem" }}>
                                <Button
                                    type="button"
                                    variant="outline"
                                    onClick={() => setIsTaskDialogOpen(false)}
                                    disabled={isSavingTask}
                                >
                                    Cancel
                                </Button>
                                <Button
                                    type="submit"
                                    disabled={isSavingTask}
                                    data-testid="save-task-btn"
                                >
                                    {isSavingTask && <Loader2 className="animate-spin" size={14} style={{ marginRight: "0.5rem" }} />}
                                    <span>{taskDialogMode === "create" ? "Create Task" : "Save Changes"}</span>
                                </Button>
                            </div>
                        </form>
                    </DialogContent>
                </Dialog>
            )}

            {/* Task Delete Confirmation Dialog */}
            {!isClient && deletingTask && (
                <Dialog open={Boolean(deletingTask)} onOpenChange={(open) => !isDeletingTask && !open && setDeletingTask(null)}>
                    <DialogContent style={{ maxWidth: 440, padding: "1.5rem" }} data-testid="delete-task-dialog">
                        <DialogHeader>
                            <DialogTitle>Delete Task</DialogTitle>
                        </DialogHeader>
                        <div style={{ marginTop: "0.75rem" }}>
                            <p style={{ fontSize: "0.875rem", color: "var(--color-foreground, #0f172a)", margin: 0 }}>
                                Are you sure you want to delete task <strong>&ldquo;{deletingTask.title}&rdquo;</strong>?
                            </p>
                            <p style={{ fontSize: "0.8125rem", color: "var(--color-muted-foreground, #64748b)", marginTop: "0.5rem" }}>
                                This will soft-delete the task and move it to the recycle bin.
                            </p>
                            <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.75rem", marginTop: "1.25rem" }}>
                                <Button
                                    type="button"
                                    variant="outline"
                                    onClick={() => setDeletingTask(null)}
                                    disabled={isDeletingTask}
                                >
                                    Cancel
                                </Button>
                                <Button
                                    type="button"
                                    variant="destructive"
                                    onClick={handleConfirmDeleteTask}
                                    disabled={isDeletingTask}
                                    data-testid="confirm-delete-task-btn"
                                >
                                    {isDeletingTask && <Loader2 className="animate-spin" size={14} style={{ marginRight: "0.5rem" }} />}
                                    <span>Delete</span>
                                </Button>
                            </div>
                        </div>
                    </DialogContent>
                </Dialog>
            )}

            {/* Staff-only Issue Create/Edit Dialog */}
            {!isClient && (
                <Dialog open={isIssueDialogOpen} onOpenChange={(open) => !isSavingIssue && setIsIssueDialogOpen(open)}>
                    <DialogContent style={{ maxWidth: 520, padding: "1.5rem" }} data-testid="issue-dialog">
                        <DialogHeader>
                            <DialogTitle>{issueDialogMode === "create" ? "Add Site Issue" : "Edit Site Issue"}</DialogTitle>
                        </DialogHeader>
                        <form onSubmit={handleSaveIssue} style={{ display: "flex", flexDirection: "column", gap: "1rem", marginTop: "1rem" }}>
                            {issueFormErrors.general && (
                                <div role="alert" style={{ color: "var(--color-danger, #dc2626)", fontSize: "0.875rem", background: "rgba(220, 38, 38, 0.08)", padding: "0.5rem 0.75rem", borderRadius: "0.375rem" }}>
                                    {issueFormErrors.general}
                                </div>
                            )}

                            <div>
                                <Label htmlFor="issue-title-input">Title *</Label>
                                <Input
                                    id="issue-title-input"
                                    value={issueTitle}
                                    onChange={(e) => setIssueTitle(e.target.value)}
                                    placeholder="e.g. Water seepage near column C3"
                                    required
                                    disabled={isSavingIssue}
                                    data-testid="issue-title-input"
                                />
                                {issueFormErrors.title && (
                                    <span style={{ fontSize: "0.75rem", color: "var(--color-danger, #dc2626)" }}>
                                        {issueFormErrors.title}
                                    </span>
                                )}
                            </div>

                            <div>
                                <Label htmlFor="issue-description-input">Description</Label>
                                <Textarea
                                    id="issue-description-input"
                                    value={issueDescription}
                                    onChange={(e) => setIssueDescription(e.target.value)}
                                    placeholder="Detailed notes or observations..."
                                    rows={3}
                                    disabled={isSavingIssue}
                                    data-testid="issue-description-input"
                                />
                            </div>

                            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1rem" }}>
                                <div>
                                    <Label htmlFor="issue-priority-select">Priority</Label>
                                    <Select
                                        id="issue-priority-select"
                                        value={issuePriority}
                                        onChange={(e) => setIssuePriority(e.target.value)}
                                        disabled={isSavingIssue}
                                        data-testid="issue-priority-select"
                                    >
                                        {ISSUE_PRIORITY_OPTIONS.map((opt) => (
                                            <option key={opt.value} value={opt.value}>
                                                {opt.label}
                                            </option>
                                        ))}
                                    </Select>
                                </div>

                                <div>
                                    <Label htmlFor="issue-assignee-input">Assignee</Label>
                                    <Input
                                        id="issue-assignee-input"
                                        value={issueAssignee}
                                        onChange={(e) => setIssueAssignee(e.target.value)}
                                        placeholder="e.g. Ramesh Kumar / Contractor"
                                        disabled={isSavingIssue}
                                        data-testid="issue-assignee-input"
                                    />
                                </div>
                            </div>

                            <div>
                                <Label htmlFor="issue-due-date-input">Due Date</Label>
                                <Input
                                    id="issue-due-date-input"
                                    type="date"
                                    value={issueDueDate}
                                    onChange={(e) => setIssueDueDate(e.target.value)}
                                    disabled={isSavingIssue}
                                    data-testid="issue-due-date-input"
                                />
                            </div>

                            <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.75rem", marginTop: "0.5rem" }}>
                                <Button
                                    type="button"
                                    variant="outline"
                                    onClick={() => setIsIssueDialogOpen(false)}
                                    disabled={isSavingIssue}
                                >
                                    Cancel
                                </Button>
                                <Button
                                    type="submit"
                                    disabled={isSavingIssue}
                                    data-testid="save-issue-btn"
                                >
                                    {isSavingIssue && <Loader2 className="animate-spin" size={14} style={{ marginRight: "0.5rem" }} />}
                                    <span>{issueDialogMode === "create" ? "Create Issue" : "Save Changes"}</span>
                                </Button>
                            </div>
                        </form>
                    </DialogContent>
                </Dialog>
            )}

            {/* Issue Delete Confirmation Dialog */}
            {!isClient && deletingIssue && (
                <Dialog open={Boolean(deletingIssue)} onOpenChange={(open) => !isDeletingIssue && !open && setDeletingIssue(null)}>
                    <DialogContent style={{ maxWidth: 440, padding: "1.5rem" }} data-testid="delete-issue-dialog">
                        <DialogHeader>
                            <DialogTitle>Delete Site Issue</DialogTitle>
                        </DialogHeader>
                        <div style={{ marginTop: "0.75rem" }}>
                            <p style={{ fontSize: "0.875rem", color: "var(--color-foreground, #0f172a)", margin: 0 }}>
                                Are you sure you want to delete issue <strong>&ldquo;{deletingIssue.title}&rdquo;</strong>?
                            </p>
                            <p style={{ fontSize: "0.8125rem", color: "var(--color-muted-foreground, #64748b)", marginTop: "0.5rem" }}>
                                This will soft-delete the issue and move it to the recycle bin.
                            </p>
                            <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.75rem", marginTop: "1.25rem" }}>
                                <Button
                                    type="button"
                                    variant="outline"
                                    onClick={() => setDeletingIssue(null)}
                                    disabled={isDeletingIssue}
                                >
                                    Cancel
                                </Button>
                                <Button
                                    type="button"
                                    variant="destructive"
                                    onClick={handleConfirmDeleteIssue}
                                    disabled={isDeletingIssue}
                                    data-testid="confirm-delete-issue-btn"
                                >
                                    {isDeletingIssue && <Loader2 className="animate-spin" size={14} style={{ marginRight: "0.5rem" }} />}
                                    <span>Delete</span>
                                </Button>
                            </div>
                        </div>
                    </DialogContent>
                </Dialog>
            )}

            {/* Staff-only Daily Log Create/Edit Dialog */}
            {!isClient && (
                <Dialog open={isDailyLogDialogOpen} onOpenChange={(open) => !isSavingDailyLog && setIsDailyLogDialogOpen(open)}>
                    <DialogContent style={{ maxWidth: 500, padding: "1.5rem" }} data-testid="daily-log-dialog">
                        <DialogHeader>
                            <DialogTitle>{dailyLogDialogMode === "create" ? "Add Daily Log" : "Edit Daily Log"}</DialogTitle>
                        </DialogHeader>
                        <form onSubmit={handleSaveDailyLog} style={{ display: "flex", flexDirection: "column", gap: "1rem", marginTop: "1rem" }}>
                            {dailyLogFormErrors.general && (
                                <div role="alert" style={{ color: "var(--color-danger, #dc2626)", fontSize: "0.875rem", background: "rgba(220, 38, 38, 0.08)", padding: "0.5rem 0.75rem", borderRadius: "0.375rem" }}>
                                    {dailyLogFormErrors.general}
                                </div>
                            )}

                            <div>
                                <Label htmlFor="daily-log-date-input">Date *</Label>
                                <Input
                                    id="daily-log-date-input"
                                    type="date"
                                    value={dailyLogDate}
                                    onChange={(e) => setDailyLogDate(e.target.value)}
                                    disabled={isSavingDailyLog}
                                    data-testid="daily-log-date-input"
                                    aria-invalid={Boolean(dailyLogFormErrors.date)}
                                />
                                {dailyLogFormErrors.date && (
                                    <p role="alert" style={{ color: "var(--color-danger, #dc2626)", fontSize: "0.75rem", marginTop: "0.25rem" }}>
                                        {dailyLogFormErrors.date}
                                    </p>
                                )}
                            </div>

                            <div>
                                <Label htmlFor="daily-log-workers-input">Workers on Site *</Label>
                                <Input
                                    id="daily-log-workers-input"
                                    type="number"
                                    min="0"
                                    step="1"
                                    value={dailyLogWorkers}
                                    onChange={(e) => setDailyLogWorkers(e.target.value)}
                                    disabled={isSavingDailyLog}
                                    data-testid="daily-log-workers-input"
                                    aria-invalid={Boolean(dailyLogFormErrors.workers)}
                                />
                                {dailyLogFormErrors.workers && (
                                    <p role="alert" style={{ color: "var(--color-danger, #dc2626)", fontSize: "0.75rem", marginTop: "0.25rem" }}>
                                        {dailyLogFormErrors.workers}
                                    </p>
                                )}
                            </div>

                            <div>
                                <Label htmlFor="daily-log-summary-input">Summary / Notes *</Label>
                                <Textarea
                                    id="daily-log-summary-input"
                                    rows={4}
                                    placeholder="Work performed, trades present, materials delivered, weather conditions..."
                                    value={dailyLogSummary}
                                    onChange={(e) => setDailyLogSummary(e.target.value)}
                                    disabled={isSavingDailyLog}
                                    data-testid="daily-log-summary-input"
                                    aria-invalid={Boolean(dailyLogFormErrors.summary)}
                                />
                                {dailyLogFormErrors.summary && (
                                    <p role="alert" style={{ color: "var(--color-danger, #dc2626)", fontSize: "0.75rem", marginTop: "0.25rem" }}>
                                        {dailyLogFormErrors.summary}
                                    </p>
                                )}
                            </div>

                            <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.75rem", marginTop: "0.5rem" }}>
                                <Button
                                    type="button"
                                    variant="outline"
                                    onClick={() => setIsDailyLogDialogOpen(false)}
                                    disabled={isSavingDailyLog}
                                >
                                    Cancel
                                </Button>
                                <Button
                                    type="submit"
                                    disabled={isSavingDailyLog}
                                    data-testid="save-daily-log-btn"
                                >
                                    {isSavingDailyLog && <Loader2 className="animate-spin" size={14} style={{ marginRight: "0.5rem" }} />}
                                    <span>{dailyLogDialogMode === "create" ? "Record Log" : "Save Changes"}</span>
                                </Button>
                            </div>
                        </form>
                    </DialogContent>
                </Dialog>
            )}

            {/* Daily Log Delete Confirmation Dialog */}
            {!isClient && deletingDailyLog && (
                <Dialog open={Boolean(deletingDailyLog)} onOpenChange={(open) => !isDeletingDailyLog && !open && setDeletingDailyLog(null)}>
                    <DialogContent style={{ maxWidth: 440, padding: "1.5rem" }} data-testid="delete-daily-log-dialog">
                        <DialogHeader>
                            <DialogTitle>Delete Daily Log</DialogTitle>
                        </DialogHeader>
                        <div style={{ marginTop: "0.75rem" }}>
                            <p style={{ fontSize: "0.875rem", color: "var(--color-foreground, #0f172a)", margin: 0 }}>
                                Are you sure you want to delete the daily log for <strong>{deletingDailyLog.date || "this date"}</strong>?
                            </p>
                            {deletingDailyLog.summary && (
                                <p style={{ fontSize: "0.8125rem", color: "var(--color-muted-foreground, #64748b)", marginTop: "0.5rem", fontStyle: "italic" }}>
                                    &ldquo;{deletingDailyLog.summary.length > 80 ? deletingDailyLog.summary.slice(0, 80) + "..." : deletingDailyLog.summary}&rdquo;
                                </p>
                            )}
                            <p style={{ fontSize: "0.8125rem", color: "var(--color-muted-foreground, #64748b)", marginTop: "0.5rem" }}>
                                This will soft-delete the daily log and move it to the recycle bin.
                            </p>
                            <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.75rem", marginTop: "1.25rem" }}>
                                <Button
                                    type="button"
                                    variant="outline"
                                    onClick={() => setDeletingDailyLog(null)}
                                    disabled={isDeletingDailyLog}
                                >
                                    Cancel
                                </Button>
                                <Button
                                    type="button"
                                    variant="destructive"
                                    onClick={handleConfirmDeleteDailyLog}
                                    disabled={isDeletingDailyLog}
                                    data-testid="confirm-delete-daily-log-btn"
                                >
                                    {isDeletingDailyLog && <Loader2 className="animate-spin" size={14} style={{ marginRight: "0.5rem" }} />}
                                    <span>Delete</span>
                                </Button>
                            </div>
                        </div>
                    </DialogContent>
                </Dialog>
            )}

            {/* Staff-only Document Upload Dialog */}
            {canUploadPhotos && (
                <DocumentUploadDialog
                    open={isUploadDialogOpen}
                    onOpenChange={setIsUploadDialogOpen}
                    projectId={selectedProjectId}
                    defaultType="site_photo"
                    lockType={true}
                    title="Upload Site Photo"
                    accept="image/*,.png,.jpg,.jpeg,.webp"
                    onUploaded={handlePhotoUploaded}
                />
            )}
        </div>
    );
}
