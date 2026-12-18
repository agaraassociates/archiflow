"use client";

import { useCallback, useEffect, useId, useState } from "react";
import { toast } from "sonner";
import {
    AlertCircle,
    CheckCircle2,
    Clock,
    Eye,
    HelpCircle,
    Lock,
    MessageSquare,
    Pencil,
    Plus,
    RefreshCw,
    Send,
    Trash2,
    User,
    ChevronRight,
    Loader2,
} from "lucide-react";
import {
    Dialog,
    DialogContent,
    DialogHeader,
    DialogTitle,
} from "@/components/ui/dialog";
import { Button } from "@/components/common/Button";
import { Input } from "@/components/common/Input";
import { Label } from "@/components/common/Label";
import { Select } from "@/components/common/Select";
import { Badge } from "@/components/common/Badge";
import { StatusChip } from "@/components/atoms/status-chip";
import {
    fetchProjectQueries,
    submitProjectQuery,
    fetchQueryDetails,
    changeQueryStatus,
    postQueryComment,
    editQueryComment,
    removeQueryComment,
    editQuery,
    removeQuery,
} from "@/services/queriesService";
import { getAuthUser, isClientUser, isStudioStaff as checkIsStudioStaff } from "@/lib/auth/session";
import "@/assets/styles/components/ProjectQueriesTab.scss";

const STATUS_FILTERS = [
    { id: "all", label: "All" },
    { id: "open", label: "Open" },
    { id: "in_progress", label: "In Progress" },
    { id: "resolved", label: "Resolved" },
    { id: "closed", label: "Closed" },
];

const VALID_QUERY_STATUS_TRANSITIONS = {
    open: ["in_progress", "resolved", "closed"],
    in_progress: ["open", "resolved", "closed"],
    resolved: ["open", "in_progress", "closed"],
    closed: ["open", "in_progress"],
};

const STATUS_LABELS = {
    open: "Open",
    in_progress: "In Progress",
    resolved: "Resolved",
    closed: "Closed",
};

function formatDate(dateValue) {
    if (!dateValue) return "—";
    const date = new Date(dateValue);
    if (Number.isNaN(date.getTime())) return String(dateValue);
    return new Intl.DateTimeFormat("en", {
        day: "numeric",
        month: "short",
        year: "numeric",
        hour: "numeric",
        minute: "2-digit",
    }).format(date);
}

function formatQueryError(err) {
    if (!err) return "Failed to process query request.";
    if (err.status === 401) {
        return "Authentication required. Please sign in to view project queries.";
    }
    if (err.status === 403) {
        return err.message || "You do not have permission to access these queries.";
    }
    if (err.status === 404) {
        return err.message || "Project or query not found.";
    }
    if (
        err.isNetworkError ||
        err.status === 0 ||
        err.message?.toLowerCase().includes("reach the server") ||
        err.message?.toLowerCase().includes("network")
    ) {
        return "Network connection error. Unable to reach the server. Please check your connection.";
    }
    return err.message || "An error occurred while processing queries.";
}

/**
 * Main Project Queries tab panel
 */
export function ProjectQueriesTab({ projectId }) {
    const authUser = getAuthUser();
    const isClient = isClientUser(authUser);
    const isStudioStaff = checkIsStudioStaff(authUser);

    const [queries, setQueries] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState(null);
    const [statusFilter, setStatusFilter] = useState("all");

    const [isNewQueryOpen, setIsNewQueryOpen] = useState(false);
    const [activeQueryId, setActiveQueryId] = useState(null);

    const loadQueries = useCallback(
        async (filterStatus = statusFilter) => {
            if (!projectId) {
                setQueries([]);
                setLoading(false);
                return;
            }

            setLoading(true);
            setError(null);

            try {
                const params = filterStatus && filterStatus !== "all" ? { status: filterStatus } : {};
                const list = await fetchProjectQueries(projectId, params);
                setQueries(Array.isArray(list) ? list : []);
            } catch (err) {
                setError(formatQueryError(err));
                setQueries([]);
            } finally {
                setLoading(false);
            }
        },
        [projectId, statusFilter]
    );

    useEffect(() => {
        loadQueries(statusFilter);
    }, [loadQueries, statusFilter]);

    const handleFilterChange = (newFilter) => {
        setStatusFilter(newFilter);
    };

    const handleQueryCreated = (newQuery) => {
        toast.success(`Query "${newQuery.subject}" submitted successfully.`);
        loadQueries();
        if (newQuery?.id) {
            setActiveQueryId(newQuery.id);
        }
    };

    const handleQueryUpdated = () => {
        loadQueries();
    };

    return (
        <div className="project-queries-tab">
            {/* Header info */}
            <div className="project-queries-tab__header">
                <div className="project-queries-tab__header-info">
                    <h3 className="project-queries-tab__title">Client Queries & Discussion</h3>
                    <p className="project-queries-tab__description">
                        Track questions, clarifications, and official communications regarding this project.
                        Clients and the studio team can exchange direct updates here.
                    </p>
                </div>
                <div className="project-queries-tab__actions">
                    <Button
                        type="button"
                        onClick={() => setIsNewQueryOpen(true)}
                        disabled={!projectId}
                    >
                        <Plus size={16} aria-hidden="true" />
                        <span>Raise Query</span>
                    </Button>
                </div>
            </div>

            {/* Filter toolbar */}
            <div className="project-queries-tab__toolbar">
                <div className="project-queries-tab__filters" role="group" aria-label="Query status filters">
                    {STATUS_FILTERS.map((f) => (
                        <Button
                            key={f.id}
                            type="button"
                            variant={statusFilter === f.id ? "default" : "outline"}
                            size="sm"
                            className="project-queries-tab__filter-btn"
                            onClick={() => handleFilterChange(f.id)}
                        >
                            {f.label}
                        </Button>
                    ))}
                </div>

                <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={() => loadQueries()}
                    disabled={loading}
                    title="Refresh queries"
                >
                    <RefreshCw size={14} className={loading ? "animate-spin" : ""} aria-hidden="true" />
                    <span>Refresh</span>
                </Button>
            </div>

            {/* List and State rendering */}
            {loading ? (
                <div className="project-queries-tab__state project-queries-tab__state--loading">
                    <Loader2 size={26} className="animate-spin" aria-hidden="true" />
                    <p>Loading project queries...</p>
                </div>
            ) : error ? (
                <div className="project-queries-tab__state project-queries-tab__state--error" role="alert">
                    <AlertCircle size={26} aria-hidden="true" />
                    <p>{error}</p>
                    <Button variant="outline" size="sm" onClick={() => loadQueries()}>
                        <RefreshCw size={14} aria-hidden="true" />
                        <span>Retry</span>
                    </Button>
                </div>
            ) : queries.length === 0 ? (
                <div className="project-queries-tab__state project-queries-tab__state--empty">
                    <HelpCircle size={36} aria-hidden="true" />
                    <p className="project-queries-tab__empty-title">
                        {statusFilter === "all" ? "No queries found" : `No ${STATUS_LABELS[statusFilter] || statusFilter} queries`}
                    </p>
                    <p className="project-queries-tab__empty-desc">
                        {isClient
                            ? "Have a question, specification concern, or design clarification? Click 'Raise Query' above to ask the studio team."
                            : "No client queries have been submitted under this filter for this project."}
                    </p>
                    <Button size="sm" onClick={() => setIsNewQueryOpen(true)}>
                        <Plus size={14} aria-hidden="true" />
                        <span>Raise New Query</span>
                    </Button>
                </div>
            ) : (
                <div className="project-queries-tab__list">
                    {queries.map((q) => (
                        <div
                            key={q.id}
                            className="project-queries-tab__card"
                            onClick={() => setActiveQueryId(q.id)}
                            onKeyDown={(e) => {
                                if (e.key === "Enter" || e.key === " ") {
                                    e.preventDefault();
                                    setActiveQueryId(q.id);
                                }
                            }}
                            tabIndex={0}
                            role="button"
                            aria-label={`View thread for query: ${q.subject}`}
                        >
                            <div className="project-queries-tab__card-header">
                                <h4 className="project-queries-tab__card-subject">
                                    <span>{q.subject}</span>
                                </h4>
                                <div className="project-queries-tab__card-badges">
                                    <StatusChip status={q.status} type="query" />
                                </div>
                            </div>

                            <p className="project-queries-tab__card-desc">{q.description}</p>

                            <div className="project-queries-tab__card-footer">
                                <div className="project-queries-tab__card-meta">
                                    <span className="project-queries-tab__card-author">
                                        {q.createdBy?.name || "Client"}
                                        {q.createdBy?.role === "staff" && (
                                            <Badge variant="outline" style={{ marginLeft: "0.35rem", fontSize: "0.6875rem" }}>
                                                Studio Staff
                                            </Badge>
                                        )}
                                    </span>
                                    <span>•</span>
                                    <span className="project-queries-tab__card-date">
                                        {formatDate(q.createdAt)}
                                    </span>
                                    {q.status === "resolved" && q.resolvedBy && (
                                        <>
                                            <span>•</span>
                                            <span style={{ color: "var(--color-success, #10b981)" }}>
                                                Resolved by {q.resolvedBy.name}
                                            </span>
                                        </>
                                    )}
                                </div>

                                <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
                                    <span className="project-queries-tab__card-comments-pill">
                                        <MessageSquare size={13} aria-hidden="true" />
                                        <span>{q.commentsCount || 0}</span>
                                    </span>
                                    <span className="project-queries-tab__card-view-btn">
                                        <span>View Thread</span>
                                        <ChevronRight size={14} aria-hidden="true" />
                                    </span>
                                </div>
                            </div>
                        </div>
                    ))}
                </div>
            )}

            {/* Raise New Query Dialog */}
            <NewQueryDialog
                open={isNewQueryOpen}
                onOpenChange={setIsNewQueryOpen}
                projectId={projectId}
                onSuccess={handleQueryCreated}
            />

            {/* Thread Details Dialog */}
            {activeQueryId && (
                <QueryThreadDialog
                    queryId={activeQueryId}
                    open={Boolean(activeQueryId)}
                    onOpenChange={(val) => {
                        if (!val) setActiveQueryId(null);
                    }}
                    isStudioStaff={isStudioStaff}
                    isClient={isClient}
                    onQueryUpdated={handleQueryUpdated}
                />
            )}
        </div>
    );
}

/**
 * Dialog to raise a new query
 */
function NewQueryDialog({ open, onOpenChange, projectId, onSuccess }) {
    const subjectId = useId();
    const descId = useId();

    const [subject, setSubject] = useState("");
    const [description, setDescription] = useState("");
    const [submitting, setSubmitting] = useState(false);
    const [error, setError] = useState(null);

    const resetForm = () => {
        setSubject("");
        setDescription("");
        setError(null);
    };

    const handleClose = () => {
        if (submitting) return;
        resetForm();
        onOpenChange?.(false);
    };

    const handleSubmit = async (e) => {
        e.preventDefault();
        setError(null);

        const cleanSubject = subject.trim();
        const cleanDesc = description.trim();

        if (!cleanSubject) {
            setError("Subject is required.");
            return;
        }

        if (!cleanDesc) {
            setError("Description is required.");
            return;
        }

        setSubmitting(true);

        try {
            const created = await submitProjectQuery(projectId, {
                subject: cleanSubject,
                description: cleanDesc,
            });
            resetForm();
            onOpenChange?.(false);
            if (onSuccess) {
                onSuccess(created);
            }
        } catch (err) {
            setError(formatQueryError(err));
        } finally {
            setSubmitting(false);
        }
    };

    return (
        <Dialog open={open} onOpenChange={(val) => { if (!val) handleClose(); else onOpenChange?.(true); }}>
            <DialogContent className="new-query-dialog__content">
                <DialogHeader>
                    <DialogTitle>Raise a Project Query</DialogTitle>
                </DialogHeader>

                <form onSubmit={handleSubmit} className="new-query-dialog__form">
                    {error && (
                        <div className="new-query-dialog__error-banner" role="alert">
                            {error}
                        </div>
                    )}

                    <div className="new-query-dialog__field">
                        <Label htmlFor={subjectId}>
                            Subject <span aria-hidden="true" style={{ color: "var(--color-danger, #b95c5c)" }}>*</span>
                        </Label>
                        <Input
                            id={subjectId}
                            type="text"
                            placeholder="e.g. Question regarding electrical points layout"
                            value={subject}
                            onChange={(e) => setSubject(e.target.value)}
                            maxLength={255}
                            required
                            disabled={submitting}
                        />
                    </div>

                    <div className="new-query-dialog__field">
                        <Label htmlFor={descId}>
                            Question / Description <span aria-hidden="true" style={{ color: "var(--color-danger, #b95c5c)" }}>*</span>
                        </Label>
                        <textarea
                            id={descId}
                            className="new-query-dialog__textarea"
                            placeholder="Describe your query, question, or change request in detail..."
                            value={description}
                            onChange={(e) => setDescription(e.target.value)}
                            required
                            disabled={submitting}
                        />
                    </div>

                    <div className="new-query-dialog__actions">
                        <Button
                            type="button"
                            variant="outline"
                            onClick={handleClose}
                            disabled={submitting}
                        >
                            Cancel
                        </Button>
                        <Button type="submit" disabled={submitting}>
                            {submitting ? (
                                <>
                                    <Loader2 size={15} className="animate-spin" aria-hidden="true" />
                                    <span>Submitting...</span>
                                </>
                            ) : (
                                <>
                                    <Send size={15} aria-hidden="true" />
                                    <span>Submit Query</span>
                                </>
                            )}
                        </Button>
                    </div>
                </form>
            </DialogContent>
        </Dialog>
    );
}

/**
 * Thread dialog showing conversation history, status transitions (staff), and comment creation
 */
function QueryThreadDialog({
    queryId,
    open,
    onOpenChange,
    isStudioStaff,
    isClient,
    onQueryUpdated,
}) {
    const [query, setQuery] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState(null);
    const authUser = getAuthUser();

    // Comment form states
    const [commentContent, setCommentContent] = useState("");
    const [commentVisibility, setCommentVisibility] = useState("client_visible");
    const [postingComment, setPostingComment] = useState(false);
    const [commentError, setCommentError] = useState(null);

    // Comment edit states
    const [editingCommentId, setEditingCommentId] = useState(null);
    const [editContent, setEditContent] = useState("");
    const [editVisibility, setEditVisibility] = useState("client_visible");
    const [savingEdit, setSavingEdit] = useState(false);
    const [editError, setEditError] = useState(null);

    // Comment delete states
    const [deletingCommentTarget, setDeletingCommentTarget] = useState(null);
    const [deletingComment, setDeletingComment] = useState(false);

    // Status transition states
    const [updatingStatus, setUpdatingStatus] = useState(false);

    // Original query author check
    const isOriginalAuthor = Boolean(isClient && authUser && query?.createdBy?.id === authUser.id);

    // Original query edit states
    const [isEditingOriginalQuery, setIsEditingOriginalQuery] = useState(false);
    const [editOriginalSubject, setEditOriginalSubject] = useState("");
    const [editOriginalDescription, setEditOriginalDescription] = useState("");
    const [savingOriginalQuery, setSavingOriginalQuery] = useState(false);
    const [originalQueryError, setOriginalQueryError] = useState(null);

    // Original query delete states
    const [isDeletingOriginalQuery, setIsDeletingOriginalQuery] = useState(false);
    const [deletingOriginalQuery, setDeletingOriginalQuery] = useState(false);

    const loadThread = useCallback(async () => {
        if (!queryId) return;
        setLoading(true);
        setError(null);

        try {
            const data = await fetchQueryDetails(queryId);
            setQuery(data);
        } catch (err) {
            setError(formatQueryError(err));
            setQuery(null);
        } finally {
            setLoading(false);
        }
    }, [queryId]);

    useEffect(() => {
        if (open && queryId) {
            loadThread();
        }
    }, [open, queryId, loadThread]);

    const handleStatusChange = async (newStatus) => {
        if (!query || !isStudioStaff || updatingStatus || newStatus === query.status) return;

        setUpdatingStatus(true);
        try {
            const updated = await changeQueryStatus(query.id, newStatus);
            setQuery((prev) => ({
                ...prev,
                status: updated.status,
                resolvedAt: updated.resolvedAt,
                resolvedBy: updated.resolvedBy,
            }));
            toast.success(`Query status updated to ${STATUS_LABELS[newStatus] || newStatus}.`);
            if (onQueryUpdated) {
                onQueryUpdated();
            }
        } catch (err) {
            toast.error(formatQueryError(err));
        } finally {
            setUpdatingStatus(false);
        }
    };

    const handleCommentSubmit = async (e) => {
        e.preventDefault();
        setCommentError(null);

        const clean = commentContent.trim();
        if (!clean) {
            setCommentError("Comment content cannot be empty.");
            return;
        }

        // Security check: clients can only post client_visible comments
        const visibility = isClient ? "client_visible" : commentVisibility;

        setPostingComment(true);

        try {
            const newComment = await postQueryComment(queryId, {
                content: clean,
                visibility,
            });

            // Append comment to thread
            setQuery((prev) => {
                if (!prev) return prev;
                const existing = Array.isArray(prev.comments) ? prev.comments : [];
                return {
                    ...prev,
                    commentsCount: (prev.commentsCount || 0) + 1,
                    comments: [...existing, newComment],
                };
            });

            setCommentContent("");
            setCommentVisibility("client_visible");
            toast.success("Reply added to thread.");
            if (onQueryUpdated) {
                onQueryUpdated();
            }
        } catch (err) {
            setCommentError(formatQueryError(err));
        } finally {
            setPostingComment(false);
        }
    };

    const handleStartEdit = (comment) => {
        setEditingCommentId(comment.id);
        setEditContent(comment.content || "");
        setEditVisibility(comment.visibility || "client_visible");
        setEditError(null);
    };

    const handleCancelEdit = () => {
        setEditingCommentId(null);
        setEditContent("");
        setEditError(null);
    };

    const handleSaveEdit = async (comment) => {
        const clean = editContent.trim();
        if (!clean) {
            setEditError("Reply content cannot be empty.");
            return;
        }

        setSavingEdit(true);
        setEditError(null);

        try {
            await editQueryComment(query.id, comment.id, {
                content: clean,
                visibility: isStudioStaff ? editVisibility : undefined,
            });
            toast.success("Reply updated successfully.");
            setEditingCommentId(null);
            setEditContent("");
            await loadThread();
            if (onQueryUpdated) {
                onQueryUpdated();
            }
        } catch (err) {
            setEditError(formatQueryError(err));
        } finally {
            setSavingEdit(false);
        }
    };

    const handleConfirmDelete = async () => {
        if (!deletingCommentTarget || !query || deletingComment) return;
        setDeletingComment(true);

        try {
            await removeQueryComment(query.id, deletingCommentTarget.id);
            toast.success("Reply deleted successfully.");
            setDeletingCommentTarget(null);
            await loadThread();
            if (onQueryUpdated) {
                onQueryUpdated();
            }
        } catch (err) {
            toast.error(formatQueryError(err));
        } finally {
            setDeletingComment(false);
        }
    };

    const handleStartEditOriginal = () => {
        if (!query) return;
        setIsEditingOriginalQuery(true);
        setEditOriginalSubject(query.subject || "");
        setEditOriginalDescription(query.description || "");
        setOriginalQueryError(null);
    };

    const handleCancelEditOriginal = () => {
        setIsEditingOriginalQuery(false);
        setEditOriginalSubject("");
        setEditOriginalDescription("");
        setOriginalQueryError(null);
    };

    const handleSaveEditOriginal = async () => {
        const cleanSubject = editOriginalSubject.trim();
        const cleanDescription = editOriginalDescription.trim();

        if (!cleanSubject) {
            setOriginalQueryError("Subject is required.");
            return;
        }
        if (!cleanDescription) {
            setOriginalQueryError("Query content cannot be empty.");
            return;
        }

        setSavingOriginalQuery(true);
        setOriginalQueryError(null);

        try {
            await editQuery(query.id, {
                subject: cleanSubject,
                description: cleanDescription,
            });
            toast.success("Query updated successfully.");
            setIsEditingOriginalQuery(false);
            await loadThread();
            if (onQueryUpdated) {
                onQueryUpdated();
            }
        } catch (err) {
            setOriginalQueryError(formatQueryError(err));
        } finally {
            setSavingOriginalQuery(false);
        }
    };

    const handleConfirmDeleteOriginal = async () => {
        if (!query || deletingOriginalQuery) return;
        setDeletingOriginalQuery(true);

        try {
            await removeQuery(query.id);
            toast.success("Query deleted successfully.");
            setIsDeletingOriginalQuery(false);
            onOpenChange(false);
            if (onQueryUpdated) {
                onQueryUpdated();
            }
        } catch (err) {
            toast.error(formatQueryError(err));
            setDeletingOriginalQuery(false);
        }
    };

    useEffect(() => {
        if (!open) {
            setEditingCommentId(null);
            setEditContent("");
            setEditError(null);
            setDeletingCommentTarget(null);
            setIsEditingOriginalQuery(false);
            setEditOriginalSubject("");
            setEditOriginalDescription("");
            setOriginalQueryError(null);
            setIsDeletingOriginalQuery(false);
            setDeletingOriginalQuery(false);
        }
    }, [open]);

    const allowedTransitions =
        isStudioStaff && query?.status
            ? VALID_QUERY_STATUS_TRANSITIONS[query.status] || []
            : [];

    return (
        <Dialog open={open} onOpenChange={onOpenChange}>
            <DialogContent className="query-thread-dialog__content">
                {/* Header */}
                <div className="query-thread-dialog__header">
                    <div className="query-thread-dialog__title-row">
                        <h3 className="query-thread-dialog__subject">
                            {query?.subject || (loading ? "Loading query..." : "Query Details")}
                        </h3>

                        <div className="query-thread-dialog__status-controls">
                            {query && <StatusChip status={query.status} type="query" />}

                            {/* Studio Staff Status Changer (NEVER rendered for clients) */}
                            {isStudioStaff && query && allowedTransitions.length > 0 && (
                                <Select
                                    className="query-thread-dialog__status-select"
                                    value={query.status}
                                    onChange={(e) => handleStatusChange(e.target.value)}
                                    disabled={updatingStatus}
                                    aria-label="Change query status"
                                >
                                    <option value={query.status} disabled>
                                        Status: {STATUS_LABELS[query.status]}
                                    </option>
                                    {allowedTransitions.map((st) => (
                                        <option key={st} value={st}>
                                            Move to: {STATUS_LABELS[st]}
                                        </option>
                                    ))}
                                </Select>
                            )}
                        </div>
                    </div>

                    {query && (
                        <div className="query-thread-dialog__meta-row">
                            <span style={{ display: "inline-flex", alignItems: "center", gap: "0.25rem" }}>
                                <User size={13} aria-hidden="true" />
                                <strong>{query.createdBy?.name || "Client"}</strong>
                                {query.createdBy?.role === "staff" && (
                                    <Badge variant="outline" style={{ fontSize: "0.6875rem" }}>
                                        Studio Team
                                    </Badge>
                                )}
                            </span>
                            <span>•</span>
                            <span style={{ display: "inline-flex", alignItems: "center", gap: "0.25rem" }}>
                                <Clock size={13} aria-hidden="true" />
                                {formatDate(query.createdAt)}
                            </span>
                            {query.projectName && (
                                <>
                                    <span>•</span>
                                    <span>Project: {query.projectName}</span>
                                </>
                            )}
                        </div>
                    )}
                </div>

                {/* Body */}
                <div className="query-thread-dialog__body">
                    {loading ? (
                        <div style={{ textAlign: "center", padding: "3rem" }}>
                            <Loader2 size={26} className="animate-spin" aria-hidden="true" style={{ margin: "0 auto" }} />
                            <p style={{ marginTop: "0.5rem", color: "var(--color-muted-foreground)" }}>
                                Loading discussion thread...
                            </p>
                        </div>
                    ) : error ? (
                        <div className="project-queries-tab__state project-queries-tab__state--error" role="alert">
                            <AlertCircle size={26} aria-hidden="true" />
                            <p>{error}</p>
                            <Button variant="outline" size="sm" onClick={loadThread}>
                                <RefreshCw size={14} aria-hidden="true" />
                                <span>Retry</span>
                            </Button>
                        </div>
                    ) : query ? (
                        <>
                            {/* Original query section */}
                            <div className="query-thread-dialog__original-query-section">
                                <div className="query-thread-dialog__original-query-header">
                                    <Label className="query-thread-dialog__original-query-label">
                                        Original Query
                                    </Label>
                                    {isOriginalAuthor && !isEditingOriginalQuery && (
                                        <div className="query-thread-dialog__original-query-actions">
                                            <button
                                                type="button"
                                                className="query-thread-dialog__comment-action-btn"
                                                onClick={handleStartEditOriginal}
                                                title="Edit your original query"
                                                aria-label="Edit your original query"
                                            >
                                                <Pencil size={12} aria-hidden="true" />
                                                <span>Edit</span>
                                            </button>
                                            <button
                                                type="button"
                                                className="query-thread-dialog__comment-action-btn query-thread-dialog__comment-action-btn--danger"
                                                onClick={() => setIsDeletingOriginalQuery(true)}
                                                title="Delete your original query"
                                                aria-label="Delete your original query"
                                            >
                                                <Trash2 size={12} aria-hidden="true" />
                                                <span>Delete</span>
                                            </button>
                                        </div>
                                    )}
                                </div>

                                {isEditingOriginalQuery ? (
                                    <div className="query-thread-dialog__original-query-edit-form">
                                        {originalQueryError && (
                                            <div className="new-query-dialog__error-banner" role="alert" style={{ margin: 0 }}>
                                                {originalQueryError}
                                            </div>
                                        )}
                                        <div className="new-query-dialog__field">
                                            <Label htmlFor="edit-query-subject" style={{ fontSize: "0.8125rem" }}>
                                                Subject <span aria-hidden="true" style={{ color: "var(--color-danger, #b95c5c)" }}>*</span>
                                            </Label>
                                            <Input
                                                id="edit-query-subject"
                                                type="text"
                                                value={editOriginalSubject}
                                                onChange={(e) => setEditOriginalSubject(e.target.value)}
                                                maxLength={255}
                                                disabled={savingOriginalQuery}
                                                placeholder="Query subject..."
                                                autoFocus
                                            />
                                        </div>
                                        <div className="new-query-dialog__field">
                                            <Label htmlFor="edit-query-desc" style={{ fontSize: "0.8125rem" }}>
                                                Question / Description <span aria-hidden="true" style={{ color: "var(--color-danger, #b95c5c)" }}>*</span>
                                            </Label>
                                            <textarea
                                                id="edit-query-desc"
                                                className="new-query-dialog__textarea"
                                                value={editOriginalDescription}
                                                onChange={(e) => setEditOriginalDescription(e.target.value)}
                                                disabled={savingOriginalQuery}
                                                placeholder="Describe your query in detail..."
                                                rows={4}
                                            />
                                        </div>
                                        <div className="query-thread-dialog__original-query-edit-actions">
                                            <Button
                                                type="button"
                                                variant="ghost"
                                                size="sm"
                                                onClick={handleCancelEditOriginal}
                                                disabled={savingOriginalQuery}
                                            >
                                                Cancel
                                            </Button>
                                            <Button
                                                type="button"
                                                size="sm"
                                                onClick={handleSaveEditOriginal}
                                                disabled={savingOriginalQuery || !editOriginalSubject.trim() || !editOriginalDescription.trim()}
                                            >
                                                {savingOriginalQuery ? (
                                                    <>
                                                        <Loader2 size={13} className="animate-spin" aria-hidden="true" />
                                                        <span>Saving...</span>
                                                    </>
                                                ) : (
                                                    <span>Save Changes</span>
                                                )}
                                            </Button>
                                        </div>
                                    </div>
                                ) : (
                                    <div className="query-thread-dialog__description-card">
                                        {query.description}
                                    </div>
                                )}
                            </div>

                            {/* Resolved banner */}
                            {query.status === "resolved" && (
                                <div className="query-thread-dialog__resolved-alert">
                                    <CheckCircle2 size={16} aria-hidden="true" />
                                    <span>
                                        Marked as Resolved
                                        {query.resolvedBy ? ` by ${query.resolvedBy.name}` : ""}
                                        {query.resolvedAt ? ` on ${formatDate(query.resolvedAt)}` : ""}.
                                    </span>
                                </div>
                            )}

                            {/* Comments thread */}
                            <div className="query-thread-dialog__comments-section">
                                <h4 className="query-thread-dialog__comments-heading">
                                    <MessageSquare size={16} aria-hidden="true" />
                                    <span>Discussion & Responses ({query.comments?.length || 0})</span>
                                </h4>

                                {(!query.comments || query.comments.length === 0) ? (
                                    <div className="query-thread-dialog__comment-empty">
                                        No comments or responses yet. Send a message below to start the conversation.
                                    </div>
                                ) : (
                                    <div className="query-thread-dialog__comments-list">
                                        {query.comments.map((comment) => {
                                            const isInternal = comment.visibility === "internal";
                                            const isAuthor = authUser && comment.author?.id === authUser.id;
                                            const isEditing = editingCommentId === comment.id;

                                            return (
                                                <div
                                                    key={comment.id}
                                                    className={`query-thread-dialog__comment-item${isInternal ? " query-thread-dialog__comment-item--internal" : ""}`}
                                                >
                                                    <div className="query-thread-dialog__comment-header">
                                                        <div className="query-thread-dialog__comment-author">
                                                            <span>{comment.author?.name || "User"}</span>
                                                            {comment.author?.role === "staff" ? (
                                                                <Badge variant="outline" style={{ fontSize: "0.6875rem" }}>
                                                                    Studio Team
                                                                </Badge>
                                                            ) : (
                                                                <Badge variant="secondary" style={{ fontSize: "0.6875rem" }}>
                                                                    Client
                                                                </Badge>
                                                            )}
                                                        </div>

                                                        <div className="query-thread-dialog__comment-badges">
                                                            {/* Visibility badge: only shown to Studio Staff */}
                                                            {isStudioStaff && (
                                                                isInternal ? (
                                                                    <Badge
                                                                        variant="warning"
                                                                        style={{ display: "inline-flex", alignItems: "center", gap: "0.25rem", fontSize: "0.6875rem" }}
                                                                    >
                                                                        <Lock size={10} aria-hidden="true" />
                                                                        <span>Internal Note</span>
                                                                    </Badge>
                                                                ) : (
                                                                    <Badge
                                                                        variant="outline"
                                                                        style={{ display: "inline-flex", alignItems: "center", gap: "0.25rem", fontSize: "0.6875rem" }}
                                                                    >
                                                                        <Eye size={10} aria-hidden="true" />
                                                                        <span>Client Visible</span>
                                                                    </Badge>
                                                                )
                                                            )}
                                                            <span className="query-thread-dialog__comment-date">
                                                                {formatDate(comment.createdAt)}
                                                            </span>

                                                            {/* Author Actions: Edit and Delete */}
                                                            {isAuthor && !isEditing && (
                                                                <div className="query-thread-dialog__comment-actions">
                                                                    <button
                                                                        type="button"
                                                                        className="query-thread-dialog__comment-action-btn"
                                                                        onClick={() => handleStartEdit(comment)}
                                                                        title="Edit your reply"
                                                                        aria-label="Edit your reply"
                                                                    >
                                                                        <Pencil size={12} aria-hidden="true" />
                                                                        <span>Edit</span>
                                                                    </button>
                                                                    <button
                                                                        type="button"
                                                                        className="query-thread-dialog__comment-action-btn query-thread-dialog__comment-action-btn--danger"
                                                                        onClick={() => setDeletingCommentTarget(comment)}
                                                                        title="Delete your reply"
                                                                        aria-label="Delete your reply"
                                                                    >
                                                                        <Trash2 size={12} aria-hidden="true" />
                                                                        <span>Delete</span>
                                                                    </button>
                                                                </div>
                                                            )}
                                                        </div>
                                                    </div>

                                                    {isEditing ? (
                                                        <div className="query-thread-dialog__comment-edit-form">
                                                            {editError && (
                                                                <div className="new-query-dialog__error-banner" role="alert" style={{ margin: 0 }}>
                                                                    {editError}
                                                                </div>
                                                            )}
                                                            <textarea
                                                                className="query-thread-dialog__comment-edit-textarea"
                                                                value={editContent}
                                                                onChange={(e) => setEditContent(e.target.value)}
                                                                disabled={savingEdit}
                                                                placeholder="Edit your reply..."
                                                                rows={3}
                                                                autoFocus
                                                            />
                                                            <div className="query-thread-dialog__comment-edit-footer">
                                                                {isStudioStaff && (
                                                                    <div className="query-thread-dialog__visibility-select" style={{ fontSize: "0.75rem" }}>
                                                                        <Label htmlFor={`edit-visibility-${comment.id}`} style={{ fontSize: "0.75rem", color: "var(--color-muted-foreground)" }}>
                                                                            Visibility:
                                                                        </Label>
                                                                        <Select
                                                                            id={`edit-visibility-${comment.id}`}
                                                                            value={editVisibility}
                                                                            onChange={(e) => setEditVisibility(e.target.value)}
                                                                            className="query-thread-dialog__visibility-select-control"
                                                                            style={{ minWidth: "220px", height: "2.125rem", minHeight: "2.125rem", fontSize: "0.75rem" }}
                                                                            disabled={savingEdit}
                                                                        >
                                                                            <option value="client_visible">Client Visible (Shared with Client)</option>
                                                                            <option value="internal">Internal Note (Studio Staff Only)</option>
                                                                        </Select>
                                                                    </div>
                                                                )}
                                                                <div className="query-thread-dialog__comment-edit-actions">
                                                                    <Button
                                                                        type="button"
                                                                        variant="ghost"
                                                                        size="sm"
                                                                        onClick={handleCancelEdit}
                                                                        disabled={savingEdit}
                                                                    >
                                                                        Cancel
                                                                    </Button>
                                                                    <Button
                                                                        type="button"
                                                                        size="sm"
                                                                        onClick={() => handleSaveEdit(comment)}
                                                                        disabled={savingEdit || !editContent.trim()}
                                                                    >
                                                                        {savingEdit ? (
                                                                            <>
                                                                                <Loader2 size={13} className="animate-spin" aria-hidden="true" />
                                                                                <span>Saving...</span>
                                                                            </>
                                                                        ) : (
                                                                            <span>Save Changes</span>
                                                                        )}
                                                                    </Button>
                                                                </div>
                                                            </div>
                                                        </div>
                                                    ) : (
                                                        <p className="query-thread-dialog__comment-content">
                                                            {comment.content}
                                                        </p>
                                                    )}
                                                </div>
                                            );
                                        })}
                                    </div>
                                )}
                            </div>
                        </>
                    ) : null}
                </div>

                {/* Reply composer */}
                {query && (
                    <form onSubmit={handleCommentSubmit} className="query-thread-dialog__reply-box">
                        <div className="query-thread-dialog__reply-header">
                            <h5 className="query-thread-dialog__reply-title">Write a Response</h5>

                            {/* Visibility Selector: ONLY for Studio Staff */}
                            {isStudioStaff && (
                                <div className="query-thread-dialog__visibility-select">
                                    <Label htmlFor="comment-visibility-select" style={{ fontSize: "0.75rem", color: "var(--color-muted-foreground)" }}>
                                        Visibility:
                                    </Label>
                                    <Select
                                        id="comment-visibility-select"
                                        value={commentVisibility}
                                        onChange={(e) => setCommentVisibility(e.target.value)}
                                        className="query-thread-dialog__visibility-select-control"
                                        disabled={postingComment}
                                    >
                                        <option value="client_visible">Client Visible (Shared with Client)</option>
                                        <option value="internal">Internal Note (Studio Staff Only)</option>
                                    </Select>
                                </div>
                            )}
                        </div>

                        {commentError && (
                            <div className="new-query-dialog__error-banner" role="alert">
                                {commentError}
                            </div>
                        )}

                        <textarea
                            className="query-thread-dialog__reply-textarea"
                            placeholder={
                                isStudioStaff && commentVisibility === "internal"
                                    ? "Add an internal note visible only to studio staff..."
                                    : "Write a reply or follow-up question..."
                            }
                            value={commentContent}
                            onChange={(e) => setCommentContent(e.target.value)}
                            required
                            disabled={postingComment}
                        />

                        <div className="query-thread-dialog__reply-actions">
                            <Button
                                type="submit"
                                size="sm"
                                disabled={postingComment || !commentContent.trim()}
                            >
                                {postingComment ? (
                                    <>
                                        <Loader2 size={14} className="animate-spin" aria-hidden="true" />
                                        <span>Sending...</span>
                                    </>
                                ) : (
                                    <>
                                        <Send size={14} aria-hidden="true" />
                                        <span>Send Reply</span>
                                    </>
                                )}
                            </Button>
                        </div>
                    </form>
                )}

                {/* Delete Reply Confirmation Dialog */}
                <Dialog
                    open={Boolean(deletingCommentTarget)}
                    onOpenChange={(val) => {
                        if (!val && !deletingComment) setDeletingCommentTarget(null);
                    }}
                >
                    <DialogContent className="query-thread-dialog__delete-modal" style={{ maxWidth: "28rem" }}>
                        <DialogHeader>
                            <DialogTitle>Delete Reply</DialogTitle>
                        </DialogHeader>
                        <div className="query-thread-dialog__delete-dialog-content" style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
                            <p style={{ fontSize: "0.875rem", color: "var(--color-foreground, #0f172a)", margin: 0 }}>
                                Are you sure you want to delete this reply? This action cannot be undone.
                            </p>
                            {deletingCommentTarget && (
                                <div className="query-thread-dialog__delete-preview">
                                    &ldquo;{deletingCommentTarget.content}&rdquo;
                                </div>
                            )}
                            <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.5rem", marginTop: "0.5rem" }}>
                                <Button
                                    type="button"
                                    variant="outline"
                                    size="sm"
                                    onClick={() => setDeletingCommentTarget(null)}
                                    disabled={deletingComment}
                                >
                                    Cancel
                                </Button>
                                <Button
                                    type="button"
                                    variant="destructive"
                                    size="sm"
                                    onClick={handleConfirmDelete}
                                    disabled={deletingComment}
                                >
                                    {deletingComment ? (
                                        <>
                                            <Loader2 size={13} className="animate-spin" aria-hidden="true" />
                                            <span>Deleting...</span>
                                        </>
                                    ) : (
                                        <span>Delete Reply</span>
                                    )}
                                </Button>
                            </div>
                        </div>
                    </DialogContent>
                </Dialog>

                {/* Delete Original Query Confirmation Dialog */}
                <Dialog
                    open={isDeletingOriginalQuery}
                    onOpenChange={(val) => {
                        if (!val && !deletingOriginalQuery) setIsDeletingOriginalQuery(false);
                    }}
                >
                    <DialogContent className="query-thread-dialog__delete-modal" style={{ maxWidth: "28rem" }}>
                        <DialogHeader>
                            <DialogTitle>Delete Original Query</DialogTitle>
                        </DialogHeader>
                        <div className="query-thread-dialog__delete-dialog-content" style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
                            <p style={{ fontSize: "0.875rem", color: "var(--color-foreground, #0f172a)", margin: 0 }}>
                                Are you sure you want to delete this query? This action will remove the query and cannot be undone.
                            </p>
                            {query && (
                                <div className="query-thread-dialog__delete-preview">
                                    <strong style={{ display: "block", color: "var(--color-foreground, #0f172a)", marginBottom: "0.25rem" }}>
                                        {query.subject}
                                    </strong>
                                    <span>{query.description}</span>
                                </div>
                            )}
                            <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.5rem", marginTop: "0.5rem" }}>
                                <Button
                                    type="button"
                                    variant="outline"
                                    size="sm"
                                    onClick={() => setIsDeletingOriginalQuery(false)}
                                    disabled={deletingOriginalQuery}
                                >
                                    Cancel
                                </Button>
                                <Button
                                    type="button"
                                    variant="destructive"
                                    size="sm"
                                    onClick={handleConfirmDeleteOriginal}
                                    disabled={deletingOriginalQuery}
                                >
                                    {deletingOriginalQuery ? (
                                        <>
                                            <Loader2 size={13} className="animate-spin" aria-hidden="true" />
                                            <span>Deleting...</span>
                                        </>
                                    ) : (
                                        <span>Delete Query</span>
                                    )}
                                </Button>
                            </div>
                        </div>
                    </DialogContent>
                </Dialog>
            </DialogContent>
        </Dialog>
    );
}

