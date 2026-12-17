import logging
from decimal import Decimal

from django.db import connection, transaction
from django.utils import timezone

from apps.audit.services import get_client_ip, log_create, log_delete, log_update
from apps.core.permissions import enforce_permission
from apps.projects.models import Project
from apps.quotations.calculations import calculate_line_amount, calculate_version_totals
from apps.quotations.constants import LineItemSource, QuotationStatus
from apps.quotations.models import Quotation, QuotationLineItem, QuotationVersion
from apps.quotations.selectors import (
    _get_boq_item_for_quotation_instance,
    _get_current_quotation_version_instance,
)
from integrations.cloudinary.service import (
    CloudinaryDeleteError,
    CloudinaryNotConfiguredError,
    CloudinaryUploadError,
    delete_file,
    upload_pdf_buffer,
)
from integrations.reportlab.service import QuotationPdfError, generate_quotation_pdf

logger = logging.getLogger(__name__)


class QuotationNotFoundError(Exception):
    def __init__(self, message="Quotation not found."):
        self.message = message
        super().__init__(self.message)


class QuotationAlreadyActiveError(Exception):
    def __init__(self, message="Quotation is already active."):
        self.message = message
        super().__init__(self.message)


class QuotationNotDeletedError(Exception):
    def __init__(self, message="Cannot permanently delete an active quotation. Move it to the Recycle Bin first."):
        self.message = message
        super().__init__(self.message)


class QuotationPermanentDeleteBlockedError(Exception):
    def __init__(self, message="Quotation cannot be permanently deleted."):
        self.message = message
        super().__init__(self.message)


class QuotationVersionNotFoundError(Exception):
    def __init__(self, message="Quotation version not found."):
        self.message = message
        super().__init__(self.message)


class InvalidProjectError(Exception):
    def __init__(self, message="A valid active project is required."):
        self.message = message
        super().__init__(self.message)


class InvalidBoqItemError(Exception):
    def __init__(self, message="Selected BOQ item is invalid for this quotation project."):
        self.message = message
        super().__init__(self.message)


class FrozenVersionError(Exception):
    def __init__(self, message="This quotation version is frozen and cannot be modified."):
        self.message = message
        super().__init__(self.message)


class SupersededVersionError(Exception):
    def __init__(self, message="Superseded quotation versions cannot be modified."):
        self.message = message
        super().__init__(self.message)


class QuotationStatusLockedError(FrozenVersionError):
    def __init__(self, message=None, status_name=None):
        if message is None:
            if status_name:
                message = f"Quotations in '{status_name}' status cannot be modified."
            else:
                message = "Quotations in sent or approved status cannot be modified."
        self.message = message
        super().__init__(self.message)


class InvalidStatusTransitionError(Exception):
    def __init__(self, message="Invalid quotation status transition."):
        self.message = message
        super().__init__(self.message)


class QuotationPdfUploadError(Exception):
    def __init__(self, message="Quotation PDF upload failed."):
        self.message = message
        super().__init__(self.message)


ALLOWED_STATUS_TRANSITIONS = {
    QuotationStatus.DRAFT: {QuotationStatus.SENT, QuotationStatus.REJECTED},
    QuotationStatus.SENT: {QuotationStatus.APPROVED, "accepted", QuotationStatus.REJECTED, QuotationStatus.DRAFT},
    QuotationStatus.APPROVED: set(),
    "accepted": set(),
    QuotationStatus.REJECTED: {QuotationStatus.DRAFT},
}


def _lock_queryset(queryset):
    if connection.features.has_select_for_update:
        return queryset.select_for_update()
    return queryset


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


def _require_active_quotation(quotation, *, lock=False):
    if quotation is None or getattr(quotation, "pk", None) is None:
        raise QuotationNotFoundError("Quotation not found.")
    qs = Quotation.all_objects.select_related("project").filter(pk=quotation.pk)
    if lock:
        qs = _lock_queryset(qs)
    fresh_quotation = qs.first()
    if fresh_quotation is None or fresh_quotation.is_deleted:
        raise QuotationNotFoundError("Quotation not found.")
    if fresh_quotation.project is None or fresh_quotation.project.is_deleted:
        raise InvalidProjectError("Parent project is deleted or inactive.")
    return fresh_quotation


def _require_mutable_version(version, *, lock=False):
    if version is None or getattr(version, "pk", None) is None:
        raise QuotationVersionNotFoundError()
    qs = QuotationVersion.objects.select_related("quotation", "quotation__project").filter(pk=version.pk)
    if lock:
        qs = _lock_queryset(qs)
    fresh_version = qs.first()
    if fresh_version is None:
        raise QuotationVersionNotFoundError()
    _require_active_quotation(fresh_version.quotation, lock=lock)
    if fresh_version.is_superseded:
        raise SupersededVersionError()
    if fresh_version.is_frozen:
        raise FrozenVersionError()
    quote_status = str(getattr(fresh_version.quotation, "status", "") or "").lower()
    if quote_status in {QuotationStatus.SENT, QuotationStatus.APPROVED, "accepted"}:
        raise QuotationStatusLockedError(status_name=fresh_version.quotation.status)
    return fresh_version


def quotation_to_audit_dict(quotation):
    return {
        "id": quotation.pk,
        "project_id": quotation.project_id,
        "title": quotation.title,
        "status": quotation.status,
        "tax_rate": str(quotation.tax_rate),
        "valid_until": quotation.valid_until.isoformat() if quotation.valid_until else None,
        "is_deleted": quotation.is_deleted,
    }


def version_to_audit_dict(version):
    return {
        "id": version.pk,
        "quotation_id": version.quotation_id,
        "version_number": version.version_number,
        "revision_notes": version.revision_notes,
        "discount": str(version.discount),
        "subtotal": str(version.subtotal),
        "tax_amount": str(version.tax_amount),
        "grand_total": str(version.grand_total),
        "is_current": version.is_current,
        "is_superseded": version.is_superseded,
        "is_frozen": version.is_frozen,
        "pdf_secure_url": version.pdf_secure_url,
    }


def line_item_to_audit_dict(line_item):
    return {
        "id": line_item.pk,
        "version_id": line_item.version_id,
        "source": line_item.source,
        "boq_item_id": line_item.boq_item_id,
        "description": line_item.description,
        "quantity": str(line_item.quantity),
        "unit": line_item.unit,
        "rate": str(line_item.rate),
        "amount": str(line_item.amount),
    }


def _recalculate_unfrozen_version_totals(version):
    if version.is_superseded:
        raise SupersededVersionError()
    if version.is_frozen:
        raise FrozenVersionError()
    line_amounts = list(version.line_items.values_list("amount", flat=True))
    totals = calculate_version_totals(
        line_amounts=line_amounts,
        discount=version.discount,
        tax_rate=version.quotation.tax_rate,
    )
    version.subtotal = totals["subtotal"]
    version.tax_amount = totals["tax_amount"]
    version.grand_total = totals["grand_total"]
    version.save(update_fields=["subtotal", "tax_amount", "grand_total", "updated_at"])


def _create_quotation_impl(
    *,
    user,
    project,
    title,
    valid_until=None,
    tax_rate=Decimal("0.00"),
    discount=Decimal("0.00"),
    items=None,
    request=None,
):
    with transaction.atomic():
        fresh_project = _require_active_project(project, lock=True)
        quotation = Quotation.objects.create(
            project=fresh_project,
            title=title.strip(),
            valid_until=valid_until,
            tax_rate=tax_rate,
            status=QuotationStatus.DRAFT,
        )
        log_create(
            user=user,
            entity_type="Quotation",
            entity_id=quotation.pk,
            new_value=quotation_to_audit_dict(quotation),
            ip_address=get_client_ip(request),
        )

        if items is not None:
            version = QuotationVersion.objects.create(
                quotation=quotation,
                version_number=1,
                revision_notes="Initial draft",
                discount=discount,
                is_current=True,
                is_superseded=False,
                is_frozen=False,
            )
            log_create(
                user=user,
                entity_type="QuotationVersion",
                entity_id=version.pk,
                new_value=version_to_audit_dict(version),
                ip_address=get_client_ip(request),
            )

            for item_data in items:
                amount = Decimal(str(item_data["amount"]))
                line_item = QuotationLineItem.objects.create(
                    version=version,
                    source=LineItemSource.MANUAL,
                    boq_item=None,
                    description=item_data["description"].strip(),
                    quantity=Decimal("1.00"),
                    unit="item",
                    rate=amount,
                    amount=amount,
                )
                log_create(
                    user=user,
                    entity_type="QuotationLineItem",
                    entity_id=line_item.pk,
                    new_value=line_item_to_audit_dict(line_item),
                    ip_address=get_client_ip(request),
                )

            _recalculate_unfrozen_version_totals(version)

    return quotation


def create_quotation(
    *,
    user,
    project,
    title,
    valid_until=None,
    tax_rate=Decimal("0.00"),
    discount=Decimal("0.00"),
    items=None,
    request=None,
):
    enforce_permission(user, "quotations.create", request=request, entity_type="Quotation", entity_id=getattr(project, "pk", None))
    return _create_quotation_impl(
        user=user,
        project=project,
        title=title,
        valid_until=valid_until,
        tax_rate=tax_rate,
        discount=discount,
        items=items,
        request=request,
    )


def _update_quotation_impl(*, user, quotation, validated_data, request=None):
    with transaction.atomic():
        fresh_quotation = _require_active_quotation(quotation, lock=True)
        if not validated_data:
            return fresh_quotation

        data = dict(validated_data)
        for lifecycle_field in ("is_deleted", "deleted_at", "deleted_by", "deleted_by_id"):
            data.pop(lifecycle_field, None)

        if "project" in data or "project_id" in data:
            raw_project = data.pop("project") if "project" in data else None
            if "project_id" in data:
                raw_project_id = data.pop("project_id")
                if raw_project is None:
                    raw_project = Project(pk=raw_project_id) if raw_project_id else None
            target_project = _require_active_project(raw_project, lock=True)
            if target_project.pk != fresh_quotation.project_id:
                quote_status = str(fresh_quotation.status or "").lower()
                if quote_status in {QuotationStatus.SENT, QuotationStatus.APPROVED, "accepted"}:
                    raise QuotationStatusLockedError(status_name=fresh_quotation.status)
                if fresh_quotation.versions.filter(is_frozen=True).exists():
                    raise FrozenVersionError("Cannot change project on a quotation with frozen versions.")
                if (
                    QuotationLineItem.objects.filter(
                        version__quotation=fresh_quotation,
                        boq_item__isnull=False,
                    )
                    .exclude(boq_item__category__floor_area__boq__project_id=target_project.pk)
                    .exists()
                ):
                    raise InvalidBoqItemError(
                        "Cannot change quotation project while BOQ line items belong to a different project."
                    )
                data["project"] = target_project

        if "status" in data:
            new_status = data["status"]
            if new_status == "accepted":
                new_status = QuotationStatus.APPROVED
                data["status"] = new_status
            allowed = ALLOWED_STATUS_TRANSITIONS.get(fresh_quotation.status, set())
            if new_status not in allowed and new_status != fresh_quotation.status:
                raise InvalidStatusTransitionError()

        old_value = quotation_to_audit_dict(fresh_quotation)
        tax_rate_changed = False
        discount_provided = "discount" in data
        discount_value = data.pop("discount") if discount_provided else None
        update_fields = ["updated_at"]

        if "tax_rate" in data and data["tax_rate"] != fresh_quotation.tax_rate:
            tax_rate_changed = True

        current_version = _lock_queryset(fresh_quotation.versions.filter(is_current=True)).first()
        if discount_provided or tax_rate_changed:
            quote_status = str(fresh_quotation.status or "").lower()
            if quote_status in {QuotationStatus.SENT, QuotationStatus.APPROVED, "accepted"}:
                raise QuotationStatusLockedError(status_name=fresh_quotation.status)
            if current_version:
                _require_mutable_version(current_version, lock=True)

        for field, value in data.items():
            setattr(fresh_quotation, field, value)
            update_fields.append(field)

        if len(update_fields) > 1:
            fresh_quotation.save(update_fields=list(set(update_fields)))
            log_update(
                user=user,
                entity_type="Quotation",
                entity_id=fresh_quotation.pk,
                old_value=old_value,
                new_value=quotation_to_audit_dict(fresh_quotation),
                ip_address=get_client_ip(request),
            )

        if discount_provided and current_version:
            old_version_value = version_to_audit_dict(current_version)
            current_version.discount = discount_value
            current_version.save(update_fields=["discount", "updated_at"])
            _recalculate_unfrozen_version_totals(current_version)
            log_update(
                user=user,
                entity_type="QuotationVersion",
                entity_id=current_version.pk,
                old_value=old_version_value,
                new_value=version_to_audit_dict(current_version),
                ip_address=get_client_ip(request),
            )
        elif tax_rate_changed:
            for version in _lock_queryset(fresh_quotation.versions.filter(is_superseded=False, is_frozen=False)):
                _recalculate_unfrozen_version_totals(version)

    if quotation is not fresh_quotation:
        for attr in ("project", "title", "valid_until", "tax_rate", "status", "updated_at"):
            setattr(quotation, attr, getattr(fresh_quotation, attr))
    return fresh_quotation


def update_quotation(*, user, quotation, validated_data, request=None):
    enforce_permission(
        user,
        "quotations.update",
        request=request,
        entity_type="Quotation",
        entity_id=getattr(quotation, "pk", None),
    )
    return _update_quotation_impl(
        user=user,
        quotation=quotation,
        validated_data=validated_data,
        request=request,
    )


def update_quotation_status(*, user, quotation, status, request=None):
    enforce_permission(
        user,
        "quotations.update",
        request=request,
        entity_type="Quotation",
        entity_id=getattr(quotation, "pk", None),
    )
    return _update_quotation_impl(
        user=user,
        quotation=quotation,
        validated_data={"status": status},
        request=request,
    )


def soft_delete_quotation(*, user, quotation, request=None):
    enforce_permission(
        user,
        "quotations.delete",
        request=request,
        entity_type="Quotation",
        entity_id=getattr(quotation, "pk", None),
    )
    with transaction.atomic():
        fresh_quotation = _require_active_quotation(quotation, lock=True)
        old_value = quotation_to_audit_dict(fresh_quotation)
        fresh_quotation.is_deleted = True
        fresh_quotation.deleted_at = timezone.now()
        fresh_quotation.deleted_by = user
        fresh_quotation.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])
        log_delete(
            user=user,
            entity_type="Quotation",
            entity_id=fresh_quotation.pk,
            old_value=old_value,
            ip_address=get_client_ip(request),
        )
    if quotation is not fresh_quotation:
        for attr in ("is_deleted", "deleted_at", "deleted_by", "updated_at"):
            setattr(quotation, attr, getattr(fresh_quotation, attr))
    return fresh_quotation


def restore_quotation(*, user, quotation_id, request=None):
    enforce_permission(user, "quotations.restore", request=request, entity_type="Quotation", entity_id=quotation_id)
    try:
        quotation = Quotation.all_objects.select_related("project").get(pk=quotation_id)
    except Quotation.DoesNotExist as exc:
        raise QuotationNotFoundError() from exc

    if not quotation.is_deleted:
        raise QuotationAlreadyActiveError()

    if quotation.project.is_deleted:
        raise InvalidProjectError("Quotation cannot be restored while its project is deleted.")

    old_value = quotation_to_audit_dict(quotation)
    quotation.is_deleted = False
    quotation.deleted_at = None
    quotation.deleted_by = None

    with transaction.atomic():
        quotation.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])
        log_update(
            user=user,
            entity_type="Quotation",
            entity_id=quotation.pk,
            old_value=old_value,
            new_value=quotation_to_audit_dict(quotation),
            ip_address=get_client_ip(request),
        )

    return quotation


def permanent_delete_quotation(*, user, quotation_id, request=None):
    from apps.core.permissions import enforce_founder_only
    enforce_founder_only(
        user,
        request=request,
        entity_type="Quotation",
        entity_id=quotation_id,
    )
    try:
        quotation = Quotation.all_objects.select_related("project").prefetch_related("versions").get(pk=quotation_id)
    except Quotation.DoesNotExist as exc:
        raise QuotationNotFoundError() from exc

    if not quotation.is_deleted:
        raise QuotationNotDeletedError("Cannot permanently delete an active quotation. Move it to the Recycle Bin first.")

    quote_status = str(quotation.status or "").lower()
    if quote_status in {QuotationStatus.APPROVED, "accepted"}:
        raise QuotationPermanentDeleteBlockedError("Approved quotations cannot be permanently deleted.")

    versions = list(quotation.versions.all())
    if any(v.is_frozen for v in versions):
        raise QuotationPermanentDeleteBlockedError("Quotations with frozen versions cannot be permanently deleted.")

    for v in versions:
        if v.pdf_cloudinary_public_id:
            try:
                delete_file(public_id=v.pdf_cloudinary_public_id, resource_type=v.pdf_resource_type or "raw")
            except CloudinaryDeleteError as exc:
                raise QuotationPermanentDeleteBlockedError(
                    "Failed to delete remote PDF from cloud storage. Permanent deletion aborted."
                ) from exc
            except CloudinaryNotConfiguredError:
                pass

    old_value = quotation_to_audit_dict(quotation)
    old_value["permanent_deleted"] = True

    with transaction.atomic():
        QuotationLineItem.objects.filter(version__quotation=quotation).delete()
        QuotationVersion.objects.filter(quotation=quotation).delete()
        quotation.delete()

        log_delete(
            user=user,
            entity_type="Quotation",
            entity_id=quotation_id,
            old_value=old_value,
            ip_address=get_client_ip(request),
        )

    return True


def _create_quotation_version_impl(
    *,
    user,
    quotation,
    revision_notes="",
    discount=Decimal("0.00"),
    copy_from_current=False,
    request=None,
):
    with transaction.atomic():
        fresh_quotation = _require_active_quotation(quotation, lock=True)
        current = _get_current_quotation_version_instance(fresh_quotation.pk)
        next_number = (current.version_number + 1) if current else 1

        if fresh_quotation.status != QuotationStatus.DRAFT:
            old_quote_val = quotation_to_audit_dict(fresh_quotation)
            fresh_quotation.status = QuotationStatus.DRAFT
            fresh_quotation.save(update_fields=["status", "updated_at"])
            log_update(
                user=user,
                entity_type="Quotation",
                entity_id=fresh_quotation.pk,
                old_value=old_quote_val,
                new_value=quotation_to_audit_dict(fresh_quotation),
                ip_address=get_client_ip(request),
            )

        if current:
            old_current_value = version_to_audit_dict(current)
            current.is_current = False
            current.is_superseded = True
            current.save(update_fields=["is_current", "is_superseded", "updated_at"])
            log_update(
                user=user,
                entity_type="QuotationVersion",
                entity_id=current.pk,
                old_value=old_current_value,
                new_value=version_to_audit_dict(current),
                ip_address=get_client_ip(request),
            )

        version = QuotationVersion.objects.create(
            quotation=fresh_quotation,
            version_number=next_number,
            revision_notes=revision_notes.strip(),
            discount=discount,
            is_current=True,
            is_superseded=False,
            is_frozen=False,
        )
        log_create(
            user=user,
            entity_type="QuotationVersion",
            entity_id=version.pk,
            new_value=version_to_audit_dict(version),
            ip_address=get_client_ip(request),
        )

        if copy_from_current and current:
            for line in current.line_items.all():
                QuotationLineItem.objects.create(
                    version=version,
                    source=line.source,
                    boq_item=line.boq_item,
                    description=line.description,
                    quantity=line.quantity,
                    unit=line.unit,
                    rate=line.rate,
                    amount=line.amount,
                )
            _recalculate_unfrozen_version_totals(version)

    if quotation is not fresh_quotation:
        for attr in ("status", "updated_at"):
            setattr(quotation, attr, getattr(fresh_quotation, attr))
    return version


def create_quotation_version(
    *,
    user,
    quotation,
    revision_notes="",
    discount=Decimal("0.00"),
    copy_from_current=False,
    request=None,
):
    enforce_permission(
        user,
        "quotations.create",
        request=request,
        entity_type="QuotationVersion",
        entity_id=getattr(quotation, "pk", None),
    )
    return _create_quotation_version_impl(
        user=user,
        quotation=quotation,
        revision_notes=revision_notes,
        discount=discount,
        copy_from_current=copy_from_current,
        request=request,
    )


def _update_quotation_version_impl(*, user, version, validated_data, request=None):
    with transaction.atomic():
        fresh_version = _require_mutable_version(version, lock=True)
        if not validated_data:
            return fresh_version

        old_value = version_to_audit_dict(fresh_version)

        update_fields = ["updated_at"]
        recalculate = False

        if "discount" in validated_data:
            fresh_version.discount = validated_data["discount"]
            update_fields.append("discount")
            recalculate = True

        if "revision_notes" in validated_data:
            fresh_version.revision_notes = validated_data["revision_notes"].strip()
            update_fields.append("revision_notes")

        new_tax_rate = validated_data.get("tax_rate", None) if "tax_rate" in validated_data else None
        tax_rate_changed = new_tax_rate is not None and new_tax_rate != fresh_version.quotation.tax_rate
        if tax_rate_changed:
            recalculate = True

        if tax_rate_changed:
            fresh_version.quotation.tax_rate = new_tax_rate
            fresh_version.quotation.save(update_fields=["tax_rate", "updated_at"])

        fresh_version.save(update_fields=list(set(update_fields)))
        if recalculate:
            _recalculate_unfrozen_version_totals(fresh_version)

        log_update(
            user=user,
            entity_type="QuotationVersion",
            entity_id=fresh_version.pk,
            old_value=old_value,
            new_value=version_to_audit_dict(fresh_version),
            ip_address=get_client_ip(request),
        )
    if version is not fresh_version:
        for attr in ("discount", "revision_notes", "subtotal", "tax_amount", "grand_total", "updated_at"):
            setattr(version, attr, getattr(fresh_version, attr))
        if tax_rate_changed and getattr(version, "quotation", None) is not None:
            version.quotation.tax_rate = fresh_version.quotation.tax_rate
    return fresh_version


def update_quotation_version(*, user, version, validated_data, request=None):
    enforce_permission(
        user,
        "quotations.update",
        request=request,
        entity_type="QuotationVersion",
        entity_id=getattr(version, "pk", None),
    )
    return _update_quotation_version_impl(
        user=user,
        version=version,
        validated_data=validated_data,
        request=request,
    )


def update_quotation_version_discount(*, user, version, discount, request=None):
    enforce_permission(
        user,
        "quotations.update",
        request=request,
        entity_type="QuotationVersion",
        entity_id=getattr(version, "pk", None),
    )
    return _update_quotation_version_impl(
        user=user,
        version=version,
        validated_data={"discount": discount},
        request=request,
    )


def _create_line_item_record(*, user, version, source, boq_item, description, quantity, unit, rate, request):
    amount = calculate_line_amount(quantity=quantity, rate=rate)
    with transaction.atomic():
        line_item = QuotationLineItem.objects.create(
            version=version,
            source=source,
            boq_item=boq_item,
            description=description.strip(),
            quantity=quantity,
            unit=unit.strip(),
            rate=rate,
            amount=amount,
        )
        log_create(
            user=user,
            entity_type="QuotationLineItem",
            entity_id=line_item.pk,
            new_value=line_item_to_audit_dict(line_item),
            ip_address=get_client_ip(request),
        )
        _recalculate_unfrozen_version_totals(version)
    return line_item


def _add_boq_line_item_impl(*, user, version, boq_item_id, request=None):
    with transaction.atomic():
        fresh_version = _require_mutable_version(version, lock=True)
        boq_item = _get_boq_item_for_quotation_instance(
            project_id=fresh_version.quotation.project_id,
            boq_item_id=boq_item_id,
        )
        if boq_item is None:
            raise InvalidBoqItemError()

        return _create_line_item_record(
            user=user,
            version=fresh_version,
            source=LineItemSource.BOQ,
            boq_item=boq_item,
            description=boq_item.material.name,
            quantity=boq_item.quantity,
            unit=boq_item.unit,
            rate=boq_item.rate,
            request=request,
        )


def add_boq_line_item(*, user, version, boq_item_id, request=None):
    enforce_permission(
        user,
        "quotations.create",
        request=request,
        entity_type="QuotationLineItem",
        entity_id=getattr(version, "pk", None),
    )
    return _add_boq_line_item_impl(
        user=user,
        version=version,
        boq_item_id=boq_item_id,
        request=request,
    )


def add_manual_line_item(*, user, version, description, quantity, unit, rate, request=None):
    enforce_permission(
        user,
        "quotations.create",
        request=request,
        entity_type="QuotationLineItem",
        entity_id=getattr(version, "pk", None),
    )
    with transaction.atomic():
        fresh_version = _require_mutable_version(version, lock=True)
        return _create_line_item_record(
            user=user,
            version=fresh_version,
            source=LineItemSource.MANUAL,
            boq_item=None,
            description=description,
            quantity=quantity,
            unit=unit,
            rate=rate,
            request=request,
        )


def _add_boq_line_items_impl(*, user, version, boq_item_ids, request=None):
    line_items = []
    with transaction.atomic():
        _require_mutable_version(version, lock=True)
        for boq_item_id in boq_item_ids:
            line_items.append(
                _add_boq_line_item_impl(
                    user=user,
                    version=version,
                    boq_item_id=boq_item_id,
                    request=request,
                )
            )
    return line_items


def add_boq_line_items(*, user, version, boq_item_ids, request=None):
    enforce_permission(
        user,
        "quotations.create",
        request=request,
        entity_type="QuotationLineItem",
        entity_id=getattr(version, "pk", None),
    )
    return _add_boq_line_items_impl(
        user=user,
        version=version,
        boq_item_ids=boq_item_ids,
        request=request,
    )


def update_line_item(*, user, line_item, validated_data, request=None):
    enforce_permission(
        user,
        "quotations.update",
        request=request,
        entity_type="QuotationLineItem",
        entity_id=getattr(line_item, "pk", None),
    )
    if line_item is None or getattr(line_item, "pk", None) is None:
        raise QuotationNotFoundError("Quotation line item not found.")

    with transaction.atomic():
        fresh_item = (
            _lock_queryset(
                QuotationLineItem.objects.select_related("version", "version__quotation", "version__quotation__project")
                .filter(pk=line_item.pk)
            )
            .first()
        )
        if fresh_item is None:
            raise QuotationNotFoundError("Quotation line item not found.")
        _require_mutable_version(fresh_item.version, lock=True)
        old_value = line_item_to_audit_dict(fresh_item)

        quantity = validated_data.get("quantity", fresh_item.quantity)
        rate = validated_data.get("rate", fresh_item.rate)
        amount = calculate_line_amount(quantity=quantity, rate=rate)

        update_fields = ["amount", "updated_at"]

        if "description" in validated_data:
            fresh_item.description = validated_data["description"].strip()
            update_fields.append("description")

        if "quantity" in validated_data:
            fresh_item.quantity = quantity
            update_fields.append("quantity")

        if "unit" in validated_data:
            fresh_item.unit = validated_data["unit"].strip()
            update_fields.append("unit")

        if "rate" in validated_data:
            fresh_item.rate = rate
            update_fields.append("rate")

        fresh_item.amount = amount

        fresh_item.save(update_fields=list(set(update_fields)))
        log_update(
            user=user,
            entity_type="QuotationLineItem",
            entity_id=fresh_item.pk,
            old_value=old_value,
            new_value=line_item_to_audit_dict(fresh_item),
            ip_address=get_client_ip(request),
        )
        _recalculate_unfrozen_version_totals(fresh_item.version)

    if line_item is not fresh_item:
        for attr in ("description", "quantity", "unit", "rate", "amount", "updated_at"):
            setattr(line_item, attr, getattr(fresh_item, attr))
    return fresh_item


def delete_line_item(*, user, line_item, request=None):
    enforce_permission(
        user,
        "quotations.delete",
        request=request,
        entity_type="QuotationLineItem",
        entity_id=getattr(line_item, "pk", None),
    )
    if line_item is None or getattr(line_item, "pk", None) is None:
        raise QuotationNotFoundError("Quotation line item not found.")

    with transaction.atomic():
        fresh_item = (
            _lock_queryset(
                QuotationLineItem.objects.select_related("version", "version__quotation", "version__quotation__project")
                .filter(pk=line_item.pk)
            )
            .first()
        )
        if fresh_item is None:
            raise QuotationNotFoundError("Quotation line item not found.")
        fresh_version = _require_mutable_version(fresh_item.version, lock=True)
        old_value = line_item_to_audit_dict(fresh_item)

        log_delete(
            user=user,
            entity_type="QuotationLineItem",
            entity_id=fresh_item.pk,
            old_value=old_value,
            ip_address=get_client_ip(request),
        )
        fresh_item.delete()
        _recalculate_unfrozen_version_totals(fresh_version)

    return True


def _freeze_quotation_version_impl(*, user, version, request=None):
    """Private freeze helper invoked only after quotation create or freeze permission enforcement."""
    with transaction.atomic():
        fresh_version = _require_mutable_version(version, lock=True)
        if not fresh_version.line_items.exists():
            raise FrozenVersionError("At least one line item is required before freezing.")

        old_value = version_to_audit_dict(fresh_version)
        _recalculate_unfrozen_version_totals(fresh_version)
        fresh_version.is_frozen = True
        fresh_version.save(update_fields=["is_frozen", "subtotal", "tax_amount", "grand_total", "updated_at"])
        log_update(
            user=user,
            entity_type="QuotationVersion",
            entity_id=fresh_version.pk,
            old_value=old_value,
            new_value=version_to_audit_dict(fresh_version),
            ip_address=get_client_ip(request),
        )
    if version is not fresh_version:
        for attr in ("is_frozen", "subtotal", "tax_amount", "grand_total", "updated_at"):
            setattr(version, attr, getattr(fresh_version, attr))
    return fresh_version


def freeze_quotation_version(*, user, version, request=None):
    enforce_permission(
        user,
        "quotations.freeze",
        request=request,
        entity_type="QuotationVersion",
        entity_id=getattr(version, "pk", None),
    )
    return _freeze_quotation_version_impl(user=user, version=version, request=request)


def generate_quotation_version_pdf(*, user, version, request=None):
    enforce_permission(
        user,
        "quotations.generate_pdf",
        request=request,
        entity_type="QuotationVersion",
        entity_id=getattr(version, "pk", None),
    )
    if version is None or getattr(version, "pk", None) is None:
        raise QuotationVersionNotFoundError()
    fresh_version = (
        QuotationVersion.objects.select_related("quotation", "quotation__project")
        .filter(pk=version.pk)
        .first()
    )
    if fresh_version is None:
        raise QuotationVersionNotFoundError()
    _require_active_quotation(fresh_version.quotation)
    if not fresh_version.is_frozen:
        raise FrozenVersionError("Only frozen quotation versions can generate PDFs.")

    old_value = version_to_audit_dict(fresh_version)
    old_pdf_public_id = fresh_version.pdf_cloudinary_public_id
    old_pdf_resource_type = fresh_version.pdf_resource_type or "raw"
    line_items = list(fresh_version.line_items.all())

    try:
        pdf_buffer = generate_quotation_pdf(
            quotation=fresh_version.quotation,
            version=fresh_version,
            line_items=line_items,
        )
        upload_result = upload_pdf_buffer(
            buffer=pdf_buffer,
            filename=f"quotation-{fresh_version.quotation_id}-v{fresh_version.version_number}.pdf",
            folder=f"quotations/project_{fresh_version.quotation.project_id}",
        )
    except (QuotationPdfError, CloudinaryNotConfiguredError, CloudinaryUploadError) as exc:
        raise QuotationPdfUploadError(getattr(exc, "message", str(exc))) from exc

    new_public_id = upload_result["cloudinary_public_id"]
    new_resource_type = upload_result.get("resource_type") or "raw"
    new_delivery_type = upload_result.get("delivery_type", "upload")

    try:
        with transaction.atomic():
            fresh_version = (
                _lock_queryset(
                    QuotationVersion.objects.select_related("quotation", "quotation__project").filter(pk=version.pk)
                )
                .first()
            )
            if fresh_version is None:
                raise QuotationVersionNotFoundError()
            _require_active_quotation(fresh_version.quotation, lock=True)
            if not fresh_version.is_frozen:
                raise FrozenVersionError("Only frozen quotation versions can generate PDFs.")
            old_value = version_to_audit_dict(fresh_version)
            old_pdf_public_id = fresh_version.pdf_cloudinary_public_id
            old_pdf_resource_type = fresh_version.pdf_resource_type or "raw"
            fresh_version.pdf_cloudinary_public_id = new_public_id
            fresh_version.pdf_secure_url = upload_result["secure_url"]
            fresh_version.pdf_resource_type = new_resource_type
            fresh_version.save(
                update_fields=[
                    "pdf_cloudinary_public_id",
                    "pdf_secure_url",
                    "pdf_resource_type",
                    "updated_at",
                ]
            )
            log_update(
                user=user,
                entity_type="QuotationVersion",
                entity_id=fresh_version.pk,
                old_value=old_value,
                new_value=version_to_audit_dict(fresh_version),
                ip_address=get_client_ip(request),
            )
            if old_pdf_public_id and old_pdf_public_id != new_public_id:
                ver_id = fresh_version.pk

                def _cleanup_old_pdf():
                    try:
                        delete_file(
                            public_id=old_pdf_public_id,
                            resource_type=old_pdf_resource_type,
                            delivery_type="upload",
                            invalidate=True,
                        )
                    except Exception:
                        logger.warning(
                            "Old quotation PDF cleanup failed after commit (version_id=%s, old_public_id=%s).",
                            ver_id,
                            old_pdf_public_id,
                            exc_info=True,
                        )

                transaction.on_commit(_cleanup_old_pdf)
    except Exception:
        if new_public_id and new_public_id != old_pdf_public_id:
            try:
                delete_file(
                    public_id=new_public_id,
                    resource_type=new_resource_type,
                    delivery_type=new_delivery_type,
                    invalidate=True,
                )
            except Exception:
                logger.exception(
                    "Quotation PDF upload compensation failed for public_id=%s version_id=%s",
                    new_public_id,
                    version.pk,
                )
        raise

    if version is not fresh_version:
        for attr in (
            "pdf_cloudinary_public_id",
            "pdf_secure_url",
            "pdf_resource_type",
            "updated_at",
        ):
            setattr(version, attr, getattr(fresh_version, attr))
    return fresh_version


def create_quotation_with_boq_items(
    *,
    user,
    project,
    title,
    tax_rate,
    boq_item_ids,
    discount=Decimal("0.00"),
    revision_notes="",
    valid_until=None,
    request=None,
):
    enforce_permission(user, "quotations.create", request=request, entity_type="Quotation", entity_id=getattr(project, "pk", None))
    with transaction.atomic():
        quotation = _create_quotation_impl(
            user=user,
            project=project,
            title=title,
            valid_until=valid_until,
            tax_rate=tax_rate,
            request=request,
        )
        version = _create_quotation_version_impl(
            user=user,
            quotation=quotation,
            revision_notes=revision_notes,
            discount=discount,
            request=request,
        )
        _add_boq_line_items_impl(
            user=user,
            version=version,
            boq_item_ids=boq_item_ids,
            request=request,
        )
        version = _freeze_quotation_version_impl(user=user, version=version, request=request)
    return quotation, version
