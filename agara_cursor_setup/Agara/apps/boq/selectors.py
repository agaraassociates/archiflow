from decimal import Decimal

from django.db.models import Sum
from django.db.models.functions import Coalesce

from apps.boq.models import BOQ, BOQCategory, BOQFloorArea, BOQItem
from apps.core.permissions import authorize_studio_object, authorize_studio_queryset, enforce_permission
from apps.projects.models import Project

_BOQ_OBJECT_PERMISSIONS = ("boq.view", "boq.create", "boq.update", "boq.delete")
_DELETED_BOQ_PERMISSIONS = ("boq.restore", "boq.delete")


def _active_item_queryset():
    return BOQItem.objects.filter(
        is_deleted=False,
        category__is_deleted=False,
        category__floor_area__is_deleted=False,
        category__floor_area__boq__is_deleted=False,
        category__floor_area__boq__project__is_deleted=False,
    )


def _get_active_boq_item_instance(item_id):
    """Private internal BOQItem lookup used by trusted service workflows after authorization."""
    try:
        return _active_item_queryset().select_related(
            "material",
            "material__subcategory",
            "category",
            "category__floor_area",
            "category__floor_area__boq",
        ).get(pk=item_id)
    except BOQItem.DoesNotExist:
        return None


def list_boqs(*, project_id=None, client_id=None, user=None):
    queryset = BOQ.objects.filter(project__is_deleted=False).select_related("project", "project__client")
    queryset = authorize_studio_queryset(queryset, user, "boq.view", entity_type="BOQ", entity_id="list")
    if project_id is not None:
        queryset = queryset.filter(project_id=project_id)
    if client_id is not None:
        queryset = queryset.filter(project__client_id=client_id)
    return queryset


def list_deleted_boqs(*, project_id=None, client_id=None, user=None):
    queryset = BOQ.all_objects.filter(is_deleted=True).select_related("project", "project__client")
    queryset = authorize_studio_queryset(
        queryset,
        user,
        _DELETED_BOQ_PERMISSIONS,
        entity_type="BOQ",
        entity_id="deleted_list",
    )
    if project_id is not None:
        queryset = queryset.filter(project_id=project_id)
    if client_id is not None:
        queryset = queryset.filter(project__client_id=client_id)
    return queryset


def get_active_boq(boq_id, user=None):
    if not authorize_studio_object(user, _BOQ_OBJECT_PERMISSIONS, entity_type="BOQ", entity_id=boq_id):
        return None
    try:
        return BOQ.objects.filter(project__is_deleted=False).select_related("project", "project__client").get(pk=boq_id)
    except BOQ.DoesNotExist:
        return None


def get_deleted_boq(boq_id, user=None):
    if not authorize_studio_object(user, _DELETED_BOQ_PERMISSIONS, entity_type="BOQ", entity_id=boq_id):
        return None
    try:
        return BOQ.all_objects.filter(is_deleted=True).select_related("project", "project__client").get(pk=boq_id)
    except BOQ.DoesNotExist:
        return None


def list_floor_areas(*, boq_id=None, project_id=None, user=None):
    queryset = BOQFloorArea.objects.filter(
        boq__is_deleted=False,
        boq__project__is_deleted=False,
    ).select_related("boq", "boq__project")
    queryset = authorize_studio_queryset(queryset, user, "boq.view", entity_type="BOQFloorArea", entity_id="list")
    if boq_id is not None:
        queryset = queryset.filter(boq_id=boq_id)
    if project_id is not None:
        queryset = queryset.filter(boq__project_id=project_id)
    return queryset


def get_active_floor_area(floor_id, user=None):
    if not authorize_studio_object(user, _BOQ_OBJECT_PERMISSIONS, entity_type="BOQFloorArea", entity_id=floor_id):
        return None
    try:
        return BOQFloorArea.objects.filter(
            boq__is_deleted=False,
            boq__project__is_deleted=False,
        ).select_related("boq", "boq__project").get(pk=floor_id)
    except BOQFloorArea.DoesNotExist:
        return None


def list_categories(*, floor_area_id, user=None):
    queryset = BOQCategory.objects.select_related(
        "floor_area",
        "floor_area__boq",
        "floor_area__boq__project",
    ).filter(
        floor_area_id=floor_area_id,
        floor_area__is_deleted=False,
        floor_area__boq__is_deleted=False,
        floor_area__boq__project__is_deleted=False,
    )
    return authorize_studio_queryset(queryset, user, "boq.view", entity_type="BOQCategory", entity_id=floor_area_id)


def get_active_category(category_id, user=None):
    if not authorize_studio_object(user, _BOQ_OBJECT_PERMISSIONS, entity_type="BOQCategory", entity_id=category_id):
        return None
    try:
        return BOQCategory.objects.select_related(
            "floor_area",
            "floor_area__boq",
            "floor_area__boq__project",
        ).filter(
            floor_area__is_deleted=False,
            floor_area__boq__is_deleted=False,
            floor_area__boq__project__is_deleted=False,
        ).get(pk=category_id)
    except BOQCategory.DoesNotExist:
        return None


def list_items(*, category_id, user=None):
    queryset = _active_item_queryset().filter(category_id=category_id).select_related(
        "material",
        "material__subcategory",
        "material__subcategory__category",
        "category",
        "category__floor_area",
        "category__floor_area__boq",
    )
    return authorize_studio_queryset(queryset, user, "boq.view", entity_type="BOQItem", entity_id=category_id)


def get_active_item(item_id, user=None):
    if not authorize_studio_object(user, _BOQ_OBJECT_PERMISSIONS, entity_type="BOQItem", entity_id=item_id):
        return None
    return _get_active_boq_item_instance(item_id)


def _calculate_category_total(category_id):
    """Private pure aggregate helper for an already-authorized BOQ category."""
    return _active_item_queryset().filter(category_id=category_id).aggregate(
        total=Coalesce(Sum("amount"), Decimal("0.00"))
    )["total"]


def get_category_total(category_id, user=None):
    """Return total BOQ amount for a category; requires `boq.view` (Founder or permitted Admin)."""
    enforce_permission(user, "boq.view", entity_type="BOQCategory", entity_id=category_id)
    return _calculate_category_total(category_id)


def _calculate_floor_area_total(floor_area_id):
    """Private pure aggregate helper for an already-authorized BOQ floor area."""
    return _active_item_queryset().filter(category__floor_area_id=floor_area_id).aggregate(
        total=Coalesce(Sum("amount"), Decimal("0.00"))
    )["total"]


def get_floor_area_total(floor_area_id, user=None):
    """Return total BOQ amount for a floor area; requires `boq.view` (Founder or permitted Admin)."""
    enforce_permission(user, "boq.view", entity_type="BOQFloorArea", entity_id=floor_area_id)
    return _calculate_floor_area_total(floor_area_id)


def _calculate_boq_total(boq_id, include_deleted_boq=False):
    """Private pure aggregate helper for an already-authorized BOQ."""
    if include_deleted_boq:
        return BOQItem.objects.filter(
            is_deleted=False,
            category__is_deleted=False,
            category__floor_area__is_deleted=False,
            category__floor_area__boq_id=boq_id,
        ).aggregate(
            total=Coalesce(Sum("amount"), Decimal("0.00"))
        )["total"]
    return _active_item_queryset().filter(category__floor_area__boq_id=boq_id).aggregate(
        total=Coalesce(Sum("amount"), Decimal("0.00"))
    )["total"]


def get_boq_total(boq_id, include_deleted_boq=False, user=None):
    """
    Return total BOQ amount for a BOQ with fail-closed authorization:
    - `include_deleted_boq=False`: requires `boq.view` (Founder or permitted Admin).
    - `include_deleted_boq=True`: requires `boq.restore` or `boq.delete` (Founder or permitted Admin).
    """
    required_perm = _DELETED_BOQ_PERMISSIONS if include_deleted_boq else "boq.view"
    enforce_permission(user, required_perm, entity_type="BOQ", entity_id=boq_id)
    return _calculate_boq_total(boq_id, include_deleted_boq=include_deleted_boq)


def get_active_project(project_id, user=None):
    if not authorize_studio_object(
        user,
        ("boq.view", "boq.create", "projects.view"),
        entity_type="Project",
        entity_id=project_id,
    ):
        return None
    try:
        return Project.objects.get(pk=project_id)
    except Project.DoesNotExist:
        return None
