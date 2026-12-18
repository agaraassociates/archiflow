"use client";
import React from "react";
import { Card, CardContent } from "@/components/common/Card";
import { Badge } from "@/components/common/Badge";
import { Button } from "@/components/common/Button";
import { Skeleton } from "@/components/ui/skeleton";
import {
    DropdownMenu,
    DropdownMenuContent,
    DropdownMenuItem,
    DropdownMenuLabel,
    DropdownMenuSeparator,
    DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
    AlertCircle,
    ArrowRight,
    Calendar,
    CheckCircle2,
    Clock,
    FolderKanban,
    MoreVertical,
    Pencil,
    Plus,
    RefreshCw,
    Trash2,
    User,
} from "lucide-react";
import { cx } from "@/lib/utils";
import "@/assets/styles/components/KanbanBoard.scss";

export const KANBAN_COLUMNS = [
    { id: "todo", title: "To Do", modifier: "todo" },
    { id: "in_progress", title: "In Progress", modifier: "in-progress" },
    { id: "inspection", title: "Inspection", modifier: "inspection" },
    { id: "done", title: "Done", modifier: "done" },
];

const priorityColors = {
    high: "destructive",
    medium: "warning",
    low: "outline",
};

function formatTaskDate(dateValue) {
    if (!dateValue) return "";
    const date = new Date(dateValue);
    if (Number.isNaN(date.getTime())) return String(dateValue);
    return new Intl.DateTimeFormat("en", {
        day: "numeric",
        month: "short",
        year: "numeric",
    }).format(date);
}

export function KanbanBoard({
    tasks = [],
    isLoading = false,
    error = null,
    onAddTask,
    onEditTask,
    onMoveTask,
    onDeleteTask,
    onRetry,
    isClient = false,
    selectedProjectId,
    className,
}) {
    if (error) {
        return (
            <div className="site-progress-page__photos-state site-progress-page__photos-state--error" role="alert">
                <AlertCircle size={26} aria-hidden="true" />
                <p>{error}</p>
                {onRetry && (
                    <Button variant="outline" size="sm" onClick={onRetry}>
                        <RefreshCw size={14} aria-hidden="true" />
                        <span>Retry</span>
                    </Button>
                )}
            </div>
        );
    }

    if (!selectedProjectId) {
        return (
            <div className="site-progress-page__photos-state site-progress-page__photos-state--empty">
                <FolderKanban size={36} aria-hidden="true" />
                <p className="site-progress-page__photos-empty-title">No Project Selected</p>
                <p className="site-progress-page__photos-empty-desc">
                    Please select a project from the dropdown above to view and manage Kanban tasks.
                </p>
            </div>
        );
    }

    return (
        <div className={cx("kanban-board", className)} data-testid="kanban-board">
            {KANBAN_COLUMNS.map((col) => {
                const colTasks = Array.isArray(tasks)
                    ? tasks.filter((t) => t.column === col.id)
                    : [];

                return (
                    <div
                        key={col.id}
                        className={cx("kanban-board__column", `kanban-board__column--${col.modifier}`)}
                        data-testid={`kanban-column-${col.id}`}
                    >
                        <div className="kanban-board__column-header">
                            <h3 className="kanban-board__column-title">{col.title}</h3>
                            <div className="kanban-board__column-header-actions">
                                <span className="kanban-board__column-count" data-testid={`column-count-${col.id}`}>
                                    {isLoading ? "..." : colTasks.length}
                                </span>
                                {!isClient && onAddTask && (
                                    <button
                                        type="button"
                                        className="kanban-board__column-add-btn"
                                        onClick={() => onAddTask(col.id)}
                                        title={`Add task to ${col.title}`}
                                        aria-label={`Add task to ${col.title}`}
                                        data-testid={`add-task-col-${col.id}-btn`}
                                    >
                                        <Plus size={14} />
                                    </button>
                                )}
                            </div>
                        </div>

                        <div className="kanban-board__tasks">
                            {isLoading ? (
                                <>
                                    <div className="kanban-board__skeleton-task">
                                        <Skeleton style={{ height: "1.125rem", width: "70%" }} />
                                        <Skeleton style={{ height: "0.875rem", width: "90%" }} />
                                        <Skeleton style={{ height: "0.75rem", width: "40%" }} />
                                    </div>
                                    <div className="kanban-board__skeleton-task">
                                        <Skeleton style={{ height: "1.125rem", width: "80%" }} />
                                        <Skeleton style={{ height: "0.875rem", width: "60%" }} />
                                    </div>
                                </>
                            ) : colTasks.length === 0 ? (
                                <div className="kanban-board__empty-column" data-testid={`empty-column-${col.id}`}>
                                    <p>No tasks in {col.title}</p>
                                    {!isClient && onAddTask && (
                                        <Button
                                            type="button"
                                            variant="ghost"
                                            size="sm"
                                            style={{ height: "1.75rem", fontSize: "0.75rem" }}
                                            onClick={() => onAddTask(col.id)}
                                        >
                                            <Plus size={12} style={{ marginRight: "0.25rem" }} />
                                            <span>Add Task</span>
                                        </Button>
                                    )}
                                </div>
                            ) : (
                                colTasks.map((task) => (
                                    <Card
                                        key={task.id}
                                        className="kanban-board__task"
                                        data-testid={`kanban-task-${task.id}`}
                                    >
                                        <CardContent className="kanban-board__task-content">
                                            <div className="kanban-board__task-header">
                                                <p className="kanban-board__task-title">{task.title}</p>
                                                <div className="kanban-board__task-header-right">
                                                    <Badge
                                                        variant={priorityColors[task.priority] || "outline"}
                                                        className="kanban-board__task-badge"
                                                    >
                                                        {task.priority}
                                                    </Badge>
                                                    {!isClient && (
                                                        <DropdownMenu>
                                                            <DropdownMenuTrigger asChild>
                                                                <button
                                                                    type="button"
                                                                    className="kanban-board__task-menu-btn"
                                                                    title="Task actions"
                                                                    aria-label={`Actions for ${task.title}`}
                                                                    data-testid={`task-menu-${task.id}-btn`}
                                                                >
                                                                    <MoreVertical size={14} />
                                                                </button>
                                                            </DropdownMenuTrigger>
                                                            <DropdownMenuContent align="end" style={{ minWidth: 180 }}>
                                                                <DropdownMenuLabel>Move to</DropdownMenuLabel>
                                                                {KANBAN_COLUMNS.filter((targetCol) => targetCol.id !== task.column).map(
                                                                    (targetCol) => (
                                                                        <DropdownMenuItem
                                                                            key={targetCol.id}
                                                                            onClick={() => onMoveTask?.(task.id, targetCol.id)}
                                                                            data-testid={`move-task-${task.id}-to-${targetCol.id}`}
                                                                        >
                                                                            <ArrowRight size={12} style={{ marginRight: "0.5rem" }} />
                                                                            <span>{targetCol.title}</span>
                                                                        </DropdownMenuItem>
                                                                    )
                                                                )}
                                                                <DropdownMenuSeparator />
                                                                <DropdownMenuItem
                                                                    onClick={() => onEditTask?.(task)}
                                                                    data-testid={`edit-task-${task.id}-btn`}
                                                                >
                                                                    <Pencil size={12} style={{ marginRight: "0.5rem" }} />
                                                                    <span>Edit Details</span>
                                                                </DropdownMenuItem>
                                                                <DropdownMenuItem
                                                                    onClick={() => onDeleteTask?.(task)}
                                                                    style={{ color: "var(--color-danger, #dc2626)" }}
                                                                    data-testid={`delete-task-${task.id}-btn`}
                                                                >
                                                                    <Trash2 size={12} style={{ marginRight: "0.5rem" }} />
                                                                    <span>Delete Task</span>
                                                                </DropdownMenuItem>
                                                            </DropdownMenuContent>
                                                        </DropdownMenu>
                                                    )}
                                                </div>
                                            </div>

                                            {task.description && (
                                                <p className="kanban-board__task-description">{task.description}</p>
                                            )}

                                            {(task.assignee || task.dueDate || task.due_date) && (
                                                <div className="kanban-board__task-meta">
                                                    {task.assignee && (
                                                        <div className="kanban-board__task-meta-item">
                                                            <User size={12} aria-hidden="true" />
                                                            <span>{task.assignee}</span>
                                                        </div>
                                                    )}
                                                    {(task.dueDate || task.due_date) && (
                                                        <div className="kanban-board__task-meta-item">
                                                            <Calendar size={12} aria-hidden="true" />
                                                            <span>{formatTaskDate(task.dueDate || task.due_date)}</span>
                                                        </div>
                                                    )}
                                                </div>
                                            )}
                                        </CardContent>
                                    </Card>
                                ))
                            )}
                        </div>
                    </div>
                );
            })}
        </div>
    );
}
