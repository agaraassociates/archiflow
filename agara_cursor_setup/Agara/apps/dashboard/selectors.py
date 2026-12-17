from decimal import Decimal

from django.db.models import Count, Sum
from django.db.models.functions import Coalesce
from rest_framework.exceptions import PermissionDenied

from apps.accounts.models import UserRole
from apps.boq.models import BOQItem
from apps.calendar.constants import MilestoneStatus
from apps.calendar.models import ProjectMilestone
from apps.clients.models import Client
from apps.core.permissions import (
    enforce_permission,
    has_active_client_profile,
    is_active_authenticated_user,
)
from apps.projects.constants import ACTIVE_PROJECT_STATUSES, ProjectStatus
from apps.projects.finance_calculations import _calculate_project_finance_summary
from apps.projects.models import Project
from apps.projects.progress_calculations import get_project_milestone_summary
from apps.quotations.constants import QuotationStatus
from apps.quotations.models import Quotation


def _active_boq_items(*, project_ids=None):
    queryset = BOQItem.objects.filter(
        is_deleted=False,
        category__is_deleted=False,
        category__floor_area__is_deleted=False,
        category__floor_area__boq__is_deleted=False,
        category__floor_area__boq__project__is_deleted=False,
    ).select_related(
        "category",
        "category__floor_area",
        "category__floor_area__boq",
        "material",
    )
    if project_ids is not None:
        queryset = queryset.filter(category__floor_area__boq__project_id__in=project_ids)
    return queryset


def _active_projects(*, client_id=None, project_id=None, status=None):
    queryset = Project.objects.filter(is_deleted=False).select_related("client")
    if client_id is not None:
        queryset = queryset.filter(client_id=client_id)
    if project_id is not None:
        queryset = queryset.filter(pk=project_id)
    if status is not None:
        queryset = queryset.filter(status=status)
    return queryset


def _quotation_status_counts(*, project_ids):
    counts = {status: 0 for status, _ in QuotationStatus.CHOICES}
    rows = (
        Quotation.objects.filter(project_id__in=project_ids, is_deleted=False)
        .values("status")
        .annotate(total=Count("id"))
    )
    for row in rows:
        counts[row["status"]] = row["total"]
    return counts


def _build_project_summary_report(*, client_id=None, project_id=None, status=None):
    """Private pure builder for non-financial project summary reports."""
    projects = _active_projects(client_id=client_id, project_id=project_id, status=status)
    project_ids = list(projects.values_list("pk", flat=True))

    by_status = {choice[0]: 0 for choice in ProjectStatus.CHOICES}
    status_rows = projects.values("status").annotate(total=Count("id"))
    for row in status_rows:
        by_status[row["status"]] = row["total"]

    project_rows = []
    for project in projects.order_by("name"):
        project_rows.append(
            {
                "id": project.pk,
                "name": project.name,
                "client_id": project.client_id,
                "client_name": project.client.name,
                "status": project.status,
                "is_active": project.is_active,
                "progress_percent": project.progress_percent,
                "milestone_summary": get_project_milestone_summary(project.pk),
            }
        )

    return {
        "summary": {
            "total_projects": len(project_ids),
            "active_projects": projects.filter(status__in=ACTIVE_PROJECT_STATUSES).count(),
            "completed_projects": by_status.get(ProjectStatus.COMPLETED, 0),
            "on_hold_projects": by_status.get(ProjectStatus.ON_HOLD, 0),
            "cancelled_projects": by_status.get(ProjectStatus.CANCELLED, 0),
            "by_status": by_status,
            "quotation_status_counts": _quotation_status_counts(project_ids=project_ids)
            if project_ids
            else {status: 0 for status, _ in QuotationStatus.CHOICES},
        },
        "projects": project_rows,
    }


def get_project_summary_report(*, client_id=None, project_id=None, status=None, user=None):
    """Return studio project summary report for active Founders or Admins with `reports.view`."""
    enforce_permission(user, "reports.view", entity_type="Report", entity_id="project-summary")
    return _build_project_summary_report(client_id=client_id, project_id=project_id, status=status)


def has_finance_access(user):
    """
    Return True iff `user` is an active authenticated user permitted to view financial data:
    - Active Founder: True.
    - Active Admin: True ONLY when `restrictions` is a dict and `restrictions["finance.view"]` is boolean True.
    - Inactive users, Client, deprecated Co-Founder, None, AnonymousUser, invalid roles, or malformed/legacy restrictions: False.
    """
    if not is_active_authenticated_user(user):
        return False

    role = getattr(user, "role", None)
    if role == UserRole.FOUNDER:
        return True
    if role == UserRole.ADMIN:
        restrictions = getattr(user, "restrictions", None)
        if not isinstance(restrictions, dict):
            return False
        finance_permission = restrictions.get("finance.view")
        return type(finance_permission) is bool and finance_permission is True
    return False


def _build_boq_summary_report(*, client_id=None, project_id=None, include_finance=False):
    """Private pure builder for BOQ summary reports; financial fields included only when `include_finance` is True."""
    projects = _active_projects(client_id=client_id, project_id=project_id)
    project_ids = list(projects.values_list("pk", flat=True))
    items = _active_boq_items(project_ids=project_ids or [])

    total_boq_value = items.aggregate(total=Coalesce(Sum("amount"), Decimal("0.00")))["total"] if include_finance else None
    item_count = items.count()

    project_rows = []
    for project in projects.order_by("name"):
        project_items = items.filter(category__floor_area__boq__project_id=project.pk)

        category_rows = []
        if include_finance:
            project_total = project_items.aggregate(total=Coalesce(Sum("amount"), Decimal("0.00")))["total"]
            category_totals = (
                project_items.values(
                    "category_id",
                    "category__name",
                    "category__floor_area__name",
                )
                .annotate(total=Coalesce(Sum("amount"), Decimal("0.00")))
                .order_by("category__floor_area__name", "category__name")
            )
            for row in category_totals:
                category_rows.append(
                    {
                        "category_id": row["category_id"],
                        "category_name": row["category__name"],
                        "floor_area_name": row["category__floor_area__name"],
                        "total": row["total"],
                    }
                )
        else:
            category_rows_raw = (
                project_items.values(
                    "category_id",
                    "category__name",
                    "category__floor_area__name",
                )
                .distinct()
                .order_by("category__floor_area__name", "category__name")
            )
            for row in category_rows_raw:
                category_rows.append(
                    {
                        "category_id": row["category_id"],
                        "category_name": row["category__name"],
                        "floor_area_name": row["category__floor_area__name"],
                    }
                )

        project_row = {
            "project_id": project.pk,
            "project_name": project.name,
            "client_id": project.client_id,
            "client_name": project.client.name,
            "item_count": project_items.count(),
            "categories": category_rows,
        }
        if include_finance:
            project_row["boq_total"] = project_total
        project_rows.append(project_row)

    summary = {
        "project_count": len(project_ids),
        "item_count": item_count,
    }
    if include_finance:
        summary["total_boq_value"] = total_boq_value

    return {
        "summary": summary,
        "projects": project_rows,
    }


def get_boq_summary_report(*, client_id=None, project_id=None, user=None):
    """Return studio BOQ summary report requiring `reports.view`, scrubbing financials without `finance.view`."""
    enforce_permission(user, "reports.view", entity_type="Report", entity_id="boq-summary")
    return _build_boq_summary_report(
        client_id=client_id,
        project_id=project_id,
        include_finance=has_finance_access(user),
    )


def _aggregate_finance_for_projects(*, project_ids, date_from=None, date_to=None):
    summary = {
        "invoice_total": Decimal("0.00"),
        "expense_total": Decimal("0.00"),
        "payment_total": Decimal("0.00"),
        "paid_amount": Decimal("0.00"),
        "outstanding_amount": Decimal("0.00"),
        "overdue_invoice_count": 0,
        "overdue_invoice_amount": Decimal("0.00"),
    }

    project_rows = []
    for project_id in project_ids:
        if date_from is not None or date_to is not None:
            finance = _finance_summary_for_project_with_dates(
                project_id=project_id,
                date_from=date_from,
                date_to=date_to,
            )
        else:
            finance = _calculate_project_finance_summary(project_id)
        project_rows.append({"project_id": project_id, **finance})
        summary["invoice_total"] += finance["invoice_total"]
        summary["expense_total"] += finance["expense_total"]
        summary["payment_total"] += finance["payment_total"]
        summary["paid_amount"] += finance["paid_amount"]
        summary["outstanding_amount"] += finance["outstanding_amount"]
        summary["overdue_invoice_count"] += finance["overdue_invoice_count"]
        summary["overdue_invoice_amount"] += finance["overdue_invoice_amount"]

    return summary, project_rows


def _finance_summary_for_project_with_dates(*, project_id, date_from=None, date_to=None):
    from apps.projects.constants import InvoiceStatus
    from apps.projects.models import Expense, Invoice, Payment
    from django.utils import timezone

    invoices = Invoice.objects.filter(project_id=project_id)
    expenses = Expense.objects.filter(project_id=project_id)
    payments = Payment.objects.filter(project_id=project_id)

    if date_from is not None:
        invoices = invoices.filter(issued_date__gte=date_from)
        expenses = expenses.filter(expense_date__gte=date_from)
        payments = payments.filter(payment_date__gte=date_from)
    if date_to is not None:
        invoices = invoices.filter(issued_date__lte=date_to)
        expenses = expenses.filter(expense_date__lte=date_to)
        payments = payments.filter(payment_date__lte=date_to)

    invoice_total = invoices.aggregate(total=Coalesce(Sum("amount"), Decimal("0.00")))["total"]
    expense_total = expenses.aggregate(total=Coalesce(Sum("amount"), Decimal("0.00")))["total"]
    payment_total = payments.aggregate(total=Coalesce(Sum("amount"), Decimal("0.00")))["total"]
    paid_amount = (
        invoices.filter(status=InvoiceStatus.PAID).aggregate(total=Coalesce(Sum("amount"), Decimal("0.00")))["total"]
    )
    pending_invoices = invoices.filter(status=InvoiceStatus.PENDING)
    outstanding_amount = pending_invoices.aggregate(total=Coalesce(Sum("amount"), Decimal("0.00")))["total"]
    today = timezone.localdate()
    overdue_invoices = pending_invoices.filter(due_date__lt=today)
    overdue_invoice_count = overdue_invoices.count()
    overdue_invoice_amount = overdue_invoices.aggregate(total=Coalesce(Sum("amount"), Decimal("0.00")))["total"]

    return {
        "invoice_total": invoice_total,
        "expense_total": expense_total,
        "payment_total": payment_total,
        "paid_amount": paid_amount,
        "outstanding_amount": outstanding_amount,
        "pending_invoice_total": outstanding_amount,
        "overdue_invoice_count": overdue_invoice_count,
        "overdue_invoice_amount": overdue_invoice_amount,
    }


def _build_financial_summary_report(*, client_id=None, project_id=None, date_from=None, date_to=None):
    """Private pure builder for financial summary reports used after authorization."""
    projects = _active_projects(client_id=client_id, project_id=project_id)
    project_ids = list(projects.values_list("pk", flat=True))

    summary, project_finance_rows = _aggregate_finance_for_projects(
        project_ids=project_ids,
        date_from=date_from,
        date_to=date_to,
    )

    project_map = {project.pk: project for project in projects}
    project_rows = []
    for row in project_finance_rows:
        project = project_map[row["project_id"]]
        project_rows.append(
            {
                "project_id": project.pk,
                "project_name": project.name,
                "client_id": project.client_id,
                "client_name": project.client.name,
                **{key: row[key] for key in row if key != "project_id"},
            }
        )

    return {
        "summary": summary,
        "projects": project_rows,
    }


def get_financial_summary_report(*, client_id=None, project_id=None, date_from=None, date_to=None, user=None):
    """Return studio financial summary report requiring both `reports.view` and `finance.view`."""
    enforce_permission(user, "reports.view", entity_type="Report", entity_id="financial-summary")
    enforce_permission(user, "finance.view", entity_type="Report", entity_id="financial-summary")
    return _build_financial_summary_report(
        client_id=client_id,
        project_id=project_id,
        date_from=date_from,
        date_to=date_to,
    )


def _build_client_portfolio_report(*, client_id=None, include_finance=False):
    """Private pure builder for client portfolio reports; financial fields included only when `include_finance` is True."""
    clients = Client.objects.filter(is_deleted=False)
    if client_id is not None:
        clients = clients.filter(pk=client_id)

    client_rows = []
    total_projects = 0
    for client in clients.order_by("name"):
        projects = _active_projects(client_id=client.pk)
        project_ids = list(projects.values_list("pk", flat=True))
        total_projects += len(project_ids)

        milestone_total = ProjectMilestone.objects.filter(project_id__in=project_ids).count()
        milestone_completed = ProjectMilestone.objects.filter(
            project_id__in=project_ids,
            status=MilestoneStatus.COMPLETED,
        ).count()

        row = {
            "client_id": client.pk,
            "client_name": client.name,
            "project_count": len(project_ids),
            "active_project_count": projects.filter(status__in=ACTIVE_PROJECT_STATUSES).count(),
            "milestone_total": milestone_total,
            "milestone_completed": milestone_completed,
        }
        if include_finance:
            finance_summary, _ = _aggregate_finance_for_projects(project_ids=project_ids)
            row.update(finance_summary)

        client_rows.append(row)

    return {
        "summary": {
            "total_clients": clients.count(),
            "total_projects": total_projects,
        },
        "clients": client_rows,
    }


def get_client_portfolio_report(*, client_id=None, user=None):
    """Return studio client portfolio report requiring `reports.view`, scrubbing financials without `finance.view`."""
    enforce_permission(user, "reports.view", entity_type="Report", entity_id="client-portfolio")
    return _build_client_portfolio_report(
        client_id=client_id,
        include_finance=has_finance_access(user),
    )


def get_report_data(report_type, *, client_id=None, project_id=None, status=None, date_from=None, date_to=None, user=None):
    """
    Build report payload for export requiring `reports.export` (distinct from `reports.view`).
    `FINANCIAL_SUMMARY` additionally requires `finance.view`.
    `BOQ_SUMMARY` and `CLIENT_PORTFOLIO` scrub financial fields when `has_finance_access(user)` is False.
    """
    from apps.dashboard.constants import ReportType

    enforce_permission(user, "reports.export", entity_type="Report", entity_id=report_type or "export")

    if report_type == ReportType.PROJECT_SUMMARY:
        return _build_project_summary_report(
            client_id=client_id,
            project_id=project_id,
            status=status,
        )
    if report_type == ReportType.BOQ_SUMMARY:
        return _build_boq_summary_report(
            client_id=client_id,
            project_id=project_id,
            include_finance=has_finance_access(user),
        )
    if report_type == ReportType.FINANCIAL_SUMMARY:
        enforce_permission(user, "finance.view", entity_type="Report", entity_id=report_type)
        return _build_financial_summary_report(
            client_id=client_id,
            project_id=project_id,
            date_from=date_from,
            date_to=date_to,
        )
    if report_type == ReportType.CLIENT_PORTFOLIO:
        return _build_client_portfolio_report(
            client_id=client_id,
            include_finance=has_finance_access(user),
        )
    return None


def _calculate_active_boq_value():
    """Private pure helper returning total BOQ value across active BOQ items."""
    return _active_boq_items().aggregate(total=Coalesce(Sum("amount"), Decimal("0.00")))["total"]


def get_active_boq_value(user=None):
    """Return total active BOQ value for Founders or Admins with `finance.view`."""
    enforce_permission(user, "finance.view", entity_type="FinanceHelper", entity_id="active_boq_value")
    return _calculate_active_boq_value()


def _calculate_pending_approvals_count():
    """Private pure aggregate helper counting designs under review and sent quotations on active projects."""
    from apps.designs.constants import DesignStatus
    from apps.designs.models import Design
    from apps.quotations.constants import QuotationStatus
    from apps.quotations.models import Quotation

    design_count = Design.objects.filter(
        is_deleted=False,
        status=DesignStatus.UNDER_REVIEW,
        project__is_deleted=False,
        project__status__in=ACTIVE_PROJECT_STATUSES,
    ).count()
    quotation_count = Quotation.objects.filter(
        is_deleted=False,
        status=QuotationStatus.SENT,
        project__is_deleted=False,
        project__status__in=ACTIVE_PROJECT_STATUSES,
    ).count()
    return design_count + quotation_count


def get_pending_approvals_count(user=None):
    """Return studio-wide count of items awaiting approval; requires `reports.view`."""
    enforce_permission(
        user,
        "reports.view",
        entity_type="DashboardHelper",
        entity_id="pending_approvals_count",
    )
    return _calculate_pending_approvals_count()


def _calculate_execution_progress_percent(*, projects=None):
    """Private pure aggregate helper returning average manual progress for in-progress projects."""
    from django.db.models import Avg

    queryset = projects if projects is not None else Project.objects.filter(is_deleted=False)
    average = queryset.filter(
        status=ProjectStatus.IN_PROGRESS,
        progress_percent__isnull=False,
    ).aggregate(avg=Avg("progress_percent"))["avg"]
    if average is None:
        return 0
    return int(round(average))


def get_execution_progress_percent(*, projects=None, user=None):
    """
    Return average manual progress for in-progress projects with fail-closed caller authorization:
    - Missing / unauthenticated / inactive / deprecated Co-Founder / invalid role -> PermissionDenied.
    - Admin -> requires `reports.view`.
    - Founder -> allowed across studio or passed `projects`.
    - Active Client -> strictly scoped to own active client projects (empty-safe 0 if missing/deleted profile).
    """
    if not is_active_authenticated_user(user):
        raise PermissionDenied("Authentication is required to view execution progress metrics.")

    if getattr(user, "role", None) == UserRole.CLIENT:
        if not has_active_client_profile(user):
            return 0
        base = projects if projects is not None else Project.objects.filter(is_deleted=False)
        scoped_projects = base.filter(client_id=user.client_id, is_deleted=False)
        return _calculate_execution_progress_percent(projects=scoped_projects)

    enforce_permission(
        user,
        "reports.view",
        entity_type="DashboardHelper",
        entity_id="execution_progress_percent",
    )
    return _calculate_execution_progress_percent(projects=projects)


def _calculate_portfolio_revenue(*, project_ids):
    """Private pure helper returning total paid invoice amount across provided project IDs."""
    if not project_ids:
        return Decimal("0.00")

    summary, _ = _aggregate_finance_for_projects(project_ids=project_ids)
    return summary["paid_amount"]


def get_portfolio_revenue(*, project_ids, user=None):
    """Return total paid invoice revenue across project IDs for Founders or Admins with `finance.view`."""
    enforce_permission(user, "finance.view", entity_type="FinanceHelper", entity_id="portfolio_revenue")
    return _calculate_portfolio_revenue(project_ids=project_ids)


def get_approval_queue(*, limit=6):
    """Build approval queue items from designs and quotations awaiting action."""
    from apps.designs.constants import DesignStatus
    from apps.designs.models import Design
    from apps.quotations.constants import QuotationStatus
    from apps.quotations.models import Quotation

    items = []

    designs = (
        Design.objects.filter(
            is_deleted=False,
            status=DesignStatus.UNDER_REVIEW,
            project__is_deleted=False,
            project__status__in=ACTIVE_PROJECT_STATUSES,
        )
        .select_related("project", "project__client")
        .order_by("-updated_at")[:limit]
    )
    for design in designs:
        items.append(
            {
                "id": f"design:{design.pk}",
                "title": design.name,
                "description": "Design is under internal review.",
                "project_name": design.project.name,
                "priority": "high",
                "action_label": "Review",
                "href": f"/app/projects/{design.project_id}/designs",
            }
        )

    remaining = limit - len(items)
    if remaining > 0:
        quotations = (
            Quotation.objects.filter(
                is_deleted=False,
                status=QuotationStatus.SENT,
                project__is_deleted=False,
                project__status__in=ACTIVE_PROJECT_STATUSES,
            )
            .select_related("project", "project__client")
            .order_by("-updated_at")[:remaining]
        )
        for quotation in quotations:
            items.append(
                {
                    "id": f"quotation:{quotation.pk}",
                    "title": quotation.title,
                    "description": "Quotation sent and awaiting client response.",
                    "project_name": quotation.project.name,
                    "priority": "medium",
                    "action_label": "Quote",
                    "href": f"/quotations/{quotation.pk}",
                }
            )

    return items


def get_dashboard_data(user=None, *, upcoming_days=30):
    """
    Return studio dashboard KPIs, upcoming calendar events, and business alerts.
    Studio-only: requires active Founder or Admin with `reports.view`; denies Client, CO_FOUNDER,
    missing/anonymous/inactive/invalid-role users with `PermissionDenied`.
    """
    from apps.calendar.selectors import _get_upcoming_calendar_events
    from apps.dashboard.business_alerts import get_business_alerts

    enforce_permission(user, "reports.view", entity_type="Dashboard", entity_id="studio")
    has_finance = has_finance_access(user)

    projects = Project.objects.filter(is_deleted=False)
    project_ids = list(projects.values_list("pk", flat=True))
    active_projects = projects.filter(status__in=ACTIVE_PROJECT_STATUSES).count()
    pending_approvals = _calculate_pending_approvals_count()
    execution_percent = _calculate_execution_progress_percent(projects=projects)

    alerts = get_business_alerts(days=upcoming_days, user=user)

    kpis = {
        "active_projects": active_projects,
        "pending_approvals": pending_approvals,
        "execution_percent": execution_percent,
        "approvals_percent": min(100, pending_approvals * 10),
    }
    if has_finance:
        kpis["revenue"] = _calculate_portfolio_revenue(project_ids=project_ids)

    payload = {
        "total_clients": Client.objects.filter(is_deleted=False).count(),
        "total_projects": projects.count(),
        "active_projects": active_projects,
        "completed_projects": projects.filter(status=ProjectStatus.COMPLETED).count(),
        "kpis": kpis,
        "approval_queue": get_approval_queue(limit=6),
        "upcoming_events": list(_get_upcoming_calendar_events(days=upcoming_days)),
        "business_alerts": alerts,
    }
    if has_finance:
        payload["active_boq_value"] = _calculate_active_boq_value()

    return payload


def _empty_client_dashboard_payload():
    return {
        "total_clients": 1,
        "total_projects": 0,
        "active_projects": 0,
        "completed_projects": 0,
        "pending_invoice_count": 0,
        "outstanding_invoice_balance": Decimal("0.00"),
        "kpis": {
            "active_projects": 0,
            "pending_approvals": 0,
            "execution_percent": 0,
            "approvals_percent": 0,
        },
        "approval_queue": [],
        "upcoming_events": [],
        "business_alerts": [],
    }


def get_client_dashboard_data(user=None, *, upcoming_days=30):
    """
    Return dashboard KPIs, upcoming calendar events, and business alerts scoped strictly to the Client.
    Never exposes company-wide revenue, expenses, profit, or other clients' data.
    - Client: allowed without `reports.view` / `finance.view` (empty-safe if missing/deleted client record).
    - Admin: requires `reports.view`.
    - Founder: allowed.
    - Missing / unauthenticated / inactive / CO_FOUNDER / invalid role: raises PermissionDenied.
    """
    from datetime import timedelta
    from django.db.models import Sum
    from django.db.models.functions import Coalesce
    from django.utils import timezone
    from apps.calendar.models import CalendarEvent
    from apps.dashboard.business_alerts import get_business_alerts
    from apps.designs.constants import DesignStatus
    from apps.designs.models import Design
    from apps.projects.constants import ACTIVE_PROJECT_STATUSES, InvoiceStatus, ProjectStatus
    from apps.projects.models import Invoice, Project

    if not is_active_authenticated_user(user):
        raise PermissionDenied("Authentication is required to view dashboard data.")

    role = getattr(user, "role", None)
    if role == UserRole.CLIENT:
        if not has_active_client_profile(user):
            return _empty_client_dashboard_payload()
        client_id = user.client_id
    else:
        enforce_permission(user, "reports.view", entity_type="Dashboard", entity_id="client_portal")
        client_id = getattr(user, "client_id", None)
        if not client_id:
            return _empty_client_dashboard_payload()

    projects = Project.objects.filter(client_id=client_id, is_deleted=False)
    project_ids = list(projects.values_list("pk", flat=True))
    active_projects = projects.filter(status__in=ACTIVE_PROJECT_STATUSES).count()
    completed_projects = projects.filter(status=ProjectStatus.COMPLETED).count()
    execution_percent = _calculate_execution_progress_percent(projects=projects)

    designs = (
        Design.objects.filter(
            project_id__in=project_ids,
            is_deleted=False,
            status=DesignStatus.UNDER_REVIEW,
            project__status__in=ACTIVE_PROJECT_STATUSES,
        )
        .select_related("project")
        .order_by("-updated_at")[:6]
    )
    approval_queue = [
        {
            "id": f"design:{design.pk}",
            "title": design.name,
            "description": "Design is under review.",
            "project_name": design.project.name,
            "priority": "high",
            "action_label": "Review",
            "href": f"/app/projects/{design.project_id}/designs",
        }
        for design in designs
    ]
    pending_approvals = len(approval_queue)

    invoices = Invoice.objects.filter(project_id__in=project_ids, is_deleted=False)
    pending_invoices = invoices.filter(status=InvoiceStatus.PENDING)
    pending_invoice_count = pending_invoices.count()
    outstanding_balance = pending_invoices.aggregate(total=Coalesce(Sum("amount"), Decimal("0.00")))["total"]

    today = timezone.localdate()
    end_date = today + timedelta(days=upcoming_days)
    upcoming_events = list(
        CalendarEvent.objects.filter(
            event_date__gte=today,
            event_date__lte=end_date,
            project_id__in=project_ids,
            project__is_deleted=False,
            project__status__in=ACTIVE_PROJECT_STATUSES,
        ).select_related("project", "project__client").order_by("event_date", "start_time", "title")
    )

    client_alerts = get_business_alerts(days=upcoming_days, user=user)

    return {
        "total_clients": 1,
        "total_projects": len(project_ids),
        "active_projects": active_projects,
        "completed_projects": completed_projects,
        "pending_invoice_count": pending_invoice_count,
        "outstanding_invoice_balance": outstanding_balance,
        "kpis": {
            "active_projects": active_projects,
            "pending_approvals": pending_approvals,
            "execution_percent": execution_percent,
            "approvals_percent": min(100, pending_approvals * 10),
        },
        "approval_queue": approval_queue,
        "upcoming_events": upcoming_events,
        "business_alerts": client_alerts,
    }
