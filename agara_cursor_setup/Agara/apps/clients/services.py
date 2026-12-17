from django.apps import apps as django_apps

from apps.clients.models import Client


class ClientDeletionBlockedError(Exception):
    """Raised when a Client cannot be soft-deleted because projects exist."""

    def __init__(
        self,
        message="Client cannot be deleted while any project exists for this client.",
    ):
        self.message = message
        super().__init__(self.message)


class ClientNotFoundError(Exception):
    """Raised when an active Client record does not exist."""

    def __init__(self, message="Client not found."):
        self.message = message
        super().__init__(self.message)


class ClientAlreadyActiveError(Exception):
    """Raised when attempting to restore a client that is not soft-deleted."""

    def __init__(self, message="Client is already active."):
        self.message = message
        super().__init__(self.message)


class ClientNotDeletedError(Exception):
    """Raised when attempting to permanently delete an active client."""

    def __init__(
        self,
        message="Cannot permanently delete an active client. Move it to the Recycle Bin first.",
    ):
        self.message = message
        super().__init__(self.message)


class ClientPermanentDeleteBlockedError(Exception):
    """Raised when a client cannot be permanently deleted because related records exist."""

    def __init__(self, message="Cannot permanently delete client. Related records exist."):
        self.message = message
        super().__init__(self.message)


def client_has_any_projects(client):
    """
    Return True if any Project exists for the client, including soft-deleted projects.

    When the Project model is not yet implemented, this safely returns False.
    """
    try:
        Project = django_apps.get_model("projects", "Project")
    except LookupError:
        return False

    queryset = getattr(Project, "all_objects", Project.objects).filter(client_id=client.pk)
    return queryset.exists()


def client_has_any_documents(client):
    """
    Return True if any Document exists for the client, including soft-deleted documents.

    When the Document model is not yet implemented, this safely returns False.
    """
    try:
        Document = django_apps.get_model("documents", "Document")
    except LookupError:
        return False

    queryset = getattr(Document, "all_objects", Document.objects).filter(client_id=client.pk)
    return queryset.exists()


def client_has_any_communications(client):
    """
    Return True if any active (non-deleted) ClientCommunication exists for the client.
    Soft-deleted communications do not block permanent Client deletion; they are
    explicitly hard-deleted and audited inside permanent_delete_client().
    """
    try:
        ClientCommunication = django_apps.get_model("clients", "ClientCommunication")
    except LookupError:
        return False

    return ClientCommunication.objects.filter(client_id=client.pk).exists()


def client_has_any_queries(client):
    """
    Return True if any ClientQuery exists for any project belonging to the client,
    including soft-deleted queries and soft-deleted projects.
    """
    try:
        ClientQuery = django_apps.get_model("projects", "ClientQuery")
    except LookupError:
        return False

    queryset = getattr(ClientQuery, "all_objects", ClientQuery.objects).filter(project__client_id=client.pk)
    return queryset.exists()


def client_to_audit_dict(client):
    """Serialize Client fields for audit payloads."""
    return {
        "id": client.pk,
        "name": client.name,
        "email": client.email,
        "phone": client.phone,
        "company": client.company,
        "gstin": client.gstin,
        "city": client.city,
        "type": client.type,
        "notes": client.notes,
        "is_deleted": client.is_deleted,
    }


def create_client(*, user, validated_data, request=None):
    from django.db import transaction
    from apps.accounts.models import UserRole
    from apps.accounts.services import create_user_account
    from apps.audit.services import get_client_ip, log_create
    from apps.core.permissions import enforce_permission

    enforce_permission(user, "clients.create", request=request, entity_type="Client")

    account_data = validated_data.pop("_account_data", None)
    for key in ["account", "password", "createAccount", "accountEmail"]:
        validated_data.pop(key, None)

    with transaction.atomic():
        client = Client.objects.create(**validated_data)

        log_create(
            user=user,
            entity_type="Client",
            entity_id=client.pk,
            new_value=client_to_audit_dict(client),
            ip_address=get_client_ip(request),
        )

        if account_data:
            user_payload = {
                "email": account_data["email"],
                "password": account_data["password"],
                "first_name": account_data.get("first_name", ""),
                "last_name": account_data.get("last_name", ""),
                "role": UserRole.CLIENT,
                "client": client,
            }
            create_user_account(
                actor=user,
                validated_data=user_payload,
                request=request,
            )

    return client


def create_client_account(*, actor, client, validated_data, request=None):
    """
    Create a new login user account for an existing Client record.
    """
    from apps.accounts.models import UserRole
    from apps.accounts.services import create_user_account

    user_payload = {
        "email": validated_data["email"],
        "password": validated_data["password"],
        "first_name": validated_data.get("first_name", ""),
        "last_name": validated_data.get("last_name", ""),
        "role": UserRole.CLIENT,
        "client": client,
    }
    return create_user_account(
        actor=actor,
        validated_data=user_payload,
        request=request,
    )


def update_client(*, user, client, validated_data, request=None):
    from django.db import connections, transaction
    from apps.audit.services import get_client_ip, log_update
    from apps.core.permissions import enforce_permission

    client_id = getattr(client, "pk", None)
    enforce_permission(user, "clients.update", request=request, entity_type="Client", entity_id=client_id)

    if client is None or client_id is None:
        raise ClientNotFoundError()

    with transaction.atomic():
        conn = connections[Client.objects.db]
        qs = Client.all_objects.filter(pk=client_id)
        if conn.features.has_select_for_update:
            qs = qs.select_for_update()
        fresh_client = qs.first()
        if fresh_client is None or fresh_client.is_deleted:
            raise ClientNotFoundError()

        data = dict(validated_data)
        for lifecycle_field in ("is_deleted", "deleted_at", "deleted_by", "deleted_by_id"):
            data.pop(lifecycle_field, None)

        old_value = client_to_audit_dict(fresh_client)
        update_fields = ["updated_at"]

        for field, value in data.items():
            setattr(fresh_client, field, value)
            update_fields.append(field)

        deduped_fields = list(dict.fromkeys(update_fields))
        fresh_client.save(update_fields=deduped_fields)

        log_update(
            user=user,
            entity_type="Client",
            entity_id=fresh_client.pk,
            old_value=old_value,
            new_value=client_to_audit_dict(fresh_client),
            ip_address=get_client_ip(request),
        )

    if client is not fresh_client:
        for field in deduped_fields:
            setattr(client, field, getattr(fresh_client, field))

    return fresh_client


def soft_delete_client(*, user, client, request=None):
    from django.db import connections, transaction
    from django.utils import timezone
    from rest_framework.authtoken.models import Token

    from apps.accounts.services import user_to_audit_dict
    from apps.audit.services import get_client_ip, log_audit, log_delete
    from apps.core.permissions import enforce_permission

    client_id = getattr(client, "pk", None)
    enforce_permission(user, "clients.delete", request=request, entity_type="Client", entity_id=client_id)

    if client is None or client_id is None:
        raise ClientNotFoundError()

    with transaction.atomic():
        conn = connections[Client.objects.db]
        qs = Client.all_objects.filter(pk=client_id)
        if conn.features.has_select_for_update:
            qs = qs.select_for_update()
        fresh_client = qs.first()
        if fresh_client is None or fresh_client.is_deleted:
            raise ClientNotFoundError()

        if client_has_any_projects(fresh_client):
            raise ClientDeletionBlockedError()

        old_value = client_to_audit_dict(fresh_client)

        fresh_client.is_deleted = True
        fresh_client.deleted_at = timezone.now()
        fresh_client.deleted_by = user
        fresh_client.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])

        # Atomically deactivate all linked Client user accounts and revoke active tokens
        ip_addr = get_client_ip(request)
        for linked_user in fresh_client.users.all():
            if linked_user.is_active:
                old_user_val = user_to_audit_dict(linked_user)
                linked_user.is_active = False
                linked_user.save(update_fields=["is_active"])
                Token.objects.filter(user=linked_user).delete()
                log_audit(
                    user=user,
                    action="DEACTIVATE",
                    entity_type="User",
                    entity_id=str(linked_user.pk),
                    old_value=old_user_val,
                    new_value=user_to_audit_dict(linked_user),
                    ip_address=ip_addr,
                )
            else:
                Token.objects.filter(user=linked_user).delete()

        log_delete(
            user=user,
            entity_type="Client",
            entity_id=fresh_client.pk,
            old_value=old_value,
            ip_address=ip_addr,
        )

    if client is not fresh_client:
        for attr in ("is_deleted", "deleted_at", "deleted_by", "updated_at"):
            setattr(client, attr, getattr(fresh_client, attr))

    return fresh_client


def restore_client(*, user, client_id, request=None):
    from django.db import transaction
    from apps.audit.services import get_client_ip, log_update
    from apps.core.permissions import enforce_permission

    enforce_permission(user, "clients.restore", request=request, entity_type="Client", entity_id=client_id)

    try:
        client = Client.all_objects.get(pk=client_id)
    except Client.DoesNotExist as exc:
        raise ClientNotFoundError() from exc

    if not client.is_deleted:
        raise ClientAlreadyActiveError()

    old_value = client_to_audit_dict(client)

    with transaction.atomic():
        client.is_deleted = False
        client.deleted_at = None
        client.deleted_by = None
        client.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])

        log_update(
            user=user,
            entity_type="Client",
            entity_id=client.pk,
            old_value=old_value,
            new_value=client_to_audit_dict(client),
            ip_address=get_client_ip(request),
        )

    return client


def permanent_delete_client(*, user, client_id, request=None):
    """
    Permanently delete a soft-deleted client from the database.
    Rejects active clients and blocks deletion if any related Project, Document,
    active ClientCommunication, ClientQuery, or linked User records exist.
    Soft-deleted ClientCommunication records are explicitly hard-deleted and audited
    atomically before Client deletion so history is never silently CASCADE-dropped.
    """
    from django.db import transaction
    from apps.audit.services import get_client_ip, log_delete
    from apps.core.permissions import enforce_founder_only

    enforce_founder_only(
        user,
        request=request,
        entity_type="Client",
        entity_id=client_id,
    )

    try:
        client = Client.all_objects.get(pk=client_id)
    except Client.DoesNotExist as exc:
        raise ClientNotFoundError() from exc

    if not client.is_deleted:
        raise ClientNotDeletedError()

    related_checks = []
    if client_has_any_projects(client):
        related_checks.append("projects")
    if client_has_any_documents(client):
        related_checks.append("documents")
    if client_has_any_communications(client):
        related_checks.append("communications")
    if client_has_any_queries(client):
        related_checks.append("queries")
    if client.users.exists():
        related_checks.append("user accounts")

    if related_checks:
        raise ClientPermanentDeleteBlockedError(
            f"Cannot permanently delete client. Related {' and '.join(related_checks)} exist."
        )

    old_value = client_to_audit_dict(client)
    old_value["permanent_deleted"] = True
    ip_addr = get_client_ip(request)

    try:
        ClientCommunication = django_apps.get_model("clients", "ClientCommunication")
    except LookupError:
        ClientCommunication = None

    with transaction.atomic():
        if ClientCommunication is not None:
            deleted_comms = list(
                ClientCommunication.all_objects.filter(client_id=client.pk, is_deleted=True).order_by("id")
            )
            for comm in deleted_comms:
                comm_id = comm.pk
                comm_old_value = {
                    "id": comm_id,
                    "client_id": comm.client_id,
                    "type": comm.type,
                    "subject": comm.subject,
                    "communication_date": str(comm.communication_date),
                    "is_deleted": comm.is_deleted,
                    "permanent_deleted": True,
                }
                comm.delete()
                log_delete(
                    user=user,
                    entity_type="ClientCommunication",
                    entity_id=comm_id,
                    old_value=comm_old_value,
                    ip_address=ip_addr,
                )

        client.delete()
        log_delete(
            user=user,
            entity_type="Client",
            entity_id=client_id,
            old_value=old_value,
            ip_address=ip_addr,
        )

    return True


def create_client_communication(
    *,
    user,
    client_id,
    type,
    subject,
    summary,
    communication_date,
    request=None,
):
    """
    Create a CRM client communication record atomically and log audit event.
    Author is strictly derived from the authenticated staff user.
    """
    from django.db import transaction
    from apps.audit.services import get_client_ip, log_create
    from apps.clients.models import Client, ClientCommunication
    from apps.core.permissions import enforce_permission

    enforce_permission(
        user,
        "communications.create",
        request=request,
        entity_type="ClientCommunication",
        entity_id=client_id,
    )

    try:
        client = Client.objects.get(pk=client_id)
    except Client.DoesNotExist as exc:
        raise ClientNotFoundError() from exc

    with transaction.atomic():
        comm = ClientCommunication.objects.create(
            client=client,
            author=user,
            type=type,
            subject=subject,
            summary=summary,
            communication_date=communication_date,
        )

        log_create(
            user=user,
            entity_type="ClientCommunication",
            entity_id=comm.pk,
            new_value={
                "client_id": client.pk,
                "type": comm.type,
                "subject": comm.subject,
                "communication_date": str(comm.communication_date),
                "author_id": user.pk,
            },
            ip_address=get_client_ip(request),
        )

    return comm


def soft_delete_client_communication(*, user, communication_id, request=None):
    """
    Soft-delete a CRM client communication record atomically and log audit event.
    Requires `clients.delete`.
    """
    from django.db import transaction
    from django.utils import timezone
    from apps.audit.services import get_client_ip, log_delete
    from apps.clients.models import ClientCommunication
    from apps.core.permissions import enforce_permission

    enforce_permission(
        user,
        "clients.delete",
        request=request,
        entity_type="ClientCommunication",
        entity_id=communication_id,
    )

    try:
        comm = ClientCommunication.objects.get(pk=communication_id)
    except ClientCommunication.DoesNotExist:
        return False

    with transaction.atomic():
        comm.is_deleted = True
        comm.deleted_at = timezone.now()
        comm.deleted_by = user
        comm.save()

        log_delete(
            user=user,
            entity_type="ClientCommunication",
            entity_id=comm.pk,
            old_value={
                "client_id": comm.client_id,
                "type": comm.type,
                "subject": comm.subject,
                "communication_date": str(comm.communication_date),
                "is_deleted": True,
            },
            ip_address=get_client_ip(request),
        )
    return True

