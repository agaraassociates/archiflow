from datetime import timedelta

from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from apps.calendar.models import CalendarEvent, ProjectMilestone
from apps.core.permissions import (
    authorize_scoped_queryset,
    authorize_studio_object,
    authorize_studio_queryset,
)
from apps.projects.constants import ACTIVE_PROJECT_STATUSES


def list_calendar_events(*, project_id=None, event_type=None, date_from=None, date_to=None, user=None):
    queryset = CalendarEvent.objects.filter(project__is_deleted=False).select_related("project", "project__client")
    queryset = authorize_studio_queryset(
        queryset,
        user,
        "calendar.view",
        entity_type="CalendarEvent",
        entity_id="list",
    )
    if project_id is not None:
        queryset = queryset.filter(project_id=project_id)
    if event_type is not None:
        queryset = queryset.filter(event_type=event_type)
    if date_from is not None:
        queryset = queryset.filter(event_date__gte=date_from)
    if date_to is not None:
        queryset = queryset.filter(event_date__lte=date_to)
    return queryset


def get_active_calendar_event(event_id, user=None):
    if not authorize_studio_object(
        user,
        ("calendar.view", "calendar.manage"),
        entity_type="CalendarEvent",
        entity_id=event_id,
    ):
        return None
    try:
        return CalendarEvent.objects.filter(project__is_deleted=False).select_related(
            "project", "project__client"
        ).get(pk=event_id)
    except CalendarEvent.DoesNotExist:
        return None


_MILESTONE_VIEW_PERMISSIONS = ("calendar.view", "site_progress.view")
_MILESTONE_OBJECT_PERMISSIONS = (
    "calendar.view",
    "calendar.manage",
    "site_progress.view",
    "site_progress.manage",
)


def list_project_milestones(*, project_id=None, status=None, date_from=None, date_to=None, user=None, required_permission="calendar.view"):
    if not isinstance(required_permission, str) or required_permission not in _MILESTONE_VIEW_PERMISSIONS:
        raise PermissionDenied("Invalid milestone permission requested.")

    queryset = ProjectMilestone.objects.filter(project__is_deleted=False).select_related(
        "project",
        "project__client",
        "calendar_event",
    )
    queryset = authorize_scoped_queryset(
        queryset,
        user,
        required_permission,
        client_field="project__client_id",
        entity_type="ProjectMilestone",
        entity_id=project_id or "list",
    )
    if project_id is not None:
        queryset = queryset.filter(project_id=project_id)
    if status is not None:
        queryset = queryset.filter(status=status)
    if date_from is not None:
        queryset = queryset.filter(milestone_date__gte=date_from)
    if date_to is not None:
        queryset = queryset.filter(milestone_date__lte=date_to)
    return queryset


def get_active_project_milestone(milestone_id, user=None, *, required_permission="calendar.view"):
    if not isinstance(required_permission, str) or required_permission not in _MILESTONE_OBJECT_PERMISSIONS:
        raise PermissionDenied("Invalid milestone permission requested.")

    if not authorize_studio_object(
        user,
        required_permission,
        entity_type="ProjectMilestone",
        entity_id=milestone_id,
    ):
        return None
    try:
        return ProjectMilestone.objects.filter(project__is_deleted=False).select_related(
            "project",
            "project__client",
            "calendar_event",
        ).get(pk=milestone_id)
    except ProjectMilestone.DoesNotExist:
        return None


def _get_upcoming_calendar_events(*, days=30):
    """Private queryset builder for upcoming calendar events after authorization."""
    today = timezone.localdate()
    end_date = today + timedelta(days=days)
    return CalendarEvent.objects.filter(
        event_date__gte=today,
        event_date__lte=end_date,
        project__is_deleted=False,
        project__status__in=ACTIVE_PROJECT_STATUSES,
    ).select_related("project", "project__client").order_by("event_date", "start_time", "title")


def get_upcoming_calendar_events(*, days=30, user=None):
    """
    Return calendar events in the next `days` days for active projects for authorized studio callers.

    Active projects: planning or in_progress.
    Excludes completed, cancelled, on_hold, and soft-deleted projects/events.
    """
    queryset = _get_upcoming_calendar_events(days=days)
    return authorize_studio_queryset(
        queryset,
        user,
        "calendar.view",
        entity_type="CalendarEvent",
        entity_id="upcoming",
    )
