from datetime import datetime, time, timedelta

from django.utils import timezone

from apps.accounts.models import UserRole
from apps.calendar.constants import CalendarEventType, MilestoneStatus
from apps.calendar.models import CalendarEvent, ProjectMilestone
from apps.core.permissions import (
    enforce_permission,
    has_active_client_profile,
    is_active_authenticated_user,
)
from apps.designs.constants import DesignStatus
from apps.designs.models import Design
from apps.projects.constants import ACTIVE_PROJECT_STATUSES, InvoiceStatus, ProjectStatus
from apps.projects.finance_calculations import is_invoice_overdue
from apps.projects.models import Invoice, Project
from apps.quotations.constants import QuotationStatus
from apps.quotations.models import Quotation

ALERT_WINDOW_DAYS = 30
WARNING_WINDOW_DAYS = 7
DEFAULT_EVENT_TIME = time(9, 0)

ALERT_TYPE_PRIORITY = {
    "payment": 6,
    "deadline": 5,
    "site_visit": 4,
    "calendar": 3,
    "project_status": 2,
    "approval": 1,
}


def _project_snapshot(project):
    return {
        "id": project.pk,
        "name": project.name,
        "client_id": project.client_id,
        "client_name": project.client.name,
    }


def _local_end_of_day(value_date):
    naive = datetime.combine(value_date, time(23, 59, 59))
    return timezone.make_aware(naive, timezone.get_current_timezone())


def _local_event_datetime(value_date, start_time=None):
    event_time = start_time or DEFAULT_EVENT_TIME
    naive = datetime.combine(value_date, event_time)
    return timezone.make_aware(naive, timezone.get_current_timezone())


def _make_alert(
    *,
    alert_type,
    source_type,
    source_id,
    title,
    description,
    project,
    severity,
    due_at,
    href,
):
    return {
        "id": f"{source_type}:{source_id}",
        "type": alert_type,
        "title": title,
        "description": description,
        "project": _project_snapshot(project),
        "severity": severity,
        "due_at": due_at,
        "source_type": source_type,
        "source_id": str(source_id),
        "href": href,
    }


def _milestone_severity(milestone_date, today):
    if milestone_date < today:
        return "critical"
    if milestone_date == today:
        return "warning"
    return "info"


def _event_severity(event_date, today):
    if event_date == today:
        return "critical"
    if today < event_date <= today + timedelta(days=WARNING_WINDOW_DAYS):
        return "warning"
    return "info"


def _deadline_alerts(*, today, end_date, client_id=None):
    milestones = ProjectMilestone.objects.filter(
        is_deleted=False,
        status__in=(MilestoneStatus.UPCOMING, MilestoneStatus.DELAYED),
        project__is_deleted=False,
        project__status__in=ACTIVE_PROJECT_STATUSES,
    ).select_related("project", "project__client")
    if client_id is not None:
        milestones = milestones.filter(project__client_id=client_id)

    alerts = []
    for milestone in milestones:
        milestone_date = milestone.milestone_date
        include = milestone_date <= end_date or (
            milestone.status == MilestoneStatus.DELAYED and milestone_date < today
        )
        if not include:
            continue

        if milestone_date < today:
            description = f"Milestone overdue since {milestone_date.isoformat()}"
        elif milestone_date == today:
            description = f"Milestone due {milestone_date.isoformat()}"
        else:
            description = f"Milestone due {milestone_date.isoformat()}"

        alerts.append(
            _make_alert(
                alert_type="deadline",
                source_type="project_milestone",
                source_id=milestone.pk,
                title=f"{milestone.title} — {milestone.project.name}",
                description=description,
                project=milestone.project,
                severity=_milestone_severity(milestone_date, today),
                due_at=_local_end_of_day(milestone_date),
                href="/site-progress",
            )
        )
    return alerts


def _approval_alerts(*, client_id=None, include_quotations=True):
    alerts = []

    designs = Design.objects.filter(
        is_deleted=False,
        status=DesignStatus.UNDER_REVIEW,
        project__is_deleted=False,
        project__status__in=ACTIVE_PROJECT_STATUSES,
    ).select_related("project", "project__client")
    if client_id is not None:
        designs = designs.filter(project__client_id=client_id)

    for design in designs:
        alerts.append(
            _make_alert(
                alert_type="approval",
                source_type="design",
                source_id=design.pk,
                title=f"{design.name} pending review — {design.project.name}",
                description="Design is under internal review.",
                project=design.project,
                severity="warning",
                due_at=design.updated_at,
                href=f"/app/projects/{design.project_id}/designs",
            )
        )

    if include_quotations:
        quotations = Quotation.objects.filter(
            is_deleted=False,
            status=QuotationStatus.SENT,
            project__is_deleted=False,
            project__status__in=ACTIVE_PROJECT_STATUSES,
        ).select_related("project", "project__client")
        if client_id is not None:
            quotations = quotations.filter(project__client_id=client_id)

        for quotation in quotations:
            alerts.append(
                _make_alert(
                    alert_type="approval",
                    source_type="quotation",
                    source_id=quotation.pk,
                    title=f"{quotation.title} awaiting response — {quotation.project.name}",
                    description="Quotation sent and awaiting client response.",
                    project=quotation.project,
                    severity="warning",
                    due_at=quotation.updated_at,
                    href=f"/quotations/{quotation.pk}",
                )
            )

    return alerts


def _calendar_event_alerts(*, today, end_date, event_type, alert_type, href, client_id=None):
    events = CalendarEvent.objects.filter(
        is_deleted=False,
        event_type=event_type,
        event_date__gte=today,
        event_date__lte=end_date,
        project__is_deleted=False,
        project__status__in=ACTIVE_PROJECT_STATUSES,
    ).select_related("project", "project__client")
    if client_id is not None:
        events = events.filter(project__client_id=client_id)

    alerts = []
    for event in events:
        alerts.append(
            _make_alert(
                alert_type=alert_type,
                source_type="calendar_event",
                source_id=event.pk,
                title=f"{event.title} — {event.project.name}",
                description=event.description or f"Scheduled for {event.event_date.isoformat()}",
                project=event.project,
                severity=_event_severity(event.event_date, today),
                due_at=_local_event_datetime(event.event_date, event.start_time),
                href=href,
            )
        )
    return alerts


def _project_status_alerts(*, client_id=None):
    projects = Project.objects.filter(
        is_deleted=False,
        status=ProjectStatus.ON_HOLD,
    ).select_related("client")
    if client_id is not None:
        projects = projects.filter(client_id=client_id)

    alerts = []
    for project in projects:
        alerts.append(
            _make_alert(
                alert_type="project_status",
                source_type="project",
                source_id=project.pk,
                title=f"{project.name} on hold",
                description="Project status is on hold.",
                project=project,
                severity="warning",
                due_at=project.updated_at,
                href=f"/app/projects/{project.pk}",
            )
        )
    return alerts


def _build_payment_alerts(*, today, client_id=None):
    invoices = Invoice.objects.filter(
        is_deleted=False,
        status=InvoiceStatus.PENDING,
        project__is_deleted=False,
    ).select_related("project", "project__client")
    if client_id is not None:
        invoices = invoices.filter(project__client_id=client_id)

    alerts = []
    for invoice in invoices:
        if not is_invoice_overdue(invoice):
            continue

        invoice_label = invoice.invoice_number or f"Invoice #{invoice.pk}"
        alerts.append(
            _make_alert(
                alert_type="payment",
                source_type="invoice",
                source_id=invoice.pk,
                title=f"Invoice overdue — {invoice.project.name}",
                description=(
                    f"{invoice_label}: {invoice.amount} due since "
                    f"{invoice.due_date.isoformat()}"
                ),
                project=invoice.project,
                severity="critical",
                due_at=_local_end_of_day(invoice.due_date),
                href="/finance",
            )
        )
    return alerts


def _payment_alerts(*, today=None, user=None):
    """
    Build overdue invoice alerts with fail-closed caller authorization.
    - Missing/unauthenticated/inactive user: returns `[]`.
    - Client: strictly own-client overdue invoices.
    - Admin: requires `reports.view` and `finance.view`.
    - Founder: all studio overdue invoices.
    """
    target_date = today or timezone.localdate()
    if not is_active_authenticated_user(user):
        return []
    if getattr(user, "role", None) == UserRole.CLIENT:
        if not has_active_client_profile(user):
            return []
        return _build_payment_alerts(today=target_date, client_id=user.client_id)
    enforce_permission(user, "reports.view", entity_type="BusinessAlert", entity_id="payment")
    enforce_permission(user, "finance.view", entity_type="BusinessAlert", entity_id="payment")
    return _build_payment_alerts(today=target_date)


def dedupe_business_alerts(alerts):
    """Keep the highest-priority alert when the same source id matches multiple types."""
    deduped = {}
    for alert in alerts:
        existing = deduped.get(alert["id"])
        if existing is None or ALERT_TYPE_PRIORITY[alert["type"]] > ALERT_TYPE_PRIORITY[existing["type"]]:
            deduped[alert["id"]] = alert
    return list(deduped.values())


def get_business_alerts(*, days=ALERT_WINDOW_DAYS, user=None):
    """
    Compute dashboard business alerts with fail-closed caller authorization.
    - Missing/unauthenticated/inactive user: returns `[]`.
    - Client: strictly own-client scoped alerts.
    - Admin: requires `reports.view`; omits payment alerts when lacking `finance.view`.
    - Founder: full studio alerts.
    - Deprecated Co-Founder / invalid role: raises PermissionDenied.
    """
    if not is_active_authenticated_user(user):
        return []

    from apps.dashboard.selectors import has_finance_access

    role = getattr(user, "role", None)
    if role == UserRole.CLIENT:
        if not has_active_client_profile(user):
            return []
        client_id = user.client_id
        include_payment = True
    else:
        enforce_permission(user, "reports.view", entity_type="BusinessAlert", entity_id="dashboard")
        client_id = None
        include_payment = has_finance_access(user)

    today = timezone.localdate()
    end_date = today + timedelta(days=days)

    alerts = []
    if include_payment:
        alerts.extend(_build_payment_alerts(today=today, client_id=client_id))
    alerts.extend(_deadline_alerts(today=today, end_date=end_date, client_id=client_id))
    alerts.extend(
        _calendar_event_alerts(
            today=today,
            end_date=end_date,
            event_type=CalendarEventType.SITE_VISIT,
            alert_type="site_visit",
            href="/site-progress",
            client_id=client_id,
        )
    )
    alerts.extend(
        _calendar_event_alerts(
            today=today,
            end_date=end_date,
            event_type=CalendarEventType.CLIENT_MEETING,
            alert_type="calendar",
            href="/calendar",
            client_id=client_id,
        )
    )
    alerts.extend(_project_status_alerts(client_id=client_id))
    alerts.extend(_approval_alerts(client_id=client_id, include_quotations=(role != UserRole.CLIENT)))

    deduped = dedupe_business_alerts(alerts)
    deduped.sort(key=lambda item: (item["due_at"], item["id"]))
    return deduped
