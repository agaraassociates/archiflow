from django.db.models import Q
from rest_framework.exceptions import PermissionDenied

from apps.clients.models import Client, ClientCommunication
from apps.core.permissions import (
    CANONICAL_PERMISSIONS,
    authorize_studio_object,
    authorize_studio_queryset,
    is_active_authenticated_user,
)

_CLIENT_CONTEXT_PERMISSIONS = (
    "clients.view",
    "clients.update",
    "clients.delete",
    "communications.view",
    "communications.create",
    "documents.view",
    "documents.upload",
    "reports.view",
    "reports.export",
)
_DELETED_CLIENT_PERMISSIONS = ("clients.restore", "clients.delete")


def list_clients(*, search=None, user=None):
    """Return active (non-deleted) clients for authorized studio callers."""
    queryset = Client.objects.prefetch_related("users").all()
    queryset = authorize_studio_queryset(
        queryset,
        user,
        "clients.view",
        entity_type="Client",
        entity_id="list",
    )

    if search:
        queryset = queryset.filter(
            Q(name__icontains=search)
            | Q(email__icontains=search)
            | Q(company__icontains=search)
            | Q(city__icontains=search)
        )

    return queryset


def get_active_client(client_id, user=None, *, required_permission=None):
    """Return an active client or None for authorized studio callers."""
    if required_permission is not None:
        if required_permission not in CANONICAL_PERMISSIONS:
            raise PermissionDenied("Invalid client permission requested.")
        perm = required_permission
    else:
        perm = _CLIENT_CONTEXT_PERMISSIONS

    if not authorize_studio_object(user, perm, entity_type="Client", entity_id=client_id):
        return None
    try:
        return Client.objects.prefetch_related("users").get(pk=client_id)
    except Client.DoesNotExist:
        return None


def list_deleted_clients(*, search=None, user=None):
    """Return soft-deleted clients for authorized studio callers."""
    queryset = Client.all_objects.filter(is_deleted=True)
    queryset = authorize_studio_queryset(
        queryset,
        user,
        _DELETED_CLIENT_PERMISSIONS,
        entity_type="Client",
        entity_id="deleted_list",
    )

    if search:
        queryset = queryset.filter(
            Q(name__icontains=search)
            | Q(email__icontains=search)
            | Q(company__icontains=search)
            | Q(city__icontains=search)
        )

    return queryset


def get_deleted_client(client_id, user=None):
    """Return a soft-deleted client or None for authorized studio callers."""
    if not authorize_studio_object(user, _DELETED_CLIENT_PERMISSIONS, entity_type="Client", entity_id=client_id):
        return None
    try:
        return Client.all_objects.get(pk=client_id, is_deleted=True)
    except Client.DoesNotExist:
        return None


def list_client_communications(client_id, *, user=None):
    """
    Return active (non-deleted) communications for an active client for authorized studio callers,
    ordered by communication_date DESC, created_at DESC, id DESC.
    Returns `.none()` if user is missing/unauth/inactive, or `None` if client does not exist.
    """
    if not is_active_authenticated_user(user):
        return ClientCommunication.objects.none()

    queryset = ClientCommunication.objects.filter(client_id=client_id).select_related(
        "author", "client"
    ).order_by("-communication_date", "-created_at", "-id")
    authorize_studio_queryset(
        queryset,
        user,
        "communications.view",
        entity_type="ClientCommunication",
        entity_id=client_id,
    )

    if not Client.objects.filter(pk=client_id).exists():
        return None

    return queryset


def get_client_communication(communication_id, *, user=None):
    """Return an active client communication or None for authorized studio callers."""
    if not authorize_studio_object(
        user,
        "communications.view",
        entity_type="ClientCommunication",
        entity_id=communication_id,
    ):
        return None
    try:
        return ClientCommunication.objects.select_related("author", "client").get(
            pk=communication_id
        )
    except ClientCommunication.DoesNotExist:
        return None


