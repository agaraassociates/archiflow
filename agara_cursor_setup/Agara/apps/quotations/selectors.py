from apps.boq.selectors import _get_active_boq_item_instance
from apps.core.permissions import authorize_studio_object, authorize_studio_queryset
from apps.quotations.models import Quotation, QuotationLineItem, QuotationVersion

_QUOTATION_OBJECT_PERMISSIONS = (
    "quotations.view",
    "quotations.create",
    "quotations.update",
    "quotations.delete",
)
_QUOTATION_VERSION_PERMISSIONS = (
    "quotations.view",
    "quotations.create",
    "quotations.update",
    "quotations.freeze",
    "quotations.generate_pdf",
)
_LINE_ITEM_PERMISSIONS = ("quotations.view", "quotations.update", "quotations.delete")
_DELETED_QUOTATION_PERMISSIONS = ("quotations.restore", "quotations.delete")


def list_quotations(*, project_id=None, client_id=None, status=None, user=None):
    queryset = Quotation.objects.select_related("project", "project__client").prefetch_related(
        "versions",
        "versions__line_items",
    )
    queryset = authorize_studio_queryset(
        queryset,
        user,
        "quotations.view",
        entity_type="Quotation",
        entity_id="list",
    )
    if project_id is not None:
        queryset = queryset.filter(project_id=project_id)
    if client_id is not None:
        queryset = queryset.filter(project__client_id=client_id)
    if status is not None:
        queryset = queryset.filter(status=status)
    return queryset


def get_active_quotation(quotation_id, user=None):
    if not authorize_studio_object(
        user,
        _QUOTATION_OBJECT_PERMISSIONS,
        entity_type="Quotation",
        entity_id=quotation_id,
    ):
        return None
    try:
        return (
            Quotation.objects.select_related("project", "project__client")
            .prefetch_related("versions", "versions__line_items")
            .get(pk=quotation_id)
        )
    except Quotation.DoesNotExist:
        return None


def list_deleted_quotations(*, project_id=None, client_id=None, user=None):
    queryset = (
        Quotation.all_objects.filter(is_deleted=True)
        .select_related("project", "project__client")
        .prefetch_related("versions", "versions__line_items")
        .order_by("-deleted_at", "-created_at")
    )
    queryset = authorize_studio_queryset(
        queryset,
        user,
        _DELETED_QUOTATION_PERMISSIONS,
        entity_type="Quotation",
        entity_id="deleted_list",
    )
    if project_id is not None:
        queryset = queryset.filter(project_id=project_id)
    if client_id is not None:
        queryset = queryset.filter(project__client_id=client_id)
    return queryset


def get_deleted_quotation(quotation_id, user=None):
    if not authorize_studio_object(
        user,
        _DELETED_QUOTATION_PERMISSIONS,
        entity_type="Quotation",
        entity_id=quotation_id,
    ):
        return None
    try:
        return (
            Quotation.all_objects.select_related("project", "project__client")
            .prefetch_related("versions", "versions__line_items")
            .get(pk=quotation_id, is_deleted=True)
        )
    except Quotation.DoesNotExist:
        return None


def list_quotation_versions(*, quotation_id, user=None):
    queryset = QuotationVersion.objects.filter(
        quotation_id=quotation_id,
        quotation__is_deleted=False,
    ).prefetch_related("line_items")
    return authorize_studio_queryset(
        queryset,
        user,
        "quotations.view",
        entity_type="QuotationVersion",
        entity_id=quotation_id,
    )


def get_quotation_version(version_id, user=None):
    if not authorize_studio_object(
        user,
        _QUOTATION_VERSION_PERMISSIONS,
        entity_type="QuotationVersion",
        entity_id=version_id,
    ):
        return None
    try:
        return (
            QuotationVersion.objects.select_related(
                "quotation",
                "quotation__project",
                "quotation__project__client",
            )
            .prefetch_related("line_items")
            .filter(quotation__is_deleted=False)
            .get(pk=version_id)
        )
    except QuotationVersion.DoesNotExist:
        return None


def _get_current_quotation_version_instance(quotation_id):
    """Private internal lookup used by quotation service workflows after authorization."""
    return QuotationVersion.objects.filter(
        quotation_id=quotation_id,
        quotation__is_deleted=False,
        is_current=True,
    ).first()


def get_current_quotation_version(quotation_id, user=None):
    if not authorize_studio_object(
        user,
        _QUOTATION_VERSION_PERMISSIONS,
        entity_type="QuotationVersion",
        entity_id=quotation_id,
    ):
        return None
    return _get_current_quotation_version_instance(quotation_id)


def list_line_items(*, version_id, user=None):
    queryset = QuotationLineItem.objects.filter(
        version_id=version_id,
        version__quotation__is_deleted=False,
    ).select_related("boq_item")
    return authorize_studio_queryset(
        queryset,
        user,
        "quotations.view",
        entity_type="QuotationLineItem",
        entity_id=version_id,
    )


def get_line_item(line_item_id, version_id=None, user=None):
    if not authorize_studio_object(
        user,
        _LINE_ITEM_PERMISSIONS,
        entity_type="QuotationLineItem",
        entity_id=line_item_id,
    ):
        return None
    try:
        qs = QuotationLineItem.objects.select_related(
            "version",
            "version__quotation",
            "boq_item",
        ).filter(version__quotation__is_deleted=False)
        if version_id is not None:
            qs = qs.filter(version_id=version_id)
        return qs.get(pk=line_item_id)
    except QuotationLineItem.DoesNotExist:
        return None


def _get_boq_item_for_quotation_instance(*, project_id, boq_item_id):
    """Private internal helper resolving a project-scoped BOQ item for trusted service workflows."""
    item = _get_active_boq_item_instance(boq_item_id)
    if item is None:
        return None
    if item.category.floor_area.boq.project_id != project_id:
        return None
    return item


def get_boq_item_for_quotation(*, project_id, boq_item_id, user=None):
    if not authorize_studio_object(
        user,
        ("quotations.create", "quotations.update", "quotations.view"),
        entity_type="BOQItem",
        entity_id=boq_item_id,
    ):
        return None
    return _get_boq_item_for_quotation_instance(
        project_id=project_id,
        boq_item_id=boq_item_id,
    )
