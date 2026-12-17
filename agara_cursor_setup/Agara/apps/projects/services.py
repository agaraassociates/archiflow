from rest_framework.exceptions import PermissionDenied

from apps.core.permissions import (
    enforce_cofounder_restriction,
    enforce_founder_only,
    enforce_permission,
    has_active_client_profile,
    is_active_authenticated_user,
    log_cross_project_client_denial,
)
from apps.clients.models import Client
from apps.projects.models import Project


class ProjectNotFoundError(Exception):
    """Raised when an active Project record does not exist."""

    def __init__(self, message="Project not found."):
        self.message = message
        super().__init__(self.message)


class ProjectAlreadyActiveError(Exception):
    """Raised when attempting to restore a project that is not soft-deleted."""

    def __init__(self, message="Project is already active."):
        self.message = message
        super().__init__(self.message)


class InvalidClientError(Exception):
    """Raised when a Project references an invalid or deleted Client."""

    def __init__(self, message="A valid active client is required."):
        self.message = message
        super().__init__(self.message)


def _lock_queryset(queryset):
    """Apply select_for_update() inside an atomic block when supported by the DB backend."""
    from django.db import connections

    conn = connections[queryset.db]
    if conn.features.has_select_for_update and conn.in_atomic_block:
        return queryset.select_for_update()
    return queryset


def _require_active_project_in_tx(project_id, *, error_cls=None, message=None):
    """Reload and lock an active Project inside transaction.atomic()."""
    cls = error_cls or ProjectNotFoundError
    if not project_id:
        raise cls(message) if message else cls()
    project = _lock_queryset(Project.all_objects.filter(pk=project_id, is_deleted=False)).first()
    if project is None:
        raise cls(message) if message else cls()
    return project


class ProjectNotDeletedError(Exception):
    """Raised when attempting to permanently delete an active project."""

    def __init__(self, message="Cannot permanently delete an active project. Move it to Completed first."):
        self.message = message
        super().__init__(self.message)


class ProjectPermanentDeleteBlockedError(Exception):
    """Raised when attempting to permanently delete a project that still has related records."""

    def __init__(self, message="Cannot permanently delete project while related financial records, documents, or design assets exist."):
        self.message = message
        super().__init__(self.message)


def get_active_client_for_project(client_id):
    """Return an active client or raise InvalidClientError."""
    try:
        return Client.objects.get(pk=client_id)
    except Client.DoesNotExist as exc:
        raise InvalidClientError() from exc


def project_to_audit_dict(project):
    """Serialize Project fields for audit payloads."""
    return {
        "id": project.pk,
        "client_id": project.client_id,
        "name": project.name,
        "type": project.type,
        "status": project.status,
        "progress_percent": project.progress_percent,
        "construction_metadata": project.construction_metadata,
        "is_deleted": project.is_deleted,
    }


def create_project(*, user, validated_data, request=None):
    from django.db import transaction

    from apps.audit.services import get_client_ip, log_create
    from apps.clients.services import create_client

    enforce_permission(user, "projects.create", request=request, entity_type="Project")

    client_obj = validated_data.pop("client", None)
    new_client_data = validated_data.pop("_new_client_data", None)

    account_data = validated_data.pop("_account_data", None)
    for key in ["account", "password", "createAccount", "accountEmail"]:
        validated_data.pop(key, None)

    with transaction.atomic():
        if client_obj is not None:
            client = get_active_client_for_project(client_obj.pk)
        elif new_client_data:
            existing_client = Client.objects.filter(
                name__iexact=str(new_client_data.get("name", "")).strip()
            ).first()
            if existing_client is not None:
                client = existing_client
            else:
                client = create_client(
                    user=user,
                    validated_data=new_client_data,
                    request=request,
                )
        else:
            raise InvalidClientError()

        project = Project.objects.create(client=client, **validated_data)

        log_create(
            user=user,
            entity_type="Project",
            entity_id=project.pk,
            new_value=project_to_audit_dict(project),
            ip_address=get_client_ip(request),
        )

        if account_data:
            from apps.clients.services import create_client_account

            create_client_account(
                actor=user,
                client=client,
                validated_data=account_data,
                request=request,
            )

    return project


def update_project(*, user, project, validated_data, request=None):
    from django.db import transaction

    from apps.audit.services import get_client_ip, log_update

    project_id = getattr(project, "pk", None)
    enforce_permission(user, "projects.update", request=request, entity_type="Project", entity_id=project_id)

    if project is None or project_id is None:
        raise ProjectNotFoundError()

    data = dict(validated_data)
    for lifecycle_field in ("is_deleted", "deleted_at", "deleted_by", "deleted_by_id"):
        data.pop(lifecycle_field, None)

    with transaction.atomic():
        fresh_project = _lock_queryset(
            Project.all_objects.select_related("client").filter(pk=project_id)
        ).first()
        if fresh_project is None or fresh_project.is_deleted:
            raise ProjectNotFoundError()

        old_value = project_to_audit_dict(fresh_project)
        update_fields = ["updated_at"]

        if "client" in data:
            raw_client = data.pop("client")
            client_pk = getattr(raw_client, "pk", raw_client)
            fresh_project.client = get_active_client_for_project(client_pk)
            update_fields.append("client")

        for field, value in data.items():
            setattr(fresh_project, field, value)
            update_fields.append(field)

        deduped_fields = list(dict.fromkeys(update_fields))
        fresh_project.save(update_fields=deduped_fields)

        log_update(
            user=user,
            entity_type="Project",
            entity_id=fresh_project.pk,
            old_value=old_value,
            new_value=project_to_audit_dict(fresh_project),
            ip_address=get_client_ip(request),
        )

    if project is not fresh_project:
        for field in deduped_fields:
            setattr(project, field, getattr(fresh_project, field))

    return fresh_project


def soft_delete_project(*, user, project, request=None):
    project_id = getattr(project, "pk", None)
    enforce_permission(user, "projects.delete", request=request, entity_type="Project", entity_id=project_id)
    from django.db import transaction
    from django.utils import timezone

    from apps.audit.services import get_client_ip, log_delete

    if project is None or project_id is None:
        raise ProjectNotFoundError()

    with transaction.atomic():
        fresh_project = _lock_queryset(Project.all_objects.filter(pk=project_id)).first()
        if fresh_project is None or fresh_project.is_deleted:
            raise ProjectNotFoundError()

        old_value = project_to_audit_dict(fresh_project)

        fresh_project.is_deleted = True
        fresh_project.deleted_at = timezone.now()
        fresh_project.deleted_by = user
        fresh_project.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])

        log_delete(
            user=user,
            entity_type="Project",
            entity_id=fresh_project.pk,
            old_value=old_value,
            ip_address=get_client_ip(request),
        )

    if project is not fresh_project:
        for attr in ("is_deleted", "deleted_at", "deleted_by", "updated_at"):
            setattr(project, attr, getattr(fresh_project, attr))

    return fresh_project


def restore_project(*, user, project_id, request=None):
    enforce_permission(user, "projects.restore", request=request, entity_type="Project", entity_id=project_id)
    from django.db import transaction

    from apps.audit.services import get_client_ip, log_update

    try:
        project = Project.all_objects.select_related("client").get(pk=project_id)
    except Project.DoesNotExist as exc:
        raise ProjectNotFoundError() from exc

    if not project.is_deleted:
        raise ProjectAlreadyActiveError()

    if project.client.is_deleted:
        raise InvalidClientError("Project cannot be restored while its client is deleted.")

    old_value = project_to_audit_dict(project)

    project.is_deleted = False
    project.deleted_at = None
    project.deleted_by = None

    with transaction.atomic():
        project.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])

        log_update(
            user=user,
            entity_type="Project",
            entity_id=project.pk,
            old_value=old_value,
            new_value=project_to_audit_dict(project),
            ip_address=get_client_ip(request),
        )

    return project


def permanent_delete_project(*, user, project_id, request=None):
    """
    Permanently delete a soft-deleted project from the database.
    Rejects active projects and blocks deletion if any protected related records exist.
    """
    enforce_founder_only(user, request=request, entity_type="Project", entity_id=project_id)
    from django.db import transaction
    from apps.audit.services import get_client_ip, log_delete

    try:
        project = Project.all_objects.select_related("client").get(pk=project_id)
    except Project.DoesNotExist as exc:
        raise ProjectNotFoundError() from exc

    from apps.projects.constants import ProjectStatus

    if not (project.is_deleted or project.status == ProjectStatus.COMPLETED):
        raise ProjectNotDeletedError()

    from apps.projects.models import Invoice, Expense, Payment, ClientQuery, ProjectTask, SiteIssue, DailyLog
    from apps.documents.models import Document
    from apps.designs.models import Design
    from apps.calendar.models import CalendarEvent, ProjectMilestone
    from apps.calendar.services import (
        permanent_delete_calendar_event,
        permanent_delete_project_milestone,
    )
    from apps.boq.models import BOQ
    from apps.quotations.models import Quotation

    related_checks = [
        ("invoice", Invoice.all_objects.filter(project=project).exists()),
        ("expense", Expense.all_objects.filter(project=project).exists()),
        ("payment", Payment.all_objects.filter(project=project).exists()),
        ("document", Document.all_objects.filter(project=project).exists()),
        ("design", Design.all_objects.filter(project=project).exists()),
        ("calendar event", CalendarEvent.objects.filter(project=project).exists()),
        ("project milestone", ProjectMilestone.objects.filter(project=project).exists()),
        ("client query", ClientQuery.all_objects.filter(project=project).exists()),
        ("project task", ProjectTask.all_objects.filter(project=project).exists()),
        ("site issue", SiteIssue.all_objects.filter(project=project).exists()),
        ("daily log", DailyLog.all_objects.filter(project=project).exists()),
        ("BOQ", BOQ.all_objects.filter(project=project).exists()),
        ("quotation", Quotation.all_objects.filter(project=project).exists()),
    ]

    found_relations = [name for name, exists in related_checks if exists]
    if found_relations:
        raise ProjectPermanentDeleteBlockedError(
            f"Cannot permanently delete project. Related {', '.join(found_relations)} records exist."
        )

    old_value = project_to_audit_dict(project)
    old_value["permanent_deleted"] = True

    with transaction.atomic():
        # Clean up soft-deleted project milestones first (clearing linked calendar event references)
        for milestone in list(ProjectMilestone.all_objects.filter(project=project)):
            permanent_delete_project_milestone(user=user, milestone_id=milestone.pk, request=request)

        # Clean up soft-deleted calendar events
        for event in list(CalendarEvent.all_objects.filter(project=project)):
            permanent_delete_calendar_event(user=user, event_id=event.pk, request=request)

        project.delete()

        log_delete(
            user=user,
            entity_type="Project",
            entity_id=project_id,
            old_value=old_value,
            ip_address=get_client_ip(request),
        )

    return True






class CommentNotFoundError(Exception):

    """Raised when an active ClientQueryComment record does not exist or is inaccessible."""



    def __init__(self, message="Comment not found."):

        self.message = message

        super().__init__(self.message)





class CommentPermissionDeniedError(Exception):

    """Raised when a user attempts to edit or delete another user's comment."""



    def __init__(self, message="You do not have permission to modify this reply."):

        self.message = message

        super().__init__(self.message)


class QueryPermissionDeniedError(Exception):
    """Raised when a user attempts to edit or delete a query without authorization."""

    def __init__(self, message="You do not have permission to modify this query."):
        self.message = message
        super().__init__(self.message)


def update_query(*, user, query_id, subject=None, description=None, request=None):
    """
    Update an existing ClientQuery.
    - Only the original Client author can edit their query.
    - Validates query ownership on the backend.
    - Validates that query content (subject and/or description) is not empty.
    - Preserves unrelated query fields (project association, status, resolved_at, resolved_by, etc.).
    - Records an UPDATE audit log event.
    """
    from django.db import transaction
    from apps.accounts.models import UserRole
    from apps.audit.services import get_client_ip, log_update
    from apps.projects.selectors import get_query

    if not is_active_authenticated_user(user):
        raise PermissionDenied("Authentication is required to edit a query.")

    if getattr(user, "role", None) == UserRole.CLIENT:
        if not has_active_client_profile(user):
            raise PermissionDenied("Active client profile is required.")
        query = get_query(query_id, user=user)
        if query is None:
            raise QueryNotFoundError("Query not found.")
        if query.created_by_id != user.pk:
            raise QueryPermissionDeniedError("You are not permitted to edit another user's query.")
    else:
        enforce_permission(user, "queries.manage", request=request, entity_type="ClientQuery", entity_id=query_id)
        query = get_query(query_id, user=user)
        if query is None:
            raise QueryNotFoundError("Query not found.")
        raise QueryPermissionDeniedError("Only the original client author can edit this query.")

    old_value = {
        "id": query.pk,
        "project_id": query.project_id,
        "subject": query.subject,
        "description": query.description,
        "status": query.status,
    }

    updated_fields = ["updated_at"]

    if subject is not None:
        trimmed_subject = str(subject).strip()
        if not trimmed_subject:
            raise ValueError("Subject cannot be empty.")
        query.subject = trimmed_subject
        updated_fields.append("subject")

    if description is not None:
        trimmed_desc = str(description).strip()
        if not trimmed_desc:
            raise ValueError("Query content cannot be empty.")
        query.description = trimmed_desc
        updated_fields.append("description")

    if len(updated_fields) == 1:
        raise ValueError("No changes provided.")

    with transaction.atomic():
        query.save(update_fields=updated_fields)

        new_value = {
            "id": query.pk,
            "project_id": query.project_id,
            "subject": query.subject,
            "description": query.description,
            "status": query.status,
        }

        log_update(
            user=user,
            entity_type="ClientQuery",
            entity_id=query.pk,
            old_value=old_value,
            new_value=new_value,
            ip_address=get_client_ip(request),
        )

    return query


def delete_query(*, user, query_id, request=None):
    """
    Soft-delete an existing ClientQuery.
    - Only the original Client author can delete their query.
    - Sets is_deleted=True, deleted_at=timezone.now(), deleted_by=user.
    - Discussion comments and replies are preserved intact.
    - Records a DELETE audit log event.
    """
    from django.db import transaction
    from django.utils import timezone
    from apps.accounts.models import UserRole
    from apps.audit.services import get_client_ip, log_delete
    from apps.projects.selectors import get_query

    if not is_active_authenticated_user(user):
        raise PermissionDenied("Authentication is required to delete a query.")

    if getattr(user, "role", None) == UserRole.CLIENT:
        if not has_active_client_profile(user):
            raise PermissionDenied("Active client profile is required.")
        query = get_query(query_id, user=user)
        if query is None:
            raise QueryNotFoundError("Query not found.")
        if query.created_by_id != user.pk:
            raise QueryPermissionDeniedError("You are not permitted to delete another user's query.")
    else:
        enforce_permission(user, "queries.manage", request=request, entity_type="ClientQuery", entity_id=query_id)
        query = get_query(query_id, user=user)
        if query is None:
            raise QueryNotFoundError("Query not found.")
        raise QueryPermissionDeniedError("Only the original client author can delete this query.")

    old_value = {
        "id": query.pk,
        "project_id": query.project_id,
        "subject": query.subject,
        "status": query.status,
    }

    with transaction.atomic():
        query.is_deleted = True
        query.deleted_at = timezone.now()
        query.deleted_by = user
        query.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])

        log_delete(
            user=user,
            entity_type="ClientQuery",
            entity_id=query.pk,
            old_value=old_value,
            ip_address=get_client_ip(request),
        )

    return True


def _require_active_project_for_finance(project_id):
    """Return an active project from DB (locked when inside atomic) or raise ProjectNotFoundError."""
    if not project_id:
        raise ProjectNotFoundError()
    project = _lock_queryset(
        Project.all_objects.select_related("client").filter(pk=project_id, is_deleted=False)
    ).first()
    if project is None:
        raise ProjectNotFoundError()
    return project


class FinanceRecordNotFoundError(Exception):
    """Raised when an active finance record does not exist."""

    def __init__(self, message="Finance record not found."):
        self.message = message
        super().__init__(self.message)


class InvalidInvoiceError(Exception):
    """Raised when an invoice reference is invalid."""

    def __init__(self, message="A valid active invoice is required."):
        self.message = message
        super().__init__(self.message)


class CrossProjectInvoiceError(Exception):
    """Raised when a payment invoice belongs to a different project."""

    def __init__(self, message="Invoice must belong to the same project."):
        self.message = message
        super().__init__(self.message)


class InvoiceDeletionBlockedError(Exception):
    """Raised when an invoice cannot be soft-deleted because active payments exist."""

    def __init__(self, message="Invoice cannot be deleted while active payments exist."):
        self.message = message
        super().__init__(self.message)


class InvoiceAlreadyActiveError(Exception):
    """Raised when attempting to restore an invoice that is already active."""

    def __init__(self, message="Invoice is already active."):
        self.message = message
        super().__init__(self.message)


class ExpenseAlreadyActiveError(Exception):
    """Raised when attempting to restore an expense that is already active."""

    def __init__(self, message="Expense is already active."):
        self.message = message
        super().__init__(self.message)


class PaymentAlreadyActiveError(Exception):
    """Raised when attempting to restore a payment that is already active."""

    def __init__(self, message="Payment is already active."):
        self.message = message
        super().__init__(self.message)


class InvoiceNotDeletedError(Exception):
    """Raised when attempting to permanently delete an active invoice."""

    def __init__(self, message="Invoice is not deleted."):
        self.message = message
        super().__init__(self.message)


class ExpenseNotDeletedError(Exception):
    """Raised when attempting to permanently delete an active expense."""

    def __init__(self, message="Expense is not deleted."):
        self.message = message
        super().__init__(self.message)


class PaymentNotDeletedError(Exception):
    """Raised when attempting to permanently delete an active payment."""

    def __init__(self, message="Payment is not deleted."):
        self.message = message
        super().__init__(self.message)


class InvoicePermanentDeleteBlockedError(Exception):
    """Raised when an invoice cannot be permanently deleted because related payments exist."""

    def __init__(self, message="Cannot permanently delete invoice while linked payments exist."):
        self.message = message
        super().__init__(self.message)


class PaymentRestoreBlockedError(Exception):
    """Raised when a payment cannot be restored because its linked invoice is soft-deleted."""

    def __init__(self, message="Payment cannot be restored while its linked invoice is deleted."):
        self.message = message
        super().__init__(self.message)


class InvalidProjectError(Exception):
    """Raised when a project is invalid or soft-deleted."""

    def __init__(self, message="Invalid project."):
        self.message = message
        super().__init__(self.message)




def invoice_to_audit_dict(invoice):
    return {
        "id": invoice.pk,
        "project_id": invoice.project_id,
        "invoice_number": invoice.invoice_number,
        "amount": str(invoice.amount),
        "issued_date": invoice.issued_date.isoformat(),
        "due_date": invoice.due_date.isoformat(),
        "status": invoice.status,
        "notes": invoice.notes,
        "is_deleted": invoice.is_deleted,
    }


def expense_to_audit_dict(expense):
    return {
        "id": expense.pk,
        "project_id": expense.project_id,
        "category": expense.category,
        "description": expense.description,
        "amount": str(expense.amount),
        "expense_date": expense.expense_date.isoformat(),
        "notes": expense.notes,
        "is_deleted": expense.is_deleted,
    }


def payment_to_audit_dict(payment):
    return {
        "id": payment.pk,
        "project_id": payment.project_id,
        "invoice_id": payment.invoice_id,
        "amount": str(payment.amount),
        "payment_date": payment.payment_date.isoformat(),
        "reference": payment.reference,
        "notes": payment.notes,
        "is_deleted": payment.is_deleted,
    }


def _resolve_optional_invoice(*, project, invoice):
    from apps.projects.models import Invoice

    if invoice is None:
        return None
    inv_pk = getattr(invoice, "pk", None)
    if inv_pk is None:
        raise InvalidInvoiceError()
    fresh_invoice = _lock_queryset(
        Invoice.all_objects.select_related("project").filter(pk=inv_pk)
    ).first()
    if (
        fresh_invoice is None
        or fresh_invoice.is_deleted
        or fresh_invoice.project is None
        or fresh_invoice.project.is_deleted
    ):
        raise InvalidInvoiceError()
    if fresh_invoice.project_id != project.pk:
        raise CrossProjectInvoiceError()
    return fresh_invoice


def _require_active_finance_parent(record, *, validated_data=None):
    """Ensure a finance record and any updated project parent are active in DB (never trusting stale state)."""
    record_pk = getattr(record, "pk", None)
    if record is None or record_pk is None:
        raise FinanceRecordNotFoundError()

    fresh_record = _lock_queryset(
        record.__class__.all_objects.select_related("project").filter(pk=record_pk)
    ).first()
    if fresh_record is None:
        raise FinanceRecordNotFoundError()

    current_project = _require_active_project_for_finance(fresh_record.project_id)
    if fresh_record.is_deleted:
        raise FinanceRecordNotFoundError()

    target_project = current_project
    if validated_data:
        if "project" in validated_data:
            new_project = validated_data["project"]
            target_project = _require_active_project_for_finance(getattr(new_project, "pk", None))
        elif "project_id" in validated_data:
            target_project = _require_active_project_for_finance(validated_data["project_id"])

    return fresh_record, target_project


def create_invoice(*, user, project_id, validated_data, request=None):
    enforce_permission(user, "finance.create", legacy_cofounder_key="can_manage_finance", request=request, entity_type="Invoice")
    from django.db import transaction

    from apps.audit.services import get_client_ip, log_create
    from apps.projects.models import Invoice

    with transaction.atomic():
        project = _require_active_project_for_finance(project_id)
        invoice = Invoice.objects.create(project=project, **validated_data)

        log_create(
            user=user,
            entity_type="Invoice",
            entity_id=invoice.pk,
            new_value=invoice_to_audit_dict(invoice),
            ip_address=get_client_ip(request),
        )

    return invoice


def update_invoice(*, user, invoice, validated_data, request=None):
    inv_pk = getattr(invoice, "pk", None)
    enforce_permission(user, "finance.update", legacy_cofounder_key="can_manage_finance", request=request, entity_type="Invoice", entity_id=inv_pk)
    from django.db import transaction

    from apps.audit.services import get_client_ip, log_update
    from apps.projects.models import Invoice

    if invoice is None or inv_pk is None:
        raise FinanceRecordNotFoundError()

    data = dict(validated_data)
    for lifecycle_field in ("is_deleted", "deleted_at", "deleted_by", "deleted_by_id"):
        data.pop(lifecycle_field, None)

    with transaction.atomic():
        fresh_invoice = _lock_queryset(
            Invoice.all_objects.select_related("project").filter(pk=inv_pk)
        ).first()
        if fresh_invoice is None:
            raise FinanceRecordNotFoundError()
        _require_active_project_for_finance(fresh_invoice.project_id)

        if "project" in data:
            target_project = _require_active_project_for_finance(getattr(data["project"], "pk", None))
            data["project"] = target_project
        elif "project_id" in data:
            target_project = _require_active_project_for_finance(data.pop("project_id"))
            data["project"] = target_project
        else:
            target_project = fresh_invoice.project

        if fresh_invoice.is_deleted:
            raise FinanceRecordNotFoundError()

        if (
            target_project.pk != fresh_invoice.project_id
            and fresh_invoice.payments.filter(is_deleted=False).exclude(project_id=target_project.pk).exists()
        ):
            raise CrossProjectInvoiceError(
                "Cannot reassign invoice project while active payments belong to its current project."
            )

        old_value = invoice_to_audit_dict(fresh_invoice)
        update_fields = ["updated_at"]

        for field, value in data.items():
            setattr(fresh_invoice, field, value)
            update_fields.append(field)

        deduped_fields = list(dict.fromkeys(update_fields))
        fresh_invoice.save(update_fields=deduped_fields)

        log_update(
            user=user,
            entity_type="Invoice",
            entity_id=fresh_invoice.pk,
            old_value=old_value,
            new_value=invoice_to_audit_dict(fresh_invoice),
            ip_address=get_client_ip(request),
        )

    if invoice is not fresh_invoice:
        for field in deduped_fields:
            setattr(invoice, field, getattr(fresh_invoice, field))

    return fresh_invoice


def soft_delete_invoice(*, user, invoice, request=None):
    inv_pk = getattr(invoice, "pk", None)
    enforce_permission(user, "finance.delete", request=request, entity_type="Invoice", entity_id=inv_pk)
    from django.db import transaction
    from django.utils import timezone

    from apps.audit.services import get_client_ip, log_delete
    from apps.projects.models import Invoice

    if invoice is None or inv_pk is None:
        raise FinanceRecordNotFoundError()

    with transaction.atomic():
        fresh_invoice = _lock_queryset(
            Invoice.all_objects.select_related("project").filter(pk=inv_pk)
        ).first()
        if fresh_invoice is None:
            raise FinanceRecordNotFoundError()
        _require_active_project_for_finance(fresh_invoice.project_id)
        if fresh_invoice.is_deleted:
            raise FinanceRecordNotFoundError()

        if fresh_invoice.payments.filter(is_deleted=False).exists():
            raise InvoiceDeletionBlockedError()

        old_value = invoice_to_audit_dict(fresh_invoice)

        fresh_invoice.is_deleted = True
        fresh_invoice.deleted_at = timezone.now()
        fresh_invoice.deleted_by = user
        fresh_invoice.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])

        log_delete(
            user=user,
            entity_type="Invoice",
            entity_id=fresh_invoice.pk,
            old_value=old_value,
            ip_address=get_client_ip(request),
        )

    if invoice is not fresh_invoice:
        for attr in ("is_deleted", "deleted_at", "deleted_by", "updated_at"):
            setattr(invoice, attr, getattr(fresh_invoice, attr))

    return fresh_invoice


def create_expense(*, user, project_id, validated_data, request=None):
    enforce_permission(user, "finance.create", legacy_cofounder_key="can_manage_finance", request=request, entity_type="Expense")
    from django.db import transaction

    from apps.audit.services import get_client_ip, log_create
    from apps.projects.models import Expense

    with transaction.atomic():
        project = _require_active_project_for_finance(project_id)
        expense = Expense.objects.create(project=project, **validated_data)

        log_create(
            user=user,
            entity_type="Expense",
            entity_id=expense.pk,
            new_value=expense_to_audit_dict(expense),
            ip_address=get_client_ip(request),
        )

    return expense


def update_expense(*, user, expense, validated_data, request=None):
    exp_pk = getattr(expense, "pk", None)
    enforce_permission(user, "finance.update", legacy_cofounder_key="can_manage_finance", request=request, entity_type="Expense", entity_id=exp_pk)
    from django.db import transaction

    from apps.audit.services import get_client_ip, log_update
    from apps.projects.models import Expense

    if expense is None or exp_pk is None:
        raise FinanceRecordNotFoundError()

    data = dict(validated_data)
    for lifecycle_field in ("is_deleted", "deleted_at", "deleted_by", "deleted_by_id"):
        data.pop(lifecycle_field, None)

    with transaction.atomic():
        fresh_expense = _lock_queryset(
            Expense.all_objects.select_related("project").filter(pk=exp_pk)
        ).first()
        if fresh_expense is None:
            raise FinanceRecordNotFoundError()
        _require_active_project_for_finance(fresh_expense.project_id)

        if "project" in data:
            data["project"] = _require_active_project_for_finance(getattr(data["project"], "pk", None))
        elif "project_id" in data:
            data["project"] = _require_active_project_for_finance(data.pop("project_id"))

        if fresh_expense.is_deleted:
            raise FinanceRecordNotFoundError()

        old_value = expense_to_audit_dict(fresh_expense)
        update_fields = ["updated_at"]

        for field, value in data.items():
            setattr(fresh_expense, field, value)
            update_fields.append(field)

        deduped_fields = list(dict.fromkeys(update_fields))
        fresh_expense.save(update_fields=deduped_fields)

        log_update(
            user=user,
            entity_type="Expense",
            entity_id=fresh_expense.pk,
            old_value=old_value,
            new_value=expense_to_audit_dict(fresh_expense),
            ip_address=get_client_ip(request),
        )

    if expense is not fresh_expense:
        for field in deduped_fields:
            setattr(expense, field, getattr(fresh_expense, field))

    return fresh_expense


def soft_delete_expense(*, user, expense, request=None):
    exp_pk = getattr(expense, "pk", None)
    enforce_permission(user, "finance.delete", request=request, entity_type="Expense", entity_id=exp_pk)
    from django.db import transaction
    from django.utils import timezone

    from apps.audit.services import get_client_ip, log_delete
    from apps.projects.models import Expense

    if expense is None or exp_pk is None:
        raise FinanceRecordNotFoundError()

    with transaction.atomic():
        fresh_expense = _lock_queryset(
            Expense.all_objects.select_related("project").filter(pk=exp_pk)
        ).first()
        if fresh_expense is None:
            raise FinanceRecordNotFoundError()
        _require_active_project_for_finance(fresh_expense.project_id)
        if fresh_expense.is_deleted:
            raise FinanceRecordNotFoundError()

        old_value = expense_to_audit_dict(fresh_expense)

        fresh_expense.is_deleted = True
        fresh_expense.deleted_at = timezone.now()
        fresh_expense.deleted_by = user
        fresh_expense.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])

        log_delete(
            user=user,
            entity_type="Expense",
            entity_id=fresh_expense.pk,
            old_value=old_value,
            ip_address=get_client_ip(request),
        )

    if expense is not fresh_expense:
        for attr in ("is_deleted", "deleted_at", "deleted_by", "updated_at"):
            setattr(expense, attr, getattr(fresh_expense, attr))

    return fresh_expense


def create_payment(*, user, project_id, validated_data, request=None):
    enforce_permission(user, "finance.create", legacy_cofounder_key="can_manage_finance", request=request, entity_type="Payment")
    from django.db import transaction

    from apps.audit.services import get_client_ip, log_create
    from apps.projects.models import Invoice, Payment

    data = dict(validated_data)
    raw_invoice = data.pop("invoice", None)
    has_invoice_id = "invoice_id" in data and raw_invoice is None
    raw_invoice_id = data.pop("invoice_id", None) if "invoice_id" in data else None

    with transaction.atomic():
        project = _require_active_project_for_finance(project_id)
        if raw_invoice is not None:
            invoice = _resolve_optional_invoice(project=project, invoice=raw_invoice)
        elif has_invoice_id and raw_invoice_id is not None:
            inv_obj = _lock_queryset(Invoice.all_objects.select_related("project").filter(pk=raw_invoice_id)).first()
            if inv_obj is None:
                raise InvalidInvoiceError()
            invoice = _resolve_optional_invoice(project=project, invoice=inv_obj)
        else:
            invoice = None

        payment = Payment.objects.create(project=project, invoice=invoice, **data)

        log_create(
            user=user,
            entity_type="Payment",
            entity_id=payment.pk,
            new_value=payment_to_audit_dict(payment),
            ip_address=get_client_ip(request),
        )

    return payment


def update_payment(*, user, payment, validated_data, request=None):
    pmt_pk = getattr(payment, "pk", None)
    enforce_permission(user, "finance.update", legacy_cofounder_key="can_manage_finance", request=request, entity_type="Payment", entity_id=pmt_pk)
    from django.db import transaction

    from apps.audit.services import get_client_ip, log_update
    from apps.projects.models import Invoice, Payment

    if payment is None or pmt_pk is None:
        raise FinanceRecordNotFoundError()

    data = dict(validated_data)
    for lifecycle_field in ("is_deleted", "deleted_at", "deleted_by", "deleted_by_id"):
        data.pop(lifecycle_field, None)

    with transaction.atomic():
        fresh_payment = _lock_queryset(
            Payment.all_objects.select_related("project", "invoice", "invoice__project").filter(pk=pmt_pk)
        ).first()
        if fresh_payment is None:
            raise FinanceRecordNotFoundError()

        _require_active_project_for_finance(fresh_payment.project_id)

        if fresh_payment.is_deleted:
            raise FinanceRecordNotFoundError()

        if "project" in data:
            target_project = _require_active_project_for_finance(getattr(data["project"], "pk", None))
            data["project"] = target_project
        elif "project_id" in data:
            target_project = _require_active_project_for_finance(data.pop("project_id"))
            data["project"] = target_project
        else:
            target_project = fresh_payment.project

        if "invoice" in data:
            raw_invoice = data.pop("invoice")
            data["invoice"] = _resolve_optional_invoice(project=target_project, invoice=raw_invoice)
        elif "invoice_id" in data:
            raw_invoice_id = data.pop("invoice_id")
            if raw_invoice_id is None:
                data["invoice"] = None
            else:
                inv_obj = _lock_queryset(Invoice.all_objects.select_related("project").filter(pk=raw_invoice_id)).first()
                if inv_obj is None:
                    raise InvalidInvoiceError()
                data["invoice"] = _resolve_optional_invoice(project=target_project, invoice=inv_obj)
        elif fresh_payment.invoice_id is not None:
            existing_inv = _lock_queryset(
                Invoice.all_objects.select_related("project").filter(pk=fresh_payment.invoice_id)
            ).first()
            if existing_inv is None or existing_inv.project is None or existing_inv.project.is_deleted:
                raise ProjectNotFoundError()
            if existing_inv.is_deleted:
                raise InvalidInvoiceError()
            if existing_inv.project_id != target_project.pk:
                raise CrossProjectInvoiceError()

        old_value = payment_to_audit_dict(fresh_payment)
        update_fields = ["updated_at"]

        for field, value in data.items():
            setattr(fresh_payment, field, value)
            update_fields.append(field)

        deduped_fields = list(dict.fromkeys(update_fields))
        fresh_payment.save(update_fields=deduped_fields)

        log_update(
            user=user,
            entity_type="Payment",
            entity_id=fresh_payment.pk,
            old_value=old_value,
            new_value=payment_to_audit_dict(fresh_payment),
            ip_address=get_client_ip(request),
        )

    if payment is not fresh_payment:
        for field in deduped_fields:
            setattr(payment, field, getattr(fresh_payment, field))

    return fresh_payment


def soft_delete_payment(*, user, payment, request=None):
    pmt_pk = getattr(payment, "pk", None)
    enforce_permission(user, "finance.delete", request=request, entity_type="Payment", entity_id=pmt_pk)
    from django.db import transaction
    from django.utils import timezone

    from apps.audit.services import get_client_ip, log_delete
    from apps.projects.models import Invoice, Payment

    if payment is None or pmt_pk is None:
        raise FinanceRecordNotFoundError()

    with transaction.atomic():
        fresh_payment = _lock_queryset(
            Payment.all_objects.select_related("project", "invoice", "invoice__project").filter(pk=pmt_pk)
        ).first()
        if fresh_payment is None:
            raise FinanceRecordNotFoundError()

        _require_active_project_for_finance(fresh_payment.project_id)
        if fresh_payment.invoice_id is not None:
            existing_inv = _lock_queryset(
                Invoice.all_objects.select_related("project").filter(pk=fresh_payment.invoice_id)
            ).first()
            if existing_inv is None or existing_inv.project is None or existing_inv.project.is_deleted:
                raise ProjectNotFoundError()

        if fresh_payment.is_deleted:
            raise FinanceRecordNotFoundError()

        old_value = payment_to_audit_dict(fresh_payment)

        fresh_payment.is_deleted = True
        fresh_payment.deleted_at = timezone.now()
        fresh_payment.deleted_by = user
        fresh_payment.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])

        log_delete(
            user=user,
            entity_type="Payment",
            entity_id=fresh_payment.pk,
            old_value=old_value,
            ip_address=get_client_ip(request),
        )

    if payment is not fresh_payment:
        for attr in ("is_deleted", "deleted_at", "deleted_by", "updated_at"):
            setattr(payment, attr, getattr(fresh_payment, attr))

    return fresh_payment


def update_project_progress(*, user, project, progress_percent, request=None):
    """Update a project's manually managed progress percentage."""
    from django.db import transaction

    from apps.audit.services import get_client_ip, log_update

    project_id = getattr(project, "pk", None)
    enforce_permission(
        user,
        "site_progress.manage",
        request=request,
        entity_type="Project",
        entity_id=project_id,
    )

    if project is None or project_id is None:
        raise ProjectNotFoundError()

    with transaction.atomic():
        fresh_project = _lock_queryset(Project.all_objects.filter(pk=project_id)).first()
        if fresh_project is None or fresh_project.is_deleted:
            raise ProjectNotFoundError()

        old_value = {
            "project_id": fresh_project.pk,
            "progress_percent": fresh_project.progress_percent,
        }
        fresh_project.progress_percent = progress_percent
        fresh_project.save(update_fields=["progress_percent", "updated_at"])

        log_update(
            user=user,
            entity_type="Project",
            entity_id=fresh_project.pk,
            old_value=old_value,
            new_value={
                "project_id": fresh_project.pk,
                "progress_percent": fresh_project.progress_percent,
            },
            ip_address=get_client_ip(request),
        )

    if project is not fresh_project:
        project.progress_percent = fresh_project.progress_percent
        project.updated_at = fresh_project.updated_at

    return fresh_project


def restore_invoice(*, user, invoice_id, request=None):
    enforce_permission(user, "finance.restore", request=request, entity_type="Invoice", entity_id=invoice_id)
    from django.db import transaction
    from apps.audit.services import get_client_ip, log_update
    from apps.projects.models import Invoice

    try:
        invoice = Invoice.all_objects.select_related("project").get(pk=invoice_id)
    except Invoice.DoesNotExist as exc:
        raise FinanceRecordNotFoundError("Invoice not found.") from exc

    if not invoice.is_deleted:
        raise InvoiceAlreadyActiveError("Invoice is already active.")

    if invoice.project.is_deleted:
        raise InvalidProjectError("Invoice cannot be restored while its project is deleted.")

    old_value = invoice_to_audit_dict(invoice)

    invoice.is_deleted = False
    invoice.deleted_at = None
    invoice.deleted_by = None

    with transaction.atomic():
        invoice.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])

        log_update(
            user=user,
            entity_type="Invoice",
            entity_id=invoice.pk,
            old_value=old_value,
            new_value=invoice_to_audit_dict(invoice),
            ip_address=get_client_ip(request),
        )

    return invoice


def restore_expense(*, user, expense_id, request=None):
    enforce_permission(user, "finance.restore", request=request, entity_type="Expense", entity_id=expense_id)
    from django.db import transaction
    from apps.audit.services import get_client_ip, log_update
    from apps.projects.models import Expense

    try:
        expense = Expense.all_objects.select_related("project").get(pk=expense_id)
    except Expense.DoesNotExist as exc:
        raise FinanceRecordNotFoundError("Expense not found.") from exc

    if not expense.is_deleted:
        raise ExpenseAlreadyActiveError("Expense is already active.")

    if expense.project.is_deleted:
        raise InvalidProjectError("Expense cannot be restored while its project is deleted.")

    old_value = expense_to_audit_dict(expense)

    expense.is_deleted = False
    expense.deleted_at = None
    expense.deleted_by = None

    with transaction.atomic():
        expense.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])

        log_update(
            user=user,
            entity_type="Expense",
            entity_id=expense.pk,
            old_value=old_value,
            new_value=expense_to_audit_dict(expense),
            ip_address=get_client_ip(request),
        )

    return expense


def restore_payment(*, user, payment_id, request=None):
    enforce_permission(user, "finance.restore", request=request, entity_type="Payment", entity_id=payment_id)
    from django.db import transaction
    from apps.audit.services import get_client_ip, log_update
    from apps.projects.models import Payment

    try:
        payment = Payment.all_objects.select_related("project", "invoice").get(pk=payment_id)
    except Payment.DoesNotExist as exc:
        raise FinanceRecordNotFoundError("Payment not found.") from exc

    if not payment.is_deleted:
        raise PaymentAlreadyActiveError("Payment is already active.")

    if payment.project.is_deleted:
        raise InvalidProjectError("Payment cannot be restored while its project is deleted.")

    if payment.invoice is not None and payment.invoice.is_deleted:
        raise PaymentRestoreBlockedError("Payment cannot be restored while its linked invoice is deleted.")

    old_value = payment_to_audit_dict(payment)

    payment.is_deleted = False
    payment.deleted_at = None
    payment.deleted_by = None

    with transaction.atomic():
        payment.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])

        log_update(
            user=user,
            entity_type="Payment",
            entity_id=payment.pk,
            old_value=old_value,
            new_value=payment_to_audit_dict(payment),
            ip_address=get_client_ip(request),
        )

    return payment


def permanent_delete_invoice(*, user, invoice_id, request=None):
    enforce_founder_only(user, request=request, entity_type="Invoice", entity_id=invoice_id)
    from django.db import transaction
    from apps.audit.services import get_client_ip, log_delete
    from apps.projects.models import Invoice, Payment

    try:
        invoice = Invoice.all_objects.select_related("project").get(pk=invoice_id)
    except Invoice.DoesNotExist as exc:
        raise FinanceRecordNotFoundError("Invoice not found.") from exc

    if not invoice.is_deleted:
        raise InvoiceNotDeletedError("Invoice is not deleted.")

    if Payment.all_objects.filter(invoice=invoice).exists():
        raise InvoicePermanentDeleteBlockedError(
            "Cannot permanently delete invoice while linked payments exist."
        )

    old_value = invoice_to_audit_dict(invoice)
    old_value["permanent_deleted"] = True

    with transaction.atomic():
        invoice.delete()

        log_delete(
            user=user,
            entity_type="Invoice",
            entity_id=invoice_id,
            old_value=old_value,
            ip_address=get_client_ip(request),
        )

    return True


def permanent_delete_expense(*, user, expense_id, request=None):
    enforce_founder_only(user, request=request, entity_type="Expense", entity_id=expense_id)
    from django.db import transaction
    from apps.audit.services import get_client_ip, log_delete
    from apps.projects.models import Expense

    try:
        expense = Expense.all_objects.select_related("project").get(pk=expense_id)
    except Expense.DoesNotExist as exc:
        raise FinanceRecordNotFoundError("Expense not found.") from exc

    if not expense.is_deleted:
        raise ExpenseNotDeletedError("Expense is not deleted.")

    old_value = expense_to_audit_dict(expense)
    old_value["permanent_deleted"] = True

    with transaction.atomic():
        expense.delete()

        log_delete(
            user=user,
            entity_type="Expense",
            entity_id=expense_id,
            old_value=old_value,
            ip_address=get_client_ip(request),
        )

    return True


def permanent_delete_payment(*, user, payment_id, request=None):
    enforce_founder_only(user, request=request, entity_type="Payment", entity_id=payment_id)
    from django.db import transaction
    from apps.audit.services import get_client_ip, log_delete
    from apps.projects.models import Payment

    try:
        payment = Payment.all_objects.select_related("project").get(pk=payment_id)
    except Payment.DoesNotExist as exc:
        raise FinanceRecordNotFoundError("Payment not found.") from exc

    if not payment.is_deleted:
        raise PaymentNotDeletedError("Payment is not deleted.")

    old_value = payment_to_audit_dict(payment)
    old_value["permanent_deleted"] = True

    with transaction.atomic():
        payment.delete()

        log_delete(
            user=user,
            entity_type="Payment",
            entity_id=payment_id,
            old_value=old_value,
            ip_address=get_client_ip(request),
        )

    return True





class QueryNotFoundError(Exception):
    """Raised when an active ClientQuery record does not exist or is inaccessible."""

    def __init__(self, message="Query not found."):
        self.message = message
        super().__init__(self.message)


class InactiveProjectQueryError(Exception):
    """Raised when a client attempts to raise a query for an inactive project."""

    def __init__(self, message="Queries can only be raised for active projects."):
        self.message = message
        super().__init__(self.message)


class InvalidQueryStatusTransitionError(Exception):
    """Raised when an invalid query status transition is attempted."""

    def __init__(self, message="Invalid query status transition."):
        self.message = message
        super().__init__(self.message)


class InternalCommentForbiddenError(Exception):
    """Raised when a client attempts to create an internal comment."""

    def __init__(self, message="Client accounts cannot create internal comments."):
        self.message = message
        super().__init__(self.message)


def create_query(*, user, project_id, subject, description, request=None):
    """
    Create a new ClientQuery on an authorized project.
    Clients can only create queries on their own active projects.
    Authorized staff (`queries.manage`) can create queries on any non-deleted project.
    """
    from django.db import transaction
    from apps.accounts.models import UserRole
    from apps.audit.services import get_client_ip, log_create
    from apps.projects.constants import QueryStatus
    from apps.projects.models import ClientQuery

    if not is_active_authenticated_user(user):
        raise PermissionDenied("Authentication is required to create a query.")

    is_client = getattr(user, "role", None) == UserRole.CLIENT
    if is_client:
        if not has_active_client_profile(user):
            raise PermissionDenied("Active client profile is required.")
    else:
        enforce_permission(user, "queries.manage", request=request, entity_type="ClientQuery", entity_id=project_id)

    with transaction.atomic():
        project = _lock_queryset(
            Project.objects.select_related("client").filter(pk=project_id)
        ).first()
        if project is None:
            raise ProjectNotFoundError("Project not found.")
        if is_client:
            if project.client_id != user.client_id:
                log_cross_project_client_denial(user, entity_type="Project", entity_id=project_id)
                raise PermissionDenied("You are not permitted to create queries on another client's project.")
            if not project.is_active:
                raise InactiveProjectQueryError("Queries can only be raised for active projects.")

        query = ClientQuery.objects.create(
            project=project,
            created_by=user,
            subject=subject.strip(),
            description=description.strip(),
            status=QueryStatus.OPEN,
        )

        log_create(
            user=user,
            entity_type="ClientQuery",
            entity_id=query.pk,
            new_value={
                "id": query.pk,
                "project_id": project.pk,
                "subject": query.subject,
                "status": query.status,
            },
            ip_address=get_client_ip(request),
        )

    return query


def update_query_status(*, user, query_id, new_status, request=None):
    """
    Update the status of a ClientQuery.
    Only authorized staff (`queries.manage`) may change status.
    Enforces valid status transitions and updates resolved_at timestamps.
    """
    from django.db import transaction
    from django.utils import timezone
    from apps.audit.services import get_client_ip, log_update
    from apps.projects.constants import QueryStatus, VALID_QUERY_STATUS_TRANSITIONS
    from apps.projects.models import ClientQuery

    enforce_permission(user, "queries.manage", request=request, entity_type="ClientQuery", entity_id=query_id)

    norm_status = str(new_status).strip().lower()
    valid_statuses = dict(QueryStatus.CHOICES)
    if norm_status not in valid_statuses:
        if not ClientQuery.objects.filter(pk=query_id, project__is_deleted=False).exists():
            raise QueryNotFoundError("Query not found.")
        raise InvalidQueryStatusTransitionError(f"Invalid status '{new_status}'.")

    with transaction.atomic():
        query = _lock_queryset(
            ClientQuery.objects.select_related("project", "project__client").filter(
                pk=query_id,
                project__is_deleted=False,
            )
        ).first()
        if query is None:
            raise QueryNotFoundError("Query not found.")

        current_status = query.status
        if norm_status != current_status:
            allowed = VALID_QUERY_STATUS_TRANSITIONS.get(current_status, set())
            if norm_status not in allowed:
                raise InvalidQueryStatusTransitionError(
                    f"Cannot transition query status from '{current_status}' to '{norm_status}'."
                )

        old_status = query.status
        query.status = norm_status

        if norm_status in (QueryStatus.RESOLVED, QueryStatus.CLOSED):
            if not query.resolved_at:
                query.resolved_at = timezone.now()
                query.resolved_by = user
        elif norm_status in (QueryStatus.OPEN, QueryStatus.IN_PROGRESS):
            query.resolved_at = None
            query.resolved_by = None

        query.save(update_fields=["status", "resolved_at", "resolved_by", "updated_at"])

        log_update(
            user=user,
            entity_type="ClientQuery",
            entity_id=query.pk,
            old_value={"status": old_status},
            new_value={
                "status": query.status,
                "resolved_at": query.resolved_at.isoformat() if query.resolved_at else None,
            },
            ip_address=get_client_ip(request),
        )

    return query


def create_query_comment(*, user, query_id, content, visibility=None, request=None):
    """
    Add a comment to an existing ClientQuery.
    Clients can only add CLIENT_VISIBLE comments on their own active client queries.
    Authorized staff (`queries.manage`) can add either CLIENT_VISIBLE or INTERNAL comments.
    """
    from django.db import transaction
    from apps.accounts.models import UserRole
    from apps.audit.services import get_client_ip, log_create
    from apps.projects.constants import CommentVisibility
    from apps.projects.models import ClientQuery, ClientQueryComment

    if not is_active_authenticated_user(user):
        raise PermissionDenied("Authentication is required to create a comment.")

    role = getattr(user, "role", None)
    if role == UserRole.CLIENT:
        if not has_active_client_profile(user):
            raise PermissionDenied("Active client profile is required.")
    else:
        enforce_permission(user, "queries.manage", request=request, entity_type="ClientQueryComment", entity_id=query_id)

    with transaction.atomic():
        query = _lock_queryset(
            ClientQuery.objects.select_related("project").filter(
                pk=query_id,
                project__is_deleted=False,
            )
        ).first()
        if query is None:
            raise QueryNotFoundError("Query not found.")

        if role == UserRole.CLIENT:
            if query.project.client_id != user.client_id:
                log_cross_project_client_denial(user, entity_type="ClientQuery", entity_id=query_id)
                raise PermissionDenied("You are not permitted to comment on another client's query.")
            if visibility and str(visibility).strip().lower() == CommentVisibility.INTERNAL:
                raise InternalCommentForbiddenError("Client accounts cannot create internal comments.")
            final_visibility = CommentVisibility.CLIENT_VISIBLE
        else:
            if visibility:
                norm_vis = str(visibility).strip().lower()
                if norm_vis not in dict(CommentVisibility.CHOICES):
                    final_visibility = CommentVisibility.CLIENT_VISIBLE
                else:
                    final_visibility = norm_vis
            else:
                final_visibility = CommentVisibility.CLIENT_VISIBLE

        comment = ClientQueryComment.objects.create(
            query=query,
            author=user,
            content=content.strip(),
            visibility=final_visibility,
        )

        audit_new_value = {
            "id": comment.pk,
            "query_id": query.pk,
            "project_id": query.project_id,
            "visibility": comment.visibility,
            "author_id": user.pk,
        }
        if comment.visibility == CommentVisibility.CLIENT_VISIBLE:
            audit_new_value["content_preview"] = (
                (comment.content[:100] + "...") if len(comment.content) > 100 else comment.content
            )
        else:
            audit_new_value["internal"] = True

        log_create(
            user=user,
            entity_type="ClientQueryComment",
            entity_id=comment.pk,
            new_value=audit_new_value,
            ip_address=get_client_ip(request),
        )

    return comment



def update_query_comment(*, user, query_id, comment_id, content=None, visibility=None, request=None):

    """

    Update an existing ClientQueryComment.

    - Only the author can edit their own comment.

    - Preserves existing visibility unless explicitly provided and permitted.

    - Client accounts cannot set visibility to internal.

    - Records an UPDATE audit log event.

    """

    from django.db import transaction

    from apps.accounts.models import UserRole

    from apps.audit.services import get_client_ip, log_update

    from apps.projects.constants import CommentVisibility

    from apps.projects.selectors import get_query_comment

    if not is_active_authenticated_user(user):
        raise PermissionDenied("Authentication is required to edit a comment.")

    if getattr(user, "role", None) == UserRole.CLIENT:
        if not has_active_client_profile(user):
            raise PermissionDenied("Active client profile is required.")
    else:
        enforce_permission(
            user,
            "queries.manage",
            request=request,
            entity_type="ClientQueryComment",
            entity_id=comment_id,
        )

    comment = get_query_comment(query_id, comment_id, user=user)

    if comment is None:

        raise CommentNotFoundError("Comment not found.")



    if comment.author_id != user.pk:

        raise CommentPermissionDeniedError("You are not permitted to edit another user's reply.")



    is_client = getattr(user, "role", None) == UserRole.CLIENT

    old_value = {

        "id": comment.pk,

        "query_id": comment.query_id,

        "visibility": comment.visibility,

        "author_id": comment.author_id,

    }

    if comment.visibility == CommentVisibility.CLIENT_VISIBLE:

        old_value["content_preview"] = (comment.content[:100] + "...") if len(comment.content) > 100 else comment.content

    else:

        old_value["internal"] = True



    if content is not None:

        trimmed = str(content).strip()

        if not trimmed:

            raise ValueError("Comment content cannot be empty.")

        comment.content = trimmed



    if visibility is not None:

        if is_client:

            if str(visibility).strip().lower() == CommentVisibility.INTERNAL:

                raise InternalCommentForbiddenError("Client accounts cannot create internal comments.")

            comment.visibility = CommentVisibility.CLIENT_VISIBLE

        else:

            norm_vis = str(visibility).strip().lower()

            if norm_vis in dict(CommentVisibility.CHOICES):

                comment.visibility = norm_vis



    with transaction.atomic():

        comment.save(update_fields=["content", "visibility", "updated_at"])

        new_value = {

            "id": comment.pk,

            "query_id": comment.query_id,

            "visibility": comment.visibility,

            "author_id": comment.author_id,

        }

        if comment.visibility == CommentVisibility.CLIENT_VISIBLE:

            new_value["content_preview"] = (comment.content[:100] + "...") if len(comment.content) > 100 else comment.content

        else:

            new_value["internal"] = True



        log_update(

            user=user,

            entity_type="ClientQueryComment",

            entity_id=comment.pk,

            old_value=old_value,

            new_value=new_value,

            ip_address=get_client_ip(request),

        )



    return comment





def delete_query_comment(*, user, query_id, comment_id, request=None):

    """

    Soft-delete an existing ClientQueryComment.

    - Only the author can delete their own comment.

    - Sets is_deleted=True, deleted_at=timezone.now(), deleted_by=user.

    - Records a DELETE audit log event.

    """

    from django.db import transaction

    from django.utils import timezone

    from apps.audit.services import get_client_ip, log_delete

    from apps.accounts.models import UserRole
    from apps.projects.constants import CommentVisibility
    from apps.projects.selectors import get_query_comment

    if not is_active_authenticated_user(user):
        raise PermissionDenied("Authentication is required to delete a comment.")

    if getattr(user, "role", None) == UserRole.CLIENT:
        if not has_active_client_profile(user):
            raise PermissionDenied("Active client profile is required.")
    else:
        enforce_permission(
            user,
            "queries.manage",
            request=request,
            entity_type="ClientQueryComment",
            entity_id=comment_id,
        )

    comment = get_query_comment(query_id, comment_id, user=user)

    if comment is None:

        raise CommentNotFoundError("Comment not found.")



    if comment.author_id != user.pk:

        raise CommentPermissionDeniedError("You are not permitted to delete another user's reply.")



    old_value = {

        "id": comment.pk,

        "query_id": comment.query_id,

        "author_id": comment.author_id,

        "visibility": comment.visibility,

    }

    if comment.visibility == CommentVisibility.CLIENT_VISIBLE:

        old_value["content_preview"] = (comment.content[:100] + "...") if len(comment.content) > 100 else comment.content

    else:

        old_value["internal"] = True



    with transaction.atomic():

        comment.is_deleted = True

        comment.deleted_at = timezone.now()

        comment.deleted_by = user

        comment.save(update_fields=["is_deleted", "deleted_at", "deleted_by"])



        log_delete(

            user=user,

            entity_type="ClientQueryComment",

            entity_id=comment.pk,

            old_value=old_value,

            ip_address=get_client_ip(request),

        )



    return True


class ProjectTaskNotFoundError(Exception):
    """Raised when an active ProjectTask record does not exist or is inaccessible."""

    def __init__(self, message="Task not found."):
        self.message = message
        super().__init__(self.message)


def task_to_audit_dict(task):
    """Serialize ProjectTask fields for audit payloads."""
    return {
        "id": task.pk,
        "project_id": task.project_id,
        "title": task.title,
        "description": task.description,
        "column": task.column,
        "priority": task.priority,
        "assignee": task.assignee,
        "due_date": task.due_date.isoformat() if task.due_date else None,
        "order": task.order,
        "is_deleted": task.is_deleted,
    }


def create_project_task(*, user, project_id, validated_data, request=None):
    """
    Create a new operational Kanban task on an active project.
    Task operations do not modify project.progress_percent.
    """
    from django.db import transaction
    from apps.audit.services import get_client_ip, log_create
    from apps.projects.models import ProjectTask
    from apps.projects.selectors import get_active_project

    resolved_project_id = getattr(project_id, "pk", project_id)
    enforce_permission(user, "site_progress.manage", request=request, entity_type="ProjectTask", entity_id=resolved_project_id)
    project = get_active_project(resolved_project_id, user=user, required_permission="site_progress.manage")
    if project is None:
        raise ProjectNotFoundError("Project not found.")

    data = validated_data.copy()
    data.pop("project", None)
    data.pop("project_id", None)
    if "title" in data and isinstance(data["title"], str):
        data["title"] = data["title"].strip()
    if "description" in data and isinstance(data["description"], str):
        data["description"] = data["description"].strip()
    if "assignee" in data and isinstance(data["assignee"], str):
        data["assignee"] = data["assignee"].strip()

    with transaction.atomic():
        project = _require_active_project_in_tx(
            project.pk,
            error_cls=ProjectNotFoundError,
            message="Project not found.",
        )
        task = ProjectTask.objects.create(
            project=project,
            **data,
        )

        log_create(
            user=user,
            entity_type="ProjectTask",
            entity_id=task.pk,
            new_value=task_to_audit_dict(task),
            ip_address=get_client_ip(request),
        )

    return task


def update_project_task(*, user, task, validated_data, request=None):
    """
    Update an existing ProjectTask.
    Supports updating task details, column movement, and order changes.
    Task operations do not modify project.progress_percent.
    """
    from django.db import transaction
    from apps.audit.services import get_client_ip, log_update
    from apps.projects.models import ProjectTask

    task_id = getattr(task, "pk", None)
    enforce_permission(user, "site_progress.manage", request=request, entity_type="ProjectTask", entity_id=task_id)

    if task is None or task_id is None:
        raise ProjectTaskNotFoundError("Cannot update a deleted task.")

    data = validated_data.copy()
    for lifecycle_field in ("is_deleted", "deleted_at", "deleted_by", "deleted_by_id"):
        data.pop(lifecycle_field, None)

    with transaction.atomic():
        fresh_task = _lock_queryset(
            ProjectTask.all_objects.select_related("project").filter(pk=task_id)
        ).first()
        if fresh_task is None or fresh_task.is_deleted:
            raise ProjectTaskNotFoundError("Cannot update a deleted task.")

        _require_active_project_in_tx(
            fresh_task.project_id,
            error_cls=InvalidProjectError,
            message="Task cannot be updated while its project is deleted.",
        )

        if "project" in data:
            target_project = data.pop("project")
            target_id = getattr(target_project, "pk", target_project)
            if target_id != fresh_task.project_id:
                raise InvalidProjectError("Task cannot be moved to a different project.")
        if "project_id" in data:
            target_project_id = data.pop("project_id")
            if target_project_id != fresh_task.project_id:
                raise InvalidProjectError("Task cannot be moved to a different project.")

        old_value = task_to_audit_dict(fresh_task)
        update_fields = ["updated_at"]

        for field, value in data.items():
            if field in ("title", "description", "assignee") and isinstance(value, str):
                value = value.strip()
            setattr(fresh_task, field, value)
            update_fields.append(field)

        deduped_fields = list(dict.fromkeys(update_fields))
        fresh_task.save(update_fields=deduped_fields)

        log_update(
            user=user,
            entity_type="ProjectTask",
            entity_id=fresh_task.pk,
            old_value=old_value,
            new_value=task_to_audit_dict(fresh_task),
            ip_address=get_client_ip(request),
        )

    if task is not fresh_task:
        for field in deduped_fields:
            setattr(task, field, getattr(fresh_task, field))

    return fresh_task


def soft_delete_project_task(*, user, task, request=None):
    """
    Soft-delete an existing ProjectTask.
    Task operations do not modify project.progress_percent.
    """
    from django.db import transaction
    from django.utils import timezone
    from apps.audit.services import get_client_ip, log_delete
    from apps.projects.models import ProjectTask

    task_id = getattr(task, "pk", None)
    enforce_permission(user, "site_progress.manage", request=request, entity_type="ProjectTask", entity_id=task_id)

    if task is None or task_id is None:
        raise ProjectTaskNotFoundError("Task not found.")

    with transaction.atomic():
        fresh_task = _lock_queryset(ProjectTask.all_objects.filter(pk=task_id)).first()
        if fresh_task is None:
            raise ProjectTaskNotFoundError("Task not found.")
        _require_active_project_in_tx(
            fresh_task.project_id,
            error_cls=InvalidProjectError,
            message="Task cannot be deleted while its project is deleted.",
        )

        if fresh_task.is_deleted:
            if task is not fresh_task:
                for attr in ("is_deleted", "deleted_at", "deleted_by", "updated_at"):
                    setattr(task, attr, getattr(fresh_task, attr))
            return fresh_task

        old_value = task_to_audit_dict(fresh_task)

        fresh_task.is_deleted = True
        fresh_task.deleted_at = timezone.now()
        fresh_task.deleted_by = user
        fresh_task.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])

        log_delete(
            user=user,
            entity_type="ProjectTask",
            entity_id=fresh_task.pk,
            old_value=old_value,
            ip_address=get_client_ip(request),
        )

    if task is not fresh_task:
        for attr in ("is_deleted", "deleted_at", "deleted_by", "updated_at"):
            setattr(task, attr, getattr(fresh_task, attr))

    return fresh_task


class SiteIssueNotFoundError(Exception):
    """Raised when an active SiteIssue record does not exist or is inaccessible."""

    def __init__(self, message="Site issue not found."):
        self.message = message
        super().__init__(self.message)


class InvalidSiteIssueError(Exception):
    """Raised when site issue validation fails (e.g. invalid choices or missing required fields)."""

    def __init__(self, message="Invalid site issue data."):
        self.message = message
        super().__init__(self.message)


def issue_to_audit_dict(issue):
    """Serialize SiteIssue fields for audit payloads."""
    return {
        "id": issue.pk,
        "project_id": issue.project_id,
        "title": issue.title,
        "description": issue.description,
        "priority": issue.priority,
        "status": issue.status,
        "assignee": issue.assignee,
        "due_date": issue.due_date.isoformat() if issue.due_date else None,
        "resolved_at": issue.resolved_at.isoformat() if issue.resolved_at else None,
        "resolved_by_id": issue.resolved_by_id,
        "is_deleted": issue.is_deleted,
    }


def create_site_issue(*, user, project_id, validated_data, request=None):
    """
    Create a new operational Site Issue on an active project.
    Site Issue operations do not modify project.progress_percent.
    """
    from django.db import transaction
    from django.utils import timezone
    from apps.audit.services import get_client_ip, log_create
    from apps.projects.constants import IssuePriority, IssueStatus
    from apps.projects.models import SiteIssue
    from apps.projects.selectors import get_active_project

    resolved_project_id = project_id.pk if isinstance(project_id, Project) else project_id
    enforce_permission(
        user,
        "site_progress.manage",
        request=request,
        entity_type="SiteIssue",
        entity_id=resolved_project_id,
    )

    project = get_active_project(resolved_project_id, user=user, required_permission="site_progress.manage")
    if project is None:
        raise ProjectNotFoundError("Project not found.")

    data = validated_data.copy()
    data.pop("project", None)
    data.pop("project_id", None)

    title = data.get("title")
    if not title or not isinstance(title, str) or not title.strip():
        raise InvalidSiteIssueError("Title is required.")
    data["title"] = title.strip()

    if "description" in data and isinstance(data["description"], str):
        data["description"] = data["description"].strip()
    if "assignee" in data and isinstance(data["assignee"], str):
        data["assignee"] = data["assignee"].strip()

    valid_priorities = {choice[0] for choice in IssuePriority.CHOICES}
    valid_statuses = {choice[0] for choice in IssueStatus.CHOICES}

    priority = data.get("priority", IssuePriority.MEDIUM)
    if priority not in valid_priorities:
        raise InvalidSiteIssueError(f"Invalid priority '{priority}'.")
    data["priority"] = priority

    status = data.get("status", IssueStatus.OPEN)
    if status not in valid_statuses:
        raise InvalidSiteIssueError(f"Invalid status '{status}'.")
    data["status"] = status

    if status == IssueStatus.RESOLVED:
        if not data.get("resolved_at"):
            data["resolved_at"] = timezone.now()
        if not data.get("resolved_by"):
            data["resolved_by"] = user
    else:
        data["resolved_at"] = None
        data["resolved_by"] = None

    with transaction.atomic():
        project = _require_active_project_in_tx(
            project.pk,
            error_cls=ProjectNotFoundError,
            message="Project not found.",
        )
        issue = SiteIssue.objects.create(
            project=project,
            **data,
        )

        log_create(
            user=user,
            entity_type="SiteIssue",
            entity_id=issue.pk,
            new_value=issue_to_audit_dict(issue),
            ip_address=get_client_ip(request),
        )

    return issue


def update_site_issue(*, user, issue, validated_data, request=None):
    """
    Update an existing SiteIssue.
    Supports updating issue details, priority, assignee, due_date, and status transitions.
    Site Issue operations do not modify project.progress_percent.
    """
    from django.db import transaction
    from django.utils import timezone
    from apps.audit.services import get_client_ip, log_update
    from apps.projects.constants import IssuePriority, IssueStatus
    from apps.projects.models import SiteIssue

    issue_id = getattr(issue, "pk", None)
    enforce_permission(user, "site_progress.manage", request=request, entity_type="SiteIssue", entity_id=issue_id)

    if issue is None or issue_id is None:
        raise SiteIssueNotFoundError("Cannot update a deleted issue.")

    data = validated_data.copy()
    for lifecycle_field in ("is_deleted", "deleted_at", "deleted_by", "deleted_by_id"):
        data.pop(lifecycle_field, None)

    valid_priorities = {choice[0] for choice in IssuePriority.CHOICES}
    valid_statuses = {choice[0] for choice in IssueStatus.CHOICES}

    if "priority" in data:
        if data["priority"] not in valid_priorities:
            raise InvalidSiteIssueError(f"Invalid priority '{data['priority']}'.")

    if "status" in data:
        if data["status"] not in valid_statuses:
            raise InvalidSiteIssueError(f"Invalid status '{data['status']}'.")

    if "title" in data:
        if not data["title"] or not isinstance(data["title"], str) or not data["title"].strip():
            raise InvalidSiteIssueError("Title cannot be empty.")
        data["title"] = data["title"].strip()

    if "description" in data and isinstance(data["description"], str):
        data["description"] = data["description"].strip()
    if "assignee" in data and isinstance(data["assignee"], str):
        data["assignee"] = data["assignee"].strip()

    with transaction.atomic():
        fresh_issue = _lock_queryset(
            SiteIssue.all_objects.select_related("project").filter(pk=issue_id)
        ).first()
        if fresh_issue is None or fresh_issue.is_deleted:
            raise SiteIssueNotFoundError("Cannot update a deleted issue.")

        _require_active_project_in_tx(
            fresh_issue.project_id,
            error_cls=InvalidProjectError,
            message="Site issue cannot be updated while its project is deleted.",
        )

        if "project" in data:
            target_project = data.pop("project")
            target_id = getattr(target_project, "pk", target_project)
            if target_id != fresh_issue.project_id:
                raise InvalidProjectError("Site issue cannot be moved to a different project.")
        if "project_id" in data:
            target_project_id = data.pop("project_id")
            if target_project_id != fresh_issue.project_id:
                raise InvalidProjectError("Site issue cannot be moved to a different project.")

        old_value = issue_to_audit_dict(fresh_issue)
        old_status = fresh_issue.status
        new_status = data.get("status", old_status)
        update_fields = ["updated_at"]

        if new_status == IssueStatus.RESOLVED and old_status != IssueStatus.RESOLVED:
            fresh_issue.resolved_at = timezone.now()
            fresh_issue.resolved_by = user
            update_fields.extend(["resolved_at", "resolved_by"])
        elif new_status in (IssueStatus.OPEN, IssueStatus.IN_PROGRESS) and old_status == IssueStatus.RESOLVED:
            fresh_issue.resolved_at = None
            fresh_issue.resolved_by = None
            update_fields.extend(["resolved_at", "resolved_by"])

        for field, value in data.items():
            if field not in ("resolved_at", "resolved_by"):
                setattr(fresh_issue, field, value)
                update_fields.append(field)

        deduped_fields = list(dict.fromkeys(update_fields))
        fresh_issue.save(update_fields=deduped_fields)

        log_update(
            user=user,
            entity_type="SiteIssue",
            entity_id=fresh_issue.pk,
            old_value=old_value,
            new_value=issue_to_audit_dict(fresh_issue),
            ip_address=get_client_ip(request),
        )

    if issue is not fresh_issue:
        for field in deduped_fields:
            setattr(issue, field, getattr(fresh_issue, field))

    return fresh_issue


def soft_delete_site_issue(*, user, issue, request=None):
    """
    Soft-delete an existing SiteIssue.
    Site Issue operations do not modify project.progress_percent.
    """
    from django.db import transaction
    from django.utils import timezone
    from apps.audit.services import get_client_ip, log_delete
    from apps.projects.models import SiteIssue

    issue_id = getattr(issue, "pk", None)
    enforce_permission(user, "site_progress.manage", request=request, entity_type="SiteIssue", entity_id=issue_id)

    if issue is None or issue_id is None:
        raise SiteIssueNotFoundError("Site issue not found.")

    with transaction.atomic():
        fresh_issue = _lock_queryset(SiteIssue.all_objects.filter(pk=issue_id)).first()
        if fresh_issue is None:
            raise SiteIssueNotFoundError("Site issue not found.")
        _require_active_project_in_tx(
            fresh_issue.project_id,
            error_cls=InvalidProjectError,
            message="Site issue cannot be deleted while its project is deleted.",
        )

        if fresh_issue.is_deleted:
            if issue is not fresh_issue:
                for attr in ("is_deleted", "deleted_at", "deleted_by", "updated_at"):
                    setattr(issue, attr, getattr(fresh_issue, attr))
            return fresh_issue

        old_value = issue_to_audit_dict(fresh_issue)

        fresh_issue.is_deleted = True
        fresh_issue.deleted_at = timezone.now()
        fresh_issue.deleted_by = user
        fresh_issue.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])

        log_delete(
            user=user,
            entity_type="SiteIssue",
            entity_id=fresh_issue.pk,
            old_value=old_value,
            ip_address=get_client_ip(request),
        )

    if issue is not fresh_issue:
        for attr in ("is_deleted", "deleted_at", "deleted_by", "updated_at"):
            setattr(issue, attr, getattr(fresh_issue, attr))

    return fresh_issue


class DailyLogNotFoundError(Exception):
    def __init__(self, message="Daily log not found."):
        self.message = message
        super().__init__(self.message)


class InvalidDailyLogError(Exception):
    def __init__(self, message="Invalid daily log data."):
        self.message = message
        super().__init__(self.message)


def daily_log_to_audit_dict(log):
    """Serialize DailyLog fields for audit payloads."""
    return {
        "id": log.pk,
        "project_id": log.project_id,
        "date": log.date.isoformat() if log.date else None,
        "workers": log.workers,
        "summary": log.summary,
        "created_by_id": log.created_by_id,
        "created_at": log.created_at.isoformat() if log.created_at else None,
        "updated_at": log.updated_at.isoformat() if log.updated_at else None,
        "is_deleted": log.is_deleted,
        "deleted_at": log.deleted_at.isoformat() if log.deleted_at else None,
        "deleted_by_id": log.deleted_by_id,
    }


def create_daily_log(*, user, project_id, validated_data, request=None):
    """
    Create a new operational Daily Log on an active project.
    Daily Log operations do not modify project.progress_percent.
    """
    from datetime import date, datetime
    from django.db import transaction
    from apps.audit.services import get_client_ip, log_create
    from apps.projects.models import DailyLog

    resolved_project_id = project_id.pk if isinstance(project_id, Project) else project_id
    enforce_permission(
        user,
        "site_progress.manage",
        request=request,
        entity_type="DailyLog",
        entity_id=resolved_project_id,
    )

    data = validated_data.copy()
    data.pop("project", None)
    data.pop("project_id", None)
    data.pop("created_by", None)
    data.pop("created_by_id", None)
    data.pop("is_deleted", None)
    data.pop("deleted_at", None)
    data.pop("deleted_by", None)

    # Validate Project existence/active state from DB before field validation errors if missing
    if not resolved_project_id or not Project.objects.filter(pk=resolved_project_id).exists():
        raise ProjectNotFoundError("Project not found.")

    # Date validation
    log_date = data.get("date")
    if not log_date:
        raise InvalidDailyLogError("Date is required.")
    if isinstance(log_date, str):
        try:
            log_date = date.fromisoformat(log_date.strip())
        except (ValueError, TypeError):
            raise InvalidDailyLogError("Date must be in valid YYYY-MM-DD format.")
    elif isinstance(log_date, datetime):
        log_date = log_date.date()
    elif not isinstance(log_date, date):
        raise InvalidDailyLogError("Date must be a valid date object or YYYY-MM-DD string.")
    data["date"] = log_date

    # Worker count validation
    workers = data.get("workers", 0)
    if workers is None:
        workers = 0
    try:
        workers = int(workers)
        if workers < 0:
            raise ValueError
    except (ValueError, TypeError):
        raise InvalidDailyLogError("Worker count must be a non-negative integer.")
    data["workers"] = workers

    # Summary validation
    summary = data.get("summary")
    if not summary or not isinstance(summary, str) or not summary.strip():
        raise InvalidDailyLogError("Summary is required.")
    data["summary"] = summary.strip()

    data["created_by"] = user

    with transaction.atomic():
        project = _require_active_project_in_tx(
            resolved_project_id,
            error_cls=ProjectNotFoundError,
            message="Project not found.",
        )
        log = DailyLog.objects.create(
            project=project,
            **data,
        )

        log_create(
            user=user,
            entity_type="DailyLog",
            entity_id=log.pk,
            new_value=daily_log_to_audit_dict(log),
            ip_address=get_client_ip(request),
        )

    return log


def update_daily_log(*, user, daily_log, validated_data, request=None):
    """
    Update an existing DailyLog.
    Supports updating date, workers, and summary.
    Daily Log operations do not modify project.progress_percent.
    """
    from datetime import date, datetime
    from django.db import transaction
    from apps.audit.services import get_client_ip, log_update
    from apps.projects.models import DailyLog

    log_id = getattr(daily_log, "pk", None)
    enforce_permission(
        user,
        "site_progress.manage",
        request=request,
        entity_type="DailyLog",
        entity_id=log_id,
    )

    if daily_log is None or log_id is None:
        raise DailyLogNotFoundError("Cannot update a deleted daily log.")

    data = validated_data.copy()
    data.pop("created_by", None)
    data.pop("created_by_id", None)
    data.pop("is_deleted", None)
    data.pop("deleted_at", None)
    data.pop("deleted_by", None)

    if "date" in data:
        log_date = data["date"]
        if not log_date:
            raise InvalidDailyLogError("Date cannot be empty.")
        if isinstance(log_date, str):
            try:
                log_date = date.fromisoformat(log_date.strip())
            except (ValueError, TypeError):
                raise InvalidDailyLogError("Date must be in valid YYYY-MM-DD format.")
        elif isinstance(log_date, datetime):
            log_date = log_date.date()
        elif not isinstance(log_date, date):
            raise InvalidDailyLogError("Date must be a valid date object or YYYY-MM-DD string.")
        data["date"] = log_date

    if "workers" in data:
        workers = data["workers"]
        try:
            workers = int(workers)
            if workers < 0:
                raise ValueError
        except (ValueError, TypeError):
            raise InvalidDailyLogError("Worker count must be a non-negative integer.")
        data["workers"] = workers

    if "summary" in data:
        summary = data["summary"]
        if not summary or not isinstance(summary, str) or not summary.strip():
            raise InvalidDailyLogError("Summary cannot be empty.")
        data["summary"] = summary.strip()

    with transaction.atomic():
        fresh_log = _lock_queryset(
            DailyLog.all_objects.select_related("project").filter(pk=log_id)
        ).first()
        if fresh_log is None or fresh_log.is_deleted:
            raise DailyLogNotFoundError("Cannot update a deleted daily log.")

        _require_active_project_in_tx(
            fresh_log.project_id,
            error_cls=InvalidProjectError,
            message="Daily log cannot be updated while its project is deleted.",
        )

        if "project" in data:
            target_project = data.pop("project")
            target_id = getattr(target_project, "pk", target_project)
            if target_id != fresh_log.project_id:
                raise InvalidProjectError("Daily log cannot be moved to a different project.")
        if "project_id" in data:
            target_project_id = data.pop("project_id")
            if target_project_id != fresh_log.project_id:
                raise InvalidProjectError("Daily log cannot be moved to a different project.")

        old_value = daily_log_to_audit_dict(fresh_log)
        update_fields = ["updated_at"]

        for field, value in data.items():
            setattr(fresh_log, field, value)
            update_fields.append(field)

        deduped_fields = list(dict.fromkeys(update_fields))
        fresh_log.save(update_fields=deduped_fields)

        log_update(
            user=user,
            entity_type="DailyLog",
            entity_id=fresh_log.pk,
            old_value=old_value,
            new_value=daily_log_to_audit_dict(fresh_log),
            ip_address=get_client_ip(request),
        )

    if daily_log is not fresh_log:
        for field in deduped_fields:
            setattr(daily_log, field, getattr(fresh_log, field))

    return fresh_log


def soft_delete_daily_log(*, user, daily_log, request=None):
    """
    Soft-delete an existing DailyLog.
    Daily Log operations do not modify project.progress_percent.
    """
    from django.db import transaction
    from django.utils import timezone
    from apps.audit.services import get_client_ip, log_delete
    from apps.projects.models import DailyLog

    log_id = getattr(daily_log, "pk", None)
    enforce_permission(
        user,
        "site_progress.manage",
        request=request,
        entity_type="DailyLog",
        entity_id=log_id,
    )

    if daily_log is None or log_id is None:
        raise DailyLogNotFoundError("Daily log not found.")

    with transaction.atomic():
        fresh_log = _lock_queryset(DailyLog.all_objects.filter(pk=log_id)).first()
        if fresh_log is None:
            raise DailyLogNotFoundError("Daily log not found.")
        _require_active_project_in_tx(
            fresh_log.project_id,
            error_cls=InvalidProjectError,
            message="Daily log cannot be deleted while its project is deleted.",
        )

        if fresh_log.is_deleted:
            if daily_log is not fresh_log:
                for attr in ("is_deleted", "deleted_at", "deleted_by", "updated_at"):
                    setattr(daily_log, attr, getattr(fresh_log, attr))
            return fresh_log

        old_value = daily_log_to_audit_dict(fresh_log)

        fresh_log.is_deleted = True
        fresh_log.deleted_at = timezone.now()
        fresh_log.deleted_by = user
        fresh_log.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])

        log_delete(
            user=user,
            entity_type="DailyLog",
            entity_id=fresh_log.pk,
            old_value=old_value,
            ip_address=get_client_ip(request),
        )

    if daily_log is not fresh_log:
        for attr in ("is_deleted", "deleted_at", "deleted_by", "updated_at"):
            setattr(daily_log, attr, getattr(fresh_log, attr))

    return fresh_log







