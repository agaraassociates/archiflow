"use client";

import { useEffect, useState, useCallback } from "react";
import { useSearchParams } from "react-router-dom";
import { getProjects, mapApiProjects } from "@/lib/api";
import { PageHeader } from "@/components/templates/page-header";
import { ProjectQueriesTab } from "@/components/organisms/project-queries-tab";
import { Button } from "@/components/common/Button";
import {
  FolderKanban,
  HelpCircle,
  AlertCircle,
  Loader2,
  RefreshCw,
} from "lucide-react";
import "@/assets/styles/pages/ClientQueriesPage.scss";

/**
 * Dedicated Queries & Communication page for Client Portal users.
 * Automatically scopes project selection to only projects belonging to the client.
 */
export function ClientQueriesPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [selectedProjectId, setSelectedProjectId] = useState(null);

  const loadClientProjects = useCallback(async () => {
    setLoading(true);
    setError(null);

    try {
      const res = await getProjects({}, { responseKey: "raw" });
      const rawList = Array.isArray(res)
        ? res
        : Array.isArray(res?.data)
          ? res.data
          : Array.isArray(res?.results)
            ? res.results
            : [];
      const mapped = mapApiProjects(rawList);
      setProjects(mapped);

      // Determine selected project:
      // 1. From URL param ?projectId=...
      // 2. Default to the first project
      const queryProjectId = searchParams.get("projectId") || searchParams.get("project");
      const matched = mapped.find((p) => String(p.id) === String(queryProjectId));

      if (matched) {
        setSelectedProjectId(matched.id);
      } else if (mapped.length > 0) {
        setSelectedProjectId(mapped[0].id);
      } else {
        setSelectedProjectId(null);
      }
    } catch (err) {
      setError(err?.message || "Failed to load your projects.");
      setProjects([]);
      setSelectedProjectId(null);
    } finally {
      setLoading(false);
    }
  }, [searchParams]);

  useEffect(() => {
    void loadClientProjects();
  }, [loadClientProjects]);

  const handleProjectSelect = (projectId) => {
    setSelectedProjectId(projectId);
    setSearchParams((prev) => {
      const next = new URLSearchParams(prev);
      next.set("projectId", projectId);
      return next;
    });
  };

  return (
    <div className="client-queries-page">
      <div className="client-queries-page__header-bar">
        <PageHeader
          title="Queries & Communication"
          description="Ask questions, track updates, and communicate with your project team."
        />

        {projects.length > 1 && (
          <div className="client-queries-page__selector-card">
            <label
              htmlFor="client-project-selector"
              className="client-queries-page__selector-label"
            >
              <FolderKanban className="client-queries-page__selector-icon" />
              Active Project
            </label>
            <select
              id="client-project-selector"
              className="client-queries-page__select"
              value={selectedProjectId || ""}
              onChange={(e) => handleProjectSelect(e.target.value)}
            >
              {projects.map((project) => (
                <option key={project.id} value={project.id}>
                  {project.name} {project.code ? `(${project.code})` : ""}
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      {loading ? (
        <div className="client-queries-page__loading">
          <Loader2 className="w-8 h-8 animate-spin text-primary" />
          <p className="text-sm text-muted-foreground">Loading your project communication...</p>
        </div>
      ) : error ? (
        <div className="client-queries-page__error">
          <AlertCircle className="client-queries-page__error-icon" />
          <h3 className="client-queries-page__error-title">Unable to Load Projects</h3>
          <p className="client-queries-page__error-desc">{error}</p>
          <Button variant="outline" size="sm" onClick={loadClientProjects}>
            <RefreshCw className="w-4 h-4 mr-2" />
            Retry
          </Button>
        </div>
      ) : projects.length === 0 ? (
        <div className="client-queries-page__empty">
          <HelpCircle className="client-queries-page__empty-icon" />
          <h3 className="client-queries-page__empty-title">No Projects Found</h3>
          <p className="client-queries-page__empty-desc">
            You do not currently have any active projects linked to your account.
            Once a project is assigned to you by the studio, you will be able to raise
            and manage queries here.
          </p>
        </div>
      ) : (
        <div className="client-queries-page__content">
          {selectedProjectId && (
            <ProjectQueriesTab
              key={selectedProjectId}
              projectId={selectedProjectId}
            />
          )}
        </div>
      )}
    </div>
  );
}
export default ClientQueriesPage;
