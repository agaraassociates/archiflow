from django.contrib import admin

from apps.calendar.models import CalendarEvent, ProjectMilestone


@admin.register(CalendarEvent)
class CalendarEventAdmin(admin.ModelAdmin):
    list_display = ("title", "project", "event_type", "event_date", "start_time", "is_deleted")
    list_filter = ("is_deleted", "event_type", "event_date")
    search_fields = ("title", "project__name", "location")
    readonly_fields = ("created_at", "updated_at", "deleted_at", "deleted_by")

    def get_queryset(self, request):
        return CalendarEvent.all_objects.select_related("project")

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ProjectMilestone)
class ProjectMilestoneAdmin(admin.ModelAdmin):
    list_display = ("title", "project", "milestone_date", "status", "calendar_event", "is_deleted")
    list_filter = ("is_deleted", "status", "milestone_date")
    search_fields = ("title", "project__name")
    readonly_fields = ("created_at", "updated_at", "deleted_at", "deleted_by")

    def get_queryset(self, request):
        return ProjectMilestone.all_objects.select_related("project", "calendar_event")

    def has_delete_permission(self, request, obj=None):
        return False
