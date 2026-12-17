from django.db import transaction
from django.utils import timezone

from apps.audit.services import get_client_ip, log_create, log_delete, log_update
from apps.boq.models import BOQ, BOQCategory, BOQFloorArea, BOQItem, calculate_boq_item_amount
from apps.boq.selectors import get_active_project
from apps.core.permissions import enforce_permission
from apps.materials.models import Material


class BoqNotFoundError(Exception):
    def __init__(self, message="BOQ not found."):
        self.message = message
        super().__init__(self.message)


class BoqFloorAreaNotFoundError(Exception):
    def __init__(self, message="BOQ floor/area not found."):
        self.message = message
        super().__init__(self.message)


class BoqCategoryNotFoundError(Exception):
    def __init__(self, message="BOQ category not found."):
        self.message = message
        super().__init__(self.message)


class BoqItemNotFoundError(Exception):
    def __init__(self, message="BOQ item not found."):
        self.message = message
        super().__init__(self.message)


class BoqAlreadyActiveError(Exception):
    def __init__(self, message="Cannot restore an active BOQ."):
        self.message = message
        super().__init__(self.message)


class BoqNotDeletedError(Exception):
    def __init__(self, message="Cannot permanently delete an active BOQ. Move it to the Recycle Bin first."):
        self.message = message
        super().__init__(self.message)


class BoqPermanentDeleteBlockedError(Exception):
    def __init__(self, message="Cannot permanently delete BOQ. One or more items are referenced in quotations."):
        self.message = message
        super().__init__(self.message)


class InvalidProjectError(Exception):
    def __init__(self, message="A valid active project is required."):
        self.message = message
        super().__init__(self.message)


class InvalidMaterialError(Exception):
    def __init__(self, message="A valid active material is required."):
        self.message = message
        super().__init__(self.message)


class InvalidParentError(Exception):
    def __init__(self, message="Cannot create or update under a deleted parent record."):
        self.message = message
        super().__init__(self.message)


def _lock_queryset(queryset):
    from django.db import connections

    conn = connections[queryset.db]
    if conn.features.has_select_for_update and conn.in_atomic_block:
        return queryset.select_for_update()
    return queryset


def _require_active_project(project):
    from apps.projects.models import Project

    project_id = getattr(project, "pk", None)
    if project is None or project_id is None or getattr(project, "is_deleted", False):
        raise InvalidProjectError()
    db_project = _lock_queryset(
        Project.all_objects.filter(pk=project_id, is_deleted=False)
    ).first()
    if db_project is None:
        raise InvalidProjectError()
    return db_project


def _require_active_material(material):
    mat_id = getattr(material, "pk", None)
    if material is None or mat_id is None or getattr(material, "is_deleted", False):
        raise InvalidMaterialError()
    db_material = _lock_queryset(
        Material.all_objects.filter(pk=mat_id, is_deleted=False)
    ).first()
    if db_material is None:
        raise InvalidMaterialError()
    return db_material


def _require_active_boq(boq):
    boq_id = getattr(boq, "pk", None)
    if boq is None or boq_id is None or getattr(boq, "is_deleted", False):
        raise InvalidParentError()
    db_boq = _lock_queryset(
        BOQ.all_objects.select_related("project").filter(
            pk=boq_id,
            is_deleted=False,
            project__is_deleted=False,
        )
    ).first()
    if db_boq is None:
        raise InvalidParentError()
    return db_boq


def _require_active_floor_area(floor_area):
    fa_id = getattr(floor_area, "pk", None)
    if floor_area is None or fa_id is None or getattr(floor_area, "is_deleted", False):
        raise InvalidParentError()
    db_fa = _lock_queryset(
        BOQFloorArea.all_objects.select_related("boq", "boq__project").filter(
            pk=fa_id,
            is_deleted=False,
            boq__is_deleted=False,
            boq__project__is_deleted=False,
        )
    ).first()
    if db_fa is None:
        raise InvalidParentError()
    return db_fa


def _require_active_category(category):
    cat_id = getattr(category, "pk", None)
    if category is None or cat_id is None or getattr(category, "is_deleted", False):
        raise InvalidParentError()
    db_cat = _lock_queryset(
        BOQCategory.all_objects.select_related(
            "floor_area",
            "floor_area__boq",
            "floor_area__boq__project",
        ).filter(
            pk=cat_id,
            is_deleted=False,
            floor_area__is_deleted=False,
            floor_area__boq__is_deleted=False,
            floor_area__boq__project__is_deleted=False,
        )
    ).first()
    if db_cat is None:
        raise InvalidParentError()
    return db_cat


def _boq_audit_dict(boq):
    return {"id": boq.pk, "project_id": boq.project_id, "is_deleted": boq.is_deleted}


def _floor_audit_dict(floor_area):
    return {
        "id": floor_area.pk,
        "boq_id": floor_area.boq_id,
        "name": floor_area.name,
        "is_deleted": floor_area.is_deleted,
    }


def _category_audit_dict(category):
    return {
        "id": category.pk,
        "floor_area_id": category.floor_area_id,
        "name": category.name,
        "is_deleted": category.is_deleted,
    }


def _item_audit_dict(item):
    return {
        "id": item.pk,
        "category_id": item.category_id,
        "material_id": item.material_id,
        "quantity": str(item.quantity),
        "unit": item.unit,
        "rate": str(item.rate),
        "amount": str(item.amount),
        "is_deleted": item.is_deleted,
    }


def get_active_material_for_write(material_id):
    try:
        material = Material.objects.get(pk=material_id)
    except Material.DoesNotExist as exc:
        raise InvalidMaterialError() from exc
    _require_active_material(material)
    return material


def create_boq(*, user, project, items_data=None, request=None):
    enforce_permission(user, "boq.create", request=request, entity_type="BOQ", entity_id=getattr(project, "pk", None))
    with transaction.atomic():
        project = _require_active_project(project)
        boq = BOQ.objects.create(project=project)
        ip_address = get_client_ip(request)
        log_create(
            user=user,
            entity_type="BOQ",
            entity_id=boq.pk,
            new_value=_boq_audit_dict(boq),
            ip_address=ip_address,
        )

        if items_data:
            floor_areas_map = {}
            categories_map = {}

            for item_data in items_data:
                material = item_data["material"]
                _require_active_material(material)

                room_name = (item_data.get("room") or "General").strip() or "General"
                cat_name = (item_data.get("category_name") or "General").strip() or "General"

                if room_name not in floor_areas_map:
                    floor_area = BOQFloorArea.objects.create(boq=boq, name=room_name)
                    log_create(
                        user=user,
                        entity_type="BOQFloorArea",
                        entity_id=floor_area.pk,
                        new_value=_floor_audit_dict(floor_area),
                        ip_address=ip_address,
                    )
                    floor_areas_map[room_name] = floor_area
                floor_area = floor_areas_map[room_name]

                cat_key = (floor_area.pk, cat_name)
                if cat_key not in categories_map:
                    category = BOQCategory.objects.create(floor_area=floor_area, name=cat_name)
                    log_create(
                        user=user,
                        entity_type="BOQCategory",
                        entity_id=category.pk,
                        new_value=_category_audit_dict(category),
                        ip_address=ip_address,
                    )
                    categories_map[cat_key] = category
                category = categories_map[cat_key]

                quantity = item_data["quantity"]
                unit = (item_data.get("unit") or material.unit or "unit").strip()
                rate = item_data.get("rate")
                resolved_rate, amount = _resolve_item_pricing(
                    material=material,
                    quantity=quantity,
                    unit=unit,
                    rate=rate,
                )

                item = BOQItem.objects.create(
                    category=category,
                    material=material,
                    quantity=quantity,
                    unit=unit,
                    rate=resolved_rate,
                    amount=amount,
                )
                log_create(
                    user=user,
                    entity_type="BOQItem",
                    entity_id=item.pk,
                    new_value=_item_audit_dict(item),
                    ip_address=ip_address,
                )

    return boq


def soft_delete_boq(*, user, boq, request=None):
    boq_id = getattr(boq, "pk", None)
    enforce_permission(user, "boq.delete", request=request, entity_type="BOQ", entity_id=boq_id)
    if boq is None or boq_id is None:
        raise BoqNotFoundError()

    with transaction.atomic():
        fresh_boq = _lock_queryset(BOQ.all_objects.filter(pk=boq_id)).first()
        if fresh_boq is None or fresh_boq.is_deleted:
            raise BoqNotFoundError()

        old_value = _boq_audit_dict(fresh_boq)
        fresh_boq.is_deleted = True
        fresh_boq.deleted_at = timezone.now()
        fresh_boq.deleted_by = user
        fresh_boq.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])
        log_delete(
            user=user,
            entity_type="BOQ",
            entity_id=fresh_boq.pk,
            old_value=old_value,
            ip_address=get_client_ip(request),
        )

    if boq is not fresh_boq:
        for attr in ("is_deleted", "deleted_at", "deleted_by", "updated_at"):
            setattr(boq, attr, getattr(fresh_boq, attr))

    return fresh_boq


def restore_boq(*, user, boq_id, request=None):
    enforce_permission(user, "boq.restore", request=request, entity_type="BOQ", entity_id=boq_id)
    try:
        boq = BOQ.all_objects.select_related("project").get(pk=boq_id)
    except BOQ.DoesNotExist as exc:
        raise BoqNotFoundError() from exc

    if not boq.is_deleted:
        raise BoqAlreadyActiveError()

    if boq.project.is_deleted:
        raise InvalidProjectError("BOQ cannot be restored while its project is deleted.")

    old_value = _boq_audit_dict(boq)
    boq.is_deleted = False
    boq.deleted_at = None
    boq.deleted_by = None

    with transaction.atomic():
        boq.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])
        log_update(
            user=user,
            entity_type="BOQ",
            entity_id=boq.pk,
            old_value=old_value,
            new_value=_boq_audit_dict(boq),
            ip_address=get_client_ip(request),
        )

    return boq


def permanent_delete_boq(*, user, boq_id, request=None):
    from apps.core.permissions import enforce_founder_only
    from apps.quotations.models import QuotationLineItem

    enforce_founder_only(
        user,
        request=request,
        entity_type="BOQ",
        entity_id=boq_id,
    )

    try:
        boq = BOQ.all_objects.select_related("project").get(pk=boq_id)
    except BOQ.DoesNotExist as exc:
        raise BoqNotFoundError() from exc

    if not boq.is_deleted:
        raise BoqNotDeletedError()

    # Check for quotation line items referencing any BOQ item under this BOQ
    # QuotationLineItem.boq_item is on_delete=models.PROTECT
    # Check all QuotationLineItems including those on soft-deleted quotations
    if QuotationLineItem.objects.filter(boq_item__category__floor_area__boq=boq).exists():
        raise BoqPermanentDeleteBlockedError(
            "Cannot permanently delete BOQ. One or more items are referenced in quotations."
        )

    old_value = _boq_audit_dict(boq)
    old_value["permanent_deleted"] = True

    with transaction.atomic():
        # Delete children in reverse-dependency order:
        BOQItem.all_objects.filter(category__floor_area__boq=boq).delete()
        BOQCategory.all_objects.filter(floor_area__boq=boq).delete()
        BOQFloorArea.all_objects.filter(boq=boq).delete()
        boq.delete()

        log_delete(
            user=user,
            entity_type="BOQ",
            entity_id=boq_id,
            old_value=old_value,
            ip_address=get_client_ip(request),
        )

    return True


def create_floor_area(*, user, boq, name, request=None):
    enforce_permission(user, "boq.create", request=request, entity_type="BOQFloorArea", entity_id=getattr(boq, "pk", None))
    with transaction.atomic():
        boq = _require_active_boq(boq)
        floor_area = BOQFloorArea.objects.create(boq=boq, name=name.strip())
        log_create(
            user=user,
            entity_type="BOQFloorArea",
            entity_id=floor_area.pk,
            new_value=_floor_audit_dict(floor_area),
            ip_address=get_client_ip(request),
        )
    return floor_area


def update_floor_area(*, user, floor_area, name, request=None):
    fa_id = getattr(floor_area, "pk", None)
    enforce_permission(user, "boq.update", request=request, entity_type="BOQFloorArea", entity_id=fa_id)
    if floor_area is None or fa_id is None:
        raise BoqFloorAreaNotFoundError()

    with transaction.atomic():
        fresh_fa = _lock_queryset(
            BOQFloorArea.all_objects.select_related("boq", "boq__project").filter(pk=fa_id)
        ).first()
        if fresh_fa is None or fresh_fa.is_deleted:
            raise BoqFloorAreaNotFoundError()
        _require_active_boq(fresh_fa.boq)

        old_value = _floor_audit_dict(fresh_fa)
        fresh_fa.name = name.strip()
        fresh_fa.save(update_fields=["name", "updated_at"])
        log_update(
            user=user,
            entity_type="BOQFloorArea",
            entity_id=fresh_fa.pk,
            old_value=old_value,
            new_value=_floor_audit_dict(fresh_fa),
            ip_address=get_client_ip(request),
        )

    if floor_area is not fresh_fa:
        floor_area.name = fresh_fa.name
        floor_area.updated_at = fresh_fa.updated_at

    return fresh_fa


def soft_delete_floor_area(*, user, floor_area, request=None):
    fa_id = getattr(floor_area, "pk", None)
    enforce_permission(user, "boq.delete", request=request, entity_type="BOQFloorArea", entity_id=fa_id)
    if floor_area is None or fa_id is None:
        raise BoqFloorAreaNotFoundError()

    with transaction.atomic():
        fresh_fa = _lock_queryset(BOQFloorArea.all_objects.filter(pk=fa_id)).first()
        if fresh_fa is None or fresh_fa.is_deleted:
            raise BoqFloorAreaNotFoundError()

        old_value = _floor_audit_dict(fresh_fa)
        fresh_fa.is_deleted = True
        fresh_fa.deleted_at = timezone.now()
        fresh_fa.deleted_by = user
        fresh_fa.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])
        log_delete(
            user=user,
            entity_type="BOQFloorArea",
            entity_id=fresh_fa.pk,
            old_value=old_value,
            ip_address=get_client_ip(request),
        )

    if floor_area is not fresh_fa:
        for attr in ("is_deleted", "deleted_at", "deleted_by", "updated_at"):
            setattr(floor_area, attr, getattr(fresh_fa, attr))

    return fresh_fa


def create_category(*, user, floor_area, name, request=None):
    enforce_permission(user, "boq.create", request=request, entity_type="BOQCategory", entity_id=getattr(floor_area, "pk", None))
    with transaction.atomic():
        floor_area = _require_active_floor_area(floor_area)
        category = BOQCategory.objects.create(floor_area=floor_area, name=name.strip())
        log_create(
            user=user,
            entity_type="BOQCategory",
            entity_id=category.pk,
            new_value=_category_audit_dict(category),
            ip_address=get_client_ip(request),
        )
    return category


def update_category(*, user, category, name, request=None):
    cat_id = getattr(category, "pk", None)
    enforce_permission(user, "boq.update", request=request, entity_type="BOQCategory", entity_id=cat_id)
    if category is None or cat_id is None:
        raise BoqCategoryNotFoundError()

    with transaction.atomic():
        fresh_cat = _lock_queryset(
            BOQCategory.all_objects.select_related(
                "floor_area",
                "floor_area__boq",
                "floor_area__boq__project",
            ).filter(pk=cat_id)
        ).first()
        if fresh_cat is None or fresh_cat.is_deleted:
            raise BoqCategoryNotFoundError()
        _require_active_floor_area(fresh_cat.floor_area)

        old_value = _category_audit_dict(fresh_cat)
        fresh_cat.name = name.strip()
        fresh_cat.save(update_fields=["name", "updated_at"])
        log_update(
            user=user,
            entity_type="BOQCategory",
            entity_id=fresh_cat.pk,
            old_value=old_value,
            new_value=_category_audit_dict(fresh_cat),
            ip_address=get_client_ip(request),
        )

    if category is not fresh_cat:
        category.name = fresh_cat.name
        category.updated_at = fresh_cat.updated_at

    return fresh_cat


def soft_delete_category(*, user, category, request=None):
    cat_id = getattr(category, "pk", None)
    enforce_permission(user, "boq.delete", request=request, entity_type="BOQCategory", entity_id=cat_id)
    if category is None or cat_id is None:
        raise BoqCategoryNotFoundError()

    with transaction.atomic():
        fresh_cat = _lock_queryset(BOQCategory.all_objects.filter(pk=cat_id)).first()
        if fresh_cat is None or fresh_cat.is_deleted:
            raise BoqCategoryNotFoundError()

        old_value = _category_audit_dict(fresh_cat)
        fresh_cat.is_deleted = True
        fresh_cat.deleted_at = timezone.now()
        fresh_cat.deleted_by = user
        fresh_cat.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])
        log_delete(
            user=user,
            entity_type="BOQCategory",
            entity_id=fresh_cat.pk,
            old_value=old_value,
            ip_address=get_client_ip(request),
        )

    if category is not fresh_cat:
        for attr in ("is_deleted", "deleted_at", "deleted_by", "updated_at"):
            setattr(category, attr, getattr(fresh_cat, attr))

    return fresh_cat


def _resolve_item_pricing(*, material, quantity, unit, rate=None):
    resolved_rate = material.rate if rate is None else rate
    amount = calculate_boq_item_amount(quantity, resolved_rate)
    return resolved_rate, amount


def create_boq_item(*, user, category, material, quantity, unit, rate=None, request=None):
    enforce_permission(user, "boq.create", request=request, entity_type="BOQItem", entity_id=getattr(category, "pk", None))
    unit = unit.strip()
    with transaction.atomic():
        category = _require_active_category(category)
        material = _require_active_material(material)
        resolved_rate, amount = _resolve_item_pricing(
            material=material,
            quantity=quantity,
            unit=unit,
            rate=rate,
        )
        item = BOQItem.objects.create(
            category=category,
            material=material,
            quantity=quantity,
            unit=unit,
            rate=resolved_rate,
            amount=amount,
        )
        log_create(
            user=user,
            entity_type="BOQItem",
            entity_id=item.pk,
            new_value=_item_audit_dict(item),
            ip_address=get_client_ip(request),
        )
    return item


def update_boq_item(*, user, item, validated_data, request=None):
    item_id = getattr(item, "pk", None)
    enforce_permission(user, "boq.update", request=request, entity_type="BOQItem", entity_id=item_id)
    if item is None or item_id is None:
        raise BoqItemNotFoundError()

    with transaction.atomic():
        fresh_item = _lock_queryset(
            BOQItem.all_objects.select_related(
                "category",
                "category__floor_area",
                "category__floor_area__boq",
                "category__floor_area__boq__project",
                "material",
            ).filter(pk=item_id)
        ).first()
        if fresh_item is None or fresh_item.is_deleted:
            raise BoqItemNotFoundError()

        _require_active_category(fresh_item.category)
        old_value = _item_audit_dict(fresh_item)

        raw_material = validated_data.get("material", fresh_item.material)
        material = _require_active_material(raw_material)

        quantity = validated_data.get("quantity", fresh_item.quantity)
        unit = validated_data.get("unit", fresh_item.unit).strip()
        rate = validated_data.get("rate", fresh_item.rate)

        resolved_rate, amount = _resolve_item_pricing(
            material=material,
            quantity=quantity,
            unit=unit,
            rate=rate,
        )

        fresh_item.material = material
        fresh_item.quantity = quantity
        fresh_item.unit = unit
        fresh_item.rate = resolved_rate
        fresh_item.amount = amount
        update_fields = ["material", "quantity", "unit", "rate", "amount", "updated_at"]
        fresh_item.save(update_fields=update_fields)

        log_update(
            user=user,
            entity_type="BOQItem",
            entity_id=fresh_item.pk,
            old_value=old_value,
            new_value=_item_audit_dict(fresh_item),
            ip_address=get_client_ip(request),
        )

    if item is not fresh_item:
        for field in update_fields:
            setattr(item, field, getattr(fresh_item, field))

    return fresh_item


def soft_delete_boq_item(*, user, item, request=None):
    item_id = getattr(item, "pk", None)
    enforce_permission(user, "boq.delete", request=request, entity_type="BOQItem", entity_id=item_id)
    if item is None or item_id is None:
        raise BoqItemNotFoundError()

    with transaction.atomic():
        fresh_item = _lock_queryset(BOQItem.all_objects.filter(pk=item_id)).first()
        if fresh_item is None or fresh_item.is_deleted:
            raise BoqItemNotFoundError()

        old_value = _item_audit_dict(fresh_item)
        fresh_item.is_deleted = True
        fresh_item.deleted_at = timezone.now()
        fresh_item.deleted_by = user
        fresh_item.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])
        log_delete(
            user=user,
            entity_type="BOQItem",
            entity_id=fresh_item.pk,
            old_value=old_value,
            ip_address=get_client_ip(request),
        )

    if item is not fresh_item:
        for attr in ("is_deleted", "deleted_at", "deleted_by", "updated_at"):
            setattr(item, attr, getattr(fresh_item, attr))

    return fresh_item
