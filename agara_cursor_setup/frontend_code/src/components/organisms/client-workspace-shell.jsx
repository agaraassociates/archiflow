"use client";
import { useCallback, useMemo, useState, useEffect } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Users, ChevronRight, ArrowLeft } from "lucide-react";
import { setStoreClients } from "@/lib/store/client-store";
import { getAllClients as getAllClientsFromApi } from "@/lib/api";
import { getAuthUser, hasPermission, isClientUser, isStudioStaff } from "@/lib/auth/session";
import { getClientWorkspaceStats, resolveClientLabel } from "@/lib/client-workspace";
import { PageHeader } from "@/components/templates/page-header";
import { Card, CardContent } from "@/components/common/Card";
import { Button } from "@/components/common/Button";
import { Badge } from "@/components/common/Badge";
import { Avatar, AvatarFallback } from "@/components/common/Avatar";
import { getInitials } from "@/lib/utils";
import "@/assets/styles/components/ClientWorkspaceShell.scss";

const MODULE_PERMISSION_BY_BASE_PATH = {
    "/boq": "boq.view",
    "/quotations": "quotations.view",
    "/design-studio": "designs.view",
};

export function ClientWorkspaceShell({ moduleTitle, moduleDescription, basePath, statLabels, headerActions, requiredPermissions, children, }) {
    const authUser = getAuthUser();
    const inferredPerm = MODULE_PERMISSION_BY_BASE_PATH[basePath];
    const modulePerms = Array.isArray(requiredPermissions)
        ? requiredPermissions
        : inferredPerm
            ? [inferredPerm]
            : [];
    const isAuthorized = Boolean(
        isStudioStaff(authUser) &&
        !isClientUser(authUser) &&
        hasPermission(authUser, "clients.view") &&
        modulePerms.every((perm) => hasPermission(authUser, perm))
    );

    const navigate = useNavigate();
    const [searchParams] = useSearchParams();
    const clientId = searchParams.get("client") ?? "";
    const [clients, setClients] = useState([]);
    const [clientsLoading, setClientsLoading] = useState(isAuthorized);
    const [clientsError, setClientsError] = useState(null);
    const [reloadClientsToken, setReloadClientsToken] = useState(0);

    useEffect(() => {
        if (!isAuthorized) {
            setClients([]);
            setClientsError(null);
            setClientsLoading(false);
            return () => {};
        }
        let cancelled = false;
        setClientsLoading(true);
        setClientsError(null);
        getAllClientsFromApi()
            .then((list) => {
                if (cancelled) return;
                if (Array.isArray(list)) {
                    setClients(list);
                    setStoreClients(list);
                } else {
                    setClients([]);
                }
                setClientsLoading(false);
            })
            .catch((err) => {
                if (cancelled) return;
                setClients([]);
                setClientsError(err?.message || "Failed to load clients.");
                setClientsLoading(false);
            });
        return () => {
            cancelled = true;
        };
    }, [reloadClientsToken, isAuthorized]);

    const selectedClient = useMemo(() => clients.find((c) => String(c.id) === String(clientId)), [clients, clientId]);
    const selectClient = useCallback((id) => {
        navigate(`${basePath}?client=${encodeURIComponent(id)}`);
    }, [navigate, basePath]);
    const clearClient = useCallback(() => {
        navigate(basePath);
    }, [navigate, basePath]);
    if (!isAuthorized) {
        return (<div className="client-workspace-shell" data-testid="workspace-access-denied">
        <PageHeader title={moduleTitle} description={moduleDescription}/>
        <Card>
          <CardContent style={{ padding: "2rem", textAlign: "center" }}>
            <p role="alert" className="client-workspace-shell__prompt-text">
              You do not have permission to access {moduleTitle} client workspaces.
            </p>
          </CardContent>
        </Card>
      </div>);
    }
    if (!selectedClient) {
        return (<div className="client-workspace-shell">
        <PageHeader title={moduleTitle} description={moduleDescription}/>

        <Card className="client-workspace-shell__prompt-card">
          <CardContent className="client-workspace-shell__prompt-content">
            <Users className="client-workspace-shell__prompt-icon"/>
            <div>
              <p className="client-workspace-shell__prompt-title">Select a client to continue</p>
              <p className="client-workspace-shell__prompt-text">
                {moduleTitle} is organized by client. Choose a client to view their projects, files, and records.
              </p>
            </div>
          </CardContent>
        </Card>

        {clientsLoading && clients.length === 0 ? (
          <div style={{ textAlign: "center", padding: "3rem" }}>
            <p className="client-workspace-shell__prompt-text">Loading clients...</p>
          </div>
        ) : clientsError && clients.length === 0 ? (
          <div role="alert" data-testid="workspace-clients-error" style={{ textAlign: "center", padding: "3rem" }}>
            <p className="client-workspace-shell__prompt-text" style={{ color: "var(--destructive, #dc2626)", marginBottom: "0.75rem" }}>
              {clientsError}
            </p>
            <Button variant="outline" size="sm" onClick={() => setReloadClientsToken((n) => n + 1)}>
              Retry
            </Button>
          </div>
        ) : clients.length === 0 ? (
          <div style={{ textAlign: "center", padding: "3rem" }}>
            <p className="client-workspace-shell__prompt-text">No clients found.</p>
          </div>
        ) : (
          <div className="client-workspace-shell__grid">
            {clients.map((client) => {
                const stats = getClientWorkspaceStats(client.id, client);
                const projectCount = typeof client.projectCount === "number"
                    ? client.projectCount
                    : stats.projectCount;
                const itemCount = statLabels?.items === "quotations"
                    ? (typeof client.quotationCount === "number" ? client.quotationCount : null)
                    : statLabels?.items === "boq"
                        ? (typeof client.boqCount === "number" ? client.boqCount : null)
                        : statLabels?.items === "drawings"
                            ? stats.drawingCount
                            : projectCount;
                return (<button key={client.id} type="button" onClick={() => selectClient(client.id)} className="client-workspace-shell__client-card">
                <div className="client-workspace-shell__client-card-inner">
                  <Avatar className="client-workspace-shell__avatar">
                    <AvatarFallback className="client-workspace-shell__avatar-fallback">
                      {getInitials(client.name)}
                    </AvatarFallback>
                  </Avatar>
                  <div className="client-workspace-shell__client-info">
                    <p className="client-workspace-shell__client-name">{client.name}</p>
                    {client.company && (<p className="client-workspace-shell__client-company">{client.company}</p>)}
                    <div className="client-workspace-shell__badges">
                      <Badge variant="outline" className="client-workspace-shell__badge">
                        {projectCount} project{projectCount !== 1 ? "s" : ""}
                      </Badge>
                      {itemCount !== null && itemCount > 0 && statLabels?.itemLabel && (<Badge variant="secondary" className="client-workspace-shell__badge">
                          {itemCount} {statLabels.itemLabel}
                        </Badge>)}
                    </div>
                  </div>
                  <ChevronRight className="client-workspace-shell__chevron"/>
                </div>
              </button>);
            })}
          </div>
        )}
      </div>);
    }
    const clientName = resolveClientLabel(clientId, selectedClient);
    const stats = getClientWorkspaceStats(clientId, selectedClient);
    const activeProjectCount = typeof selectedClient?.projectCount === "number"
        ? selectedClient.projectCount
        : stats.projectCount;
    return (<div className="client-workspace-shell">
      <div className="client-workspace-shell__header-row">
        <div className="client-workspace-shell__header-main">
          <Button variant="ghost" size="sm" className="client-workspace-shell__back-btn" onClick={clearClient}>
            <ArrowLeft className="client-workspace-shell__back-icon"/> Change client
          </Button>
          <PageHeader title={moduleTitle} description={<span>
                <span className="client-workspace-shell__description-name">{clientName}</span>
                <span className="client-workspace-shell__description-meta"> · {activeProjectCount} active project{activeProjectCount !== 1 ? "s" : ""}</span>
              </span>}/>
        </div>
        {headerActions && <div className="client-workspace-shell__header-actions">{headerActions}</div>}
      </div>

      <div className="client-workspace-shell__context-bar">
        <Avatar className="client-workspace-shell__context-avatar">
          <AvatarFallback className="client-workspace-shell__context-avatar-fallback">
            {getInitials(selectedClient.name)}
          </AvatarFallback>
        </Avatar>
        <div className="client-workspace-shell__context-info">
          <p className="client-workspace-shell__context-name">{selectedClient.name}</p>
          <p className="client-workspace-shell__context-meta">
            {selectedClient.city}{selectedClient.type ? ` · ${selectedClient.type}` : ""}
          </p>
        </div>
        <Badge variant="outline" className="client-workspace-shell__context-badge">Client workspace</Badge>
      </div>

      {children({ clientId, clientName: selectedClient.name })}
    </div>);
}
