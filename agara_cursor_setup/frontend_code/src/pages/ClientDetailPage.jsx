import { useCallback, useEffect, useRef, useState } from "react";
import { Link, Navigate, useParams } from "react-router-dom";
import {
    AlertCircle,
    AlertTriangle,
    ArrowLeft,
    KeyRound,
    Loader2,
    Mail,
    MapPin,
    Pencil,
    Phone,
    Plus,
    RefreshCw,
    UserCheck,
    UserPlus,
    UserX,
} from "lucide-react";
import { toast } from "sonner";
import { getClientById, getClientCommunications, getClientQuotations, getProjects } from "@/lib/api";
import {
    activateClientAccountRecord,
    deactivateClientAccountRecord,
} from "@/services/clientsService";
import { getAuthUser, hasPermission } from "@/lib/auth/session";
import { PageHeader } from "@/components/templates/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/common/Card";
import { Badge } from "@/components/common/Badge";
import { Avatar, AvatarFallback } from "@/components/common/Avatar";
import { Button } from "@/components/common/Button";
import { StatusChip } from "@/components/atoms/status-chip";
import { ClientFormDialog } from "@/components/organisms/client-form-dialog";
import { CreateClientAccountDialog } from "@/components/organisms/create-client-account-dialog";
import { LogCommunicationDialog } from "@/components/organisms/log-communication-dialog";
import {
    Dialog,
    DialogContent,
    DialogHeader,
    DialogTitle,
} from "@/components/ui/dialog";
import { formatCurrency, getInitials } from "@/lib/utils";
import "@/assets/styles/pages/ClientDetailPage.scss";

export function ClientDetailPage() {
    const { id } = useParams();
    const [client, setClient] = useState(null);
    const [projects, setProjects] = useState([]);
    const [quotations, setQuotations] = useState([]);
    const [quotationsLoading, setQuotationsLoading] = useState(false);
    const [quotationsError, setQuotationsError] = useState(null);
    const [loading, setLoading] = useState(true);
    const [notFound, setNotFound] = useState(false);
    const [error, setError] = useState(null);

    const [communications, setCommunications] = useState([]);
    const [commsLoading, setCommsLoading] = useState(false);
    const [commsError, setCommsError] = useState(null);
    const [isLogDialogOpen, setIsLogDialogOpen] = useState(false);
    const [isEditDialogOpen, setIsEditDialogOpen] = useState(false);

    // Client Account Management dialog states
    const [createAccountDialogOpen, setCreateAccountDialogOpen] = useState(false);
    const [deactivateDialogOpen, setDeactivateDialogOpen] = useState(false);
    const [accountActionLoading, setAccountActionLoading] = useState(false);

    const authUser = getAuthUser();
    const isClientRole = authUser?.role === "client";
    const canManageComms = !isClientRole;
    const canViewQuotations = !isClientRole && hasPermission(authUser, "quotations.view");

    const reloadClientDetails = useCallback(async () => {
        try {
            const fresh = await getClientById(id);
            if (fresh) {
                setClient(fresh);
            }
        } catch {
            // Keep existing state on transient fetch error
        }
    }, [id]);

    const fetchCommunications = useCallback(async (clientId) => {
        if (!clientId) return;
        const currentUser = getAuthUser();
        if (currentUser?.role === "client") {
            setCommunications([]);
            return;
        }

        setCommsLoading(true);
        setCommsError(null);
        try {
            const commsData = await getClientCommunications(clientId);
            setCommunications(Array.isArray(commsData) ? commsData : []);
        } catch (err) {
            if (err?.status === 403) {
                setCommsError("CRM communications are only accessible to studio staff.");
            } else {
                setCommsError(err?.message || "Failed to load communications history.");
            }
            setCommunications([]);
        } finally {
            setCommsLoading(false);
        }
    }, []);

    const quotationsReqRef = useRef(0);

    const invalidateQuotationsRequest = useCallback(() => {
        quotationsReqRef.current += 1;
    }, []);

    const fetchQuotations = useCallback(async (clientId) => {
        const reqId = ++quotationsReqRef.current;
        if (!clientId || !canViewQuotations) {
            setQuotationsLoading(false);
            setQuotationsError(null);
            setQuotations([]);
            return;
        }
        setQuotationsLoading(true);
        setQuotationsError(null);
        try {
            const quotationsData = await getClientQuotations(clientId);
            if (reqId !== quotationsReqRef.current) return;
            const qList = Array.isArray(quotationsData) ? quotationsData : quotationsData?.data ?? [];
            setQuotations(qList);
        } catch (err) {
            if (reqId !== quotationsReqRef.current) return;
            setQuotationsError(err?.message || "Failed to load quotations.");
            setQuotations([]);
        } finally {
            if (reqId === quotationsReqRef.current) {
                setQuotationsLoading(false);
            }
        }
    }, [canViewQuotations]);

    useEffect(() => {
        let cancelled = false;
        invalidateQuotationsRequest();
        setLoading(true);
        setError(null);
        setNotFound(false);
        setQuotations([]);
        setQuotationsError(null);
        setQuotationsLoading(false);

        Promise.all([
            getClientById(id),
            getProjects().catch(() => []),
        ])
            .then(([clientData, projectsData]) => {
                if (cancelled) return;
                if (!clientData) {
                    setNotFound(true);
                    setLoading(false);
                    return;
                }
                setClient(clientData);
                const pList = Array.isArray(projectsData) ? projectsData : projectsData?.data ?? [];
                setProjects(pList.filter((p) => String(p.clientId) === String(clientData.id)));
                setLoading(false);

                // Fetch quotations and communications using resolved numeric client ID
                fetchQuotations(clientData.id);
                fetchCommunications(clientData.id);
            })
            .catch((err) => {
                if (cancelled) return;
                if (err?.status === 404) {
                    setNotFound(true);
                } else {
                    setError(err?.message || "Failed to load client details.");
                }
                setLoading(false);
            });

        return () => {
            cancelled = true;
            invalidateQuotationsRequest();
        };
    }, [id, fetchQuotations, fetchCommunications, invalidateQuotationsRequest]);

    // Handle account activation
    const handleActivateAccount = async () => {
        if (!client?.id || accountActionLoading) return;
        setAccountActionLoading(true);
        try {
            await activateClientAccountRecord(client.id);
            toast.success(`Client portal account for "${client.name}" activated successfully.`);
            await reloadClientDetails();
        } catch (err) {
            const msg = err?.message || "Failed to activate client login account.";
            toast.error(msg);
        } finally {
            setAccountActionLoading(false);
        }
    };

    // Handle account deactivation
    const handleConfirmDeactivate = async () => {
        if (!client?.id || accountActionLoading) return;
        setAccountActionLoading(true);
        try {
            await deactivateClientAccountRecord(client.id);
            toast.success(`Client portal account for "${client.name}" deactivated.`);
            setDeactivateDialogOpen(false);
            await reloadClientDetails();
        } catch (err) {
            const msg = err?.message || "Failed to deactivate client login account.";
            toast.error(msg);
        } finally {
            setAccountActionLoading(false);
        }
    };

    if (loading) {
        return (
            <div className="client-detail-page">
                <Link to="/clients" className="client-detail-page__back-link">
                    <ArrowLeft /> Back to Clients
                </Link>
                <div style={{ padding: "3rem", textAlign: "center" }}>
                    <p>Loading client details...</p>
                </div>
            </div>
        );
    }

    if (notFound) {
        return <Navigate to="/clients" replace />;
    }

    if (error || !client) {
        return (
            <div className="client-detail-page">
                <Link to="/clients" className="client-detail-page__back-link">
                    <ArrowLeft /> Back to Clients
                </Link>
                <div style={{ padding: "3rem", textAlign: "center" }}>
                    <p>{error || "Client could not be loaded."}</p>
                </div>
            </div>
        );
    }

    return (
        <div className="client-detail-page">
            <Link to="/clients" className="client-detail-page__back-link">
                <ArrowLeft /> Back to Clients
            </Link>

            <PageHeader title={client.name} description={client.company ?? client.type}>
                <div style={{ display: "flex", gap: "0.5rem", alignItems: "center" }}>
                    <Badge variant="outline">{client.type}</Badge>
                    {!isClientRole && (
                        <Button
                            variant="outline"
                            size="sm"
                            onClick={() => setIsEditDialogOpen(true)}
                            data-testid="edit-client-btn"
                        >
                            <Pencil style={{ width: "0.875rem", height: "0.875rem", marginRight: "0.25rem" }} /> Edit Client
                        </Button>
                    )}
                </div>
            </PageHeader>

            <div className="client-detail-page__layout">
                {/* Left Sidebar: Profile Card + Client Portal Account Card */}
                <div className="client-detail-page__sidebar">
                    <Card className="client-detail-page__profile-card">
                        <CardContent className="client-detail-page__profile-content">
                            <div className="client-detail-page__profile-header">
                                <Avatar className="client-detail-page__avatar">
                                    <AvatarFallback className="client-detail-page__avatar-fallback">
                                        {getInitials(client.name)}
                                    </AvatarFallback>
                                </Avatar>
                                <div>
                                    <p className="client-detail-page__profile-name">{client.name}</p>
                                    {client.company && (
                                        <p className="client-detail-page__profile-company">{client.company}</p>
                                    )}
                                </div>
                            </div>
                            <div className="client-detail-page__contact-list">
                                {client.email && (
                                    <p>
                                        <Mail />
                                        {client.email}
                                    </p>
                                )}
                                {client.phone && (
                                    <p>
                                        <Phone />
                                        {client.phone}
                                    </p>
                                )}
                                {client.city && (
                                    <p>
                                        <MapPin />
                                        {client.city}
                                    </p>
                                )}
                            </div>
                            <div className="client-detail-page__stats">
                                <div>
                                    <p className="client-detail-page__stat-value">{client.projectCount}</p>
                                    <p className="client-detail-page__stat-label">Projects</p>
                                </div>
                                <div>
                                    <p className="client-detail-page__stat-value">{client.activeProjects}</p>
                                    <p className="client-detail-page__stat-label">Active</p>
                                </div>
                                <div>
                                    <p className="client-detail-page__stat-value client-detail-page__stat-value--sm">
                                        {formatCurrency(client.totalRevenue)}
                                    </p>
                                    <p className="client-detail-page__stat-label">Revenue</p>
                                </div>
                            </div>
                            {client.notes && <p className="client-detail-page__notes">{client.notes}</p>}
                        </CardContent>
                    </Card>

                    {/* Client Portal Account Management Card */}
                    {!isClientRole && (
                        <Card className="client-detail-page__account-card" data-testid="client-account-card">
                            <CardHeader className="client-detail-page__account-card-header">
                                <CardTitle className="client-detail-page__section-title" style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                                    <KeyRound size={16} /> Portal Access
                                </CardTitle>
                                {client.hasAccount ? (
                                    <Badge
                                        variant={client.isAccountActive ? "default" : "secondary"}
                                        data-testid="client-account-status-badge"
                                    >
                                        {client.isAccountActive ? "Active" : "Deactivated"}
                                    </Badge>
                                ) : (
                                    <Badge variant="outline" data-testid="client-account-status-badge">
                                        No Account
                                    </Badge>
                                )}
                            </CardHeader>
                            <CardContent className="client-detail-page__account-card-content">
                                {client.hasAccount ? (
                                    <div className="client-detail-page__account-details">
                                        <div className="client-detail-page__account-field">
                                            <span className="client-detail-page__account-label">Login Email</span>
                                            <span className="client-detail-page__account-value" data-testid="client-account-email">
                                                {client.userEmail || client.email || "—"}
                                            </span>
                                        </div>
                                        <div className="client-detail-page__account-field">
                                            <span className="client-detail-page__account-label">Account Status</span>
                                            <span className="client-detail-page__account-value" data-testid="client-account-status-text">
                                                {client.isAccountActive ? "Active · Can log in" : "Deactivated · Logins blocked"}
                                            </span>
                                        </div>
                                        <div className="client-detail-page__account-actions">
                                            {client.isAccountActive ? (
                                                <Button
                                                    variant="outline"
                                                    size="sm"
                                                    onClick={() => setDeactivateDialogOpen(true)}
                                                    disabled={accountActionLoading}
                                                    className="client-detail-page__btn--deactivate"
                                                    data-testid="deactivate-account-btn"
                                                >
                                                    <UserX size={14} style={{ marginRight: "0.25rem" }} /> Deactivate Account
                                                </Button>
                                            ) : (
                                                <Button
                                                    variant="outline"
                                                    size="sm"
                                                    onClick={handleActivateAccount}
                                                    disabled={accountActionLoading}
                                                    className="client-detail-page__btn--activate"
                                                    data-testid="activate-account-btn"
                                                >
                                                    {accountActionLoading ? (
                                                        <Loader2 className="animate-spin" size={14} style={{ marginRight: "0.25rem" }} />
                                                    ) : (
                                                        <UserCheck size={14} style={{ marginRight: "0.25rem" }} />
                                                    )}
                                                    Activate Account
                                                </Button>
                                            )}
                                        </div>
                                    </div>
                                ) : (
                                    <div className="client-detail-page__account-empty">
                                        <p className="client-detail-page__account-empty-text">
                                            This client does not have a Client Portal login account yet.
                                        </p>
                                        <Button
                                            variant="default"
                                            size="sm"
                                            onClick={() => setCreateAccountDialogOpen(true)}
                                            data-testid="create-client-login-btn"
                                        >
                                            <UserPlus size={14} style={{ marginRight: "0.25rem" }} /> Create Client Login
                                        </Button>
                                    </div>
                                )}
                            </CardContent>
                        </Card>
                    )}
                </div>

                <div className="client-detail-page__main">
                    <Card>
                        <CardHeader>
                            <CardTitle className="client-detail-page__section-title">Projects</CardTitle>
                        </CardHeader>
                        <CardContent className="client-detail-page__section-content">
                            {projects.length === 0 ? (
                                <p className="client-detail-page__empty">No projects linked.</p>
                            ) : (
                                projects.map((p) => (
                                    <Link key={p.id} to={`/app/projects/${p.id}`} className="client-detail-page__list-link">
                                        <div>
                                            <p className="client-detail-page__profile-name">{p.name}</p>
                                            <p className="client-detail-page__list-link-meta">
                                                {p.city} · {p.progress}% complete
                                            </p>
                                        </div>
                                        <StatusChip status={p.status} />
                                    </Link>
                                ))
                            )}
                        </CardContent>
                    </Card>

                    {canViewQuotations && (
                        <Card data-testid="client-detail-quotations-card">
                            <CardHeader>
                                <CardTitle className="client-detail-page__section-title">Quotations</CardTitle>
                            </CardHeader>
                            <CardContent className="client-detail-page__section-content">
                                {quotationsLoading ? (
                                    <p className="client-detail-page__empty">Loading quotations...</p>
                                ) : quotationsError ? (
                                    <div role="alert" data-testid="client-quotations-error" style={{ padding: "0.5rem 0" }}>
                                        <p className="client-detail-page__empty" style={{ color: "var(--destructive, #dc2626)", marginBottom: "0.5rem" }}>
                                            {quotationsError}
                                        </p>
                                        <Button
                                            type="button"
                                            variant="outline"
                                            size="sm"
                                            data-testid="client-quotations-retry"
                                            onClick={() => fetchQuotations(client?.id || id)}
                                        >
                                            Retry
                                        </Button>
                                    </div>
                                ) : quotations.length === 0 ? (
                                    <p className="client-detail-page__empty">No quotations yet.</p>
                                ) : (
                                    quotations.map((q) => (
                                        <Link
                                            key={q.id}
                                            to={`/quotations/${q.id}?client=${id}`}
                                            className="client-detail-page__list-link"
                                        >
                                            <div>
                                                <p className="client-detail-page__profile-name">{q.title}</p>
                                                <p className="client-detail-page__list-link-meta">{q.projectName}</p>
                                            </div>
                                            <div className="client-detail-page__list-link-right">
                                                <p className="client-detail-page__list-link-amount">
                                                    {formatCurrency(q.amount)}
                                                </p>
                                                <StatusChip status={q.status} type="quotation" />
                                            </div>
                                        </Link>
                                    ))
                                )}
                            </CardContent>
                        </Card>
                    )}

                    {!isClientRole && (
                        <Card>
                            <CardHeader className="client-detail-page__comm-card-header">
                                <CardTitle className="client-detail-page__section-title">Communications</CardTitle>
                                {canManageComms && (
                                    <Button
                                        variant="outline"
                                        size="sm"
                                        onClick={() => setIsLogDialogOpen(true)}
                                    >
                                        <Plus className="icon-sm" /> Log Interaction
                                    </Button>
                                )}
                            </CardHeader>
                            <CardContent className="client-detail-page__section-content">
                                {commsLoading ? (
                                    <div className="client-detail-page__comm-loading">
                                        <Loader2 className="animate-spin" />
                                        <p>Loading communication history...</p>
                                    </div>
                                ) : commsError ? (
                                    <div className="client-detail-page__comm-error">
                                        <AlertCircle />
                                        <div className="client-detail-page__comm-error-content">
                                            <p>{commsError}</p>
                                            <Button
                                                variant="outline"
                                                size="sm"
                                                onClick={() => client && fetchCommunications(client.id)}
                                            >
                                                <RefreshCw className="icon-xs" /> Retry
                                            </Button>
                                        </div>
                                    </div>
                                ) : communications.length === 0 ? (
                                    <p className="client-detail-page__empty">No communication log.</p>
                                ) : (
                                    communications.map((c) => (
                                        <div key={c.id} className="client-detail-page__comm-item">
                                            <div className="client-detail-page__comm-header">
                                                <p className="client-detail-page__comm-subject">{c.subject}</p>
                                                <Badge variant="outline" className="client-detail-page__comm-badge">
                                                    {c.type}
                                                </Badge>
                                            </div>
                                            <p className="client-detail-page__comm-summary">{c.summary}</p>
                                            <div className="client-detail-page__comm-footer">
                                                <p className="client-detail-page__comm-date">{c.date}</p>
                                                {c.author?.name && (
                                                  <p className="client-detail-page__comm-author">Logged by {c.author.name}</p>
                                                )}
                                            </div>
                                        </div>
                                    ))
                                )}
                            </CardContent>
                        </Card>
                    )}
                </div>
            </div>

            {/* Create Client Account Dialog */}
            {!isClientRole && client && (
                <CreateClientAccountDialog
                    open={createAccountDialogOpen}
                    onOpenChange={setCreateAccountDialogOpen}
                    client={client}
                    onSuccess={reloadClientDetails}
                />
            )}

            {/* Deactivation Confirmation Dialog */}
            {!isClientRole && client && (
                <Dialog open={deactivateDialogOpen} onOpenChange={setDeactivateDialogOpen}>
                    <DialogContent className="client-detail-page__dialog" data-testid="deactivate-confirm-modal">
                        <DialogHeader>
                            <DialogTitle>Deactivate Client Portal Account</DialogTitle>
                        </DialogHeader>

                        <div style={{ display: "flex", flexDirection: "column", gap: "1rem", marginTop: "0.5rem" }}>
                            <div
                                style={{
                                    display: "flex",
                                    alignItems: "flex-start",
                                    gap: "0.75rem",
                                    padding: "0.75rem 1rem",
                                    borderRadius: "0.5rem",
                                    backgroundColor: "rgba(239, 68, 68, 0.08)",
                                    border: "1px solid rgba(239, 68, 68, 0.2)",
                                    color: "#ef4444",
                                    fontSize: "0.875rem",
                                }}
                                role="alert"
                            >
                                <AlertTriangle style={{ width: "1.25rem", height: "1.25rem", flexShrink: 0, marginTop: "2px" }} />
                                <div>
                                    <p style={{ fontWeight: 600, margin: "0 0 0.25rem 0" }}>Session Revocation & Access Block</p>
                                    <p style={{ margin: 0, color: "var(--color-foreground, #2b2825)" }}>
                                        Deactivating the login account for <strong>{client?.name}</strong> ({client?.userEmail || client?.email})
                                        will immediately revoke all active session tokens and block them from logging in to the Client Portal.
                                    </p>
                                </div>
                            </div>

                            <p style={{ fontSize: "0.8125rem", color: "var(--color-muted-foreground, #706a63)", margin: 0 }}>
                                The client profile, contact details, projects, and quotation records will remain unaffected. You can reactivate this account at any time.
                            </p>

                            <div style={{ display: "flex", justifyContent: "flex-end", gap: "0.5rem", marginTop: "0.5rem" }}>
                                <Button
                                    type="button"
                                    variant="outline"
                                    size="sm"
                                    onClick={() => setDeactivateDialogOpen(false)}
                                    disabled={accountActionLoading}
                                >
                                    Cancel
                                </Button>
                                <Button
                                    type="button"
                                    variant="destructive"
                                    size="sm"
                                    onClick={handleConfirmDeactivate}
                                    disabled={accountActionLoading}
                                    data-testid="confirm-deactivate-btn"
                                >
                                    {accountActionLoading ? (
                                        <>
                                            <Loader2 className="animate-spin icon-xs" style={{ marginRight: "0.25rem" }} /> Deactivating...
                                        </>
                                    ) : (
                                        "Deactivate Account"
                                    )}
                                </Button>
                            </div>
                        </div>
                    </DialogContent>
                </Dialog>
            )}

            {canManageComms && client && (
                <LogCommunicationDialog
                    open={isLogDialogOpen}
                    onOpenChange={setIsLogDialogOpen}
                    clientId={client.id}
                    clientName={client.name}
                    onSuccess={() => fetchCommunications(client.id)}
                />
            )}

            {!isClientRole && client && (
                <ClientFormDialog
                    open={isEditDialogOpen}
                    onOpenChange={setIsEditDialogOpen}
                    mode="edit"
                    client={client}
                    onSuccess={(updatedClient) => {
                        setClient((prev) => ({
                            ...prev,
                            ...updatedClient,
                        }));
                    }}
                />
            )}
        </div>
    );
}
