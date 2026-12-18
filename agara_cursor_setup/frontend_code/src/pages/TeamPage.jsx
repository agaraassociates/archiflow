"use client";

import { useEffect, useState, useMemo, useCallback } from "react";
import { toast } from "sonner";
import {
    Search,
    Plus,
    MoreVertical,
    Edit2,
    Eye,
    UserCheck,
    UserX,
    Trash2,
    Shield,
    ShieldAlert,
    AlertTriangle,
    Check,
    X,
    RefreshCw,
    Lock,
    Mail,
    Calendar,
    Clock,
} from "lucide-react";

import { isNetworkError } from "@/lib/api";
import {
    CANONICAL_PERMISSION_GROUPS,
    CANONICAL_PERMISSION_KEYS,
    getAuthUser,
} from "@/lib/auth/session";
import { getAllTasks, toggleTaskCompleted } from "@/lib/store/team-store";
import {
    fetchStudioTeam,
    fetchUserDetails,
    createTeamMember,
    updateTeamMember,
    activateTeamMember,
    deactivateTeamMember,
    deleteTeamMember,
    canViewTeamDirectory,
    canUserManageUsers,
    canConfigureRestrictions,
    canActorEditOwnProfile,
    canActorManageTarget,
    canActorToggleTargetStatus,
    canActorDeleteTarget,
    buildCanonicalRestrictionsPayload,
} from "@/services/teamService";

import { PageHeader } from "@/components/templates/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/common/Card";
import { Button } from "@/components/common/Button";
import { Badge } from "@/components/common/Badge";
import { Input } from "@/components/common/Input";
import { Label } from "@/components/common/Label";
import { Select } from "@/components/common/Select";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/common/Avatar";
import {
    Dialog,
    DialogContent,
    DialogHeader,
    DialogTitle,
} from "@/components/ui/dialog";
import {
    DropdownMenu,
    DropdownMenuTrigger,
    DropdownMenuContent,
    DropdownMenuItem,
    DropdownMenuSeparator,
} from "@/components/ui/dropdown-menu";
import { getInitials } from "@/lib/utils";
import "@/assets/styles/pages/TeamPage.scss";

function CanonicalPermissionMatrixEditor({
    mode,
    restrictions,
    onChange,
    disabled = false,
}) {
    const [permSearch, setPermSearch] = useState("");
    const totalCount = CANONICAL_PERMISSION_KEYS.length;
    const grantedCount = useMemo(
        () => CANONICAL_PERMISSION_KEYS.filter((key) => restrictions?.[key] === true).length,
        [restrictions],
    );

    const normalizedQuery = permSearch.trim().toLowerCase();
    const visibleGroups = useMemo(() => {
        if (!normalizedQuery) return CANONICAL_PERMISSION_GROUPS;
        return CANONICAL_PERMISSION_GROUPS
            .map((group) => {
                const groupMatches = group.label.toLowerCase().includes(normalizedQuery);
                const perms = groupMatches
                    ? group.permissions
                    : group.permissions.filter(
                        (perm) =>
                            perm.key.toLowerCase().includes(normalizedQuery)
                            || perm.label.toLowerCase().includes(normalizedQuery),
                    );
                return perms.length > 0 ? { ...group, permissions: perms } : null;
            })
            .filter(Boolean);
    }, [normalizedQuery]);

    const handleSelectAll = () => {
        const next = {};
        CANONICAL_PERMISSION_KEYS.forEach((key) => {
            next[key] = true;
        });
        onChange(next);
    };

    const handleClearAll = () => {
        onChange(buildCanonicalRestrictionsPayload({}));
    };

    const handleModuleToggle = (group, grantAll) => {
        const next = { ...(restrictions || {}) };
        group.permissions.forEach((perm) => {
            next[perm.key] = grantAll;
        });
        onChange(next);
    };

    return (
        <div className="team-page__restrictions-box" data-testid={`${mode}-permissions-editor`}>
            <div className="team-page__restrictions-header">
                <ShieldAlert className="team-page__restrictions-icon" />
                <div>
                    <p className="team-page__restrictions-title">
                        Canonical Admin Permissions ({grantedCount}/{totalCount} granted)
                    </p>
                    <p className="team-page__restrictions-subtitle">
                        Configure permissions across all 15 modules (56 canonical keys). Unchecked keys remain denied.
                    </p>
                </div>
            </div>

            <div className="team-page__restrictions-toolbar">
                <Input
                    type="text"
                    placeholder="Filter modules or permission keys..."
                    value={permSearch}
                    onChange={(e) => setPermSearch(e.target.value)}
                    disabled={disabled}
                    className="team-page__restrictions-search"
                    data-testid={`${mode}-permissions-search`}
                />
                <div className="team-page__restrictions-bulk-actions">
                    <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        onClick={handleSelectAll}
                        disabled={disabled}
                        data-testid={`${mode}-permissions-select-all`}
                    >
                        Select All ({totalCount})
                    </Button>
                    <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        onClick={handleClearAll}
                        disabled={disabled}
                        data-testid={`${mode}-permissions-clear-all`}
                    >
                        Clear All
                    </Button>
                </div>
            </div>

            <div className="team-page__restrictions-list">
                {visibleGroups.map((group) => {
                    const moduleGrantedCount = group.permissions.filter(
                        (perm) => restrictions?.[perm.key] === true,
                    ).length;
                    const allModuleGranted = moduleGrantedCount === group.permissions.length;

                    return (
                        <div
                            key={group.id}
                            className="team-page__permission-module"
                            data-testid={`${mode}-module-${group.id}`}
                        >
                            <div className="team-page__permission-module-header">
                                <span className="team-page__permission-module-title">
                                    {group.label} ({moduleGrantedCount}/{group.permissions.length})
                                </span>
                                <Button
                                    type="button"
                                    variant="ghost"
                                    size="sm"
                                    onClick={() => handleModuleToggle(group, !allModuleGranted)}
                                    disabled={disabled}
                                    data-testid={`${mode}-module-toggle-${group.id}`}
                                >
                                    {allModuleGranted ? "Revoke Module" : "Grant Module"}
                                </Button>
                            </div>

                            <div className="team-page__permission-module-items">
                                {group.permissions.map((perm) => {
                                    const isChecked = restrictions?.[perm.key] === true;
                                    return (
                                        <label
                                            key={perm.key}
                                            className={`team-page__restriction-item ${isChecked ? "team-page__restriction-item--checked" : ""}`}
                                        >
                                            <input
                                                type="checkbox"
                                                checked={isChecked}
                                                onChange={(e) => {
                                                    onChange({
                                                        ...(restrictions || {}),
                                                        [perm.key]: e.target.checked,
                                                    });
                                                }}
                                                className="team-page__restriction-checkbox"
                                                disabled={disabled}
                                                data-testid={`${mode}-permission-${perm.key}`}
                                            />
                                            <div className="team-page__restriction-text">
                                                <span className="team-page__restriction-name">{perm.label}</span>
                                                <span className="team-page__restriction-desc">{perm.key}</span>
                                            </div>
                                        </label>
                                    );
                                })}
                            </div>
                        </div>
                    );
                })}
            </div>
        </div>
    );
}

export function TeamPage({ view = "all", hideHeader = false }) {
    const [authUser] = useState(() => getAuthUser());

    // Team roster state
    const [team, setTeam] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState(null);

    // Filter states
    const [searchQuery, setSearchQuery] = useState("");
    const [roleFilter, setRoleFilter] = useState("all");
    const [statusFilter, setStatusFilter] = useState("all");

    // Tasks state (local mock queue preserved)
    const [taskVersion, setTaskVersion] = useState(0);
    const [taskFilter, setTaskFilter] = useState("all");

    // Modal dialog visibility states
    const [createDialogOpen, setCreateDialogOpen] = useState(false);
    const [editDialogOpen, setEditDialogOpen] = useState(false);
    const [detailsDialogOpen, setDetailsDialogOpen] = useState(false);
    const [activationDialogOpen, setActivationDialogOpen] = useState(false);
    const [deleteDialogOpen, setDeleteDialogOpen] = useState(false);
    const [userToDelete, setUserToDelete] = useState(null);
    const [deleteLoading, setDeleteLoading] = useState(false);
    const [deleteError, setDeleteError] = useState(null);

    // Active selected user for dialogs
    const [selectedUser, setSelectedUser] = useState(null);
    const [isSelfEdit, setIsSelfEdit] = useState(false);
    const [actionLoading, setActionLoading] = useState(false);
    const [actionError, setActionError] = useState(null);

    // Create form state
    const [createForm, setCreateForm] = useState({
        email: "",
        password: "",
        firstName: "",
        lastName: "",
        role: "admin",
        restrictions: buildCanonicalRestrictionsPayload({}),
    });

    // Edit form state
    const [editForm, setEditForm] = useState({
        email: "",
        password: "",
        firstName: "",
        lastName: "",
        role: "admin",
        restrictions: buildCanonicalRestrictionsPayload({}),
    });

    // Canonical permission flags
    const canViewDirectory = useMemo(() => canViewTeamDirectory(authUser), [authUser]);
    const userCanManage = useMemo(() => canUserManageUsers(authUser), [authUser]);
    const isFounderActor = useMemo(() => canConfigureRestrictions(authUser), [authUser]);

    /**
     * Load Studio Staff roster across all pages from backend API.
     */
    const loadTeam = useCallback(async () => {
        if (!canViewDirectory) {
            setTeam([]);
            setError(null);
            setLoading(false);
            return;
        }

        setLoading(true);
        setError(null);
        try {
            const data = await fetchStudioTeam(
                {
                    search: searchQuery,
                    role: roleFilter,
                    isActive: statusFilter === "all" ? undefined : statusFilter === "active",
                },
                { actor: authUser },
            );
            setTeam(Array.isArray(data) ? data : []);
        } catch (err) {
            setTeam([]);
            if (err?.status === 401) {
                setError("Authentication required. Please sign in to view the studio roster.");
            } else if (err?.status === 403) {
                setError("You do not have permission to access the studio roster.");
            } else if (isNetworkError(err)) {
                setError("Unable to reach the server. Please check your connection and try again.");
            } else {
                setError(err?.message || "Failed to load studio roster.");
            }
        } finally {
            setLoading(false);
        }
    }, [canViewDirectory, searchQuery, roleFilter, statusFilter, authUser]);

    useEffect(() => {
        loadTeam();
    }, [loadTeam]);

    // -------------------------------------------------------------
    // CREATE TEAM MEMBER (Founder only — Admin accounts)
    // -------------------------------------------------------------
    const openCreateDialog = () => {
        if (!userCanManage) return;
        setCreateForm({
            email: "",
            password: "",
            firstName: "",
            lastName: "",
            role: "admin",
            restrictions: buildCanonicalRestrictionsPayload({}),
        });
        setActionError(null);
        setCreateDialogOpen(true);
    };

    const handleCreateSubmit = async (e) => {
        e.preventDefault();
        setActionError(null);

        if (!userCanManage) {
            setActionError("Only Founder accounts can create studio team members.");
            return;
        }
        if (!createForm.email.trim()) {
            setActionError("Email address is required.");
            return;
        }
        if (!createForm.password.trim()) {
            setActionError("Password is required.");
            return;
        }

        setActionLoading(true);
        try {
            const payload = {
                email: createForm.email.trim(),
                password: createForm.password,
                firstName: createForm.firstName.trim(),
                lastName: createForm.lastName.trim(),
                role: "admin",
                restrictions: buildCanonicalRestrictionsPayload(createForm.restrictions),
            };

            await createTeamMember(payload, { actor: authUser });
            toast.success("Team member created successfully.");
            setCreateDialogOpen(false);
            await loadTeam();
        } catch (err) {
            const msg = err?.message || "Failed to create team member.";
            setActionError(msg);
            toast.error(msg);
        } finally {
            setActionLoading(false);
        }
    };

    // -------------------------------------------------------------
    // EDIT TEAM MEMBER / SELF PROFILE
    // -------------------------------------------------------------
    const openEditDialog = (member) => {
        const selfMode = canActorEditOwnProfile(authUser, member);
        const founderManageMode = canActorManageTarget(authUser, member);
        if (!selfMode && !founderManageMode) {
            return;
        }

        setSelectedUser(member);
        setIsSelfEdit(selfMode);
        setActionError(null);
        setEditForm({
            email: member.email || "",
            password: "",
            firstName: member.firstName || "",
            lastName: member.lastName || "",
            role: member.rawRole || "admin",
            restrictions: buildCanonicalRestrictionsPayload(member.restrictions || {}),
        });
        setEditDialogOpen(true);
    };

    const handleEditSubmit = async (e) => {
        e.preventDefault();
        if (!selectedUser) return;
        setActionError(null);

        setActionLoading(true);
        try {
            const payload = isSelfEdit
                ? {
                    firstName: editForm.firstName.trim(),
                    lastName: editForm.lastName.trim(),
                }
                : {
                    email: editForm.email.trim(),
                    firstName: editForm.firstName.trim(),
                    lastName: editForm.lastName.trim(),
                };

            if (!isSelfEdit && isFounderActor && selectedUser.rawRole === "admin") {
                payload.role = "admin";
                payload.restrictions = buildCanonicalRestrictionsPayload(editForm.restrictions);
            }

            if (editForm.password.trim()) {
                payload.password = editForm.password.trim();
            }

            await updateTeamMember(selectedUser.id, payload, {
                actor: authUser,
                targetUser: selectedUser,
            });
            toast.success(isSelfEdit ? "Profile updated successfully." : "Team member updated successfully.");
            setEditDialogOpen(false);
            await loadTeam();
        } catch (err) {
            const msg = err?.message || "Failed to update team member.";
            setActionError(msg);
            toast.error(msg);
        } finally {
            setActionLoading(false);
        }
    };

    // -------------------------------------------------------------
    // VIEW USER DETAILS
    // -------------------------------------------------------------
    const openDetailsDialog = async (member) => {
        setSelectedUser(member);
        setDetailsDialogOpen(true);
        try {
            const fresh = await fetchUserDetails(member.id, { actor: authUser });
            if (fresh) setSelectedUser(fresh);
        } catch {
            // Keep existing mapped member data if detail fetch fails
        }
    };

    // -------------------------------------------------------------
    // ACTIVATE / DEACTIVATE (Founder-only, never self or peer Founder)
    // -------------------------------------------------------------
    const openActivationDialog = (member) => {
        if (!canActorToggleTargetStatus(authUser, member)) return;
        setSelectedUser(member);
        setActionError(null);
        setActivationDialogOpen(true);
    };

    const handleActivationConfirm = async () => {
        if (!selectedUser) return;
        setActionError(null);
        setActionLoading(true);

        const isCurrentlyActive = selectedUser.active;

        try {
            if (isCurrentlyActive) {
                await deactivateTeamMember(selectedUser.id, {
                    actor: authUser,
                    targetUser: selectedUser,
                });
                toast.success(`${selectedUser.name || "User"} has been deactivated.`);
            } else {
                await activateTeamMember(selectedUser.id, {
                    actor: authUser,
                    targetUser: selectedUser,
                });
                toast.success(`${selectedUser.name || "User"} has been activated.`);
            }

            setActivationDialogOpen(false);
            await loadTeam();
        } catch (err) {
            const msg = err?.message || `Failed to ${isCurrentlyActive ? "deactivate" : "activate"} user.`;
            setActionError(msg);
            toast.error(msg);
        } finally {
            setActionLoading(false);
        }
    };

    // -------------------------------------------------------------
    // PERMANENT DELETE (Founder-only, never self or peer Founder)
    // -------------------------------------------------------------
    const openDeleteDialog = (member) => {
        if (!canActorDeleteTarget(authUser, member)) return;
        setUserToDelete(member);
        setDeleteError(null);
        setDeleteDialogOpen(true);
    };

    const handleDeleteConfirm = async () => {
        if (!userToDelete) return;
        setDeleteError(null);
        setDeleteLoading(true);

        try {
            await deleteTeamMember(userToDelete.id, {
                actor: authUser,
                targetUser: userToDelete,
            });
            toast.success(`${userToDelete.name || "Team member"} has been permanently deleted.`);

            setDeleteDialogOpen(false);
            setUserToDelete(null);

            if (detailsDialogOpen && selectedUser?.id === userToDelete.id) {
                setDetailsDialogOpen(false);
                setSelectedUser(null);
            }

            await loadTeam();
        } catch (err) {
            const msg = err?.message || "Failed to permanently delete team member.";
            setDeleteError(msg);
            toast.error(msg);
        } finally {
            setDeleteLoading(false);
        }
    };

    // Tasks integration (local mock queue preserved)
    const tasks = getAllTasks();
    const openTasks = tasks.filter((t) => !t.completed);
    const displayedTasks = useMemo(() => {
        if (taskFilter === "open") return tasks.filter((t) => !t.completed);
        if (taskFilter === "completed") return tasks.filter((t) => t.completed);
        return tasks;
    }, [tasks, taskFilter, taskVersion]);

    return (
        <div className="team-page">
            {!hideHeader && (
                <PageHeader
                    title={view === "tasks" ? "Project Tasks" : view === "team" ? "Team Management" : "Team & Tasks"}
                    description={
                        view === "tasks"
                            ? "Cross-project tasks and deliverable action items"
                            : view === "team"
                                ? "Studio roster and access permissions"
                                : "Studio roster and cross-project task queue"
                    }
                >
                    {view !== "tasks" && userCanManage && (
                        <Button
                            type="button"
                            size="sm"
                            className="team-page__add-btn"
                            onClick={openCreateDialog}
                            data-testid="add-team-member-btn"
                        >
                            <Plus className="team-page__btn-icon" />
                            Add Team Member
                        </Button>
                    )}
                </PageHeader>
            )}

            {/* Filter and Search Toolbar */}
            {view !== "tasks" && canViewDirectory && (
                <div className="team-page__toolbar">
                    <div className="team-page__search-wrapper">
                        <Search className="team-page__search-icon" />
                        <Input
                            type="text"
                            placeholder="Search by name or email..."
                            value={searchQuery}
                            onChange={(e) => setSearchQuery(e.target.value)}
                            className="team-page__search-input"
                            data-testid="team-search-input"
                        />
                    </div>

                    <div className="team-page__filter-group">
                        <Select
                            value={roleFilter}
                            onChange={(e) => setRoleFilter(e.target.value)}
                            className="team-page__filter-select"
                            data-testid="team-role-filter"
                            aria-label="Filter by role"
                        >
                            <option value="all">All Roles</option>
                            {isFounderActor ? <option value="founder">Founder</option> : null}
                            <option value="admin">Admin</option>
                        </Select>

                        <Select
                            value={statusFilter}
                            onChange={(e) => setStatusFilter(e.target.value)}
                            className="team-page__filter-select"
                            data-testid="team-status-filter"
                            aria-label="Filter by status"
                        >
                            <option value="all">All Status</option>
                            <option value="active">Active</option>
                            <option value="inactive">Inactive</option>
                        </Select>

                        <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            onClick={loadTeam}
                            title="Refresh Roster"
                            className="team-page__refresh-btn"
                            data-testid="team-refresh-btn"
                        >
                            <RefreshCw className={loading ? "team-page__refresh-icon team-page__refresh-icon--spin" : "team-page__refresh-icon"} />
                        </Button>

                        {hideHeader && userCanManage && (
                            <Button
                                type="button"
                                size="sm"
                                className="team-page__add-btn"
                                onClick={openCreateDialog}
                                data-testid="add-team-member-btn"
                            >
                                <Plus className="team-page__btn-icon" />
                                Add Team Member
                            </Button>
                        )}
                    </div>
                </div>
            )}

            {view === "tasks" && (
                <div className="team-page__toolbar team-page__toolbar--tasks">
                    <div className="team-page__task-filter-group">
                        <Button
                            type="button"
                            variant={taskFilter === "all" ? "default" : "outline"}
                            size="sm"
                            onClick={() => setTaskFilter("all")}
                        >
                            All Tasks ({tasks.length})
                        </Button>
                        <Button
                            type="button"
                            variant={taskFilter === "open" ? "default" : "outline"}
                            size="sm"
                            onClick={() => setTaskFilter("open")}
                        >
                            Open ({openTasks.length})
                        </Button>
                        <Button
                            type="button"
                            variant={taskFilter === "completed" ? "default" : "outline"}
                            size="sm"
                            onClick={() => setTaskFilter("completed")}
                        >
                            Completed ({tasks.length - openTasks.length})
                        </Button>
                    </div>
                </div>
            )}

            <div className={`team-page__layout${view !== "all" ? " team-page__layout--single" : ""}`}>
                {/* Left Column: Studio Team Roster */}
                {view !== "tasks" && (
                <Card className="team-page__roster-card">
                    <CardHeader className="team-page__card-header">
                        <CardTitle className="team-page__section-title">
                            Studio Roster ({!canViewDirectory ? 0 : loading ? "..." : team.length})
                        </CardTitle>
                        {canViewDirectory && !isFounderActor ? (
                            <span className="team-page__readonly-banner" data-testid="team-readonly-badge">
                                <Lock className="team-page__locked-icon" />
                                Read-only directory
                            </span>
                        ) : null}
                    </CardHeader>
                    <CardContent className="team-page__member-list" data-testid="team-member-list">
                        {!canViewDirectory ? (
                            <div
                                className="team-page__state-container team-page__state-container--error"
                                role="alert"
                                data-testid="team-access-denied"
                            >
                                <p className="team-page__error-title">Directory Access Restricted</p>
                                <p className="team-page__state-text">
                                    You do not have permission to view the Studio Staff directory. Requires the{" "}
                                    <code>users.view</code> permission or Founder access.
                                </p>
                            </div>
                        ) : loading ? (
                            <div className="team-page__state-container" role="status">
                                <p className="team-page__state-text">Loading studio roster...</p>
                            </div>
                        ) : error ? (
                            <div className="team-page__state-container team-page__state-container--error" role="alert">
                                <p className="team-page__error-title">Unable to load team roster</p>
                                <p className="team-page__state-text">{error}</p>
                                <Button
                                    type="button"
                                    variant="outline"
                                    size="sm"
                                    onClick={loadTeam}
                                    className="team-page__retry-btn"
                                >
                                    Try Again
                                </Button>
                            </div>
                        ) : team.length === 0 ? (
                            <div className="team-page__state-container" role="status">
                                <p className="team-page__state-text">No studio team members found.</p>
                            </div>
                        ) : (
                            team.map((member) => {
                                const isCurrentUser =
                                    authUser &&
                                    ((authUser.id != null && member.id != null && String(member.id) === String(authUser.id))
                                        || (!authUser.id && member.email && member.email.toLowerCase() === authUser.email?.toLowerCase()));

                                const canEditSelf = canActorEditOwnProfile(authUser, member);
                                const canManageTarget = canActorManageTarget(authUser, member);
                                const canToggleStatus = canActorToggleTargetStatus(authUser, member);
                                const canDeleteTarget = canActorDeleteTarget(authUser, member);
                                const isOtherFounder = member.rawRole === "founder" && !isCurrentUser;

                                return (
                                    <div
                                        key={member.id}
                                        className={`team-page__member-row ${!member.active ? "team-page__member-row--inactive" : ""}`}
                                        data-testid={`team-member-row-${member.id}`}
                                    >
                                        <Avatar className="team-page__avatar">
                                            {member.avatar ? (
                                                <AvatarImage src={member.avatar} alt={member.name} />
                                            ) : null}
                                            <AvatarFallback className="team-page__avatar-fallback">
                                                {getInitials(member.name)}
                                            </AvatarFallback>
                                        </Avatar>

                                        <div className="team-page__member-info">
                                            <div className="team-page__member-name-row">
                                                <p className="team-page__member-name">{member.name}</p>
                                                {isCurrentUser ? (
                                                    <span className="team-page__you-badge">You</span>
                                                ) : null}
                                                {member.rawRole === "founder" && member.founderSlot ? (
                                                    <Badge variant="outline">
                                                        Founder #{member.founderSlot}
                                                    </Badge>
                                                ) : null}
                                                {isOtherFounder && isFounderActor ? (
                                                    <span
                                                        className="team-page__restriction-indicator"
                                                        title="Neither Founder can modify or deactivate the other Founder"
                                                    >
                                                        <Shield className="team-page__shield-icon" />
                                                    </span>
                                                ) : null}
                                            </div>
                                            <p className="team-page__member-role">
                                                <span className="team-page__role-tag">{member.role}</span>
                                                {member.email ? (
                                                    <span className="team-page__member-email"> · {member.email}</span>
                                                ) : null}
                                            </p>
                                        </div>

                                        <div className="team-page__member-status">
                                            <Badge variant={member.active ? "success" : "outline"}>
                                                {member.active ? "Active" : "Inactive"}
                                            </Badge>
                                        </div>

                                        {/* Action Dropdown Menu */}
                                        <div className="team-page__member-actions">
                                            <DropdownMenu>
                                                <DropdownMenuTrigger asChild>
                                                    <Button
                                                        variant="ghost"
                                                        size="sm"
                                                        className="team-page__action-trigger"
                                                        aria-label={`Actions for ${member.name}`}
                                                        data-testid={`team-action-menu-${member.id}`}
                                                    >
                                                        <MoreVertical className="team-page__more-icon" />
                                                    </Button>
                                                </DropdownMenuTrigger>
                                                <DropdownMenuContent align="end" className="team-page__menu-content">
                                                    <DropdownMenuItem
                                                        onClick={() => openDetailsDialog(member)}
                                                        className="team-page__menu-item"
                                                        data-testid={`team-view-details-${member.id}`}
                                                    >
                                                        <Eye className="team-page__menu-icon" />
                                                        View Details
                                                    </DropdownMenuItem>

                                                    {canEditSelf ? (
                                                        <DropdownMenuItem
                                                            onClick={() => openEditDialog(member)}
                                                            className="team-page__menu-item"
                                                            data-testid={`team-edit-${member.id}`}
                                                        >
                                                            <Edit2 className="team-page__menu-icon" />
                                                            Edit My Profile
                                                        </DropdownMenuItem>
                                                    ) : null}

                                                    {canManageTarget ? (
                                                        <>
                                                            <DropdownMenuItem
                                                                onClick={() => openEditDialog(member)}
                                                                className="team-page__menu-item"
                                                                data-testid={`team-edit-${member.id}`}
                                                            >
                                                                <Edit2 className="team-page__menu-icon" />
                                                                Edit Member
                                                            </DropdownMenuItem>

                                                            {canToggleStatus ? (
                                                                <>
                                                                    <DropdownMenuSeparator />
                                                                    {member.active ? (
                                                                        <DropdownMenuItem
                                                                            onClick={() => openActivationDialog(member)}
                                                                            className="team-page__menu-item team-page__menu-item--danger"
                                                                            data-testid={`team-deactivate-${member.id}`}
                                                                        >
                                                                            <UserX className="team-page__menu-icon" />
                                                                            Deactivate Account
                                                                        </DropdownMenuItem>
                                                                    ) : (
                                                                        <DropdownMenuItem
                                                                            onClick={() => openActivationDialog(member)}
                                                                            className="team-page__menu-item team-page__menu-item--success"
                                                                            data-testid={`team-activate-${member.id}`}
                                                                        >
                                                                            <UserCheck className="team-page__menu-icon" />
                                                                            Activate Account
                                                                        </DropdownMenuItem>
                                                                    )}
                                                                </>
                                                            ) : null}

                                                            {canDeleteTarget ? (
                                                                <>
                                                                    <DropdownMenuSeparator />
                                                                    <DropdownMenuItem
                                                                        onClick={() => openDeleteDialog(member)}
                                                                        className="team-page__menu-item team-page__menu-item--danger"
                                                                        data-testid={`team-delete-${member.id}`}
                                                                    >
                                                                        <Trash2 className="team-page__menu-icon" />
                                                                        Delete Member
                                                                    </DropdownMenuItem>
                                                                </>
                                                            ) : null}
                                                        </>
                                                    ) : null}

                                                    {isOtherFounder && isFounderActor ? (
                                                        <DropdownMenuItem
                                                            disabled
                                                            className="team-page__menu-item"
                                                            data-testid={`team-protected-founder-${member.id}`}
                                                        >
                                                            <Lock className="team-page__menu-icon" />
                                                            Protected Peer Founder
                                                        </DropdownMenuItem>
                                                    ) : null}
                                                </DropdownMenuContent>
                                            </DropdownMenu>
                                        </div>
                                    </div>
                                );
                            })
                        )}
                    </CardContent>
                </Card>
                )}

                {/* Right Column: Open Tasks Queue (Preserved) */}
                {view !== "team" && (
                <Card className="team-page__tasks-card">
                    <CardHeader className="team-page__card-header">
                        <CardTitle className="team-page__section-title">
                            {view === "tasks" ? `Project Tasks (${displayedTasks.length})` : `Open Tasks (${openTasks.length})`}
                        </CardTitle>
                    </CardHeader>
                    <CardContent className="team-page__task-list">
                        {(view === "tasks" ? displayedTasks : tasks).map((task) => (
                            <div key={task.id} className="team-page__task-row">
                                <input
                                    type="checkbox"
                                    checked={task.completed}
                                    className="team-page__checkbox"
                                    aria-label={`Toggle task ${task.title}`}
                                    onChange={() => {
                                        toggleTaskCompleted(task.id);
                                        setTaskVersion((v) => v + 1);
                                        toast.success(task.completed ? "Task reopened" : "Task completed");
                                    }}
                                />
                                <div className="team-page__task-info">
                                    <p
                                        className={
                                            task.completed
                                                ? "team-page__task-title team-page__task-title--completed"
                                                : "team-page__task-title"
                                        }
                                    >
                                        {task.title}
                                    </p>
                                    <p className="team-page__task-meta">
                                        {task.projectName} · Due {task.dueDate}
                                    </p>
                                </div>
                                <Badge
                                    variant={
                                        task.priority === "high"
                                            ? "destructive"
                                            : task.priority === "medium"
                                                ? "warning"
                                                : "outline"
                                    }
                                >
                                    {task.priority}
                                </Badge>
                            </div>
                        ))}
                    </CardContent>
                </Card>
                )}
            </div>

            {/* ============================================================= */}
            {/* MODAL DIALOGS (Studio Team Management)                       */}
            {/* ============================================================= */}
            {view !== "tasks" && (
                <>
                    {/* 1. CREATE ADMIN DIALOG (Founder-only) */}
                    <Dialog open={createDialogOpen} onOpenChange={setCreateDialogOpen}>
                        <DialogContent className="team-page__dialog" data-testid="create-user-modal">
                            <DialogHeader>
                                <DialogTitle>Add Studio Admin</DialogTitle>
                            </DialogHeader>

                            <form onSubmit={handleCreateSubmit} className="team-page__form">
                                {actionError ? (
                                    <div className="team-page__form-alert" role="alert">
                                        <AlertTriangle className="team-page__alert-icon" />
                                        <span>{actionError}</span>
                                    </div>
                                ) : null}

                                <div className="team-page__form-grid">
                                    <div className="team-page__field">
                                        <Label htmlFor="create-firstName">First Name</Label>
                                        <Input
                                            id="create-firstName"
                                            type="text"
                                            placeholder="e.g. Rahul"
                                            value={createForm.firstName}
                                            onChange={(e) => setCreateForm({ ...createForm, firstName: e.target.value })}
                                            disabled={actionLoading}
                                        />
                                    </div>
                                    <div className="team-page__field">
                                        <Label htmlFor="create-lastName">Last Name</Label>
                                        <Input
                                            id="create-lastName"
                                            type="text"
                                            placeholder="e.g. Sharma"
                                            value={createForm.lastName}
                                            onChange={(e) => setCreateForm({ ...createForm, lastName: e.target.value })}
                                            disabled={actionLoading}
                                        />
                                    </div>
                                </div>

                                <div className="team-page__field">
                                    <Label htmlFor="create-email">
                                        Email Address <span className="team-page__required">*</span>
                                    </Label>
                                    <Input
                                        id="create-email"
                                        type="email"
                                        placeholder="name@agaraassociates.com"
                                        value={createForm.email}
                                        onChange={(e) => setCreateForm({ ...createForm, email: e.target.value })}
                                        required
                                        disabled={actionLoading}
                                        data-testid="create-user-email"
                                    />
                                </div>

                                <div className="team-page__field">
                                    <Label htmlFor="create-password">
                                        Initial Password <span className="team-page__required">*</span>
                                    </Label>
                                    <Input
                                        id="create-password"
                                        type="password"
                                        placeholder="Minimum 8 characters"
                                        value={createForm.password}
                                        onChange={(e) => setCreateForm({ ...createForm, password: e.target.value })}
                                        required
                                        disabled={actionLoading}
                                        data-testid="create-user-password"
                                    />
                                </div>

                                <div className="team-page__field">
                                    <Label htmlFor="create-role">Studio Role</Label>
                                    <Select
                                        id="create-role"
                                        value={createForm.role}
                                        onChange={(e) => setCreateForm({ ...createForm, role: e.target.value })}
                                        disabled
                                        data-testid="create-user-role"
                                    >
                                        <option value="admin">Admin</option>
                                    </Select>
                                    <p className="team-page__field-help">
                                        Studio staff accounts are created with the Admin role and granular canonical permissions.
                                    </p>
                                </div>

                                {isFounderActor ? (
                                    <CanonicalPermissionMatrixEditor
                                        mode="create"
                                        restrictions={createForm.restrictions}
                                        onChange={(nextRestrictions) =>
                                            setCreateForm({ ...createForm, restrictions: nextRestrictions })
                                        }
                                        disabled={actionLoading}
                                    />
                                ) : null}

                                <div className="team-page__dialog-footer">
                                    <Button
                                        type="button"
                                        variant="outline"
                                        onClick={() => setCreateDialogOpen(false)}
                                        disabled={actionLoading}
                                    >
                                        Cancel
                                    </Button>
                                    <Button
                                        type="submit"
                                        disabled={actionLoading}
                                        data-testid="create-user-submit"
                                    >
                                        {actionLoading ? "Creating..." : "Create Team Member"}
                                    </Button>
                                </div>
                            </form>
                        </DialogContent>
                    </Dialog>

                    {/* 2. EDIT USER / SELF-PROFILE DIALOG */}
                    <Dialog open={editDialogOpen} onOpenChange={setEditDialogOpen}>
                        <DialogContent className="team-page__dialog" data-testid="edit-user-modal">
                            <DialogHeader>
                                <DialogTitle>
                                    {isSelfEdit ? "Edit My Profile" : `Edit Team Member: ${selectedUser?.name}`}
                                </DialogTitle>
                            </DialogHeader>

                            <form onSubmit={handleEditSubmit} className="team-page__form">
                                {actionError ? (
                                    <div className="team-page__form-alert" role="alert">
                                        <AlertTriangle className="team-page__alert-icon" />
                                        <span>{actionError}</span>
                                    </div>
                                ) : null}

                                <div className="team-page__form-grid">
                                    <div className="team-page__field">
                                        <Label htmlFor="edit-firstName">First Name</Label>
                                        <Input
                                            id="edit-firstName"
                                            type="text"
                                            value={editForm.firstName}
                                            onChange={(e) => setEditForm({ ...editForm, firstName: e.target.value })}
                                            disabled={actionLoading}
                                            data-testid="edit-user-first-name"
                                        />
                                    </div>
                                    <div className="team-page__field">
                                        <Label htmlFor="edit-lastName">Last Name</Label>
                                        <Input
                                            id="edit-lastName"
                                            type="text"
                                            value={editForm.lastName}
                                            onChange={(e) => setEditForm({ ...editForm, lastName: e.target.value })}
                                            disabled={actionLoading}
                                            data-testid="edit-user-last-name"
                                        />
                                    </div>
                                </div>

                                <div className="team-page__field">
                                    <Label htmlFor="edit-email">Email Address</Label>
                                    <Input
                                        id="edit-email"
                                        type="email"
                                        value={editForm.email}
                                        onChange={(e) => setEditForm({ ...editForm, email: e.target.value })}
                                        required
                                        disabled={actionLoading || isSelfEdit}
                                        data-testid="edit-user-email"
                                    />
                                    {isSelfEdit ? (
                                        <p className="team-page__field-help">
                                            Only name and password can be changed on your own profile.
                                        </p>
                                    ) : null}
                                </div>

                                <div className="team-page__field">
                                    <Label htmlFor="edit-password">New Password (Optional)</Label>
                                    <Input
                                        id="edit-password"
                                        type="password"
                                        placeholder="Leave blank to keep current password"
                                        value={editForm.password}
                                        onChange={(e) => setEditForm({ ...editForm, password: e.target.value })}
                                        disabled={actionLoading}
                                        data-testid="edit-user-password"
                                    />
                                </div>

                                <div className="team-page__field">
                                    <Label htmlFor="edit-role">Studio Role</Label>
                                    <div className="team-page__locked-role" data-testid="edit-user-role-locked">
                                        <Lock className="team-page__locked-icon" />
                                        <span>
                                            {selectedUser?.rawRole === "founder"
                                                ? `Founder${selectedUser?.founderSlot ? ` #${selectedUser.founderSlot}` : ""} (Role is immutable)`
                                                : `${selectedUser?.role || "Admin"} (Role locked)`}
                                        </span>
                                    </div>
                                </div>

                                {!isSelfEdit && isFounderActor && selectedUser?.rawRole === "admin" ? (
                                    <CanonicalPermissionMatrixEditor
                                        mode="edit"
                                        restrictions={editForm.restrictions}
                                        onChange={(nextRestrictions) =>
                                            setEditForm({ ...editForm, restrictions: nextRestrictions })
                                        }
                                        disabled={actionLoading}
                                    />
                                ) : null}

                                <div className="team-page__dialog-footer">
                                    <Button
                                        type="button"
                                        variant="outline"
                                        onClick={() => setEditDialogOpen(false)}
                                        disabled={actionLoading}
                                    >
                                        Cancel
                                    </Button>
                                    <Button
                                        type="submit"
                                        disabled={actionLoading}
                                        data-testid="edit-user-submit"
                                    >
                                        {actionLoading ? "Saving..." : "Save Changes"}
                                    </Button>
                                </div>
                            </form>
                        </DialogContent>
                    </Dialog>

                    {/* 3. USER DETAILS DIALOG */}
                    <Dialog open={detailsDialogOpen} onOpenChange={setDetailsDialogOpen}>
                        <DialogContent className="team-page__dialog" data-testid="user-details-modal">
                            <DialogHeader>
                                <DialogTitle>Member Details</DialogTitle>
                            </DialogHeader>

                            {selectedUser ? (
                                <div className="team-page__details-content">
                                    <div className="team-page__details-header">
                                        <Avatar className="team-page__details-avatar">
                                            <AvatarFallback>{getInitials(selectedUser.name)}</AvatarFallback>
                                        </Avatar>
                                        <div>
                                            <h3 className="team-page__details-name">{selectedUser.name}</h3>
                                            <p className="team-page__details-email">{selectedUser.email}</p>
                                            <div className="team-page__details-badges">
                                                <Badge variant="outline">{selectedUser.role}</Badge>
                                                {selectedUser.rawRole === "founder" && selectedUser.founderSlot ? (
                                                    <Badge variant="outline">Founder #{selectedUser.founderSlot}</Badge>
                                                ) : null}
                                                <Badge variant={selectedUser.active ? "success" : "destructive"}>
                                                    {selectedUser.active ? "Active" : "Inactive"}
                                                </Badge>
                                                {selectedUser.isSuperuser ? (
                                                    <Badge variant="secondary">Superuser</Badge>
                                                ) : selectedUser.isStaff ? (
                                                    <Badge variant="secondary">Studio Staff</Badge>
                                                ) : null}
                                            </div>
                                        </div>
                                    </div>

                                    <div className="team-page__details-metadata">
                                        <div className="team-page__meta-item">
                                            <Mail className="team-page__meta-icon" />
                                            <div>
                                                <span className="team-page__meta-label">Email</span>
                                                <span className="team-page__meta-val">{selectedUser.email}</span>
                                            </div>
                                        </div>
                                        <div className="team-page__meta-item">
                                            <Calendar className="team-page__meta-icon" />
                                            <div>
                                                <span className="team-page__meta-label">Joined</span>
                                                <span className="team-page__meta-val">
                                                    {selectedUser.dateJoined
                                                        ? new Date(selectedUser.dateJoined).toLocaleDateString()
                                                        : "N/A"}
                                                </span>
                                            </div>
                                        </div>
                                        <div className="team-page__meta-item">
                                            <Clock className="team-page__meta-icon" />
                                            <div>
                                                <span className="team-page__meta-label">Last Login</span>
                                                <span className="team-page__meta-val">
                                                    {selectedUser.lastLogin
                                                        ? new Date(selectedUser.lastLogin).toLocaleString()
                                                        : "Never"}
                                                </span>
                                            </div>
                                        </div>
                                    </div>

                                    {selectedUser.rawRole === "admin" ? (
                                        <div className="team-page__details-restrictions">
                                            <p className="team-page__details-section-title">
                                                Admin Permissions (
                                                {CANONICAL_PERMISSION_KEYS.filter(
                                                    (key) => selectedUser.restrictions?.[key] === true,
                                                ).length}
                                                /{CANONICAL_PERMISSION_KEYS.length})
                                            </p>
                                            <div className="team-page__restrictions-list">
                                                {CANONICAL_PERMISSION_GROUPS.map((group) => (
                                                    <div key={group.id} className="team-page__permission-module">
                                                        <p className="team-page__permission-module-title">{group.label}</p>
                                                        <div className="team-page__details-restrictions-grid">
                                                            {group.permissions.map((perm) => {
                                                                const isGranted = selectedUser.restrictions?.[perm.key] === true;
                                                                return (
                                                                    <div
                                                                        key={perm.key}
                                                                        className={`team-page__details-restriction-pill ${isGranted ? "team-page__details-restriction-pill--granted" : ""}`}
                                                                        data-testid={`details-permission-${perm.key}`}
                                                                    >
                                                                        {isGranted ? (
                                                                            <Check className="team-page__check-icon" />
                                                                        ) : (
                                                                            <X className="team-page__cross-icon" />
                                                                        )}
                                                                        <span>{perm.label}</span>
                                                                    </div>
                                                                );
                                                            })}
                                                        </div>
                                                    </div>
                                                ))}
                                            </div>
                                        </div>
                                    ) : null}

                                    <div className="team-page__dialog-footer">
                                        {canActorDeleteTarget(authUser, selectedUser) ? (
                                            <Button
                                                type="button"
                                                variant="destructive"
                                                onClick={() => openDeleteDialog(selectedUser)}
                                                data-testid="details-delete-user-btn"
                                            >
                                                <Trash2 className="team-page__menu-icon" style={{ marginRight: "0.5rem" }} />
                                                Delete Member
                                            </Button>
                                        ) : null}
                                        <Button
                                            type="button"
                                            variant="outline"
                                            onClick={() => setDetailsDialogOpen(false)}
                                        >
                                            Close
                                        </Button>
                                    </div>
                                </div>
                            ) : null}
                        </DialogContent>
                    </Dialog>

                    {/* 4. ACTIVATE / DEACTIVATE CONFIRMATION DIALOG */}
                    <Dialog open={activationDialogOpen} onOpenChange={setActivationDialogOpen}>
                        <DialogContent className="team-page__dialog" data-testid="activation-modal">
                            <DialogHeader>
                                <DialogTitle>
                                    {selectedUser?.active ? "Deactivate Account" : "Activate Account"}
                                </DialogTitle>
                            </DialogHeader>

                            {actionError ? (
                                <div className="team-page__form-alert" role="alert">
                                    <AlertTriangle className="team-page__alert-icon" />
                                    <span>{actionError}</span>
                                </div>
                            ) : null}

                            {selectedUser ? (
                                <div className="team-page__confirm-body">
                                    {selectedUser.active ? (
                                        <div className="team-page__warning-box">
                                            <AlertTriangle className="team-page__warning-icon" />
                                            <div>
                                                <p className="team-page__warning-title">Immediate Session Revocation</p>
                                                <p className="team-page__warning-text">
                                                    Deactivating <strong>{selectedUser.name}</strong> ({selectedUser.email}) will immediately
                                                    revoke all active authentication tokens and block future sign-ins.
                                                </p>
                                            </div>
                                        </div>
                                    ) : (
                                        <p className="team-page__info-text">
                                            Activating <strong>{selectedUser.name}</strong> ({selectedUser.email}) will restore full studio
                                            access and allow them to sign in with their existing credentials.
                                        </p>
                                    )}

                                    <div className="team-page__dialog-footer">
                                        <Button
                                            type="button"
                                            variant="outline"
                                            onClick={() => setActivationDialogOpen(false)}
                                            disabled={actionLoading}
                                        >
                                            Cancel
                                        </Button>
                                        <Button
                                            type="button"
                                            variant={selectedUser.active ? "destructive" : "default"}
                                            onClick={handleActivationConfirm}
                                            disabled={actionLoading || !canActorToggleTargetStatus(authUser, selectedUser)}
                                            data-testid="activation-confirm-btn"
                                        >
                                            {actionLoading
                                                ? "Processing..."
                                                : selectedUser.active
                                                    ? "Deactivate Account"
                                                    : "Activate Account"}
                                        </Button>
                                    </div>
                                </div>
                            ) : null}
                        </DialogContent>
                    </Dialog>

                    {/* 5. PERMANENT DELETE CONFIRMATION DIALOG (FOUNDER ONLY) */}
                    <Dialog
                        open={deleteDialogOpen}
                        onOpenChange={(open) => {
                            if (!deleteLoading) {
                                setDeleteDialogOpen(open);
                                if (!open) {
                                    setDeleteError(null);
                                    setUserToDelete(null);
                                }
                            }
                        }}
                    >
                        <DialogContent className="team-page__dialog" data-testid="permanent-delete-user-modal">
                            <DialogHeader>
                                <DialogTitle>Permanent Delete Member</DialogTitle>
                            </DialogHeader>

                            {deleteError ? (
                                <div className="team-page__form-alert" role="alert" data-testid="delete-user-error">
                                    <AlertTriangle className="team-page__alert-icon" />
                                    <span>{deleteError}</span>
                                </div>
                            ) : null}

                            {userToDelete ? (
                                <div className="team-page__confirm-body">
                                    <div className="team-page__warning-box">
                                        <AlertTriangle className="team-page__warning-icon" />
                                        <div>
                                            <p className="team-page__warning-title">Irreversible Permanent Deletion</p>
                                            <p className="team-page__warning-text">
                                                Are you sure you want to permanently delete <strong>{userToDelete.name}</strong> ({userToDelete.email})?
                                                This action <strong>cannot be undone</strong>.
                                            </p>
                                            <p className="team-page__warning-text" style={{ marginTop: "0.5rem", fontSize: "0.8125rem", color: "var(--muted-foreground)" }}>
                                                The user account, authentication credentials, and active sessions will be permanently purged from the database.
                                                Audit logs will capture this deletion event.
                                            </p>
                                        </div>
                                    </div>

                                    <div className="team-page__dialog-footer">
                                        <Button
                                            type="button"
                                            variant="outline"
                                            onClick={() => setDeleteDialogOpen(false)}
                                            disabled={deleteLoading}
                                            data-testid="cancel-delete-user-btn"
                                        >
                                            Cancel
                                        </Button>
                                        <Button
                                            type="button"
                                            variant="destructive"
                                            onClick={handleDeleteConfirm}
                                            disabled={deleteLoading || !canActorDeleteTarget(authUser, userToDelete)}
                                            data-testid="confirm-delete-user-btn"
                                        >
                                            {deleteLoading ? "Deleting..." : "Permanently Delete Member"}
                                        </Button>
                                    </div>
                                </div>
                            ) : null}
                        </DialogContent>
                    </Dialog>
                </>
            )}
        </div>
    );
}
