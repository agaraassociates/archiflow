import { useEffect, useState, useMemo } from "react";
import { Link } from "react-router-dom";
import { Plus, Trash2, RotateCcw, AlertTriangle, Loader2, Pencil } from "lucide-react";
import { toast } from "sonner";
import {
  fetchClients,
  fetchDeletedClients,
  deleteClientRecord,
  restoreClientRecord,
  permanentDeleteClientRecord,
} from "@/services/clientsService";
import { PageHeader } from "@/components/templates/page-header";
import { Card, CardContent } from "@/components/common/Card";
import { Button } from "@/components/common/Button";
import { Badge } from "@/components/common/Badge";
import { Avatar, AvatarFallback } from "@/components/common/Avatar";
import { Select } from "@/components/common/Select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { ClientFormDialog } from "@/components/organisms/client-form-dialog";
import { getAuthUser, isFounder } from "@/lib/auth/session";
import { formatCurrency, getInitials } from "@/lib/utils";
import "@/assets/styles/pages/ClientsPage.scss";

export function ClientsPage() {
  const authUser = getAuthUser();
  const isClientRole = String(authUser?.rawRole || authUser?.role || "").toLowerCase() === "client";
  const canPermanentlyDelete = isFounder(authUser);

  const [activeTab, setActiveTab] = useState("active");
  const [clients, setClients] = useState([]);
  const [deletedClients, setDeletedClients] = useState([]);
  const [loading, setLoading] = useState(true);
  const [deletedLoading, setDeletedLoading] = useState(false);
  const [error, setError] = useState(null);
  const [deletedError, setDeletedError] = useState(null);

  // Client form dialog states
  const [createDialogOpen, setCreateDialogOpen] = useState(false);
  const [editingClient, setEditingClient] = useState(null);
  const [editDialogOpen, setEditDialogOpen] = useState(false);

  // Dialog states
  const [deleteConfirmOpen, setDeleteConfirmOpen] = useState(false);
  const [restoreConfirmOpen, setRestoreConfirmOpen] = useState(false);
  const [permanentDeleteConfirmOpen, setPermanentDeleteConfirmOpen] = useState(false);
  const [selectedClient, setSelectedClient] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const [restoring, setRestoring] = useState(false);
  const [permanentDeleting, setPermanentDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState(null);
  const [restoreError, setRestoreError] = useState(null);
  const [permanentDeleteError, setPermanentDeleteError] = useState(null);

  // Sorting state
  const [sortOption, setSortOption] = useState("name_asc");

  const sortedClients = useMemo(() => {
    const list = [...clients];
    const parseTime = (dateVal) => {
      if (!dateVal) return 0;
      const t = new Date(dateVal).getTime();
      return Number.isNaN(t) ? 0 : t;
    };

    switch (sortOption) {
      case "name_asc":
        return list.sort((a, b) => {
          const nameA = String(a?.name || "").trim();
          const nameB = String(b?.name || "").trim();
          const comp = nameA.localeCompare(nameB, undefined, { sensitivity: "base" });
          return comp !== 0 ? comp : String(a?.id || "").localeCompare(String(b?.id || ""));
        });
      case "name_desc":
        return list.sort((a, b) => {
          const nameA = String(a?.name || "").trim();
          const nameB = String(b?.name || "").trim();
          const comp = nameB.localeCompare(nameA, undefined, { sensitivity: "base" });
          return comp !== 0 ? comp : String(b?.id || "").localeCompare(String(a?.id || ""));
        });
      case "newest":
        return list.sort((a, b) => {
          const timeA = parseTime(a?.createdAt);
          const timeB = parseTime(b?.createdAt);
          const timeDiff = timeB - timeA;
          if (timeDiff !== 0) return timeDiff;
          const nameA = String(a?.name || "").trim();
          const nameB = String(b?.name || "").trim();
          return nameA.localeCompare(nameB, undefined, { sensitivity: "base" }) || String(a?.id || "").localeCompare(String(b?.id || ""));
        });
      case "oldest":
        return list.sort((a, b) => {
          const timeA = parseTime(a?.createdAt);
          const timeB = parseTime(b?.createdAt);
          const timeDiff = timeA - timeB;
          if (timeDiff !== 0) return timeDiff;
          const nameA = String(a?.name || "").trim();
          const nameB = String(b?.name || "").trim();
          return nameA.localeCompare(nameB, undefined, { sensitivity: "base" }) || String(a?.id || "").localeCompare(String(b?.id || ""));
        });
      default:
        return list;
    }
  }, [clients, sortOption]);

  const loadClients = () => {
    setLoading(true);
    setError(null);

    fetchClients()
      .then((data) => {
        setClients(Array.isArray(data) ? data : []);
        setLoading(false);
      })
      .catch((err) => {
        setError(err?.message || "Failed to load clients.");
        setLoading(false);
      });
  };

  const loadDeletedClients = () => {
    setDeletedLoading(true);
    setDeletedError(null);

    fetchDeletedClients()
      .then((data) => {
        setDeletedClients(Array.isArray(data) ? data : []);
        setDeletedLoading(false);
      })
      .catch((err) => {
        setDeletedError(err?.message || "Failed to load recycle bin.");
        setDeletedLoading(false);
      });
  };

  useEffect(() => {
    loadClients();
    loadDeletedClients();
  }, []);

  const handleConfirmDelete = async () => {
    if (!selectedClient?.id) return;
    setDeleting(true);
    setDeleteError(null);

    try {
      await deleteClientRecord(selectedClient.id);
      toast.success(`Client "${selectedClient.name}" moved to Recycle Bin.`);
      const deletedItem = {
        ...selectedClient,
        isDeleted: true,
        deletedAt: new Date().toISOString().slice(0, 10),
      };
      setClients((prev) =>
        prev.filter(
          (c) =>
            c.id !== selectedClient.id &&
            String(c.id) !== String(selectedClient.id)
        )
      );
      setDeletedClients((prev) => [
        deletedItem,
        ...prev.filter(
          (c) =>
            c.id !== selectedClient.id &&
            String(c.id) !== String(selectedClient.id)
        ),
      ]);
      setDeleteConfirmOpen(false);
      setSelectedClient(null);
    } catch (err) {
      const errorMsg =
        err?.errors?.non_field_errors?.[0] ||
        err?.message ||
        "Failed to delete client.";
      setDeleteError(errorMsg);
      toast.error(errorMsg);
    } finally {
      setDeleting(false);
    }
  };

  const handleConfirmRestore = async () => {
    if (!selectedClient?.id) return;
    setRestoring(true);
    setRestoreError(null);

    try {
      const res = await restoreClientRecord(selectedClient.id);
      toast.success(`Client "${selectedClient.name}" restored successfully.`);
      const restoredItem = {
        ...(res?.data || selectedClient),
        isDeleted: false,
        deletedAt: null,
      };
      setDeletedClients((prev) =>
        prev.filter(
          (c) =>
            c.id !== selectedClient.id &&
            String(c.id) !== String(selectedClient.id)
        )
      );
      setClients((prev) => [
        restoredItem,
        ...prev.filter(
          (c) =>
            c.id !== selectedClient.id &&
            String(c.id) !== String(selectedClient.id)
        ),
      ]);
      setRestoreConfirmOpen(false);
      setSelectedClient(null);
    } catch (err) {
      const errorMsg =
        err?.errors?.non_field_errors?.[0] ||
        err?.message ||
        "Failed to restore client.";
      setRestoreError(errorMsg);
      toast.error(errorMsg);
    } finally {
      setRestoring(false);
    }
  };

  const handleConfirmPermanentDelete = async () => {
    if (!selectedClient?.id || permanentDeleting) return;
    setPermanentDeleting(true);
    setPermanentDeleteError(null);

    try {
      await permanentDeleteClientRecord(selectedClient.id);
      toast.success(`Client "${selectedClient.name}" permanently deleted.`);
      setDeletedClients((prev) =>
        prev.filter(
          (c) =>
            c.id !== selectedClient.id &&
            String(c.id) !== String(selectedClient.id)
        )
      );
      setPermanentDeleteConfirmOpen(false);
      setSelectedClient(null);
    } catch (err) {
      const errorMsg =
        err?.errors?.non_field_errors?.[0] ||
        err?.message ||
        "Failed to permanently delete client.";
      setPermanentDeleteError(errorMsg);
      toast.error(errorMsg);
    } finally {
      setPermanentDeleting(false);
    }
  };

  return (
    <div className="clients-page">
      <PageHeader
        title="Clients"
        description="Client relationship management and contact directory"
      >
        <div className="clients-page__header-actions" style={{ display: "flex", gap: "0.5rem", alignItems: "center" }}>
          {!isClientRole && (
            <Button
              className="clients-page__action-btn"
              onClick={() => setCreateDialogOpen(true)}
              data-testid="create-client-btn"
            >
              <Plus className="clients-page__action-icon" /> New Client
            </Button>
          )}
          <Button variant="outline" className="clients-page__action-btn" asChild>
            <Link to="/app/projects/new">
              <Plus className="clients-page__action-icon" /> Add via Project
            </Link>
          </Button>
        </div>
      </PageHeader>

      <Tabs
        value={activeTab}
        onValueChange={setActiveTab}
        className="clients-page__tabs"
      >
        <TabsList>
          <TabsTrigger value="active" data-testid="tab-active-clients">
            Active Clients
            <span className="clients-page__tab-count">{clients.length}</span>
          </TabsTrigger>
          <TabsTrigger value="recycle-bin" data-testid="tab-recycle-bin">
            Recycle Bin
            <span className="clients-page__tab-count">
              {deletedClients.length}
            </span>
          </TabsTrigger>
        </TabsList>

        <TabsContent value="active">
          {loading ? (
            <div style={{ padding: "3rem", textAlign: "center" }}>
              <p>Loading clients...</p>
            </div>
          ) : error ? (
            <div style={{ padding: "3rem", textAlign: "center" }}>
              <p>{error}</p>
            </div>
          ) : clients.length === 0 ? (
            <div style={{ padding: "3rem", textAlign: "center" }}>
              <p>No clients found.</p>
            </div>
          ) : (
            <>
              <div className="clients-page__toolbar">
                <div className="clients-page__sort-group">
                  <label htmlFor="clients-sort-select" className="clients-page__sort-label">
                    Sort by:
                  </label>
                  <Select
                    id="clients-sort-select"
                    value={sortOption}
                    onChange={(e) => setSortOption(e.target.value)}
                    className="clients-page__sort-select"
                    data-testid="clients-sort-select"
                    aria-label="Sort clients"
                  >
                    <option value="name_asc">Name (A–Z)</option>
                    <option value="name_desc">Name (Z–A)</option>
                    <option value="newest">Newest First</option>
                    <option value="oldest">Oldest First</option>
                  </Select>
                </div>
              </div>

              <div className="clients-page__grid">
                {sortedClients.map((client) => (
                <Link
                  key={client.id}
                  to={`/clients/${client.id}`}
                  className="clients-page__card-link"
                >
                  <Card className="clients-page__card">
                    <CardContent className="clients-page__card-content">
                      <div className="clients-page__card-header">
                        <Avatar className="clients-page__avatar">
                          <AvatarFallback className="clients-page__avatar-fallback">
                            {getInitials(client.name)}
                          </AvatarFallback>
                        </Avatar>
                        <div className="clients-page__card-info">
                          <h3 className="clients-page__client-name">
                            {client.name}
                          </h3>
                          {client.company && (
                            <p className="clients-page__client-company">
                              {client.company}
                            </p>
                          )}
                        </div>
                        <div className="clients-page__card-actions">
                          <Badge variant="outline">
                            {client.type || "Client"}
                          </Badge>
                          {client.hasAccount && (
                            <Badge
                              variant={client.isAccountActive ? "default" : "secondary"}
                              className="clients-page__portal-badge"
                              data-testid={`client-portal-badge-${client.id}`}
                            >
                              {client.isAccountActive ? "Portal" : "Portal Inactive"}
                            </Badge>
                          )}
                          {!isClientRole && (
                            <Button
                              variant="ghost"
                              size="icon"
                              className="clients-page__edit-btn"
                              onClick={(e) => {
                                e.preventDefault();
                                e.stopPropagation();
                                setEditingClient(client);
                                setEditDialogOpen(true);
                              }}
                              aria-label={`Edit ${client.name}`}
                              title={`Edit ${client.name}`}
                              data-testid={`edit-client-btn-${client.id}`}
                            >
                              <Pencil className="clients-page__edit-icon" size={14} />
                            </Button>
                          )}
                          <Button
                            variant="ghost"
                            size="icon"
                            className="clients-page__delete-btn"
                            onClick={(e) => {
                              e.preventDefault();
                              e.stopPropagation();
                              setSelectedClient(client);
                              setDeleteError(null);
                              setDeleteConfirmOpen(true);
                            }}
                            aria-label={`Delete ${client.name}`}
                            title={`Delete ${client.name}`}
                            data-testid={`delete-client-btn-${client.id}`}
                          >
                            <Trash2 className="clients-page__delete-icon" />
                          </Button>
                        </div>
                      </div>

                      <div className="clients-page__contact-list">
                        {client.email && <p>{client.email}</p>}
                        {client.phone && <p>{client.phone}</p>}
                        {client.city && <p>{client.city}</p>}
                      </div>

                      <div className="clients-page__stats">
                        <div>
                          <p className="clients-page__stat-value">
                            {client.projectCount ?? 0}
                          </p>
                          <p className="clients-page__stat-label">Projects</p>
                        </div>
                        <div>
                          <p className="clients-page__stat-value">
                            {client.activeProjects ?? 0}
                          </p>
                          <p className="clients-page__stat-label">Active</p>
                        </div>
                        <div>
                          <p className="clients-page__stat-value clients-page__stat-value--sm">
                            {formatCurrency(client.totalRevenue ?? 0)}
                          </p>
                          <p className="clients-page__stat-label">Revenue</p>
                        </div>
                      </div>

                      <p className="clients-page__last-contact">
                        Last contact: {client.lastContact || "—"}
                      </p>
                    </CardContent>
                  </Card>
                </Link>
              ))}
            </div>
          </>
        )}
        </TabsContent>

        <TabsContent value="recycle-bin">
          {deletedLoading ? (
            <div style={{ padding: "3rem", textAlign: "center" }}>
              <p>Loading recycle bin...</p>
            </div>
          ) : deletedError ? (
            <div style={{ padding: "3rem", textAlign: "center" }}>
              <p>{deletedError}</p>
            </div>
          ) : deletedClients.length === 0 ? (
            <div className="clients-page__empty-wrap">
              <p className="clients-page__empty-heading">Recycle Bin is empty</p>
              <p className="clients-page__empty-text">
                No deleted clients found. When clients are deleted, they will
                appear here and can be restored.
              </p>
            </div>
          ) : (
            <div className="clients-page__recycle-list">
              {deletedClients.map((client) => (
                <Card
                  key={client.id}
                  className="clients-page__recycle-card"
                  data-testid={`deleted-client-card-${client.id}`}
                >
                  <CardContent className="clients-page__recycle-content">
                    <Avatar className="clients-page__avatar">
                      <AvatarFallback className="clients-page__avatar-fallback">
                        {getInitials(client.name)}
                      </AvatarFallback>
                    </Avatar>
                    <div className="clients-page__recycle-info">
                      <div className="clients-page__recycle-title-row">
                        <h3 className="clients-page__recycle-name">
                          {client.name}
                        </h3>
                        {client.company && (
                          <span className="clients-page__recycle-company">
                            · {client.company}
                          </span>
                        )}
                        <Badge
                          variant="outline"
                          className="clients-page__type-badge"
                        >
                          {client.type || "Client"}
                        </Badge>
                      </div>
                      <div className="clients-page__recycle-details">
                        {client.email && <span>{client.email}</span>}
                        {client.phone && <span>{client.phone}</span>}
                        {client.city && <span>{client.city}</span>}
                      </div>
                      <div className="clients-page__recycle-meta">
                        <span className="clients-page__deletion-meta">
                          Deleted {client.deletedAt || "recently"}
                          {client.deletedBy ? ` by ${client.deletedBy}` : ""}
                        </span>
                      </div>
                    </div>
                    <div className="clients-page__recycle-action">
                      <Button
                        variant="outline"
                        size="sm"
                        className="clients-page__btn clients-page__btn--restore"
                        onClick={() => {
                          setSelectedClient(client);
                          setRestoreError(null);
                          setRestoreConfirmOpen(true);
                        }}
                        disabled={restoring || permanentDeleting}
                        aria-label={`Restore ${client.name}`}
                        title={`Restore ${client.name}`}
                        data-testid={`restore-client-btn-${client.id}`}
                      >
                        <RotateCcw size={14} />
                        Restore
                      </Button>
                      {canPermanentlyDelete && (
                        <Button
                          variant="outline"
                          size="sm"
                          className="clients-page__btn clients-page__btn--permanent-delete"
                          onClick={() => {
                            setSelectedClient(client);
                            setPermanentDeleteError(null);
                            setPermanentDeleteConfirmOpen(true);
                          }}
                          disabled={restoring || permanentDeleting}
                          aria-label={`Permanently delete ${client.name}`}
                          title={`Permanently delete ${client.name}`}
                          data-testid={`permanent-delete-client-btn-${client.id}`}
                        >
                          <Trash2 size={13} aria-hidden="true" />
                          <span>Delete Permanently</span>
                        </Button>
                      )}
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </TabsContent>
      </Tabs>

      {/* Delete Confirmation Dialog */}
      <Dialog
        open={deleteConfirmOpen}
        onOpenChange={(open) => {
          if (!deleting) {
            setDeleteConfirmOpen(open);
            if (!open) {
              setSelectedClient(null);
              setDeleteError(null);
            }
          }
        }}
      >
        <DialogContent className="client-delete-dialog" data-testid="delete-client-dialog">
          <DialogHeader>
            <DialogTitle>Move Client to Recycle Bin</DialogTitle>
          </DialogHeader>

          <div className="client-delete-dialog__body">
            <p className="client-delete-dialog__message">
              Are you sure you want to delete <strong>{selectedClient?.name}</strong>? It will be moved to the Recycle Bin and can be restored later.
            </p>
            <p className="client-delete-dialog__message" style={{ fontSize: "0.8rem", color: "var(--muted-foreground, #64748b)" }}>
              Note: A client cannot be deleted while any related projects exist.
            </p>
            {deleteError && (
              <div className="client-delete-dialog__error" role="alert">
                <AlertTriangle size={16} />
                <span>{deleteError}</span>
              </div>
            )}
          </div>

          <div className="client-delete-dialog__actions">
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                setDeleteConfirmOpen(false);
                setSelectedClient(null);
                setDeleteError(null);
              }}
              disabled={deleting}
            >
              Cancel
            </Button>
            <Button
              variant="destructive"
              size="sm"
              onClick={handleConfirmDelete}
              disabled={deleting}
              data-testid="confirm-delete-client-btn"
            >
              {deleting ? (
                <>
                  <Loader2 className="animate-spin" size={14} />
                  Deleting...
                </>
              ) : (
                "Move to Recycle Bin"
              )}
            </Button>
          </div>
        </DialogContent>
      </Dialog>

      {/* Restore Confirmation Dialog */}
      <Dialog
        open={restoreConfirmOpen}
        onOpenChange={(open) => {
          if (!restoring) {
            setRestoreConfirmOpen(open);
            if (!open) {
              setSelectedClient(null);
              setRestoreError(null);
            }
          }
        }}
      >
        <DialogContent className="client-restore-dialog" data-testid="restore-client-dialog">
          <DialogHeader>
            <DialogTitle>Restore Client</DialogTitle>
          </DialogHeader>

          <div className="client-restore-dialog__body">
            <p className="client-restore-dialog__message">
              Are you sure you want to restore <strong>{selectedClient?.name}</strong>? This will make the client active again.
            </p>
            {restoreError && (
              <div className="client-restore-dialog__error" role="alert">
                <AlertTriangle size={16} />
                <span>{restoreError}</span>
              </div>
            )}
          </div>

          <div className="client-restore-dialog__actions">
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                setRestoreConfirmOpen(false);
                setSelectedClient(null);
                setRestoreError(null);
              }}
              disabled={restoring}
            >
              Cancel
            </Button>
            <Button
              variant="default"
              size="sm"
              onClick={handleConfirmRestore}
              disabled={restoring}
              data-testid="confirm-restore-client-btn"
            >
              {restoring ? (
                <>
                  <Loader2 className="animate-spin" size={14} />
                  Restoring...
                </>
              ) : (
                "Restore Client"
              )}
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
            if (!open) {
              setSelectedClient(null);
              setPermanentDeleteError(null);
            }
          }
        }}
      >
        <DialogContent className="client-permanent-delete-dialog" data-testid="permanent-delete-client-dialog">
          <DialogHeader>
            <DialogTitle>Permanently Delete Client</DialogTitle>
          </DialogHeader>

          <div className="client-permanent-delete-dialog__body">
            <p className="client-permanent-delete-dialog__message">
              This action cannot be undone. Are you sure you want to permanently delete <strong>{selectedClient?.name}</strong>? All client records will be permanently removed from the system.
            </p>
            <p className="client-permanent-delete-dialog__message" style={{ fontSize: "0.8rem", color: "var(--muted-foreground, #64748b)" }}>
              Note: A client cannot be permanently deleted while any related projects or documents exist.
            </p>
            {permanentDeleteError && (
              <div className="client-permanent-delete-dialog__error" role="alert">
                <AlertTriangle size={16} />
                <span>{permanentDeleteError}</span>
              </div>
            )}
          </div>

          <div className="client-permanent-delete-dialog__actions">
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                setPermanentDeleteConfirmOpen(false);
                setSelectedClient(null);
                setPermanentDeleteError(null);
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
              data-testid="confirm-permanent-delete-client-btn"
            >
              {permanentDeleting ? (
                <>
                  <Loader2 className="animate-spin" size={14} />
                  Deleting Permanently...
                </>
              ) : (
                "Delete Permanently"
              )}
            </Button>
          </div>
        </DialogContent>
      </Dialog>

      {/* Create Client Dialog */}
      <ClientFormDialog
        open={createDialogOpen}
        onOpenChange={setCreateDialogOpen}
        mode="create"
        onSuccess={() => {
          loadClients();
        }}
      />

      {/* Edit Client Dialog */}
      <ClientFormDialog
        open={editDialogOpen}
        onOpenChange={(open) => {
          setEditDialogOpen(open);
          if (!open) setEditingClient(null);
        }}
        mode="edit"
        client={editingClient}
        onSuccess={() => {
          loadClients();
        }}
      />
    </div>
  );
}
