from decimal import Decimal

from django.apps import apps as django_apps
from django.db import transaction
from django.utils import timezone

from apps.audit.services import get_client_ip, log_create, log_delete, log_update
from apps.core.permissions import enforce_permission, has_studio_permission
from apps.materials.excel_import import (
    IMPORT_TOKEN_TTL_SECONDS,
    MaterialImportError,
    acquire_nonce_lock,
    build_materials_template_bytes,
    mark_nonce_consumed,
    parse_uploaded_materials_xlsx,
    release_nonce_lock,
    sign_preview_payload,
    unsign_preview_payload,
    validate_and_parse_rate,
)
from apps.materials.models import Material, MaterialCategory, MaterialSubcategory
from apps.materials.selectors import material_is_referenced_by_boq


class MaterialCategoryNotFoundError(Exception):
    def __init__(self, message="Material category not found."):
        self.message = message
        super().__init__(self.message)


class MaterialCategoryAlreadyActiveError(Exception):
    def __init__(self, message="Cannot restore an active category."):
        self.message = message
        super().__init__(self.message)


class MaterialCategoryNotDeletedError(Exception):
    def __init__(self, message="Cannot permanently delete an active category. Move it to the Recycle Bin first."):
        self.message = message
        super().__init__(self.message)


class MaterialSubcategoryNotFoundError(Exception):
    def __init__(self, message="Material subcategory not found."):
        self.message = message
        super().__init__(self.message)


class MaterialSubcategoryAlreadyActiveError(Exception):
    def __init__(self, message="Cannot restore an active subcategory."):
        self.message = message
        super().__init__(self.message)


class MaterialSubcategoryNotDeletedError(Exception):
    def __init__(self, message="Cannot permanently delete an active subcategory. Move it to the Recycle Bin first."):
        self.message = message
        super().__init__(self.message)


class MaterialNotFoundError(Exception):
    def __init__(self, message="Material not found."):
        self.message = message
        super().__init__(self.message)


class MaterialAlreadyActiveError(Exception):
    def __init__(self, message="Cannot restore an active material."):
        self.message = message
        super().__init__(self.message)


class MaterialNotDeletedError(Exception):
    def __init__(self, message="Cannot permanently delete an active material. Move it to the Recycle Bin first."):
        self.message = message
        super().__init__(self.message)


class DuplicateNameError(Exception):
    def __init__(self, message="A record with this name already exists."):
        self.message = message
        super().__init__(self.message)


class DeletionBlockedError(Exception):
    def __init__(self, message="This record cannot be deleted while related records exist."):
        self.message = message
        super().__init__(self.message)


class InvalidSubcategoryError(Exception):
    def __init__(self, message="A valid active subcategory is required."):
        self.message = message
        super().__init__(self.message)


class InvalidCategoryError(InvalidSubcategoryError):
    def __init__(self, message="A valid active category is required."):
        super().__init__(message)


class MaterialHardDeleteBlockedError(Exception):
    def __init__(self, message="Material cannot be hard-deleted while referenced by BOQ."):
        self.message = message
        super().__init__(self.message)


def _category_audit_dict(category):
    return {"id": category.pk, "name": category.name, "is_deleted": category.is_deleted}


def _subcategory_audit_dict(subcategory):
    return {
        "id": subcategory.pk,
        "category_id": subcategory.category_id,
        "name": subcategory.name,
        "is_deleted": subcategory.is_deleted,
    }


def _material_audit_dict(material):
    return {
        "id": material.pk,
        "subcategory_id": material.subcategory_id,
        "name": material.name,
        "unit": str(material.unit),
        "rate": str(material.rate),
        "supplier": material.supplier,
        "is_deleted": material.is_deleted,
    }


def _lock_queryset(queryset):
    from django.db import connections

    conn = connections[queryset.db]
    if conn.features.has_select_for_update and conn.in_atomic_block:
        return queryset.select_for_update()
    return queryset


def _require_active_category(category, *, message="A valid active category is required."):
    category_id = getattr(category, "pk", None)
    if category is None or category_id is None or getattr(category, "is_deleted", False):
        raise InvalidCategoryError(message)
    db_category = _lock_queryset(
        MaterialCategory.all_objects.filter(pk=category_id, is_deleted=False)
    ).first()
    if db_category is None:
        raise InvalidCategoryError(message)
    return db_category


def get_active_subcategory_for_write(subcategory_id):
    if not subcategory_id:
        raise InvalidSubcategoryError()
    subcategory = _lock_queryset(
        MaterialSubcategory.all_objects.select_related("category").filter(
            pk=subcategory_id,
            is_deleted=False,
        )
    ).first()
    if subcategory is None:
        raise InvalidSubcategoryError()

    if subcategory.category is None or subcategory.category.is_deleted:
        raise InvalidSubcategoryError("Material subcategory category is deleted.")

    return subcategory


def create_category(*, user, name, request=None):
    enforce_permission(user, "materials.create", request=request, entity_type="MaterialCategory")
    name = name.strip()
    if MaterialCategory.all_objects.filter(name__iexact=name).exists():
        raise DuplicateNameError("Material category with this name already exists.")

    with transaction.atomic():
        category = MaterialCategory.objects.create(name=name)
        log_create(
            user=user,
            entity_type="MaterialCategory",
            entity_id=category.pk,
            new_value=_category_audit_dict(category),
            ip_address=get_client_ip(request),
        )
    return category


def update_category(*, user, category, name, request=None):
    cat_id = getattr(category, "pk", None)
    enforce_permission(user, "materials.update", request=request, entity_type="MaterialCategory", entity_id=cat_id)

    if category is None or cat_id is None:
        raise MaterialCategoryNotFoundError()

    name = name.strip()

    with transaction.atomic():
        fresh_category = _lock_queryset(MaterialCategory.all_objects.filter(pk=cat_id)).first()
        if fresh_category is None or fresh_category.is_deleted:
            raise MaterialCategoryNotFoundError()

        if MaterialCategory.all_objects.filter(name__iexact=name).exclude(pk=fresh_category.pk).exists():
            raise DuplicateNameError("Material category with this name already exists.")

        old_value = _category_audit_dict(fresh_category)
        fresh_category.name = name
        fresh_category.save(update_fields=["name", "updated_at"])

        log_update(
            user=user,
            entity_type="MaterialCategory",
            entity_id=fresh_category.pk,
            old_value=old_value,
            new_value=_category_audit_dict(fresh_category),
            ip_address=get_client_ip(request),
        )

    if category is not fresh_category:
        category.name = fresh_category.name
        category.updated_at = fresh_category.updated_at

    return fresh_category


def soft_delete_category(*, user, category, request=None):
    cat_id = getattr(category, "pk", None)
    enforce_permission(user, "materials.delete", request=request, entity_type="MaterialCategory", entity_id=cat_id)

    if category is None or cat_id is None:
        raise MaterialCategoryNotFoundError()

    with transaction.atomic():
        fresh_category = _lock_queryset(MaterialCategory.all_objects.filter(pk=cat_id)).first()
        if fresh_category is None or fresh_category.is_deleted:
            raise MaterialCategoryNotFoundError()

        if MaterialSubcategory.objects.filter(category=fresh_category).exists():
            raise DeletionBlockedError(
                "Material category cannot be deleted while subcategories exist."
            )

        old_value = _category_audit_dict(fresh_category)
        fresh_category.is_deleted = True
        fresh_category.deleted_at = timezone.now()
        fresh_category.deleted_by = user
        fresh_category.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])

        log_delete(
            user=user,
            entity_type="MaterialCategory",
            entity_id=fresh_category.pk,
            old_value=old_value,
            ip_address=get_client_ip(request),
        )

    if category is not fresh_category:
        for attr in ("is_deleted", "deleted_at", "deleted_by", "updated_at"):
            setattr(category, attr, getattr(fresh_category, attr))

    return fresh_category


def restore_category(*, user, category_id, request=None):
    enforce_permission(user, "materials.restore", request=request, entity_type="MaterialCategory", entity_id=category_id)
    with transaction.atomic():
        category = _lock_queryset(MaterialCategory.all_objects.filter(pk=category_id)).first()
        if category is None:
            raise MaterialCategoryNotFoundError()

        if not category.is_deleted:
            raise MaterialCategoryAlreadyActiveError()

        if MaterialCategory.objects.filter(name__iexact=category.name).exclude(pk=category.pk).exists():
            raise DuplicateNameError("An active category with this name already exists.")

        old_value = _category_audit_dict(category)
        category.is_deleted = False
        category.deleted_at = None
        category.deleted_by = None
        category.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])

        log_update(
            user=user,
            entity_type="MaterialCategory",
            entity_id=category.pk,
            old_value=old_value,
            new_value=_category_audit_dict(category),
            ip_address=get_client_ip(request),
        )
    return category


def permanent_delete_category(*, user, category_id, request=None):
    from apps.core.permissions import enforce_founder_only
    enforce_founder_only(
        user,
        request=request,
        entity_type="MaterialCategory",
        entity_id=category_id,
    )
    with transaction.atomic():
        category = _lock_queryset(MaterialCategory.all_objects.filter(pk=category_id)).first()
        if category is None:
            raise MaterialCategoryNotFoundError()

        if not category.is_deleted:
            raise MaterialCategoryNotDeletedError()

        if MaterialSubcategory.all_objects.filter(category=category).exists():
            raise DeletionBlockedError(
                "Material category cannot be permanently deleted while subcategories exist."
            )

        old_value = _category_audit_dict(category)
        old_value["permanent_deleted"] = True

        category.delete()
        log_delete(
            user=user,
            entity_type="MaterialCategory",
            entity_id=category_id,
            old_value=old_value,
            ip_address=get_client_ip(request),
        )
    return True


def create_subcategory(*, user, category, name, request=None):
    enforce_permission(user, "materials.create", request=request, entity_type="MaterialSubcategory", entity_id=getattr(category, "pk", None))
    name = name.strip()

    with transaction.atomic():
        active_category = _require_active_category(
            category,
            message="Subcategory cannot be created under a missing or deleted category.",
        )
        if MaterialSubcategory.all_objects.filter(category=active_category, name__iexact=name).exists():
            raise DuplicateNameError("Subcategory with this name already exists in the category.")

        subcategory = MaterialSubcategory.objects.create(category=active_category, name=name)
        log_create(
            user=user,
            entity_type="MaterialSubcategory",
            entity_id=subcategory.pk,
            new_value=_subcategory_audit_dict(subcategory),
            ip_address=get_client_ip(request),
        )
    return subcategory


def update_subcategory(*, user, subcategory, validated_data, request=None):
    sub_id = getattr(subcategory, "pk", None)
    enforce_permission(user, "materials.update", request=request, entity_type="MaterialSubcategory", entity_id=sub_id)

    if subcategory is None or sub_id is None:
        raise MaterialSubcategoryNotFoundError()

    data = dict(validated_data)

    with transaction.atomic():
        fresh_sub = _lock_queryset(
            MaterialSubcategory.all_objects.select_related("category").filter(pk=sub_id)
        ).first()
        if fresh_sub is None or fresh_sub.is_deleted:
            raise MaterialSubcategoryNotFoundError()

        old_value = _subcategory_audit_dict(fresh_sub)
        update_fields = ["updated_at"]

        if "category" in data:
            target_cat = _require_active_category(
                data.pop("category"),
                message="Target category is deleted.",
            )
            fresh_sub.category = target_cat
            update_fields.append("category")
        else:
            _require_active_category(
                fresh_sub.category,
                message="Target category is deleted.",
            )

        if "name" in data:
            name = data.pop("name").strip()
            if MaterialSubcategory.all_objects.filter(
                category=fresh_sub.category,
                name__iexact=name,
            ).exclude(pk=fresh_sub.pk).exists():
                raise DuplicateNameError("Subcategory with this name already exists in the category.")
            fresh_sub.name = name
            update_fields.append("name")

        deduped_fields = list(dict.fromkeys(update_fields))
        fresh_sub.save(update_fields=deduped_fields)
        log_update(
            user=user,
            entity_type="MaterialSubcategory",
            entity_id=fresh_sub.pk,
            old_value=old_value,
            new_value=_subcategory_audit_dict(fresh_sub),
            ip_address=get_client_ip(request),
        )

    if subcategory is not fresh_sub:
        for field in deduped_fields:
            setattr(subcategory, field, getattr(fresh_sub, field))

    return fresh_sub


def soft_delete_subcategory(*, user, subcategory, request=None):
    sub_id = getattr(subcategory, "pk", None)
    enforce_permission(user, "materials.delete", request=request, entity_type="MaterialSubcategory", entity_id=sub_id)

    if subcategory is None or sub_id is None:
        raise MaterialSubcategoryNotFoundError()

    with transaction.atomic():
        fresh_sub = _lock_queryset(MaterialSubcategory.all_objects.filter(pk=sub_id)).first()
        if fresh_sub is None or fresh_sub.is_deleted:
            raise MaterialSubcategoryNotFoundError()

        if Material.objects.filter(subcategory=fresh_sub).exists():
            raise DeletionBlockedError(
                "Material subcategory cannot be deleted while materials exist."
            )

        old_value = _subcategory_audit_dict(fresh_sub)
        fresh_sub.is_deleted = True
        fresh_sub.deleted_at = timezone.now()
        fresh_sub.deleted_by = user
        fresh_sub.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])

        log_delete(
            user=user,
            entity_type="MaterialSubcategory",
            entity_id=fresh_sub.pk,
            old_value=old_value,
            ip_address=get_client_ip(request),
        )

    if subcategory is not fresh_sub:
        for attr in ("is_deleted", "deleted_at", "deleted_by", "updated_at"):
            setattr(subcategory, attr, getattr(fresh_sub, attr))

    return fresh_sub


def restore_subcategory(*, user, subcategory_id, request=None):
    enforce_permission(user, "materials.restore", request=request, entity_type="MaterialSubcategory", entity_id=subcategory_id)
    with transaction.atomic():
        subcategory = _lock_queryset(
            MaterialSubcategory.all_objects.select_related("category").filter(pk=subcategory_id)
        ).first()
        if subcategory is None:
            raise MaterialSubcategoryNotFoundError()

        if not subcategory.is_deleted:
            raise MaterialSubcategoryAlreadyActiveError()

        parent_category = _lock_queryset(
            MaterialCategory.all_objects.filter(pk=subcategory.category_id)
        ).first()
        if parent_category is None or parent_category.is_deleted:
            raise InvalidSubcategoryError("Material subcategory cannot be restored while its category is deleted.")

        if MaterialSubcategory.objects.filter(
            category=parent_category,
            name__iexact=subcategory.name,
        ).exclude(pk=subcategory.pk).exists():
            raise DuplicateNameError("An active subcategory with this name already exists in the category.")

        old_value = _subcategory_audit_dict(subcategory)
        subcategory.is_deleted = False
        subcategory.deleted_at = None
        subcategory.deleted_by = None
        subcategory.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])

        log_update(
            user=user,
            entity_type="MaterialSubcategory",
            entity_id=subcategory.pk,
            old_value=old_value,
            new_value=_subcategory_audit_dict(subcategory),
            ip_address=get_client_ip(request),
        )
    return subcategory


def permanent_delete_subcategory(*, user, subcategory_id, request=None):
    from apps.core.permissions import enforce_founder_only
    enforce_founder_only(
        user,
        request=request,
        entity_type="MaterialSubcategory",
        entity_id=subcategory_id,
    )
    with transaction.atomic():
        subcategory = _lock_queryset(MaterialSubcategory.all_objects.filter(pk=subcategory_id)).first()
        if subcategory is None:
            raise MaterialSubcategoryNotFoundError()

        if not subcategory.is_deleted:
            raise MaterialSubcategoryNotDeletedError()

        if Material.all_objects.filter(subcategory=subcategory).exists():
            raise DeletionBlockedError(
                "Material subcategory cannot be permanently deleted while materials exist."
            )

        old_value = _subcategory_audit_dict(subcategory)
        old_value["permanent_deleted"] = True

        subcategory.delete()
        log_delete(
            user=user,
            entity_type="MaterialSubcategory",
            entity_id=subcategory_id,
            old_value=old_value,
            ip_address=get_client_ip(request),
        )
    return True


def create_material(*, user, validated_data, request=None):
    enforce_permission(user, "materials.create", request=request, entity_type="Material")
    data = dict(validated_data)
    raw_subcategory = data.pop("subcategory")

    with transaction.atomic():
        subcategory = get_active_subcategory_for_write(getattr(raw_subcategory, "pk", raw_subcategory))
        material = Material.objects.create(subcategory=subcategory, **data)
        log_create(
            user=user,
            entity_type="Material",
            entity_id=material.pk,
            new_value=_material_audit_dict(material),
            ip_address=get_client_ip(request),
        )
    return material


def update_material(*, user, material, validated_data, request=None):
    mat_id = getattr(material, "pk", None)
    enforce_permission(user, "materials.update", request=request, entity_type="Material", entity_id=mat_id)

    if material is None or mat_id is None:
        raise MaterialNotFoundError()

    data = dict(validated_data)
    for lifecycle_field in ("is_deleted", "deleted_at", "deleted_by", "deleted_by_id"):
        data.pop(lifecycle_field, None)

    with transaction.atomic():
        fresh_material = _lock_queryset(
            Material.all_objects.select_related("subcategory", "subcategory__category").filter(pk=mat_id)
        ).first()
        if fresh_material is None or fresh_material.is_deleted:
            raise MaterialNotFoundError()

        old_value = _material_audit_dict(fresh_material)
        update_fields = ["updated_at"]

        if "subcategory" in data:
            raw_subcategory = data.pop("subcategory")
            fresh_material.subcategory = get_active_subcategory_for_write(
                getattr(raw_subcategory, "pk", raw_subcategory)
            )
            update_fields.append("subcategory")
        else:
            get_active_subcategory_for_write(fresh_material.subcategory_id)

        for field, value in data.items():
            setattr(fresh_material, field, value)
            update_fields.append(field)

        deduped_fields = list(dict.fromkeys(update_fields))
        fresh_material.save(update_fields=deduped_fields)
        log_update(
            user=user,
            entity_type="Material",
            entity_id=fresh_material.pk,
            old_value=old_value,
            new_value=_material_audit_dict(fresh_material),
            ip_address=get_client_ip(request),
        )

    if material is not fresh_material:
        for field in deduped_fields:
            setattr(material, field, getattr(fresh_material, field))

    return fresh_material


def soft_delete_material(*, user, material, request=None):
    mat_id = getattr(material, "pk", None)
    enforce_permission(user, "materials.delete", request=request, entity_type="Material", entity_id=mat_id)

    if material is None or mat_id is None:
        raise MaterialNotFoundError()

    with transaction.atomic():
        fresh_material = _lock_queryset(Material.all_objects.filter(pk=mat_id)).first()
        if fresh_material is None or fresh_material.is_deleted:
            raise MaterialNotFoundError()

        old_value = _material_audit_dict(fresh_material)
        fresh_material.is_deleted = True
        fresh_material.deleted_at = timezone.now()
        fresh_material.deleted_by = user
        fresh_material.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])

        log_delete(
            user=user,
            entity_type="Material",
            entity_id=fresh_material.pk,
            old_value=old_value,
            ip_address=get_client_ip(request),
        )

    if material is not fresh_material:
        for attr in ("is_deleted", "deleted_at", "deleted_by", "updated_at"):
            setattr(material, attr, getattr(fresh_material, attr))

    return fresh_material


def restore_material(*, user, material_id, request=None):
    enforce_permission(user, "materials.restore", request=request, entity_type="Material", entity_id=material_id)
    with transaction.atomic():
        material = _lock_queryset(
            Material.all_objects.select_related("subcategory", "subcategory__category").filter(pk=material_id)
        ).first()
        if material is None:
            raise MaterialNotFoundError()

        if not material.is_deleted:
            raise MaterialAlreadyActiveError()

        parent_sub = _lock_queryset(
            MaterialSubcategory.all_objects.filter(pk=material.subcategory_id)
        ).first()
        parent_cat = (
            _lock_queryset(MaterialCategory.all_objects.filter(pk=parent_sub.category_id)).first()
            if parent_sub is not None
            else None
        )
        if parent_sub is None or parent_sub.is_deleted or parent_cat is None or parent_cat.is_deleted:
            raise InvalidSubcategoryError(
                "Material cannot be restored while its subcategory or category is deleted."
            )

        norm_name = (material.name or "").strip().lower()
        norm_supplier = (material.supplier or "").strip().lower()
        for active_match in _lock_queryset(
            Material.objects.filter(subcategory_id=material.subcategory_id).exclude(pk=material.pk)
        ).only("id", "name", "supplier"):
            if (
                (active_match.name or "").strip().lower() == norm_name
                and (active_match.supplier or "").strip().lower() == norm_supplier
            ):
                raise DuplicateNameError(
                    "An active material with the same subcategory, name, and supplier already exists."
                )

        old_value = _material_audit_dict(material)
        material.is_deleted = False
        material.deleted_at = None
        material.deleted_by = None
        material.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])

        log_update(
            user=user,
            entity_type="Material",
            entity_id=material.pk,
            old_value=old_value,
            new_value=_material_audit_dict(material),
            ip_address=get_client_ip(request),
        )
    return material


def permanent_delete_material(*, user, material_id, request=None):
    from apps.core.permissions import enforce_founder_only
    enforce_founder_only(
        user,
        request=request,
        entity_type="Material",
        entity_id=material_id,
    )
    with transaction.atomic():
        material = _lock_queryset(Material.all_objects.filter(pk=material_id)).first()
        if material is None:
            raise MaterialNotFoundError()

        if not material.is_deleted:
            raise MaterialNotDeletedError()

        if material_is_referenced_by_boq(material):
            raise MaterialHardDeleteBlockedError(
                "Material cannot be permanently deleted while referenced by BOQ."
            )

        old_value = _material_audit_dict(material)
        old_value["permanent_deleted"] = True

        material.delete()
        log_delete(
            user=user,
            entity_type="Material",
            entity_id=material_id,
            old_value=old_value,
            ip_address=get_client_ip(request),
        )
    return True


def assert_material_can_be_hard_deleted(material):
    if material_is_referenced_by_boq(material):
        raise MaterialHardDeleteBlockedError()


def _enforce_any_material_permission(user, permission_keys, *, request=None, entity_id="bulk_import"):
    if any(has_studio_permission(user, key) for key in permission_keys):
        return
    enforce_permission(
        user,
        permission_keys[0],
        request=request,
        entity_type="Material",
        entity_id=entity_id,
    )


def _normalize_rate_overrides(raw_overrides, valid_row_numbers):
    if raw_overrides is None:
        return {}
    if not isinstance(raw_overrides, dict):
        raise MaterialImportError({"rateOverrides": ["rateOverrides must be a mapping of rowNumber to rate."]})
    normalized = {}
    for raw_key, raw_val in raw_overrides.items():
        try:
            row_num = int(raw_key)
        except (TypeError, ValueError) as exc:
            raise MaterialImportError({"rateOverrides": [f"Invalid row number key: {raw_key}."]}) from exc
        if row_num not in valid_row_numbers:
            raise MaterialImportError({"rateOverrides": [f"Unknown row number in rateOverrides: {row_num}."]})
        normalized[row_num] = raw_val
    return normalized


def _evaluate_import_rows(
    rows,
    *,
    categories_by_key,
    subcategories_by_key,
    materials_by_key,
    rate_overrides=None,
):
    overrides = rate_overrides or {}
    key_counts = {}
    row_identities = {}
    for row in rows:
        cat_key = row["category"].lower()
        sub_key = row["subcategory"].lower()
        name_key = row["name"].lower()
        sup_key = row["supplier"].lower()
        identity = (cat_key, sub_key, name_key, sup_key)
        row_identities[row["rowNumber"]] = identity
        if all((cat_key, sub_key, name_key)):
            key_counts[identity] = key_counts.get(identity, 0) + 1

    evaluated = []
    create_count = 0
    update_count = 0
    unchanged_count = 0
    error_count = 0
    seen_new_categories = set()
    seen_new_subcategories = set()

    for row in rows:
        row_num = row["rowNumber"]
        category_name = row["category"]
        subcategory_name = row["subcategory"]
        name = row["name"]
        unit = row["unit"]
        supplier = row["supplier"]
        raw_rate = overrides[row_num] if row_num in overrides else row["rawRate"]

        errors = {}
        if not category_name:
            errors["category"] = "Category is required."
        elif len(category_name) > 128:
            errors["category"] = "Category must be at most 128 characters."

        if not subcategory_name:
            errors["subcategory"] = "Subcategory is required."
        elif len(subcategory_name) > 128:
            errors["subcategory"] = "Subcategory must be at most 128 characters."

        if not name:
            errors["name"] = "Material name is required."
        elif len(name) > 255:
            errors["name"] = "Material name must be at most 255 characters."

        if not unit:
            errors["unit"] = "Unit is required."
        elif len(unit) > 32:
            errors["unit"] = "Unit must be at most 32 characters."

        parsed_rate, rate_error = validate_and_parse_rate(raw_rate)
        if rate_error:
            errors["rate"] = rate_error

        identity = row_identities[row_num]
        if key_counts.get(identity, 0) > 1:
            errors["duplicate"] = "Duplicate material entry in workbook (same category, subcategory, name, and supplier)."

        action = "error"
        existing_material = None
        will_create_category = False
        will_create_subcategory = False

        cat_key = category_name.lower()
        sub_key = subcategory_name.lower()

        if category_name and subcategory_name:
            existing_cat = categories_by_key.get(cat_key)
            if existing_cat is not None and existing_cat.is_deleted:
                errors["category"] = "Category is deleted in Recycle Bin. Restore it before importing."
            elif existing_cat is None:
                will_create_category = True
                will_create_subcategory = True
                seen_new_categories.add(cat_key)
                seen_new_subcategories.add((cat_key, sub_key))
            else:
                existing_sub = subcategories_by_key.get((existing_cat.pk, sub_key))
                if existing_sub is not None and existing_sub.is_deleted:
                    errors["subcategory"] = "Subcategory is deleted in Recycle Bin. Restore it before importing."
                elif existing_sub is None:
                    will_create_subcategory = True
                    seen_new_subcategories.add((cat_key, sub_key))
                elif name:
                    existing_mat = materials_by_key.get((existing_sub.pk, name.lower(), supplier.lower()))
                    if existing_mat is not None:
                        if existing_mat.is_deleted:
                            errors["duplicate"] = "Material is deleted in Recycle Bin. Restore it before importing."
                        else:
                            existing_material = existing_mat

        if not errors:
            if existing_material is not None:
                if existing_material.rate != parsed_rate or existing_material.unit != unit:
                    action = "update"
                    update_count += 1
                else:
                    action = "unchanged"
                    unchanged_count += 1
            else:
                action = "create"
                create_count += 1
        else:
            error_count += 1

        evaluated.append({
            "rowNumber": row_num,
            "category": category_name,
            "subcategory": subcategory_name,
            "name": name,
            "unit": unit,
            "supplier": supplier,
            "rate": str(parsed_rate) if parsed_rate is not None else ("" if raw_rate is None else str(raw_rate)),
            "parsedRate": parsed_rate,
            "action": action,
            "existingMaterialId": existing_material.pk if existing_material is not None else None,
            "existingRate": str(existing_material.rate) if existing_material is not None else None,
            "existingUnit": existing_material.unit if existing_material is not None else None,
            "willCreateCategory": will_create_category,
            "willCreateSubcategory": will_create_subcategory,
            "errors": errors,
            "isValid": not errors,
            "existingMaterialObj": existing_material,
        })

    return evaluated, {
        "totalRows": len(evaluated),
        "createCount": create_count,
        "updateCount": update_count,
        "unchangedCount": unchanged_count,
        "errorCount": error_count,
        "hasErrors": error_count > 0,
        "canConfirm": error_count == 0 and (create_count > 0 or update_count > 0 or unchanged_count > 0),
    }


def build_material_import_template(*, user, request=None):
    _enforce_any_material_permission(
        user,
        ("materials.view", "materials.create"),
        request=request,
        entity_id="import_template",
    )
    return build_materials_template_bytes()


def preview_material_import(*, user, uploaded_file, request=None):
    """Parse and validate an uploaded .xlsx file without writing to the database."""
    _enforce_any_material_permission(
        user,
        ("materials.create", "materials.update"),
        request=request,
        entity_id="import_preview",
    )
    raw_rows = parse_uploaded_materials_xlsx(uploaded_file)

    categories_by_key = {
        cat.name.strip().lower(): cat
        for cat in MaterialCategory.all_objects.all()
    }
    subcategories_by_key = {
        (sub.category_id, sub.name.strip().lower()): sub
        for sub in MaterialSubcategory.all_objects.select_related("category").all()
    }
    materials_by_key = {
        (mat.subcategory_id, mat.name.strip().lower(), (mat.supplier or "").strip().lower()): mat
        for mat in Material.all_objects.all()
    }

    evaluated, summary = _evaluate_import_rows(
        raw_rows,
        categories_by_key=categories_by_key,
        subcategories_by_key=subcategories_by_key,
        materials_by_key=materials_by_key,
    )
    preview_token = sign_preview_payload(user_id=user.pk, rows=raw_rows)

    public_rows = [
        {k: v for k, v in row.items() if k not in {"parsedRate", "existingMaterialObj"}}
        for row in evaluated
    ]
    return {
        "previewToken": preview_token,
        "expiresInSeconds": IMPORT_TOKEN_TTL_SECONDS,
        "rows": public_rows,
        "summary": {
            **summary,
            "canCreate": has_studio_permission(user, "materials.create"),
            "canUpdate": has_studio_permission(user, "materials.update"),
        },
    }


def confirm_material_import(*, user, preview_token, rate_overrides=None, request=None):
    """Validate preview token & manual rate overrides, then atomically persist import rows."""
    _enforce_any_material_permission(
        user,
        ("materials.create", "materials.update"),
        request=request,
        entity_id="import_confirm",
    )
    nonce, signed_rows = unsign_preview_payload(preview_token=preview_token, user_id=user.pk)
    valid_row_numbers = {row["rowNumber"] for row in signed_rows}
    overrides = _normalize_rate_overrides(rate_overrides, valid_row_numbers)

    if not acquire_nonce_lock(nonce):
        raise MaterialImportError(
            {"previewToken": ["Import confirmation is already in progress for this preview."]},
            status_code=409,
        )

    try:
        with transaction.atomic():
            categories_by_key = {
                cat.name.strip().lower(): cat
                for cat in _lock_queryset(MaterialCategory.all_objects.all())
            }
            subcategories_by_key = {
                (sub.category_id, sub.name.strip().lower()): sub
                for sub in _lock_queryset(MaterialSubcategory.all_objects.select_related("category").all())
            }
            materials_by_key = {
                (mat.subcategory_id, mat.name.strip().lower(), (mat.supplier or "").strip().lower()): mat
                for mat in _lock_queryset(Material.all_objects.all())
            }

            evaluated, summary = _evaluate_import_rows(
                signed_rows,
                categories_by_key=categories_by_key,
                subcategories_by_key=subcategories_by_key,
                materials_by_key=materials_by_key,
                rate_overrides=overrides,
            )

            if summary["hasErrors"]:
                row_errors = [
                    {"rowNumber": r["rowNumber"], "errors": r["errors"]}
                    for r in evaluated
                    if r["errors"]
                ]
                raise MaterialImportError(
                    {
                        "non_field_errors": ["Fix all row validation errors before confirming import."],
                        "rows": row_errors,
                    },
                    status_code=400,
                )

            requires_create = any(
                row["action"] == "create" or row["willCreateCategory"] or row["willCreateSubcategory"]
                for row in evaluated
            )
            requires_update = any(row["action"] == "update" for row in evaluated)

            if requires_create:
                enforce_permission(
                    user,
                    "materials.create",
                    request=request,
                    entity_type="Material",
                    entity_id="import_confirm",
                )
            if requires_update:
                enforce_permission(
                    user,
                    "materials.update",
                    request=request,
                    entity_type="Material",
                    entity_id="import_confirm",
                )

            categories_created = 0
            subcategories_created = 0
            materials_created = 0
            materials_updated = 0
            materials_unchanged = 0
            client_ip = get_client_ip(request)

            for row in evaluated:
                if row["action"] == "unchanged":
                    materials_unchanged += 1
                    continue

                cat_key = row["category"].lower()
                category = categories_by_key.get(cat_key)
                if category is None:
                    category = MaterialCategory.objects.create(name=row["category"])
                    categories_by_key[cat_key] = category
                    categories_created += 1
                    log_create(
                        user=user,
                        entity_type="MaterialCategory",
                        entity_id=category.pk,
                        new_value=_category_audit_dict(category),
                        ip_address=client_ip,
                    )

                sub_key = (category.pk, row["subcategory"].lower())
                subcategory = subcategories_by_key.get(sub_key)
                if subcategory is None:
                    subcategory = MaterialSubcategory.objects.create(
                        category=category,
                        name=row["subcategory"],
                    )
                    subcategories_by_key[sub_key] = subcategory
                    subcategories_created += 1
                    log_create(
                        user=user,
                        entity_type="MaterialSubcategory",
                        entity_id=subcategory.pk,
                        new_value=_subcategory_audit_dict(subcategory),
                        ip_address=client_ip,
                    )

                if row["action"] == "update":
                    existing_mat = row["existingMaterialObj"]
                    old_value = _material_audit_dict(existing_mat)
                    update_fields = ["updated_at"]
                    if existing_mat.rate != row["parsedRate"]:
                        existing_mat.rate = row["parsedRate"]
                        update_fields.append("rate")
                    if existing_mat.unit != row["unit"]:
                        existing_mat.unit = row["unit"]
                        update_fields.append("unit")

                    existing_mat.save(update_fields=update_fields)
                    materials_updated += 1
                    log_update(
                        user=user,
                        entity_type="Material",
                        entity_id=existing_mat.pk,
                        old_value=old_value,
                        new_value=_material_audit_dict(existing_mat),
                        ip_address=client_ip,
                    )
                elif row["action"] == "create":
                    created_mat = Material.objects.create(
                        subcategory=subcategory,
                        name=row["name"],
                        unit=row["unit"],
                        rate=row["parsedRate"],
                        supplier=row["supplier"],
                    )
                    materials_by_key[(subcategory.pk, row["name"].lower(), row["supplier"].lower())] = created_mat
                    materials_created += 1
                    log_create(
                        user=user,
                        entity_type="Material",
                        entity_id=created_mat.pk,
                        new_value=_material_audit_dict(created_mat),
                        ip_address=client_ip,
                    )

            transaction.on_commit(lambda: mark_nonce_consumed(nonce))

        return {
            "categoriesCreated": categories_created,
            "subcategoriesCreated": subcategories_created,
            "createdCount": materials_created,
            "updatedCount": materials_updated,
            "unchangedCount": materials_unchanged,
            "rejectedCount": 0,
            "totalProcessed": materials_created + materials_updated + materials_unchanged,
        }
    finally:
        release_nonce_lock(nonce)
