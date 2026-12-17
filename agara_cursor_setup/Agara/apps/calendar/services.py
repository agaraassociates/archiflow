from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from apps.audit.services import get_client_ip, log_create, log_delete, log_update
from apps.calendar.constants import MilestoneStatus
from apps.calendar.models import CalendarEvent, ProjectMilestone
from apps.core.permissions import enforce_founder_only, enforce_permission

_MILESTONE_MANAGE_PERMISSIONS = ("calendar.manage", "site_progress.manage")


def _validate_milestone_manage_permission(required_permission):
    if not isinstance(required_permission, str) or required_permission not in _MILESTONE_MANAGE_PERMISSIONS:
        raise PermissionDenied("Invalid milestone permission requested.")


class CalendarEventNotFoundError(Exception):
    def __init__(self, message="Calendar event not found."):
        self.message = message
        super().__init__(self.message)


class CalendarEventNotDeletedError(Exception):
    def __init__(self, message="Cannot permanently delete active calendar event. Move it to the Recycle Bin first."):
        self.message = message
        super().__init__(self.message)


class ProjectMilestoneNotFoundError(Exception):
    def __init__(self, message="Project milestone not found."):
        self.message = message
        super().__init__(self.message)


class ProjectMilestoneNotDeletedError(Exception):
    def __init__(self, message="Cannot permanently delete active project milestone. Move it to the Recycle Bin first."):
        self.message = message
        super().__init__(self.message)


class InvalidProjectError(Exception):
    def __init__(self, message="A valid active project is required."):
        self.message = message
        super().__init__(self.message)


class InvalidCalendarEventError(Exception):
    def __init__(self, message="A valid calendar event is required."):
        self.message = message
        super().__init__(self.message)


class InvalidDateRangeError(Exception):
    def __init__(self, message="End time must be after start time."):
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


def _require_active_calendar_event(calendar_event):
    event_id = getattr(calendar_event, "pk", None)
    if calendar_event is None or event_id is None or getattr(calendar_event, "is_deleted", False):
        raise InvalidCalendarEventError()
    db_event = _lock_queryset(
        CalendarEvent.all_objects.select_related("project").filter(
            pk=event_id,
            is_deleted=False,
            project__is_deleted=False,
        )
    ).first()
    if db_event is None:
        raise InvalidCalendarEventError()
    return db_event


def _validate_event_times(*, start_time, end_time):
    if start_time and end_time and end_time <= start_time:
        raise InvalidDateRangeError()


def calendar_event_to_audit_dict(event):
    return {
        "id": event.pk,
        "project_id": event.project_id,
        "event_type": event.event_type,
        "title": event.title,
        "event_date": event.event_date.isoformat(),
        "start_time": event.start_time.isoformat() if event.start_time else None,
        "end_time": event.end_time.isoformat() if event.end_time else None,
        "location": event.location,
        "description": event.description,
        "is_deleted": event.is_deleted,
    }


def milestone_to_audit_dict(milestone):
    return {
        "id": milestone.pk,
        "project_id": milestone.project_id,
        "title": milestone.title,
        "milestone_date": milestone.milestone_date.isoformat(),
        "status": milestone.status,
        "calendar_event_id": milestone.calendar_event_id,
        "is_deleted": milestone.is_deleted,
    }


def create_calendar_event(*, user, validated_data, request=None):
    enforce_permission(user, "calendar.manage", request=request, entity_type="CalendarEvent")
    _validate_event_times(
        start_time=validated_data.get("start_time"),
        end_time=validated_data.get("end_time"),
    )

    with transaction.atomic():
        project = _require_active_project(validated_data["project"])
        event = CalendarEvent.objects.create(
            project=project,
            event_type=validated_data["event_type"],
            title=validated_data["title"].strip(),
            event_date=validated_data["event_date"],
            start_time=validated_data.get("start_time"),
            end_time=validated_data.get("end_time"),
            location=validated_data.get("location", "").strip(),
            description=validated_data.get("description", "").strip(),
        )
        log_create(
            user=user,
            entity_type="CalendarEvent",
            entity_id=event.pk,
            new_value=calendar_event_to_audit_dict(event),
            ip_address=get_client_ip(request),
        )
    return event


def update_calendar_event(*, user, event, validated_data, request=None):
    event_id = getattr(event, "pk", None)
    enforce_permission(user, "calendar.manage", request=request, entity_type="CalendarEvent", entity_id=event_id)

    if event is None or event_id is None:
        raise CalendarEventNotFoundError()

    with transaction.atomic():
        fresh_event = _lock_queryset(
            CalendarEvent.all_objects.select_related("project").filter(pk=event_id)
        ).first()
        if fresh_event is None or fresh_event.is_deleted:
            raise CalendarEventNotFoundError()

        old_value = calendar_event_to_audit_dict(fresh_event)
        update_fields = ["updated_at"]

        if "project" in validated_data:
            target_project = _require_active_project(validated_data["project"])
            if (
                target_project.pk != fresh_event.project_id
                and ProjectMilestone.objects.filter(calendar_event=fresh_event)
                .exclude(project_id=target_project.pk)
                .exists()
            ):
                raise InvalidCalendarEventError(
                    "Cannot move calendar event to another project while linked milestones belong to a different project."
                )
            fresh_event.project = target_project
            update_fields.append("project")
        else:
            _require_active_project(fresh_event.project)

        if "event_type" in validated_data:
            fresh_event.event_type = validated_data["event_type"]
            update_fields.append("event_type")
        if "title" in validated_data:
            fresh_event.title = validated_data["title"].strip()
            update_fields.append("title")
        if "event_date" in validated_data:
            fresh_event.event_date = validated_data["event_date"]
            update_fields.append("event_date")
        if "start_time" in validated_data:
            fresh_event.start_time = validated_data["start_time"]
            update_fields.append("start_time")
        if "end_time" in validated_data:
            fresh_event.end_time = validated_data["end_time"]
            update_fields.append("end_time")
        if "location" in validated_data:
            fresh_event.location = validated_data["location"].strip()
            update_fields.append("location")
        if "description" in validated_data:
            fresh_event.description = validated_data["description"].strip()
            update_fields.append("description")

        _validate_event_times(start_time=fresh_event.start_time, end_time=fresh_event.end_time)
        deduped_fields = list(dict.fromkeys(update_fields))
        fresh_event.save(update_fields=deduped_fields)
        log_update(
            user=user,
            entity_type="CalendarEvent",
            entity_id=fresh_event.pk,
            old_value=old_value,
            new_value=calendar_event_to_audit_dict(fresh_event),
            ip_address=get_client_ip(request),
        )

    if event is not fresh_event:
        for field in deduped_fields:
            setattr(event, field, getattr(fresh_event, field))

    return fresh_event


def soft_delete_calendar_event(*, user, event, request=None):
    event_id = getattr(event, "pk", None)
    enforce_permission(user, "calendar.manage", request=request, entity_type="CalendarEvent", entity_id=event_id)

    if event is None or event_id is None:
        raise CalendarEventNotFoundError()

    with transaction.atomic():
        fresh_event = _lock_queryset(
            CalendarEvent.all_objects.select_related("project").filter(pk=event_id)
        ).first()
        if fresh_event is None or fresh_event.is_deleted:
            raise CalendarEventNotFoundError()
        _require_active_project(fresh_event.project)

        old_value = calendar_event_to_audit_dict(fresh_event)
        fresh_event.is_deleted = True
        fresh_event.deleted_at = timezone.now()
        fresh_event.deleted_by = user
        fresh_event.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])
        log_delete(
            user=user,
            entity_type="CalendarEvent",
            entity_id=fresh_event.pk,
            old_value=old_value,
            ip_address=get_client_ip(request),
        )

    if event is not fresh_event:
        for attr in ("is_deleted", "deleted_at", "deleted_by", "updated_at"):
            setattr(event, attr, getattr(fresh_event, attr))

    return fresh_event


def permanent_delete_calendar_event(*, user, event_id, request=None):
    from apps.core.permissions import enforce_founder_only

    enforce_founder_only(
        user,
        request=request,
        entity_type="CalendarEvent",
        entity_id=event_id,
    )
    try:
        event = CalendarEvent.all_objects.select_related("project").get(pk=event_id)
    except CalendarEvent.DoesNotExist as exc:
        raise CalendarEventNotFoundError() from exc

    if not event.is_deleted:
        raise CalendarEventNotDeletedError()

    old_value = calendar_event_to_audit_dict(event)
    old_value["permanent_deleted"] = True

    with transaction.atomic():
        event.delete()
        log_delete(
            user=user,
            entity_type="CalendarEvent",
            entity_id=event_id,
            old_value=old_value,
            ip_address=get_client_ip(request),
        )
    return True


def create_project_milestone(*, user, validated_data, request=None, required_permission="calendar.manage"):
    _validate_milestone_manage_permission(required_permission)
    enforce_permission(user, required_permission, request=request, entity_type="ProjectMilestone")

    with transaction.atomic():
        project = _require_active_project(validated_data["project"])
        calendar_event = validated_data.get("calendar_event")
        if calendar_event is not None:
            calendar_event = _require_active_calendar_event(calendar_event)
            if calendar_event.project_id != project.pk:
                raise InvalidCalendarEventError("Calendar event must belong to the same project.")

        milestone = ProjectMilestone.objects.create(
            project=project,
            title=validated_data["title"].strip(),
            milestone_date=validated_data["milestone_date"],
            status=validated_data.get("status", MilestoneStatus.DEFAULT),
            calendar_event=calendar_event,
        )
        log_create(
            user=user,
            entity_type="ProjectMilestone",
            entity_id=milestone.pk,
            new_value=milestone_to_audit_dict(milestone),
            ip_address=get_client_ip(request),
        )
    return milestone


def update_project_milestone(*, user, milestone, validated_data, request=None, required_permission="calendar.manage"):
    _validate_milestone_manage_permission(required_permission)
    milestone_id = getattr(milestone, "pk", None)
    enforce_permission(
        user,
        required_permission,
        request=request,
        entity_type="ProjectMilestone",
        entity_id=milestone_id,
    )

    if milestone is None or milestone_id is None:
        raise ProjectMilestoneNotFoundError()

    with transaction.atomic():
        fresh_milestone = _lock_queryset(
            ProjectMilestone.all_objects.select_related(
                "project",
                "calendar_event",
                "calendar_event__project",
            ).filter(pk=milestone_id)
        ).first()
        if fresh_milestone is None or fresh_milestone.is_deleted:
            raise ProjectMilestoneNotFoundError()

        old_value = milestone_to_audit_dict(fresh_milestone)
        update_fields = ["updated_at"]

        if "project" in validated_data:
            target_project = _require_active_project(validated_data["project"])
            fresh_milestone.project = target_project
            update_fields.append("project")
        else:
            target_project = _require_active_project(fresh_milestone.project)

        if "title" in validated_data:
            fresh_milestone.title = validated_data["title"].strip()
            update_fields.append("title")
        if "milestone_date" in validated_data:
            fresh_milestone.milestone_date = validated_data["milestone_date"]
            update_fields.append("milestone_date")
        if "status" in validated_data:
            fresh_milestone.status = validated_data["status"]
            update_fields.append("status")

        if "calendar_event" in validated_data:
            raw_event = validated_data["calendar_event"]
            if raw_event is not None:
                effective_event = _require_active_calendar_event(raw_event)
            else:
                effective_event = None
            fresh_milestone.calendar_event = effective_event
            update_fields.append("calendar_event")
        elif fresh_milestone.calendar_event_id is not None:
            effective_event = _require_active_calendar_event(fresh_milestone.calendar_event)
        else:
            effective_event = None

        if effective_event is not None and effective_event.project_id != target_project.pk:
            raise InvalidCalendarEventError("Calendar event must belong to the same project.")

        deduped_fields = list(dict.fromkeys(update_fields))
        fresh_milestone.save(update_fields=deduped_fields)
        log_update(
            user=user,
            entity_type="ProjectMilestone",
            entity_id=fresh_milestone.pk,
            old_value=old_value,
            new_value=milestone_to_audit_dict(fresh_milestone),
            ip_address=get_client_ip(request),
        )

    if milestone is not fresh_milestone:
        for field in deduped_fields:
            setattr(milestone, field, getattr(fresh_milestone, field))

    return fresh_milestone


def soft_delete_project_milestone(*, user, milestone, request=None, required_permission="calendar.manage"):
    _validate_milestone_manage_permission(required_permission)
    milestone_id = getattr(milestone, "pk", None)
    enforce_permission(
        user,
        required_permission,
        request=request,
        entity_type="ProjectMilestone",
        entity_id=milestone_id,
    )

    if milestone is None or milestone_id is None:
        raise ProjectMilestoneNotFoundError()

    with transaction.atomic():
        fresh_milestone = _lock_queryset(
            ProjectMilestone.all_objects.select_related("project").filter(pk=milestone_id)
        ).first()
        if fresh_milestone is None or fresh_milestone.is_deleted:
            raise ProjectMilestoneNotFoundError()
        _require_active_project(fresh_milestone.project)

        old_value = milestone_to_audit_dict(fresh_milestone)
        fresh_milestone.is_deleted = True
        fresh_milestone.deleted_at = timezone.now()
        fresh_milestone.deleted_by = user
        fresh_milestone.save(update_fields=["is_deleted", "deleted_at", "deleted_by", "updated_at"])
        log_delete(
            user=user,
            entity_type="ProjectMilestone",
            entity_id=fresh_milestone.pk,
            old_value=old_value,
            ip_address=get_client_ip(request),
        )

    if milestone is not fresh_milestone:
        for attr in ("is_deleted", "deleted_at", "deleted_by", "updated_at"):
            setattr(milestone, attr, getattr(fresh_milestone, attr))

    return fresh_milestone


def permanent_delete_project_milestone(*, user, milestone_id, request=None):
    from apps.core.permissions import enforce_founder_only

    enforce_founder_only(
        user,
        request=request,
        entity_type="ProjectMilestone",
        entity_id=milestone_id,
    )
    try:
        milestone = ProjectMilestone.all_objects.select_related("project").get(pk=milestone_id)
    except ProjectMilestone.DoesNotExist as exc:
        raise ProjectMilestoneNotFoundError() from exc

    if not milestone.is_deleted:
        raise ProjectMilestoneNotDeletedError()

    old_value = milestone_to_audit_dict(milestone)
    old_value["permanent_deleted"] = True

    with transaction.atomic():
        milestone.delete()
        log_delete(
            user=user,
            entity_type="ProjectMilestone",
            entity_id=milestone_id,
            old_value=old_value,
            ip_address=get_client_ip(request),
        )
    return True
