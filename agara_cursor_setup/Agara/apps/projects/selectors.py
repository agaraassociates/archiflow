from decimal import Decimal

from django.db.models import Q
from rest_framework.exceptions import PermissionDenied

from apps.accounts.models import UserRole
from apps.core.permissions import (
    CANONICAL_PERMISSIONS,
    authorize_scoped_object,
    authorize_scoped_queryset,
    authorize_studio_object,
    authorize_studio_queryset,
    enforce_permission,
    has_active_client_profile,
    is_active_authenticated_user,
    log_cross_project_client_denial,
    scope_queryset_for_user,
)
from apps.projects.constants import ACTIVE_PROJECT_STATUSES, ProjectStatus
from apps.projects.finance_calculations import get_project_finance_summary
from apps.projects.models import Expense, Invoice, Payment, Project
from apps.projects.progress_calculations import get_project_milestone_summary

_PROJECT_CONTEXT_PERMISSIONS = (
    "projects.view",
    "projects.update",
    "projects.delete",
    "finance.view",
    "finance.create",
    "finance.update",
    "queries.view",
    "queries.manage",
    "site_progress.view",
    "site_progress.manage",
    "boq.view",
    "boq.create",
    "reports.view",
    "reports.export",
    "designs.view",
    "designs.upload",
    "documents.view",
    "documents.upload",
    "quotations.view",
    "quotations.create",
    "calendar.view",
    "calendar.manage",
)
_FINANCE_OBJECT_PERMISSIONS = ("finance.view", "finance.update", "finance.delete")
_DELETED_PROJECT_PERMISSIONS = ("projects.restore", "projects.delete")
_DELETED_FINANCE_PERMISSIONS = ("finance.restore", "finance.delete")


def list_projects(user=None):
    """Return active (non-deleted) projects authorized and scoped for `user`."""
    queryset = Project.objects.select_related("client").all()
    return authorize_scoped_queryset(
        queryset,
        user,
        "projects.view",
        client_field="client_id",
        entity_type="Project",
        entity_id="list",
    )


def list_active_projects(user=None):
    """Return active, non-deleted projects in active statuses authorized and scoped for `user`."""
    queryset = Project.objects.select_related("client").filter(status__in=ACTIVE_PROJECT_STATUSES)
    return authorize_scoped_queryset(
        queryset,
        user,
        "projects.view",
        client_field="client_id",
        entity_type="Project",
        entity_id="active_list",
    )


def list_completed_projects(user=None, *, client_id=None):
    """Return completed, non-deleted projects, authorized and scoped for `user`."""
    queryset = Project.objects.select_related("client").filter(status=ProjectStatus.COMPLETED)
    queryset = authorize_scoped_queryset(
        queryset,
        user,
        "projects.view",
        client_field="client_id",
        entity_type="Project",
        entity_id="completed_list",
    )
    if client_id is not None and getattr(user, "role", None) != UserRole.CLIENT:
        queryset = queryset.filter(client_id=client_id)
    return queryset


def get_active_project(project_id, user=None, *, required_permission=None):
    """Return an active project or None, enforcing role/permission authorization and Client scoping."""
    if required_permission is not None:
        if required_permission not in CANONICAL_PERMISSIONS:
            raise PermissionDenied("Invalid project permission requested.")
        perm = required_permission
    else:
        perm = _PROJECT_CONTEXT_PERMISSIONS

    mode = authorize_scoped_object(user, perm, entity_type="Project", entity_id=project_id)
    if mode is None:
        return None
    try:
        queryset = Project.objects.select_related("client").all()
        if mode == "client":
            queryset = scope_queryset_for_user(queryset, user, client_field="client_id")
        return queryset.get(pk=project_id)
    except Project.DoesNotExist:
        if mode == "client" and Project.objects.filter(pk=project_id).exists():
            log_cross_project_client_denial(user, entity_type="Project", entity_id=project_id)
        return None


def list_deleted_projects(*, client_id=None, user=None):
    """Return soft-deleted projects for authorized studio callers."""
    queryset = Project.all_objects.select_related("client").filter(is_deleted=True)
    queryset = authorize_studio_queryset(
        queryset,
        user,
        _DELETED_PROJECT_PERMISSIONS,
        entity_type="Project",
        entity_id="deleted_list",
    )
    if client_id is not None:
        queryset = queryset.filter(client_id=client_id)
    return queryset


def get_deleted_project(project_id, user=None):
    """Return a soft-deleted project or None for authorized studio callers."""
    if not authorize_studio_object(user, _DELETED_PROJECT_PERMISSIONS, entity_type="Project", entity_id=project_id):
        return None
    try:
        return Project.all_objects.select_related("client").get(pk=project_id, is_deleted=True)
    except Project.DoesNotExist:
        return None


def is_active_project_status(status):
    """Return True when the status represents an active project."""
    return status in ACTIVE_PROJECT_STATUSES


def list_invoices(user=None, *, project_id=None, status=None):
    """Return active invoices for active (non-deleted) projects, authorized and scoped for `user`."""
    queryset = Invoice.objects.filter(project__is_deleted=False).select_related("project", "project__client")
    queryset = authorize_scoped_queryset(
        queryset,
        user,
        "finance.view",
        client_field="project__client_id",
        entity_type="Invoice",
        entity_id="list",
    )
    if project_id is not None:
        queryset = queryset.filter(project_id=project_id)
    if status:
        queryset = queryset.filter(status=status)
    return queryset


def _validate_finance_object_permission(required_permission):
    if required_permission not in _FINANCE_OBJECT_PERMISSIONS:
        raise PermissionDenied("Invalid finance permission requested.")


def get_active_invoice(invoice_id, user=None, *, required_permission="finance.view"):
    """Return an active invoice on an active project or None, enforcing permission and Client scoping."""
    _validate_finance_object_permission(required_permission)
    if not is_active_authenticated_user(user):
        return None
    if getattr(user, "role", None) == UserRole.CLIENT and required_permission != "finance.view":
        enforce_permission(user, required_permission, entity_type="Invoice", entity_id=invoice_id)

    mode = authorize_scoped_object(user, required_permission, entity_type="Invoice", entity_id=invoice_id)
    if mode is None:
        return None
    try:
        queryset = Invoice.objects.filter(project__is_deleted=False).select_related("project", "project__client")
        if mode == "client":
            queryset = scope_queryset_for_user(queryset, user, client_field="project__client_id")
        return queryset.get(pk=invoice_id)
    except Invoice.DoesNotExist:
        if mode == "client" and Invoice.objects.filter(pk=invoice_id, project__is_deleted=False).exists():
            log_cross_project_client_denial(user, entity_type="Invoice", entity_id=invoice_id)
        return None


def list_deleted_invoices(*, project_id=None, user=None):
    """Return soft-deleted invoices for authorized studio callers."""
    queryset = Invoice.all_objects.select_related("project", "project__client", "deleted_by").filter(is_deleted=True)
    queryset = authorize_studio_queryset(
        queryset,
        user,
        _DELETED_FINANCE_PERMISSIONS,
        entity_type="Invoice",
        entity_id="deleted_list",
    )
    if project_id is not None:
        queryset = queryset.filter(project_id=project_id)
    return queryset


def get_deleted_invoice(invoice_id, user=None):
    """Return a soft-deleted invoice or None for authorized studio callers."""
    if not authorize_studio_object(user, _DELETED_FINANCE_PERMISSIONS, entity_type="Invoice", entity_id=invoice_id):
        return None
    try:
        return Invoice.all_objects.select_related("project", "project__client", "deleted_by").get(
            pk=invoice_id, is_deleted=True
        )
    except Invoice.DoesNotExist:
        return None


def list_expenses(*, project_id=None, user=None):
    """Return active expenses on active (non-deleted) projects for authorized studio callers only."""
    queryset = Expense.objects.filter(project__is_deleted=False).select_related("project", "project__client")
    queryset = authorize_studio_queryset(
        queryset,
        user,
        "finance.view",
        entity_type="Expense",
        entity_id="list",
    )
    if project_id is not None:
        queryset = queryset.filter(project_id=project_id)
    return queryset


def get_active_expense(expense_id, user=None, *, required_permission="finance.view"):
    """Return an active expense on an active project or None for authorized studio callers only."""
    _validate_finance_object_permission(required_permission)
    if not authorize_studio_object(user, required_permission, entity_type="Expense", entity_id=expense_id):
        return None
    try:
        return Expense.objects.filter(project__is_deleted=False).select_related("project", "project__client").get(pk=expense_id)
    except Expense.DoesNotExist:
        return None


def list_deleted_expenses(*, project_id=None, user=None):
    """Return soft-deleted expenses for authorized studio callers."""
    queryset = Expense.all_objects.select_related("project", "project__client", "deleted_by").filter(is_deleted=True)
    queryset = authorize_studio_queryset(
        queryset,
        user,
        _DELETED_FINANCE_PERMISSIONS,
        entity_type="Expense",
        entity_id="deleted_list",
    )
    if project_id is not None:
        queryset = queryset.filter(project_id=project_id)
    return queryset


def get_deleted_expense(expense_id, user=None):
    """Return a soft-deleted expense or None for authorized studio callers."""
    if not authorize_studio_object(user, _DELETED_FINANCE_PERMISSIONS, entity_type="Expense", entity_id=expense_id):
        return None
    try:
        return Expense.all_objects.select_related("project", "project__client", "deleted_by").get(
            pk=expense_id, is_deleted=True
        )
    except Expense.DoesNotExist:
        return None


def _active_payment_queryset():
    return Payment.objects.filter(
        Q(project__is_deleted=False),
        Q(invoice__isnull=True) | (Q(invoice__is_deleted=False) & Q(invoice__project__is_deleted=False)),
    ).select_related("project", "project__client", "invoice")


def list_payments(user=None, *, project_id=None):
    """Return active payments with active project/invoice parents, authorized and scoped for `user`."""
    queryset = _active_payment_queryset()
    queryset = authorize_scoped_queryset(
        queryset,
        user,
        "finance.view",
        client_field="project__client_id",
        entity_type="Payment",
        entity_id="list",
    )
    if project_id is not None:
        queryset = queryset.filter(project_id=project_id)
    return queryset


def get_active_payment(payment_id, user=None, *, required_permission="finance.view"):
    """Return an active payment with active parent records or None, enforcing permission and Client scoping."""
    _validate_finance_object_permission(required_permission)
    if not is_active_authenticated_user(user):
        return None
    if getattr(user, "role", None) == UserRole.CLIENT and required_permission != "finance.view":
        enforce_permission(user, required_permission, entity_type="Payment", entity_id=payment_id)

    mode = authorize_scoped_object(user, required_permission, entity_type="Payment", entity_id=payment_id)
    if mode is None:
        return None
    try:
        queryset = _active_payment_queryset()
        if mode == "client":
            queryset = scope_queryset_for_user(queryset, user, client_field="project__client_id")
        return queryset.get(pk=payment_id)
    except Payment.DoesNotExist:
        if mode == "client" and _active_payment_queryset().filter(pk=payment_id).exists():
            log_cross_project_client_denial(user, entity_type="Payment", entity_id=payment_id)
        return None


def list_deleted_payments(*, project_id=None, user=None):
    """Return soft-deleted payments for authorized studio callers."""
    queryset = Payment.all_objects.select_related("project", "project__client", "invoice", "deleted_by").filter(is_deleted=True)
    queryset = authorize_studio_queryset(
        queryset,
        user,
        _DELETED_FINANCE_PERMISSIONS,
        entity_type="Payment",
        entity_id="deleted_list",
    )
    if project_id is not None:
        queryset = queryset.filter(project_id=project_id)
    return queryset


def get_deleted_payment(payment_id, user=None):
    """Return a soft-deleted payment or None for authorized studio callers."""
    if not authorize_studio_object(user, _DELETED_FINANCE_PERMISSIONS, entity_type="Payment", entity_id=payment_id):
        return None
    try:
        return Payment.all_objects.select_related("project", "project__client", "invoice", "deleted_by").get(
            pk=payment_id, is_deleted=True
        )
    except Payment.DoesNotExist:
        return None


def get_finance_summary_for_project(project_id, user=None):
    """
    Return finance summary totals for an active project, enforcing authorization
    and stripping `expense_total` for Clients.
    """
    if not is_active_authenticated_user(user):
        raise PermissionDenied("Authentication is required to view project financial summary.")
    if getattr(user, "role", None) != UserRole.CLIENT:
        enforce_permission(user, "finance.view", entity_type="FinanceSummary", entity_id=project_id)
    project = get_active_project(project_id, user=user, required_permission="finance.view")
    if project is None:
        return None
    return get_project_finance_summary(project_id, user=user)


def get_global_finance_summary(user=None):
    """
    Return aggregated portfolio and per-project finance totals with fail-closed authorization.
    Reuses `_build_financial_summary_report()` to preserve Decimal precision, deleted-record
    and deleted-project exclusions, and existing invoice/expense/payment calculation rules.
    - Missing / unauthenticated / inactive: raises PermissionDenied.
    - Client: scoped strictly to own active projects, stripped of internal/studio fields.
    - Founder / Admin with `finance.view`: full global portfolio and per-project summary.
    - Deprecated Co-Founder / invalid role / Admin without `finance.view`: raises PermissionDenied.
    """
    from apps.dashboard.selectors import _build_financial_summary_report

    if not is_active_authenticated_user(user):
        raise PermissionDenied("Authentication is required to view financial summary.")

    if getattr(user, "role", None) == UserRole.CLIENT:
        if not has_active_client_profile(user):
            return {
                "invoice_total": Decimal("0.00"),
                "paid_amount": Decimal("0.00"),
                "outstanding_amount": Decimal("0.00"),
                "pending_invoice_total": Decimal("0.00"),
                "projects": [],
            }
        report = _build_financial_summary_report(client_id=user.client_id)
        summary = report["summary"]
        return {
            "invoice_total": summary["invoice_total"],
            "paid_amount": summary["paid_amount"],
            "outstanding_amount": summary["outstanding_amount"],
            "pending_invoice_total": summary["outstanding_amount"],
            "projects": [
                {
                    "project_id": row["project_id"],
                    "project_name": row["project_name"],
                    "invoice_total": row["invoice_total"],
                    "paid_amount": row["paid_amount"],
                    "outstanding_amount": row["outstanding_amount"],
                    "pending_invoice_total": row["pending_invoice_total"],
                }
                for row in report["projects"]
            ],
        }

    enforce_permission(user, "finance.view", entity_type="FinanceSummary", entity_id="global")
    report = _build_financial_summary_report()
    summary = report["summary"]
    return {
        **summary,
        "pending_invoice_total": summary["outstanding_amount"],
        "projects": report["projects"],
    }


def get_project_site_progress(project_id, user=None, *, required_permission="site_progress.view"):
    """Return site progress data for an active project, or None when not found."""
    if required_permission == "site_progress.view":
        mode = authorize_scoped_object(
            user,
            "site_progress.view",
            entity_type="Project",
            entity_id=project_id,
        )
        if mode is None:
            return None
    elif required_permission == "site_progress.manage":
        if not authorize_studio_object(
            user,
            "site_progress.manage",
            entity_type="Project",
            entity_id=project_id,
        ):
            return None
    else:
        raise PermissionDenied("Invalid site progress permission requested.")

    project = get_active_project(project_id, user=user, required_permission=required_permission)
    if project is None:
        return None

    return {
        "project_id": project.pk,
        "project_name": project.name,
        "status": project.status,
        "is_active": project.is_active,
        "progress_percent": project.progress_percent,
        "milestone_summary": get_project_milestone_summary(project_id),
    }


def list_project_queries(project_id, user=None, status=None):
    """
    Return active queries for a project, authorized and scoped to `user`.
    """
    from apps.projects.models import ClientQuery

    if not is_active_authenticated_user(user):
        return ClientQuery.objects.none()
    if get_active_project(project_id, user=user, required_permission="queries.view") is None:
        return ClientQuery.objects.none()

    queryset = ClientQuery.objects.filter(project_id=project_id).select_related(
        "project", "project__client", "created_by", "resolved_by"
    )
    queryset = authorize_scoped_queryset(
        queryset,
        user,
        "queries.view",
        client_field="project__client_id",
        entity_type="ClientQuery",
        entity_id=project_id,
    )

    if status:
        norm_status = str(status).strip().lower()
        queryset = queryset.filter(status=norm_status)

    return queryset


def get_query(query_id, user=None):
    """
    Return a single active ClientQuery, authorized and scoped to `user`.
    Returns None if missing/unauth/inactive, soft-deleted, or belonging to another client.
    """
    from apps.projects.models import ClientQuery

    mode = authorize_scoped_object(
        user,
        ("queries.view", "queries.manage"),
        entity_type="ClientQuery",
        entity_id=query_id,
    )
    if mode is None:
        return None

    try:
        query = (
            ClientQuery.objects.select_related("project", "project__client", "created_by", "resolved_by")
            .get(pk=query_id)
        )
    except ClientQuery.DoesNotExist:
        return None

    if getattr(query.project, "is_deleted", False):
        return None

    if mode == "client":
        if not getattr(user, "client_id", None) or query.project.client_id != user.client_id:
            log_cross_project_client_denial(user, entity_type="ClientQuery", entity_id=query_id)
            return None

    return query


def list_query_comments(query_id, user=None):
    """
    Return active comments for a query, authorized and scoped to `user`.
    Clients receive ONLY `client_visible` comments.
    """
    from apps.projects.constants import CommentVisibility
    from apps.projects.models import ClientQueryComment

    if not is_active_authenticated_user(user):
        return ClientQueryComment.objects.none()

    query = get_query(query_id, user=user)
    if query is None:
        return ClientQueryComment.objects.none()

    queryset = ClientQueryComment.objects.filter(query_id=query_id).select_related("author")
    if getattr(user, "role", None) == UserRole.CLIENT:
        queryset = queryset.filter(visibility=CommentVisibility.CLIENT_VISIBLE)

    return queryset


def get_query_comment(query_id, comment_id, user=None):
    """
    Return a single active ClientQueryComment belonging to `query_id`, authorized and scoped to `user`.
    """
    from apps.projects.constants import CommentVisibility
    from apps.projects.models import ClientQueryComment

    if not is_active_authenticated_user(user):
        return None

    query = get_query(query_id, user=user)
    if query is None:
        return None

    try:
        comment = (
            ClientQueryComment.objects.select_related("author", "query", "query__project")
            .get(pk=comment_id, query_id=query_id)
        )
    except ClientQueryComment.DoesNotExist:
        return None

    if getattr(user, "role", None) == UserRole.CLIENT and comment.visibility != CommentVisibility.CLIENT_VISIBLE:
        return None

    return comment


def list_project_tasks(project_id, *, column=None, user=None):
    """Return active Kanban tasks for a project for authorized studio callers."""
    from apps.projects.models import ProjectTask

    queryset = ProjectTask.objects.filter(project_id=project_id, project__is_deleted=False)
    queryset = authorize_studio_queryset(
        queryset,
        user,
        "site_progress.view",
        entity_type="ProjectTask",
        entity_id=project_id,
    )
    if get_active_project(project_id, user=user, required_permission="site_progress.view") is None:
        return ProjectTask.objects.none()
    if column is not None:
        queryset = queryset.filter(column=column)
    return queryset.order_by("order", "id")


def get_project_task(task_id, *, project_id=None, user=None):
    """Return an active ProjectTask or None for authorized studio callers."""
    from apps.projects.models import ProjectTask

    if not authorize_studio_object(
        user,
        ("site_progress.view", "site_progress.manage"),
        entity_type="ProjectTask",
        entity_id=task_id,
    ):
        return None
    queryset = ProjectTask.objects.select_related("project").filter(project__is_deleted=False)
    if project_id is not None:
        queryset = queryset.filter(project_id=project_id)
    try:
        return queryset.get(pk=task_id)
    except ProjectTask.DoesNotExist:
        return None


def list_project_site_issues(project_id, *, status=None, priority=None, user=None):
    """Return active Site Issues for a project for authorized studio callers."""
    from apps.projects.models import SiteIssue

    queryset = SiteIssue.objects.select_related("project", "resolved_by").filter(
        project_id=project_id,
        project__is_deleted=False,
    )
    queryset = authorize_studio_queryset(
        queryset,
        user,
        "site_progress.view",
        entity_type="SiteIssue",
        entity_id=project_id,
    )
    if get_active_project(project_id, user=user, required_permission="site_progress.view") is None:
        return SiteIssue.objects.none()
    if status is not None:
        queryset = queryset.filter(status=status)
    if priority is not None:
        queryset = queryset.filter(priority=priority)
    return queryset.order_by("-created_at", "-id")


def get_site_issue(issue_id, *, project_id=None, user=None):
    """Return an active SiteIssue or None for authorized studio callers."""
    from apps.projects.models import SiteIssue

    if not authorize_studio_object(
        user,
        ("site_progress.view", "site_progress.manage"),
        entity_type="SiteIssue",
        entity_id=issue_id,
    ):
        return None
    try:
        queryset = SiteIssue.objects.select_related("project", "resolved_by").filter(project__is_deleted=False)
        if project_id is not None:
            queryset = queryset.filter(project_id=project_id)
        return queryset.get(pk=issue_id)
    except SiteIssue.DoesNotExist:
        return None


def list_project_daily_logs(project_id, *, user=None):
    """
    Return active Daily Logs for a project for authorized studio callers:
    - Missing / unauthenticated / inactive user -> `.none()`.
    - Client / CO_FOUNDER / invalid role / Admin without `site_progress.view` -> `PermissionDenied`.
    - Active Founder or permitted Admin -> active logs for active project (`.none()` if missing/deleted).
    """
    from apps.projects.models import DailyLog

    queryset = DailyLog.objects.select_related("project", "created_by").filter(
        project_id=project_id,
        project__is_deleted=False,
    ).order_by("-date", "-created_at", "-id")
    return authorize_studio_queryset(
        queryset,
        user,
        "site_progress.view",
        entity_type="DailyLog",
        entity_id=project_id,
    )


_DAILY_LOG_OBJECT_PERMISSIONS = ("site_progress.view", "site_progress.manage")


def get_daily_log(daily_log_id, *, project_id=None, user=None, required_permission="site_progress.view"):
    """
    Return an active DailyLog or None for authorized studio callers:
    - Missing / unauthenticated / inactive user -> `None`.
    - Client / CO_FOUNDER / invalid role / Admin without required `site_progress.*` permission -> `PermissionDenied`.
    """
    from apps.projects.models import DailyLog

    if not isinstance(required_permission, str) or required_permission not in _DAILY_LOG_OBJECT_PERMISSIONS:
        raise PermissionDenied("Invalid daily log permission requested.")

    if not authorize_studio_object(
        user,
        required_permission,
        entity_type="DailyLog",
        entity_id=daily_log_id,
    ):
        return None
    try:
        queryset = DailyLog.objects.select_related("project", "created_by").filter(project__is_deleted=False)
        if project_id is not None:
            queryset = queryset.filter(project_id=project_id)
        return queryset.get(pk=daily_log_id)
    except DailyLog.DoesNotExist:
        return None
