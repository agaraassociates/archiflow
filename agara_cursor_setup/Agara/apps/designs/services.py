import logging

from django.db import transaction
from django.utils import timezone

from apps.audit.services import get_client_ip, log_create, log_delete, log_update
from apps.core.permissions import enforce_permission
from apps.designs.constants import DesignStatus
from apps.designs.models import Design
from integrations.cloudinary.service import (
    CloudinaryDeleteError,
    CloudinaryNotConfiguredError,
    CloudinaryUploadError,
    InvalidUploadFileError,
    check_file_exists,
    delete_file,
    upload_file,
)

logger = logging.getLogger(__name__)


class DesignNotFoundError(Exception):
    def __init__(self, message="Design not found."):
        self.message = message
        super().__init__(self.message)


class DesignAlreadyActiveError(Exception):
    def __init__(self, message="Design is already active."):
        self.message = message
        super().__init__(self.message)


class DesignNotDeletedError(Exception):
    def __init__(self, message="Cannot permanently delete an active design. Move it to the Recycle Bin first."):
        self.message = message
        super().__init__(self.message)


class DesignCloudinaryDeleteError(Exception):
    def __init__(self, message="Failed to delete remote file from cloud storage. Permanent deletion aborted."):
        self.message = message
        super().__init__(self.message)


class InvalidProjectError(Exception):
    def __init__(self, message="A valid active project is required."):
        self.message = message
        super().__init__(self.message)


class DesignUploadError(Exception):
    def __init__(self, message="Design file upload failed."):
        self.message = message
        super().__init__(self.message)


def _require_active_project(project):
    from apps.projects.models import Project

    if project is None or getattr(project, "pk", None) is None or project.is_deleted:
        raise InvalidProjectError()
    if not Project.all_objects.filter(pk=project.pk, is_deleted=False).exists():
        raise InvalidProjectError()


def _require_active_project_for_id(project_id):
    from apps.projects.models import Project

    if not project_id:
        raise InvalidProjectError()
    project = Project.all_objects.filter(pk=project_id, is_deleted=False).first()
    if project is None:
        raise InvalidProjectError()
    return project


def _compensate_uploaded_asset(*, metadata, context):
    """Best-effort Cloudinary cleanup when DB write or audit logging fails after upload."""
    public_id = metadata.get("cloudinary_public_id") if metadata else None
    if not public_id:
        return
    resource_type = metadata.get("resource_type") or "raw"
    delivery_type = metadata.get("delivery_type") or "upload"
    try:
        delete_file(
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


def design_to_audit_dict(design):
    return {
        "id": design.pk,
        "project_id": design.project_id,
        "name": design.name,
        "design_type": design.design_type,
        "status": design.status,
        "version_label": design.version_label,
        "cloudinary_public_id": design.cloudinary_public_id,
        "secure_url": design.secure_url,
        "resource_type": design.resource_type,
        "original_filename": design.original_filename,
        "file_type": design.file_type,
        "file_size": design.file_size,
        "uploaded_by_id": design.uploaded_by_id,
        "uploaded_at": design.uploaded_at.isoformat() if design.uploaded_at else None,
        "is_deleted": design.is_deleted,
    }


def _cloudinary_folder(project):
    return f"designs/project_{project.pk}"


def _map_cloudinary_error(exc):
    if isinstance(exc, InvalidUploadFileError):
        return DesignUploadError(exc.message)
    if isinstance(exc, CloudinaryNotConfiguredError):
        return DesignUploadError(exc.message)
    if isinstance(exc, CloudinaryUploadError):
        return DesignUploadError(exc.message)
    return DesignUploadError("Design file upload failed.")


def create_design(*, user, project, validated_data, uploaded_file, request=None):
    enforce_permission(user, "designs.upload", request=request, entity_type="Design", entity_id=getattr(project, "pk", None))
    _require_active_project(project)

    try:
        cloudinary_metadata = upload_file(
            file=uploaded_file,
            folder=_cloudinary_folder(project),
        )
    except (InvalidUploadFileError, CloudinaryNotConfiguredError, CloudinaryUploadError) as exc:
        raise _map_cloudinary_error(exc) from exc

    upload_metadata = dict(cloudinary_metadata)
    design_metadata = dict(cloudinary_metadata)
    design_metadata.pop("delivery_type", None)

    try:
        with transaction.atomic():
            _require_active_project(project)
            design = Design.objects.create(
                project=project,
                name=validated_data["name"].strip(),
                design_type=validated_data["design_type"],
                status=validated_data.get("status", DesignStatus.DEFAULT),
                version_label=validated_data.get("version_label", "").strip(),
                uploaded_by=user,
                uploaded_at=timezone.now(),
                **design_metadata,
            )
            log_create(
                user=user,
                entity_type="Design",
                entity_id=design.pk,
                new_value=design_to_audit_dict(design),
                ip_address=get_client_ip(request),
            )
    except Exception:
        _compensate_uploaded_asset(
            metadata=upload_metadata,
            context="create_design",
        )
        raise

    return design


def _lock_queryset(queryset):
    from django.db import connections

    conn = connections[queryset.db]
    if conn.features.has_select_for_update and conn.in_atomic_block:
        return queryset.select_for_update()
    return queryset


def update_design(*, user, design, validated_data, uploaded_file=None, request=None):
    design_id = getattr(design, "pk", None)
    enforce_permission(user, "designs.update", request=request, entity_type="Design", entity_id=design_id)
    if design is None or design_id is None:
        raise DesignNotFoundError()

    pre_design = Design.all_objects.filter(pk=design_id).first()
    if pre_design is None or pre_design.is_deleted:
        raise DesignNotFoundError()

    active_project = _require_active_project_for_id(pre_design.project_id)

    upload_metadata = None
    cloudinary_metadata = None
    if uploaded_file is not None:
        try:
            cloudinary_metadata = upload_file(
                file=uploaded_file,
                folder=_cloudinary_folder(active_project),
            )
        except (InvalidUploadFileError, CloudinaryNotConfiguredError, CloudinaryUploadError) as exc:
            raise _map_cloudinary_error(exc) from exc

        upload_metadata = dict(cloudinary_metadata)

    new_public_id = upload_metadata.get("cloudinary_public_id") if upload_metadata else None
    old_public_id = pre_design.cloudinary_public_id

    try:
        with transaction.atomic():
            fresh_design = _lock_queryset(Design.all_objects.filter(pk=design_id)).first()
            if fresh_design is None or fresh_design.is_deleted:
                raise DesignNotFoundError()

            _require_active_project_for_id(fresh_design.project_id)
            old_value = design_to_audit_dict(fresh_design)
            old_public_id = fresh_design.cloudinary_public_id
            old_resource_type = fresh_design.resource_type or "raw"

            if "name" in validated_data:
                fresh_design.name = validated_data["name"].strip()
            if "design_type" in validated_data:
                fresh_design.design_type = validated_data["design_type"]
            if "status" in validated_data:
                fresh_design.status = validated_data["status"]
            if "version_label" in validated_data:
                fresh_design.version_label = validated_data["version_label"].strip()

            if cloudinary_metadata is not None:
                for field, value in cloudinary_metadata.items():
                    if field != "delivery_type":
                        setattr(fresh_design, field, value)
                fresh_design.uploaded_by = user
                fresh_design.uploaded_at = timezone.now()

            should_cleanup_old = bool(
                uploaded_file is not None and old_public_id and old_public_id != new_public_id
            )

            fresh_design.save()
            log_update(
                user=user,
                entity_type="Design",
                entity_id=fresh_design.pk,
                old_value=old_value,
                new_value=design_to_audit_dict(fresh_design),
                ip_address=get_client_ip(request),
            )
            if should_cleanup_old:
                def _cleanup_old_asset():
                    try:
                        delete_file(
                            public_id=old_public_id,
                            resource_type=old_resource_type,
                            delivery_type="upload",
                            invalidate=True,
                        )
                    except Exception:
                        logger.warning(
                            "Old Cloudinary asset cleanup failed after design replacement commit "
                            "(design_id=%s, old_public_id=%s).",
                            design_id,
                            old_public_id,
                            exc_info=True,
                        )

                transaction.on_commit(_cleanup_old_asset)
    except Exception:
        if upload_metadata is not None and new_public_id != old_public_id:
            _compensate_uploaded_asset(
                metadata=upload_metadata,
                context="update_design",
            )
        raise

    if design is not fresh_design:
        for attr in (
            "name",
            "design_type",
            "status",
            "version_label",
            "cloudinary_public_id",
            "secure_url",
            "resource_type",
            "original_filename",
            "file_type",
            "file_size",
            "uploaded_by",
            "uploaded_at",
            "updated_at",
        ):
            setattr(design, attr, getattr(fresh_design, attr))

    return fresh_design


def soft_delete_design(*, user, design, request=None):
    from django.db import connections

    design_id = getattr(design, "pk", None)
    enforce_permission(user, "designs.delete", request=request, entity_type="Design", entity_id=design_id)

    if design is None or design_id is None:
        raise DesignNotFoundError()

    with transaction.atomic():
        conn = connections[Design.objects.db]
        qs = Design.all_objects.filter(pk=design_id)
        if conn.features.has_select_for_update:
            qs = qs.select_for_update()
        fresh_design = qs.first()
        if fresh_design is None or fresh_design.is_deleted:
            raise DesignNotFoundError()

        old_value = design_to_audit_dict(fresh_design)
        fresh_design.is_deleted = True
        fresh_design.deleted_at = timezone.now()
        fresh_design.deleted_by = user
        fresh_design.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])
        log_delete(
            user=user,
            entity_type="Design",
            entity_id=fresh_design.pk,
            old_value=old_value,
            ip_address=get_client_ip(request),
        )

    if design is not fresh_design:
        for attr in ("is_deleted", "deleted_at", "deleted_by", "updated_at"):
            setattr(design, attr, getattr(fresh_design, attr))

    return fresh_design


def restore_design(*, user, design_id, request=None):
    enforce_permission(user, "designs.restore", request=request, entity_type="Design", entity_id=design_id)
    try:
        design = Design.all_objects.select_related(
            "project",
            "project__client",
            "uploaded_by",
        ).get(pk=design_id)
    except Design.DoesNotExist as exc:
        raise DesignNotFoundError() from exc

    if not design.is_deleted:
        raise DesignAlreadyActiveError()

    if design.project.is_deleted:
        raise InvalidProjectError("Design cannot be restored while its project is deleted.")

    file_check = check_file_exists(
        public_id=design.cloudinary_public_id,
        resource_type=design.resource_type or "raw",
    )

    old_value = design_to_audit_dict(design)

    design.is_deleted = False
    design.deleted_at = None
    design.deleted_by = None

    with transaction.atomic():
        design.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])
        log_update(
            user=user,
            entity_type="Design",
            entity_id=design.pk,
            old_value=old_value,
            new_value=design_to_audit_dict(design),
            ip_address=get_client_ip(request),
        )

    return design, file_check


def permanent_delete_design(*, user, design_id, request=None):
    from apps.core.permissions import enforce_founder_only
    enforce_founder_only(
        user,
        request=request,
        entity_type="Design",
        entity_id=design_id,
    )
    try:
        design = Design.all_objects.select_related(
            "project",
            "uploaded_by",
        ).get(pk=design_id)
    except Design.DoesNotExist as exc:
        raise DesignNotFoundError() from exc

    if not design.is_deleted:
        raise DesignNotDeletedError()

    public_id = design.cloudinary_public_id
    resource_type = design.resource_type or "raw"

    if public_id:
        try:
            delete_file(public_id=public_id, resource_type=resource_type)
        except CloudinaryDeleteError as exc:
            raise DesignCloudinaryDeleteError(
                "Failed to delete remote file from cloud storage. Permanent deletion aborted."
            ) from exc
        except CloudinaryNotConfiguredError:
            pass

    old_value = design_to_audit_dict(design)
    old_value["permanent_deleted"] = True

    with transaction.atomic():
        design.delete()
        log_delete(
            user=user,
            entity_type="Design",
            entity_id=design_id,
            old_value=old_value,
            ip_address=get_client_ip(request),
        )

    return True

