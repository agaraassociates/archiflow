from apps.accounts.models import UserRole
from apps.core.permissions import (
    _log_access_denied,
    has_studio_permission,
    is_active_authenticated_user,
    log_cross_project_client_denial,
    scope_queryset_for_user,
)
from apps.documents.constants import DocumentType
from apps.documents.models import Document

_DELETED_DOCUMENT_PERMISSIONS = ("documents.restore", "documents.delete")
_ACTIVE_DOCUMENT_PERMISSIONS = ("documents.view", "documents.update", "documents.delete")


def _can_access_report_documents(user):
    """Fail-closed check determining whether `user` may access report documents."""
    from apps.dashboard.selectors import has_finance_access

    return has_finance_access(user)


def list_documents(user=None, *, client_id=None, project_id=None, document_type=None, status=None, is_internal=None):
    """
    Return active documents strictly scoped and permission-checked.
    Preserves RISK-01/RISK-02 fail-closed `.none()` contract for missing/unauthenticated/
    inactive/malformed/unauthorized callers, while scoping Clients to own non-internal,
    non-REPORT documents and gating DocumentType.REPORT on `finance.view`.
    """
    if not is_active_authenticated_user(user):
        return Document.objects.none()

    role = getattr(user, "role", None)
    if role == UserRole.CLIENT:
        queryset = scope_queryset_for_user(
            Document.objects.select_related("client", "project", "project__client", "uploaded_by"),
            user,
            client_field="client_id",
        ).filter(is_internal=False).exclude(document_type=DocumentType.REPORT)
    elif has_studio_permission(user, "documents.view"):
        queryset = Document.objects.select_related(
            "client",
            "project",
            "project__client",
            "uploaded_by",
        )
        if not _can_access_report_documents(user):
            queryset = queryset.exclude(document_type=DocumentType.REPORT)
    else:
        return Document.objects.none()

    if client_id is not None and role != UserRole.CLIENT:
        queryset = queryset.filter(client_id=client_id)
    if project_id is not None:
        queryset = queryset.filter(project_id=project_id)
    if document_type is not None:
        queryset = queryset.filter(document_type=document_type)
    if status is not None:
        queryset = queryset.filter(status=status)
    if is_internal is not None and role != UserRole.CLIENT:
        queryset = queryset.filter(is_internal=is_internal)

    return queryset


def get_active_document(document_id, user=None):
    """
    Return an active document or None, enforcing role/permission checks, Client
    non-internal/non-REPORT scoping, and RISK-02 `finance.view` restriction on reports.
    """
    if not is_active_authenticated_user(user):
        return None

    role = getattr(user, "role", None)
    if role != UserRole.CLIENT and not has_studio_permission(user, _ACTIVE_DOCUMENT_PERMISSIONS):
        return None

    try:
        queryset = Document.objects.select_related(
            "client",
            "project",
            "project__client",
            "uploaded_by",
        )
        if role == UserRole.CLIENT:
            queryset = scope_queryset_for_user(queryset, user, client_field="client_id").filter(is_internal=False)
        if not _can_access_report_documents(user):
            queryset = queryset.exclude(document_type=DocumentType.REPORT)

        return queryset.get(pk=document_id)
    except Document.DoesNotExist:
        existing = Document.objects.filter(pk=document_id).values("document_type").first()
        if existing is not None:
            if role == UserRole.CLIENT:
                log_cross_project_client_denial(
                    user,
                    entity_type="Document",
                    entity_id=document_id,
                    reason="cross_project_or_internal_document_access",
                )
            elif existing["document_type"] == DocumentType.REPORT and not _can_access_report_documents(user):
                _log_access_denied(
                    user,
                    entity_type="Document",
                    entity_id=document_id,
                    new_value={
                        "permission": "finance.view",
                        "document_type": DocumentType.REPORT,
                        "reason": "Missing finance.view permission for report document",
                    },
                )
        return None


def list_deleted_documents(*, user=None, client_id=None, project_id=None, document_type=None, status=None, is_internal=None):
    """
    Return soft-deleted documents for authorized studio callers with `documents.restore`
    or `documents.delete`, failing closed with `.none()` otherwise (preserving RISK-01/RISK-02).
    """
    if not has_studio_permission(user, _DELETED_DOCUMENT_PERMISSIONS):
        return Document.all_objects.none()

    queryset = Document.all_objects.filter(is_deleted=True).select_related(
        "client",
        "project",
        "project__client",
        "uploaded_by",
        "deleted_by",
    )
    if not _can_access_report_documents(user):
        queryset = queryset.exclude(document_type=DocumentType.REPORT)
    if client_id is not None:
        queryset = queryset.filter(client_id=client_id)
    if project_id is not None:
        queryset = queryset.filter(project_id=project_id)
    if document_type is not None:
        queryset = queryset.filter(document_type=document_type)
    if status is not None:
        queryset = queryset.filter(status=status)
    if is_internal is not None:
        queryset = queryset.filter(is_internal=is_internal)
    return queryset


def get_deleted_document(document_id, user=None):
    """
    Return a soft-deleted document for authorized studio callers with `documents.restore`
    or `documents.delete`, failing closed with `None` otherwise (preserving RISK-01/RISK-02).
    """
    if not has_studio_permission(user, _DELETED_DOCUMENT_PERMISSIONS):
        return None
    try:
        queryset = Document.all_objects.select_related(
            "client",
            "project",
            "project__client",
            "uploaded_by",
            "deleted_by",
        )
        if not _can_access_report_documents(user):
            queryset = queryset.exclude(document_type=DocumentType.REPORT)
        return queryset.get(pk=document_id, is_deleted=True)
    except Document.DoesNotExist:
        return None
