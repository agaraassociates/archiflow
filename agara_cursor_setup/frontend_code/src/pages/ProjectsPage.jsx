import { useEffect, useState, useMemo, useCallback } from "react";
import { Link, useNavigate } from "react-router-dom";
import { toast } from "sonner";
import {
  Plus,
  MapPin,
  User,
  DollarSign,
  Search,
  X,
  ChevronLeft,
  ChevronRight,
  RotateCcw,
  Trash2,
  Briefcase,
  CheckCircle2,
} from "lucide-react";
import { getProjects, mapApiProjects, mapApiProject, apiGet, parsePaginationPath } from "@/lib/api";
import { PageHeader } from "@/components/templates/page-header";
import { StatusChip } from "@/components/atoms/status-chip";
import { Card, CardContent } from "@/components/common/Card";
import { Button } from "@/components/common/Button";
import { Progress } from "@/components/ui/progress";
import { Badge } from "@/components/common/Badge";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { SERVICE_TYPE_LABELS } from "@/lib/constants/onboarding";
import { formatCurrency, cx } from "@/lib/utils";
import {
  completeProjectRecord,
  fetchCompletedProjects,
  permanentDeleteProjectRecord,
} from "@/services/projectsService";
import { getAuthUser, isClientUser, isFounder } from "@/lib/auth/session";
import "@/assets/styles/pages/ProjectsPage.scss";

const STATUS_FILTERS = [
  { id: "all", label: "All" },
  { id: "planning", label: "Planning" },
  { id: "in_progress", label: "In Progress" },
  { id: "on_hold", label: "On Hold" },
  { id: "cancelled", label: "Cancelled" },
];

const PAGE_SIZE = 6;

function toTitleCase(value) {
  if (!value) return "";
  return String(value)
    .replace(/[_-]+/g, " ")
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

export function ProjectsPage() {
  const navigate = useNavigate();
  const [authUser] = useState(() => getAuthUser());

  const isClient = isClientUser(authUser);

  // Permanent deletion is strictly Founder-only across the platform.
  const canPermanentlyDelete = useMemo(() => isFounder(authUser), [authUser]);

  // Clients cannot move projects to completed
  const canCompleteProjects = useMemo(() => {
    return !isClient;
  }, [isClient]);

  const [activeTab, setActiveTab] = useState("active");
  const [projects, setProjects] = useState([]);
  const [completedProjects, setCompletedProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [completedLoading, setCompletedLoading] = useState(false);
  const [error, setError] = useState(null);
  const [completedError, setCompletedError] = useState(null);
  const [apiMeta, setApiMeta] = useState({ count: 0, loadedCount: 0, countMismatch: false, next: null, previous: null });

  // Dialog states
  const [completeConfirmOpen, setCompleteConfirmOpen] = useState(false);
  const [permanentDeleteConfirmOpen, setPermanentDeleteConfirmOpen] = useState(false);
  const [selectedProject, setSelectedProject] = useState(null);
  const [completing, setCompleting] = useState(false);
  const [permanentDeleting, setPermanentDeleting] = useState(false);

  // Filter & Search states (for Active Projects)
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedStatus, setSelectedStatus] = useState("all");
  const [currentPage, setCurrentPage] = useState(1);

  const loadAllProjects = async () => {
    setLoading(true);
    setError(null);

    try {
      // 1. Fetch initial Projects page
      const initialRes = await getProjects({}, { responseKey: "raw" });

      const initialList = Array.isArray(initialRes)
        ? initialRes
        : Array.isArray(initialRes?.data)
          ? initialRes.data
          : Array.isArray(initialRes?.results)
            ? initialRes.results
            : [];

      const expectedCount = Number(initialRes?.count ?? initialList.length);
      let nextUrl = initialRes?.next || null;
      const accumulated = [...initialList];

      // 2. Fetch subsequent pages while next is non-null
      while (nextUrl) {
        const nextPath = parsePaginationPath(nextUrl);
        if (!nextPath) break;

        const nextPageRes = await apiGet(nextPath, { responseKey: "raw" });

        const pageData = Array.isArray(nextPageRes)
          ? nextPageRes
          : Array.isArray(nextPageRes?.data)
            ? nextPageRes.data
            : Array.isArray(nextPageRes?.results)
              ? nextPageRes.results
              : [];
        accumulated.push(...pageData);
        nextUrl = nextPageRes?.next || null;
      }

      // 3. Deduplicate by actual project ID preserving stable ordering
      const seenIds = new Set();
      const deduplicated = [];
      for (const item of accumulated) {
        if (item && item.id != null) {
          if (!seenIds.has(item.id)) {
            seenIds.add(item.id);
            deduplicated.push(item);
          }
        } else if (item) {
          deduplicated.push(item);
        }
      }

      // 4. Completeness check
      const hasMismatch = expectedCount > 0 && deduplicated.length !== expectedCount;
      if (hasMismatch) {
        console.warn(
          `[ProjectsPage] Record count mismatch: expected ${expectedCount} from backend count, but loaded ${deduplicated.length} unique records.`
        );
      }

      // 5. Update state only after complete fetch succeeds
      const list = mapApiProjects(deduplicated);
      setProjects(list);
      setApiMeta({
        count: expectedCount,
        loadedCount: list.length,
        countMismatch: hasMismatch,
        next: null,
        previous: null,
      });
      setLoading(false);
    } catch (err) {
      setError(err?.message || "Failed to load projects. Incomplete data was not displayed.");
      setLoading(false);
    }
  };

  const loadCompletedProjects = useCallback(() => {
    if (isClient) return;
    setCompletedLoading(true);
    setCompletedError(null);

    fetchCompletedProjects()
      .then((data) => {
        setCompletedProjects(Array.isArray(data) ? data : []);
        setCompletedLoading(false);
      })
      .catch((err) => {
        setCompletedError(err?.message || "Failed to load completed projects.");
        setCompletedLoading(false);
      });
  }, [isClient]);

  useEffect(() => {
    loadAllProjects();
    if (!isClient) {
      loadCompletedProjects();
    }
  }, [isClient, loadCompletedProjects]);

  // Filter out completed projects from active list (they live in the dedicated Completed tab)
  const activeProjects = useMemo(() => {
    return projects.filter((p) => p.status !== "completed");
  }, [projects]);

  // Status counts calculated from loaded active projects
  const statusCounts = useMemo(() => {
    const counts = { all: activeProjects.length, planning: 0, in_progress: 0, on_hold: 0, cancelled: 0 };
    activeProjects.forEach((p) => {
      if (counts[p.status] !== undefined) {
        counts[p.status] += 1;
      }
    });
    return counts;
  }, [activeProjects]);

  // Client-side filtering across name, clientName, location, and city
  const filteredProjects = useMemo(() => {
    const term = searchQuery.trim().toLowerCase();
    return activeProjects.filter((project) => {
      // Status match
      const matchesStatus = selectedStatus === "all" || project.status === selectedStatus;
      if (!matchesStatus) return false;

      // Search match across available frontend fields
      if (!term) return true;
      const name = String(project.name || "").toLowerCase();
      const clientName = String(project.clientName || "").toLowerCase();
      const location = String(project.location || "").toLowerCase();
      const city = String(project.city || "").toLowerCase();

      return (
        name.includes(term) ||
        clientName.includes(term) ||
        location.includes(term) ||
        city.includes(term)
      );
    });
  }, [activeProjects, selectedStatus, searchQuery]);

  // Pagination calculation
  const totalPages = Math.max(1, Math.ceil(filteredProjects.length / PAGE_SIZE));
  const safeCurrentPage = Math.min(currentPage, totalPages);

  const paginatedProjects = useMemo(() => {
    const startIndex = (safeCurrentPage - 1) * PAGE_SIZE;
    return filteredProjects.slice(startIndex, startIndex + PAGE_SIZE);
  }, [filteredProjects, safeCurrentPage]);

  const startIndex = filteredProjects.length === 0 ? 0 : (safeCurrentPage - 1) * PAGE_SIZE + 1;
  const endIndex = Math.min(safeCurrentPage * PAGE_SIZE, filteredProjects.length);

  const handleSearchChange = (e) => {
    setSearchQuery(e.target.value);
    setCurrentPage(1);
  };

  const handleClearSearch = () => {
    setSearchQuery("");
    setCurrentPage(1);
  };

  const handleStatusChange = (statusId) => {
    setSelectedStatus(statusId);
    setCurrentPage(1);
  };

  const handleResetAllFilters = () => {
    setSearchQuery("");
    setSelectedStatus("all");
    setCurrentPage(1);
  };

  const handleConfirmComplete = async () => {
    if (!selectedProject?.id || completing) return;
    setCompleting(true);
    try {
      const res = await completeProjectRecord(selectedProject.id);
      const rawItem = (res && res.id != null) ? res : (res?.data && res.data.id != null) ? res.data : null;
      if (!rawItem) {
        throw new Error("Server confirmed completion but returned an invalid project record.");
      }
      const completedItem = mapApiProject(rawItem);
      toast.success(`Project "${selectedProject.name}" moved to Completed.`);
      setProjects((prev) => prev.filter((p) => String(p.id) !== String(selectedProject.id)));
      setCompletedProjects((prev) => [completedItem, ...prev.filter((p) => String(p.id) !== String(selectedProject.id))]);
      setApiMeta((prev) => ({
        ...prev,
        count: Math.max(0, prev.count - 1),
        loadedCount: Math.max(0, prev.loadedCount - 1),
      }));
      setCompleteConfirmOpen(false);
      setSelectedProject(null);
    } catch (err) {
      toast.error(err?.message || "Failed to mark project as completed.");
    } finally {
      setCompleting(false);
    }
  };

  const handleConfirmPermanentDelete = async () => {
    if (!canPermanentlyDelete || !selectedProject?.id || permanentDeleting) return;
    setPermanentDeleting(true);
    try {
      await permanentDeleteProjectRecord(selectedProject.id, { actor: authUser });
      toast.success(`Project "${selectedProject.name}" permanently deleted.`);
      setCompletedProjects((prev) => prev.filter((p) => String(p.id) !== String(selectedProject.id)));
      setPermanentDeleteConfirmOpen(false);
      setSelectedProject(null);
    } catch (err) {
      toast.error(err?.message || "Failed to permanently delete project.");
    } finally {
      setPermanentDeleting(false);
    }
  };

  const hasActiveFilters = searchQuery.trim() !== "" || selectedStatus !== "all";

  return (
    <div className="projects-page">
      <PageHeader title="Projects" description="Manage your architecture and design projects">
        {!isClient && (
          <Button className="projects-page__action-btn" data-testid="new-project-btn" asChild>
            <Link to="/app/projects/new">
              <Plus className="projects-page__action-icon" /> New Project
            </Link>
          </Button>
        )}
      </PageHeader>

      <Tabs value={isClient ? "active" : activeTab} onValueChange={setActiveTab} className="projects-page__tabs">
        <TabsList>
          <TabsTrigger value="active" data-testid="tab-active-projects">
            Active Projects
            <span className="projects-page__tab-count">{activeProjects.length}</span>
          </TabsTrigger>
          {!isClient && (
            <TabsTrigger value="completed" data-testid="tab-completed-projects">
              Completed
              <span className="projects-page__tab-count">{completedProjects.length}</span>
            </TabsTrigger>
          )}
        </TabsList>

        <TabsContent value="active">
          {/* Search and Filters Toolbar */}
          <div className="projects-page__toolbar">
            <div className="projects-page__search-wrap">
              <Search className="projects-page__search-icon" aria-hidden="true" />
              <input
                type="text"
                className="projects-page__search-input"
                placeholder="Search by project name, client, or location..."
                value={searchQuery}
                onChange={handleSearchChange}
                aria-label="Search projects"
              />
              {searchQuery && (
                <button
                  type="button"
                  className="projects-page__search-clear-btn"
                  onClick={handleClearSearch}
                  aria-label="Clear search"
                  title="Clear search"
                >
                  <X className="projects-page__clear-icon" />
                </button>
              )}
            </div>

            {/* Status Filter Tabs */}
            <div className="projects-page__filter-bar" role="tablist" aria-label="Filter projects by status">
              {STATUS_FILTERS.map((tab) => {
                const isActive = selectedStatus === tab.id;
                const count = statusCounts[tab.id] ?? 0;
                return (
                  <button
                    key={tab.id}
                    type="button"
                    role="tab"
                    aria-selected={isActive}
                    className={cx(
                      "projects-page__filter-pill",
                      isActive && "projects-page__filter-pill--active"
                    )}
                    onClick={() => handleStatusChange(tab.id)}
                  >
                    <span>{tab.label}</span>
                    <span className="projects-page__filter-count">{count}</span>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Active Filter Metadata */}
          {hasActiveFilters && (
            <div className="projects-page__active-filter-meta">
              <span>
                Filtering by:{" "}
                {searchQuery && (
                  <strong>"{searchQuery}"</strong>
                )}
                {searchQuery && selectedStatus !== "all" && " + "}
                {selectedStatus !== "all" && (
                  <strong>{STATUS_FILTERS.find((f) => f.id === selectedStatus)?.label}</strong>
                )}
              </span>
              <button
                type="button"
                className="projects-page__reset-link-btn"
                onClick={handleResetAllFilters}
              >
                <RotateCcw className="projects-page__reset-icon" /> Reset all
              </button>
            </div>
          )}

          {loading ? (
            <div style={{ padding: "3rem", textAlign: "center" }}>
              <p>Loading projects...</p>
            </div>
          ) : error ? (
            <div style={{ padding: "3rem", textAlign: "center" }}>
              <p>{error}</p>
            </div>
          ) : projects.length === 0 ? (
            <div className="projects-page__empty-wrap">
              <p className="projects-page__empty-text">No projects found.</p>
            </div>
          ) : filteredProjects.length === 0 ? (
            <div className="projects-page__empty-wrap">
              <p className="projects-page__empty-heading">No matching projects</p>
              <p className="projects-page__empty-text">
                No projects matched your criteria
                {searchQuery ? ` for "${searchQuery}"` : ""}
                {selectedStatus !== "all" ? ` with status "${STATUS_FILTERS.find((f) => f.id === selectedStatus)?.label}"` : ""}.
              </p>
              <Button variant="outline" size="sm" onClick={handleResetAllFilters} className="projects-page__empty-reset-btn">
                <RotateCcw className="projects-page__reset-icon" /> Clear Filters
              </Button>
            </div>
          ) : (
            <>
              <div className="projects-page__grid">
                {paginatedProjects.map((project) => {
                  const projectTypeLabel = toTitleCase(project.type || project.projectType);
                  const locationLabel = [project.location, project.city].filter(Boolean).join(", ");
                  const plotArea = project.constructionDetails?.plotArea || project.constructionDetails?.builtUpArea;
                  const plotLabel = plotArea ? `${plotArea} sq.ft` : null;
                  const locationPlot = [locationLabel, plotLabel].filter(Boolean).join(" · ");
                  const badges = project.serviceTypes || [];
                  const visibleBadges = badges.slice(0, 3);
                  const extraBadgeCount = badges.length > 3 ? badges.length - 3 : 0;

                  return (
                    <Link key={project.id} to={`/app/projects/${project.id}`} className="projects-page__card-link">
                      <Card className="projects-page__card">
                        <div className="projects-page__card-banner">
                          {canCompleteProjects && (
                            <button
                              type="button"
                              className="projects-page__complete-btn"
                              title={`Move ${project.name} to Completed`}
                              aria-label={`Move ${project.name} to Completed`}
                              data-testid={`complete-project-btn-${project.id}`}
                              onClick={(e) => {
                                e.preventDefault();
                                e.stopPropagation();
                                setSelectedProject(project);
                                setCompleteConfirmOpen(true);
                              }}
                            >
                              <CheckCircle2 className="projects-page__complete-icon" />
                            </button>
                          )}
                          <div className="projects-page__status-overlay">
                            <StatusChip status={project.status} />
                          </div>
                        </div>
                        <CardContent className="projects-page__card-content">
                          <div className="projects-page__card-heading">
                            <h3 className="projects-page__project-name">{project.name}</h3>
                            <p className="projects-page__project-type">{projectTypeLabel}</p>
                          </div>

                          <div className="projects-page__info-row">
                            {locationPlot ? (
                              <p className="projects-page__info-item">
                                <MapPin className="projects-page__info-icon" />
                                <span>{locationPlot}</span>
                              </p>
                            ) : null}
                          </div>

                          <div className="projects-page__info-row">
                            <p className="projects-page__info-item">
                              <User className="projects-page__info-icon" />
                              <span>{project.clientName}</span>
                            </p>
                          </div>

                          <div className="projects-page__badge-row">
                            {visibleBadges.map((service) => (
                              <Badge key={service} variant="outline" className="projects-page__type-badge">
                                {SERVICE_TYPE_LABELS[service] || toTitleCase(service)}
                              </Badge>
                            ))}
                            {extraBadgeCount > 0 && (
                              <Badge variant="outline" className="projects-page__type-badge">
                                +{extraBadgeCount}
                              </Badge>
                            )}
                          </div>

                          <div className="projects-page__progress-block">
                            <div className="projects-page__progress-label-row">
                              <span>Progress</span>
                              <strong>{project.progress}%</strong>
                            </div>
                            <Progress value={project.progress} className="projects-page__progress" />
                          </div>

                          {!isClient && (
                            <div className="projects-page__budget-row">
                              <div className="projects-page__budget-meta">
                                <DollarSign className="projects-page__budget-icon" />
                                <span>Budget</span>
                              </div>
                              <span className="projects-page__budget-value">{formatCurrency(project.budget)}</span>
                            </div>
                          )}
                        </CardContent>
                      </Card>
                    </Link>
                  );
                })}
              </div>

              {/* Pagination Controls */}
              {totalPages > 1 && (
                <div className="projects-page__pagination">
                  <div className="projects-page__pagination-info">
                    Showing <strong>{startIndex}</strong>–<strong>{endIndex}</strong> of <strong>{filteredProjects.length}</strong> projects
                    {activeProjects.length !== filteredProjects.length && (
                      <span className="projects-page__pagination-total-note">
                        {" "}(filtered from {activeProjects.length} total)
                      </span>
                    )}
                    {apiMeta.countMismatch && (
                      <span className="projects-page__pagination-mismatch-note" title={`Server reported ${apiMeta.count} records, loaded ${apiMeta.loadedCount} unique records.`}>
                        {" "}({apiMeta.loadedCount} of {apiMeta.count} loaded)
                      </span>
                    )}
                  </div>
                  <div className="projects-page__pagination-nav">
                    <Button
                      variant="outline"
                      size="sm"
                      className="projects-page__pagination-btn"
                      onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
                      disabled={safeCurrentPage <= 1}
                      aria-label="Previous page"
                    >
                      <ChevronLeft className="projects-page__nav-icon" /> Previous
                    </Button>

                    <div className="projects-page__page-numbers">
                      {Array.from({ length: totalPages }, (_, i) => i + 1).map((pageNum) => (
                        <button
                          key={pageNum}
                          type="button"
                          className={cx(
                            "projects-page__page-num-btn",
                            pageNum === safeCurrentPage && "projects-page__page-num-btn--active"
                          )}
                          onClick={() => setCurrentPage(pageNum)}
                          aria-label={`Go to page ${pageNum}`}
                          aria-current={pageNum === safeCurrentPage ? "page" : undefined}
                        >
                          {pageNum}
                        </button>
                      ))}
                    </div>

                    <Button
                      variant="outline"
                      size="sm"
                      className="projects-page__pagination-btn"
                      onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
                      disabled={safeCurrentPage >= totalPages}
                      aria-label="Next page"
                    >
                      Next <ChevronRight className="projects-page__nav-icon" />
                    </Button>
                  </div>
                </div>
              )}
            </>
          )}
        </TabsContent>

        {/* Completed Tab (Studio Staff Only) */}
        {!isClient && (
          <TabsContent value="completed">
            {completedLoading ? (
              <Card>
                <CardContent style={{ padding: "3rem", textAlign: "center" }}>
                  <p className="projects-page__empty-text">Loading completed projects...</p>
                </CardContent>
              </Card>
            ) : completedError ? (
              <Card>
                <CardContent style={{ padding: "3rem", textAlign: "center" }}>
                  <div style={{ width: "100%" }}>
                    <p className="projects-page__empty-heading" style={{ color: "var(--color-danger, #ef4444)" }}>
                      Failed to load completed projects
                    </p>
                    <p className="projects-page__empty-text" style={{ marginTop: "0.5rem" }}>
                      {completedError}
                    </p>
                    <div style={{ marginTop: "1rem" }}>
                      <Button variant="outline" size="sm" onClick={loadCompletedProjects}>
                        Try Again
                      </Button>
                    </div>
                  </div>
                </CardContent>
              </Card>
            ) : completedProjects.length === 0 ? (
              <div className="projects-page__empty-wrap">
                <p className="projects-page__empty-heading">No completed projects</p>
                <p className="projects-page__empty-text">
                  Projects marked as completed will appear here.
                </p>
              </div>
            ) : (
              <div className="projects-page__recycle-list">
                {completedProjects.map((project) => {
                  const projectTypeLabel = toTitleCase(project.type || project.projectType);
                  const locationLabel = [project.location, project.city].filter(Boolean).join(", ");
                  return (
                    <Card
                      key={project.id}
                      className="projects-page__recycle-card projects-page__recycle-card--clickable"
                      data-testid={`completed-project-card-${project.id}`}
                      onClick={() => navigate(`/app/projects/${project.id}`)}
                    >
                      <CardContent className="projects-page__recycle-content">
                        <div className="projects-page__recycle-icon-wrap" style={{ color: "var(--color-success, #10b981)" }}>
                          <Briefcase className="projects-page__recycle-icon" />
                        </div>
                        <div className="projects-page__recycle-info">
                          <div className="projects-page__recycle-title-row">
                            <Link
                              to={`/app/projects/${project.id}`}
                              className="projects-page__recycle-name"
                              title={project.name}
                              onClick={(e) => e.stopPropagation()}
                            >
                              {project.name}
                            </Link>
                            <StatusChip status="completed" />
                            <Badge variant="outline" className="projects-page__type-badge">
                              {projectTypeLabel}
                            </Badge>
                          </div>
                          <div className="projects-page__recycle-details">
                            <span className="projects-page__recycle-detail-item">
                              <User size={13} className="projects-page__info-icon" />
                              {project.clientName}
                            </span>
                            {locationLabel && (
                              <span className="projects-page__recycle-detail-item">
                                <MapPin size={13} className="projects-page__info-icon" />
                                {locationLabel}
                              </span>
                            )}
                            {!isClient && project.budget > 0 && (
                              <span className="projects-page__recycle-detail-item">
                                <DollarSign size={13} className="projects-page__info-icon" />
                                {formatCurrency(project.budget)}
                              </span>
                            )}
                          </div>
                          <div className="projects-page__recycle-meta">
                            <span className="projects-page__deletion-meta">
                              {project.completedAt ? `Completed on ${project.completedAt}` : (project.updatedAt ? `Updated ${project.updatedAt.slice(0, 10)}` : "Completed")}
                            </span>
                          </div>
                        </div>
                        {canPermanentlyDelete && (
                          <div className="projects-page__recycle-action">
                            <Button
                              variant="outline"
                              size="sm"
                              className="projects-page__btn projects-page__btn--permanent-delete"
                              onClick={(e) => {
                                e.stopPropagation();
                                setSelectedProject(project);
                                setPermanentDeleteConfirmOpen(true);
                              }}
                              disabled={permanentDeleting}
                              aria-label={`Permanently delete ${project.name}`}
                              title={`Permanently delete ${project.name}`}
                              data-testid={`permanent-delete-project-btn-${project.id}`}
                            >
                              <Trash2 size={13} aria-hidden="true" />
                              <span>Delete Permanently</span>
                            </Button>
                          </div>
                        )}
                      </CardContent>
                    </Card>
                  );
                })}
              </div>
            )}
          </TabsContent>
        )}
      </Tabs>

      {/* Move to Completed Confirmation Dialog */}
      <Dialog
        open={completeConfirmOpen}
        onOpenChange={(open) => {
          if (!completing) {
            setCompleteConfirmOpen(open);
            if (!open) setSelectedProject(null);
          }
        }}
      >
        <DialogContent className="project-complete-dialog" data-testid="complete-confirm-dialog">
          <DialogHeader>
            <DialogTitle>Move Project to Completed</DialogTitle>
          </DialogHeader>
          <p className="project-complete-dialog__message">
            Are you sure you want to mark <strong>"{selectedProject?.name}"</strong> as completed? It will be moved to the Completed section.
          </p>
          <div className="project-complete-dialog__actions">
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                setCompleteConfirmOpen(false);
                setSelectedProject(null);
              }}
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

      {/* Permanent Delete Confirmation Dialog */}
      <Dialog
        open={permanentDeleteConfirmOpen}
        onOpenChange={(open) => {
          if (!permanentDeleting) {
            setPermanentDeleteConfirmOpen(open);
            if (!open) setSelectedProject(null);
          }
        }}
      >
        <DialogContent className="project-permanent-delete-dialog" data-testid="permanent-delete-confirm-dialog">
          <DialogHeader>
            <DialogTitle>Permanently Delete Project</DialogTitle>
          </DialogHeader>
          <p className="project-permanent-delete-dialog__message">
            This action cannot be undone. Are you sure you want to permanently delete <strong>"{selectedProject?.name}"</strong>? All project data will be permanently removed from the system.
          </p>
          <div className="project-permanent-delete-dialog__actions">
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                setPermanentDeleteConfirmOpen(false);
                setSelectedProject(null);
              }}
              disabled={permanentDeleting}
            >
              Cancel
            </Button>
            <Button
              variant="destructive"
              size="sm"
              onClick={handleConfirmPermanentDelete}
              disabled={permanentDeleting}
              data-testid="confirm-permanent-delete-btn"
            >
              {permanentDeleting ? "Deleting Permanently..." : "Delete Permanently"}
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}
