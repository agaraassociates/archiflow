from django.db import models

from apps.calendar.constants import CalendarEventType, MilestoneStatus
from apps.core.models import SoftDeleteModel, TimeStampedModel
from apps.projects.models import Project


class ActiveCalendarEventManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False)


class CalendarEvent(TimeStampedModel, SoftDeleteModel):
    project = models.ForeignKey(
        Project,
        on_delete=models.PROTECT,
        related_name="calendar_events",
    )
    event_type = models.CharField(max_length=32, choices=CalendarEventType.CHOICES)
    title = models.CharField(max_length=255)
    event_date = models.DateField()
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    location = models.CharField(max_length=255, blank=True, default="")
    description = models.TextField(blank=True, default="")

    objects = ActiveCalendarEventManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ["event_date", "start_time", "title"]
        indexes = [
            models.Index(fields=["project", "is_deleted"]),
            models.Index(fields=["event_type"]),
            models.Index(fields=["event_date"]),
        ]

    def __str__(self):
        return self.title


class ActiveProjectMilestoneManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False)


class ProjectMilestone(TimeStampedModel, SoftDeleteModel):
    project = models.ForeignKey(
        Project,
        on_delete=models.PROTECT,
        related_name="milestones",
    )
    title = models.CharField(max_length=255)
    milestone_date = models.DateField()
    status = models.CharField(
        max_length=32,
        choices=MilestoneStatus.CHOICES,
        default=MilestoneStatus.DEFAULT,
    )
    calendar_event = models.ForeignKey(
        CalendarEvent,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="linked_milestones",
    )

    objects = ActiveProjectMilestoneManager()
    all_objects = models.Manager()

    class Meta:
        ordering = ["milestone_date", "title"]
        indexes = [
            models.Index(fields=["project", "is_deleted"]),
            models.Index(fields=["status"]),
            models.Index(fields=["milestone_date"]),
        ]

    def __str__(self):
        return self.title
