from django.apps import apps as django_apps
from django.db.models import Q

from apps.core.permissions import authorize_studio_object, authorize_studio_queryset
from apps.materials.models import Material, MaterialCategory, MaterialSubcategory

_MATERIAL_OBJECT_PERMISSIONS = ("materials.view", "materials.update", "materials.delete")
_DELETED_MATERIAL_PERMISSIONS = ("materials.restore", "materials.delete")


def list_categories(*, user=None):
    return authorize_studio_queryset(
        MaterialCategory.objects.all(),
        user,
        "materials.view",
        entity_type="MaterialCategory",
        entity_id="list",
    )


def list_deleted_categories(*, user=None):
    return authorize_studio_queryset(
        MaterialCategory.all_objects.filter(is_deleted=True),
        user,
        _DELETED_MATERIAL_PERMISSIONS,
        entity_type="MaterialCategory",
        entity_id="deleted_list",
    )


def get_active_category(category_id, user=None):
    if not authorize_studio_object(
        user,
        _MATERIAL_OBJECT_PERMISSIONS,
        entity_type="MaterialCategory",
        entity_id=category_id,
    ):
        return None
    try:
        return MaterialCategory.objects.get(pk=category_id)
    except MaterialCategory.DoesNotExist:
        return None


def get_deleted_category(category_id, user=None):
    if not authorize_studio_object(
        user,
        _DELETED_MATERIAL_PERMISSIONS,
        entity_type="MaterialCategory",
        entity_id=category_id,
    ):
        return None
    try:
        return MaterialCategory.all_objects.filter(is_deleted=True).get(pk=category_id)
    except MaterialCategory.DoesNotExist:
        return None


def list_subcategories(*, category_id=None, user=None):
    queryset = MaterialSubcategory.objects.filter(category__is_deleted=False).select_related("category")
    queryset = authorize_studio_queryset(
        queryset,
        user,
        "materials.view",
        entity_type="MaterialSubcategory",
        entity_id="list",
    )
    if category_id is not None:
        queryset = queryset.filter(category_id=category_id)
    return queryset


def list_deleted_subcategories(*, category_id=None, user=None):
    queryset = MaterialSubcategory.all_objects.filter(is_deleted=True).select_related("category")
    queryset = authorize_studio_queryset(
        queryset,
        user,
        _DELETED_MATERIAL_PERMISSIONS,
        entity_type="MaterialSubcategory",
        entity_id="deleted_list",
    )
    if category_id is not None:
        queryset = queryset.filter(category_id=category_id)
    return queryset


def get_active_subcategory(subcategory_id, user=None):
    if not authorize_studio_object(
        user,
        _MATERIAL_OBJECT_PERMISSIONS,
        entity_type="MaterialSubcategory",
        entity_id=subcategory_id,
    ):
        return None
    try:
        return MaterialSubcategory.objects.filter(category__is_deleted=False).select_related("category").get(pk=subcategory_id)
    except MaterialSubcategory.DoesNotExist:
        return None


def get_deleted_subcategory(subcategory_id, user=None):
    if not authorize_studio_object(
        user,
        _DELETED_MATERIAL_PERMISSIONS,
        entity_type="MaterialSubcategory",
        entity_id=subcategory_id,
    ):
        return None
    try:
        return MaterialSubcategory.all_objects.filter(is_deleted=True).select_related("category").get(pk=subcategory_id)
    except MaterialSubcategory.DoesNotExist:
        return None


def list_materials(*, search=None, category_id=None, subcategory_id=None, user=None):
    queryset = Material.objects.filter(
        subcategory__is_deleted=False,
        subcategory__category__is_deleted=False,
    ).select_related(
        "subcategory",
        "subcategory__category",
    )
    queryset = authorize_studio_queryset(
        queryset,
        user,
        "materials.view",
        entity_type="Material",
        entity_id="list",
    )

    if search:
        queryset = queryset.filter(
            Q(name__icontains=search) | Q(supplier__icontains=search)
        )

    if category_id is not None:
        queryset = queryset.filter(subcategory__category_id=category_id)

    if subcategory_id is not None:
        queryset = queryset.filter(subcategory_id=subcategory_id)

    return queryset


def list_deleted_materials(*, search=None, category_id=None, subcategory_id=None, user=None):
    queryset = Material.all_objects.filter(is_deleted=True).select_related(
        "subcategory",
        "subcategory__category",
    )
    queryset = authorize_studio_queryset(
        queryset,
        user,
        _DELETED_MATERIAL_PERMISSIONS,
        entity_type="Material",
        entity_id="deleted_list",
    )

    if search:
        queryset = queryset.filter(
            Q(name__icontains=search) | Q(supplier__icontains=search)
        )

    if category_id is not None:
        queryset = queryset.filter(subcategory__category_id=category_id)

    if subcategory_id is not None:
        queryset = queryset.filter(subcategory_id=subcategory_id)

    return queryset


def get_active_material(material_id, user=None):
    if not authorize_studio_object(
        user,
        _MATERIAL_OBJECT_PERMISSIONS,
        entity_type="Material",
        entity_id=material_id,
    ):
        return None
    try:
        return Material.objects.filter(
            subcategory__is_deleted=False,
            subcategory__category__is_deleted=False,
        ).select_related(
            "subcategory",
            "subcategory__category",
        ).get(pk=material_id)
    except Material.DoesNotExist:
        return None


def get_deleted_material(material_id, user=None):
    if not authorize_studio_object(
        user,
        _DELETED_MATERIAL_PERMISSIONS,
        entity_type="Material",
        entity_id=material_id,
    ):
        return None
    try:
        return Material.all_objects.filter(is_deleted=True).select_related(
            "subcategory",
            "subcategory__category",
        ).get(pk=material_id)
    except Material.DoesNotExist:
        return None


def material_is_referenced_by_boq(material):
    """Return True when a BOQ item references this material."""
    try:
        BOQItem = django_apps.get_model("boq", "BOQItem")
    except LookupError:
        return False

    return BOQItem.all_objects.filter(material_id=material.pk).exists()
