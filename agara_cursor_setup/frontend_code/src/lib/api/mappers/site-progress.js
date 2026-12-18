/**
 * Site Progress, Milestone, and Task API mappers.
 * Normalizes backend responses from /api/projects/<id>/milestones/,
 * /api/projects/<id>/tasks/, /api/tasks/<id>/,
 * and /api/projects/<id>/progress/ into the frontend contract.
 */

export function mapApiTask(raw) {
  if (!raw) return null;
  const task = raw.data || raw;
  const dueDate = task.dueDate || task.due_date || null;
  const projectObj = (typeof task.project === "object" && task.project !== null) ? task.project : {};
  return {
    id: task.id,
    projectId: task.projectId ?? task.project_id ?? projectObj.id ?? (typeof task.project === "number" ? task.project : null),
    title: task.title || "",
    description: task.description || "",
    column: task.column || "todo",
    priority: task.priority || "medium",
    assignee: task.assignee || "",
    dueDate: dueDate,
    due_date: dueDate,
    order: typeof task.order === "number" ? task.order : 0,
    createdAt: task.createdAt || task.created_at || null,
    updatedAt: task.updatedAt || task.updated_at || null,
  };
}

export function mapApiTasks(payload) {
  if (!payload) return [];
  const list = Array.isArray(payload)
    ? payload
    : Array.isArray(payload.data)
      ? payload.data
      : Array.isArray(payload.results)
        ? payload.results
        : [];
  return list.map(mapApiTask).filter(Boolean);
}

export function mapApiMilestone(raw) {
  if (!raw) return null;
  const projectObj = (typeof raw.project === "object" && raw.project !== null) ? raw.project : {};
  const milestoneDate = raw.milestoneDate || raw.milestone_date || raw.date || "";
  return {
    id: raw.id,
    projectId: raw.projectId || raw.project_id || projectObj.id,
    projectName: raw.projectName || raw.project_name || projectObj.name || "",
    title: raw.title || "",
    date: milestoneDate,
    milestoneDate: milestoneDate,
    status: raw.status || "upcoming",
  };
}

export function mapApiMilestones(payload) {
  if (!payload) return [];
  const list = Array.isArray(payload)
    ? payload
    : Array.isArray(payload.data)
      ? payload.data
      : Array.isArray(payload.results)
        ? payload.results
        : [];
  return list.map(mapApiMilestone).filter(Boolean);
}

export function mapApiProjectProgress(raw) {
  if (!raw) return null;
  const data = raw.data || raw.progress || raw;
  const ms = data.milestoneSummary || data.milestone_summary || {};
  return {
    projectId: data.projectId ?? data.project_id,
    projectName: data.projectName || data.project_name || "",
    status: data.status || "",
    isActive: data.isActive ?? data.is_active ?? true,
    progressPercent: data.progress ?? data.progress_percent ?? 0,
    progress: data.progress ?? data.progress_percent ?? 0,
    milestoneSummary: {
      total: ms.total ?? 0,
      upcoming: ms.upcoming ?? 0,
      inProgress: ms.inProgress ?? ms.in_progress ?? 0,
      in_progress: ms.inProgress ?? ms.in_progress ?? 0,
      completed: ms.completed ?? 0,
      delayed: ms.delayed ?? 0,
    },
  };
}

export function mapApiIssue(raw) {
  if (!raw) return null;
  const issue = raw.data || raw;
  const dueDate = issue.dueDate || issue.due_date || null;
  const resolvedAt = issue.resolvedAt || issue.resolved_at || null;
  const projectObj = (typeof issue.project === "object" && issue.project !== null) ? issue.project : {};

  // Normalize resolvedBy object, ensuring email is never used as display name
  const rawResolver = (issue.resolvedBy && typeof issue.resolvedBy === "object")
    ? issue.resolvedBy
    : (issue.resolved_by && typeof issue.resolved_by === "object")
      ? issue.resolved_by
      : null;

  let resolvedBy = null;
  if (rawResolver) {
    const rawFullName = rawResolver.fullName || rawResolver.full_name || rawResolver.name;
    const constructedName = [
      rawResolver.firstName || rawResolver.first_name,
      rawResolver.lastName || rawResolver.last_name,
    ].filter(Boolean).join(" ").trim();

    let displayName = "Unknown user";
    if (rawFullName && typeof rawFullName === "string" && !rawFullName.includes("@")) {
      displayName = rawFullName.trim();
    } else if (constructedName) {
      displayName = constructedName;
    } else if (rawResolver.role) {
      displayName = String(rawResolver.role).charAt(0).toUpperCase() + String(rawResolver.role).slice(1);
    }

    resolvedBy = {
      id: rawResolver.id,
      name: displayName,
      fullName: displayName,
      full_name: displayName,
      email: rawResolver.email || "",
      role: rawResolver.role || "",
    };
  }

  return {
    id: issue.id,
    projectId: issue.projectId ?? issue.project_id ?? projectObj.id ?? (typeof issue.project === "number" ? issue.project : null),
    title: issue.title || "",
    description: issue.description || "",
    priority: issue.priority || "medium",
    status: issue.status || "open",
    assignee: issue.assignee || "",
    dueDate: dueDate,
    due_date: dueDate,
    resolvedAt: resolvedAt,
    resolved_at: resolvedAt,
    resolvedBy: resolvedBy,
    resolved_by: typeof issue.resolved_by === "number" ? issue.resolved_by : (resolvedBy?.id || null),
    createdAt: issue.createdAt || issue.created_at || null,
    updatedAt: issue.updatedAt || issue.updated_at || null,
  };
}

export function mapApiIssues(payload) {
  if (!payload) return [];
  const list = Array.isArray(payload)
    ? payload
    : Array.isArray(payload.data)
      ? payload.data
      : Array.isArray(payload.results)
        ? payload.results
        : [];
  return list.map(mapApiIssue).filter(Boolean);
}

export function mapApiDailyLog(raw) {
  if (!raw) return null;
  const log = raw.data || raw;
  const projectObj = (typeof log.project === "object" && log.project !== null) ? log.project : {};

  // Normalize createdBy object, ensuring email is never used as display name
  const rawCreator = (log.createdBy && typeof log.createdBy === "object")
    ? log.createdBy
    : (log.created_by && typeof log.created_by === "object")
      ? log.created_by
      : null;

  let createdBy = null;
  if (rawCreator) {
    const rawFullName = rawCreator.fullName || rawCreator.full_name || rawCreator.name;
    const constructedName = [
      rawCreator.firstName || rawCreator.first_name,
      rawCreator.lastName || rawCreator.last_name,
    ].filter(Boolean).join(" ").trim();

    let displayName = "Unknown user";
    if (rawFullName && typeof rawFullName === "string" && !rawFullName.includes("@")) {
      displayName = rawFullName.trim();
    } else if (constructedName) {
      displayName = constructedName;
    } else if (rawCreator.role) {
      displayName = String(rawCreator.role).charAt(0).toUpperCase() + String(rawCreator.role).slice(1);
    }

    createdBy = {
      id: rawCreator.id,
      name: displayName,
      fullName: displayName,
      full_name: displayName,
      email: rawCreator.email || "",
      role: rawCreator.role || "",
    };
  }

  return {
    id: log.id,
    projectId: log.projectId ?? log.project_id ?? projectObj.id ?? (typeof log.project === "number" ? log.project : null),
    date: log.date || "",
    workers: typeof log.workers === "number" ? log.workers : (parseInt(log.workers, 10) || 0),
    summary: log.summary || "",
    createdBy: createdBy,
    created_by: typeof log.created_by === "number" ? log.created_by : (createdBy?.id || null),
    createdAt: log.createdAt || log.created_at || null,
    updatedAt: log.updatedAt || log.updated_at || null,
  };
}

export function mapApiDailyLogs(payload) {
  if (!payload) return [];
  const list = Array.isArray(payload)
    ? payload
    : Array.isArray(payload.data)
      ? payload.data
      : Array.isArray(payload.results)
        ? payload.results
        : [];
  return list.map(mapApiDailyLog).filter(Boolean);
}

