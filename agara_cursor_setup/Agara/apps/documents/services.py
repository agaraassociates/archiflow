import logging

from django.db import connection, transaction
from django.utils import timezone

from apps.audit.services import get_client_ip, log_create, log_delete, log_update
from apps.clients.models import Client
from apps.documents.constants import DeliveryType, DocumentStatus, DocumentType
from apps.documents.models import Document
from apps.projects.models import Project
from integrations.cloudinary.service import (
    CloudinaryDeleteError,
    CloudinaryNotConfiguredError,
    CloudinaryUploadError,
    InvalidUploadFileError,
    check_file_exists,
    delete_file,
    upload_document_file,
)

logger = logging.getLogger(__name__)


class DocumentNotFoundError(Exception):
    def __init__(self, message="Document not found."):
        self.message = message
        super().__init__(self.message)


class DocumentAlreadyActiveError(Exception):
    def __init__(self, message="Document is already active."):
        self.message = message
        super().__init__(self.message)


class DocumentNotDeletedError(Exception):
    def __init__(self, message="Cannot permanently delete an active document. Move it to the Recycle Bin first."):
        self.message = message
        super().__init__(self.message)


class DocumentCloudinaryDeleteError(Exception):
    def __init__(self, message="Failed to delete remote file from cloud storage. Permanent deletion aborted."):
        self.message = message
        super().__init__(self.message)


class InvalidClientError(Exception):
    def __init__(self, message="A valid active client is required."):
        self.message = message
        super().__init__(self.message)


class InvalidProjectError(Exception):
    def __init__(self, message="A valid active project is required."):
        self.message = message
        super().__init__(self.message)


class ClientProjectMismatchError(Exception):
    def __init__(self, message="Project must belong to the selected client."):
        self.message = message
        super().__init__(self.message)


class DocumentUploadError(Exception):
    def __init__(self, message="Document file upload failed."):
        self.message = message
        super().__init__(self.message)


def _lock_queryset(queryset):
    if connection.features.has_select_for_update:
        return queryset.select_for_update()
    return queryset


def _require_active_client(client, *, lock=False):
    if client is None or getattr(client, "pk", None) is None:
        raise InvalidClientError()
    qs = Client.all_objects.filter(pk=client.pk)
    if lock:
        qs = _lock_queryset(qs)
    fresh_client = qs.first()
    if fresh_client is None or fresh_client.is_deleted:
        raise InvalidClientError()
    return fresh_client


def _require_active_project(project, *, lock=False):
    if project is None or getattr(project, "pk", None) is None:
        raise InvalidProjectError()
    qs = Project.all_objects.filter(pk=project.pk)
    if lock:
        qs = _lock_queryset(qs)
    fresh_project = qs.first()
    if fresh_project is None or fresh_project.is_deleted:
        raise InvalidProjectError()
    return fresh_project


def _validate_client_project(client, project):
    if project is not None and project.client_id != client.pk:
        raise ClientProjectMismatchError()


def document_to_audit_dict(document):
    return {
        "id": document.pk,
        "client_id": document.client_id,
        "project_id": document.project_id,
        "name": document.name,
        "document_type": document.document_type,
        "status": document.status,
        "is_internal": document.is_internal,
        "delivery_type": getattr(document, "delivery_type", DeliveryType.UPLOAD),
        "cloudinary_public_id": document.cloudinary_public_id,
        "secure_url": document.secure_url,
        "resource_type": document.resource_type,
        "original_filename": document.original_filename,
        "file_type": document.file_type,
        "file_size": document.file_size,
        "uploaded_by_id": document.uploaded_by_id,
        "uploaded_at": document.uploaded_at.isoformat() if document.uploaded_at else None,
        "is_deleted": document.is_deleted,
    }


def _cloudinary_folder(*, client, project=None):
    if project is not None:
        return f"documents/client_{client.pk}/project_{project.pk}"
    return f"documents/client_{client.pk}"


def _map_cloudinary_error(exc):
    if isinstance(exc, InvalidUploadFileError):
        return DocumentUploadError(exc.message)
    if isinstance(exc, CloudinaryNotConfiguredError):
        return DocumentUploadError(exc.message)
    if isinstance(exc, CloudinaryUploadError):
        return DocumentUploadError(exc.message)
    return DocumentUploadError("Document file upload failed.")


def _compensate_uploaded_asset(
    *,
    metadata,
    context,
    delete_fn=None,
    default_delivery_type=DeliveryType.AUTHENTICATED,
):
    """Best-effort Cloudinary cleanup when DB write or audit logging fails after upload."""
    public_id = metadata.get("cloudinary_public_id") if metadata else None
    if not public_id:
        return
    cleanup = delete_fn or delete_file
    resource_type = metadata.get("resource_type") or "raw"
    delivery_type = metadata.get("delivery_type") or default_delivery_type
    try:
        cleanup(
            public_id=public_id,
            resource_type=resource_type,
            delivery_type=delivery_type,
            invalidate=True,
        )
    except Exception:
        logger.exception(
            "Cloudinary upload compensation failed (%s) for public_id=%s resource_type=%s delivery_type=%s",
            context,
            public_id,
            resource_type,
            delivery_type,
        )


def _enforce_report_document_write_permission(*, user, document_type, request=None, entity_id=None):
    """Fail-closed service guard requiring finance.view for DocumentType.REPORT operations."""
    if document_type != DocumentType.REPORT:
        return
    from apps.core.permissions import enforce_permission

    enforce_permission(
        user,
        "finance.view",
        request=request,
        entity_type="Document",
        entity_id=entity_id,
    )


def create_document(*, user, validated_data, uploaded_file, request=None):
    from apps.core.permissions import enforce_permission

    enforce_permission(user, "documents.upload", request=request, entity_type="Document")
    _enforce_report_document_write_permission(
        user=user,
        document_type=validated_data.get("document_type"),
        request=request,
    )
    client = validated_data["client"]
    project = validated_data.get("project")
    is_internal = validated_data.get("is_internal", True)

    client = _require_active_client(client)
    if project is not None:
        project = _require_active_project(project)
    _validate_client_project(client, project)

    try:
        cloudinary_metadata = upload_document_file(
            file=uploaded_file,
            folder=_cloudinary_folder(client=client, project=project),
            delivery_type=DeliveryType.AUTHENTICATED,
        )
    except (InvalidUploadFileError, CloudinaryNotConfiguredError, CloudinaryUploadError) as exc:
        raise _map_cloudinary_error(exc) from exc

    upload_metadata = dict(cloudinary_metadata)
    # Pop delivery_type if present in upload metadata or default to AUTHENTICATED
    delivery_type = cloudinary_metadata.pop("delivery_type", DeliveryType.AUTHENTICATED)

    try:
        with transaction.atomic():
            fresh_client = _require_active_client(client, lock=True)
            fresh_project = _require_active_project(project, lock=True) if project is not None else None
            _validate_client_project(fresh_client, fresh_project)
            document = Document.objects.create(
                client=fresh_client,
                project=fresh_project,
                name=validated_data["name"].strip(),
                document_type=validated_data["document_type"],
                status=validated_data.get("status", DocumentStatus.DEFAULT),
                is_internal=is_internal,
                delivery_type=delivery_type,
                uploaded_by=user,
                uploaded_at=timezone.now(),
                **cloudinary_metadata,
            )
            log_create(
                user=user,
                entity_type="Document",
                entity_id=document.pk,
                new_value=document_to_audit_dict(document),
                ip_address=get_client_ip(request),
            )
    except Exception:
        _compensate_uploaded_asset(
            metadata=upload_metadata,
            context="create_document",
        )
        raise
    return document


def update_document(*, user, document, validated_data, uploaded_file=None, request=None):
    from apps.core.permissions import enforce_permission

    enforce_permission(
        user,
        "documents.update",
        request=request,
        entity_type="Document",
        entity_id=getattr(document, "pk", None),
    )
    if document is None or getattr(document, "pk", None) is None:
        if validated_data.get("document_type") == DocumentType.REPORT:
            _enforce_report_document_write_permission(
                user=user,
                document_type=DocumentType.REPORT,
                request=request,
                entity_id=None,
            )
        raise DocumentNotFoundError()

    pre_doc = Document.all_objects.select_related("client", "project").filter(pk=document.pk).first()
    pre_type = pre_doc.document_type if pre_doc is not None else getattr(document, "document_type", None)
    if (
        pre_type == DocumentType.REPORT
        or getattr(document, "document_type", None) == DocumentType.REPORT
        or validated_data.get("document_type") == DocumentType.REPORT
    ):
        _enforce_report_document_write_permission(
            user=user,
            document_type=DocumentType.REPORT,
            request=request,
            entity_id=document.pk,
        )
    if pre_doc is None or pre_doc.is_deleted:
        raise DocumentNotFoundError()

    client = validated_data.get("client", pre_doc.client)
    project = validated_data.get("project", pre_doc.project)

    client = _require_active_client(client)
    if project is not None:
        project = _require_active_project(project)
    _validate_client_project(client, project)

    upload_metadata = None
    cloudinary_metadata = None
    if uploaded_file is not None:
        try:
            cloudinary_metadata = upload_document_file(
                file=uploaded_file,
                folder=_cloudinary_folder(client=client, project=project),
                delivery_type=DeliveryType.AUTHENTICATED,
            )
        except (InvalidUploadFileError, CloudinaryNotConfiguredError, CloudinaryUploadError) as exc:
            raise _map_cloudinary_error(exc) from exc

        upload_metadata = dict(cloudinary_metadata)

    new_public_id = upload_metadata.get("cloudinary_public_id") if upload_metadata else None
    old_public_id = pre_doc.cloudinary_public_id

    try:
        with transaction.atomic():
            fresh_document = _lock_queryset(
                Document.all_objects.select_related("client", "project").filter(pk=document.pk)
            ).first()
            if fresh_document is None or fresh_document.is_deleted:
                raise DocumentNotFoundError()

            old_value = document_to_audit_dict(fresh_document)
            old_public_id = fresh_document.cloudinary_public_id
            old_resource_type = fresh_document.resource_type
            old_delivery_type = getattr(fresh_document, "delivery_type", DeliveryType.UPLOAD)

            target_client = _require_active_client(validated_data.get("client", fresh_document.client), lock=True)
            target_project = validated_data.get("project", fresh_document.project)
            if target_project is not None:
                target_project = _require_active_project(target_project, lock=True)
            _validate_client_project(target_client, target_project)

            if "client" in validated_data:
                fresh_document.client = target_client
            if "project" in validated_data:
                fresh_document.project = target_project
            if "name" in validated_data:
                fresh_document.name = validated_data["name"].strip()
            if "document_type" in validated_data:
                fresh_document.document_type = validated_data["document_type"]
            if "status" in validated_data:
                fresh_document.status = validated_data["status"]
            if "is_internal" in validated_data:
                fresh_document.is_internal = validated_data["is_internal"]

            if cloudinary_metadata is not None:
                for field, value in cloudinary_metadata.items():
                    setattr(fresh_document, field, value)
                fresh_document.uploaded_by = user
                fresh_document.uploaded_at = timezone.now()

            should_cleanup_old = bool(
                uploaded_file is not None and old_public_id and old_public_id != new_public_id
            )

            fresh_document.save()
            log_update(
                user=user,
                entity_type="Document",
                entity_id=fresh_document.pk,
                old_value=old_value,
                new_value=document_to_audit_dict(fresh_document),
                ip_address=get_client_ip(request),
            )
            if should_cleanup_old:
                doc_id = fresh_document.pk

                def _cleanup_old_asset():
                    try:
                        delete_file(
                            public_id=old_public_id,
                            resource_type=old_resource_type,
                            delivery_type=old_delivery_type,
                            invalidate=True,
                        )
                    except Exception:
                        logger.warning(
                            "Old Cloudinary asset cleanup failed after document replacement commit "
                            "(document_id=%s, old_public_id=%s).",
                            doc_id,
                            old_public_id,
                            exc_info=True,
                        )

                transaction.on_commit(_cleanup_old_asset)
    except Exception:
        if upload_metadata is not None and new_public_id != old_public_id:
            _compensate_uploaded_asset(
                metadata=upload_metadata,
                context="update_document",
            )
        raise

    if document is not fresh_document:
        for attr in (
            "client",
            "project",
            "name",
            "document_type",
            "status",
            "is_internal",
            "cloudinary_public_id",
            "secure_url",
            "resource_type",
            "delivery_type",
            "original_filename",
            "file_type",
            "file_size",
            "uploaded_by",
            "uploaded_at",
            "updated_at",
        ):
            setattr(document, attr, getattr(fresh_document, attr))
    return fresh_document


def soft_delete_document(*, user, document, request=None):
    from apps.core.permissions import enforce_permission

    enforce_permission(
        user,
        "documents.delete",
        request=request,
        entity_type="Document",
        entity_id=getattr(document, "pk", None),
    )
    if document is None or getattr(document, "pk", None) is None:
        raise DocumentNotFoundError()
    pre_doc = Document.all_objects.filter(pk=document.pk).first()
    effective_type = pre_doc.document_type if pre_doc is not None else getattr(document, "document_type", None)
    _enforce_report_document_write_permission(
        user=user,
        document_type=effective_type,
        request=request,
        entity_id=document.pk,
    )

    with transaction.atomic():
        fresh_document = _lock_queryset(Document.all_objects.filter(pk=document.pk)).first()
        if fresh_document is None or fresh_document.is_deleted:
            raise DocumentNotFoundError()
        old_value = document_to_audit_dict(fresh_document)

        fresh_document.is_deleted = True
        fresh_document.deleted_at = timezone.now()
        fresh_document.deleted_by = user
        fresh_document.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])

        log_delete(
            user=user,
            entity_type="Document",
            entity_id=fresh_document.pk,
            old_value=old_value,
            ip_address=get_client_ip(request),
        )

    if document is not fresh_document:
        for attr in ("is_deleted", "deleted_at", "deleted_by", "updated_at"):
            setattr(document, attr, getattr(fresh_document, attr))
    return fresh_document


def restore_document(*, user, document_id, request=None):
    from apps.audit.services import get_client_ip, log_update
    from apps.core.permissions import enforce_permission

    enforce_permission(user, "documents.restore", request=request, entity_type="Document", entity_id=document_id)

    try:
        document = Document.all_objects.select_related(
            "client",
            "project",
            "project__client",
            "uploaded_by",
        ).get(pk=document_id)
    except Document.DoesNotExist as exc:
        raise DocumentNotFoundError() from exc

    _enforce_report_document_write_permission(
        user=user,
        document_type=document.document_type,
        request=request,
        entity_id=document_id,
    )

    if not document.is_deleted:
        raise DocumentAlreadyActiveError()

    if document.client.is_deleted:
        raise InvalidClientError("Document cannot be restored while its client is deleted.")

    if document.project is not None and document.project.is_deleted:
        raise InvalidProjectError("Document cannot be restored while its project is deleted.")

    # Check Cloudinary file availability using document's actual delivery type
    file_check = check_file_exists(
        public_id=document.cloudinary_public_id,
        resource_type=document.resource_type or "raw",
        delivery_type=getattr(document, "delivery_type", DeliveryType.UPLOAD),
    )

    old_value = document_to_audit_dict(document)

    document.is_deleted = False
    document.deleted_at = None
    document.deleted_by = None

    with transaction.atomic():
        document.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])

        log_update(
            user=user,
            entity_type="Document",
            entity_id=document.pk,
            old_value=old_value,
            new_value=document_to_audit_dict(document),
            ip_address=get_client_ip(request),
        )

    document._file_available = file_check["available"]
    document._file_status = file_check["status"]
    document._file_detail = file_check["detail"]

    return document, file_check


def permanent_delete_document(*, user, document_id, request=None):
    """
    Permanently delete a soft-deleted document from the database and remove its asset from Cloudinary.
    Rejects active documents and aborts database deletion if remote Cloudinary asset deletion fails.
    Uses the document's actual delivery type and invalidates cached CDN copies.
    """
    from apps.audit.services import get_client_ip, log_delete
    from apps.core.permissions import enforce_founder_only

    enforce_founder_only(
        user,
        request=request,
        entity_type="Document",
        entity_id=document_id,
    )

    try:
        document = Document.all_objects.select_related(
            "client",
            "project",
            "uploaded_by",
        ).get(pk=document_id)
    except Document.DoesNotExist as exc:
        raise DocumentNotFoundError() from exc

    if not document.is_deleted:
        raise DocumentNotDeletedError()

    public_id = document.cloudinary_public_id
    resource_type = document.resource_type or "raw"
    delivery_type = getattr(document, "delivery_type", DeliveryType.UPLOAD)

    if public_id:
        try:
            delete_file(
                public_id=public_id,
                resource_type=resource_type,
                delivery_type=delivery_type,
                invalidate=True,
            )
        except (CloudinaryDeleteError, CloudinaryNotConfiguredError) as exc:
            raise DocumentCloudinaryDeleteError(
                "Failed to delete remote file from cloud storage. Permanent deletion aborted."
            ) from exc

    old_value = document_to_audit_dict(document)
    old_value["permanent_deleted"] = True

    try:
        with transaction.atomic():
            document.delete()

            log_delete(
                user=user,
                entity_type="Document",
                entity_id=document_id,
                old_value=old_value,
                ip_address=get_client_ip(request),
            )
    except Exception:
        if public_id:
            logger.error(
                "Database or audit transaction failed during permanent_delete_document after remote "
                "Cloudinary deletion (document_id=%s, public_id=%s, resource_type=%s, delivery_type=%s). "
                "Remote deletion cannot be rolled back; retry permanent deletion to clean up DB state.",
                document_id,
                public_id,
                resource_type,
                delivery_type,
                exc_info=True,
            )
        raise

    return True
