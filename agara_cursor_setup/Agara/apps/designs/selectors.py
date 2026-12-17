from apps.accounts.models import UserRole
from apps.core.permissions import (
    authorize_scoped_object,
    authorize_scoped_queryset,
    authorize_studio_object,
    authorize_studio_queryset,
    log_cross_project_client_denial,
    scope_queryset_for_user,
)
from apps.designs.models import Design
from apps.projects.models import Project

_DELETED_DESIGN_PERMISSIONS = ("designs.restore", "designs.delete")


def list_designs(user=None, *, project_id=None, client_id=None, design_type=None, status=None):
    queryset = Design.objects.select_related("project", "project__client", "uploaded_by")
    queryset = authorize_scoped_queryset(
        queryset,
        user,
        "designs.view",
        client_field="project__client_id",
        entity_type="Design",
        entity_id="list",
    )
    if client_id is not None and getattr(user, "role", None) != UserRole.CLIENT:
        queryset = queryset.filter(project__client_id=client_id)
    if project_id is not None:
        queryset = queryset.filter(project_id=project_id)
    if design_type is not None:
        queryset = queryset.filter(design_type=design_type)
    if status is not None:
        queryset = queryset.filter(status=status)
    return queryset


def get_active_design(design_id, user=None):
    mode = authorize_scoped_object(
        user,
        ("designs.view", "designs.update", "designs.delete"),
        entity_type="Design",
        entity_id=design_id,
    )
    if mode is None:
        return None
    try:
        queryset = Design.objects.select_related(
            "project",
            "project__client",
            "uploaded_by",
        )
        if mode == "client":
            queryset = scope_queryset_for_user(queryset, user, client_field="project__client_id")
        return queryset.get(pk=design_id)
    except Design.DoesNotExist:
        if mode == "client" and Design.objects.filter(pk=design_id).exists():
            log_cross_project_client_denial(user, entity_type="Design", entity_id=design_id)
        return None


def get_active_project(project_id, user=None):
    if not authorize_studio_object(
        user,
        ("designs.view", "designs.upload", "projects.view"),
        entity_type="Project",
        entity_id=project_id,
    ):
        return None
    try:
        return Project.objects.get(pk=project_id)
    except Project.DoesNotExist:
        return None


def list_deleted_designs(*, project_id=None, client_id=None, design_type=None, status=None, user=None):
    queryset = Design.all_objects.filter(is_deleted=True).select_related(
        "project",
        "project__client",
        "uploaded_by",
        "deleted_by",
    )
    queryset = authorize_studio_queryset(
        queryset,
        user,
        _DELETED_DESIGN_PERMISSIONS,
        entity_type="Design",
        entity_id="deleted_list",
    )
    if project_id is not None:
        queryset = queryset.filter(project_id=project_id)
    if client_id is not None:
        queryset = queryset.filter(project__client_id=client_id)
    if design_type is not None:
        queryset = queryset.filter(design_type=design_type)
    if status is not None:
        queryset = queryset.filter(status=status)
    return queryset


def get_deleted_design(design_id, user=None):
    if not authorize_studio_object(user, _DELETED_DESIGN_PERMISSIONS, entity_type="Design", entity_id=design_id):
        return None
    try:
        return Design.all_objects.select_related(
            "project",
            "project__client",
            "uploaded_by",
            "deleted_by",
        ).get(pk=design_id, is_deleted=True)
    except Design.DoesNotExist:
        return None


def get_any_design(design_id, user=None):
    if not authorize_studio_object(
        user,
        ("designs.view", "designs.update", "designs.delete", "designs.restore"),
        entity_type="Design",
        entity_id=design_id,
    ):
        return None
    try:
        return Design.all_objects.select_related(
            "project",
            "project__client",
            "uploaded_by",
            "deleted_by",
        ).get(pk=design_id)
    except Design.DoesNotExist:
        return None

