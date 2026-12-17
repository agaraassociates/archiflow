from rest_framework import serializers

from apps.calendar.constants import CalendarEventType, MilestoneStatus
from apps.calendar.models import CalendarEvent, ProjectMilestone
from apps.projects.models import Project
from apps.projects.serializers import ProjectSerializer


class CalendarEventSerializer(serializers.ModelSerializer):
    project = ProjectSerializer(read_only=True)
    projectId = serializers.IntegerField(source="project_id", read_only=True)
    projectName = serializers.CharField(source="project.name", read_only=True)
    date = serializers.DateField(source="event_date", read_only=True)
    time = serializers.SerializerMethodField()
    type = serializers.SerializerMethodField()
    eventType = serializers.CharField(source="event_type", read_only=True)
    eventDate = serializers.DateField(source="event_date", read_only=True)
    startTime = serializers.TimeField(source="start_time", read_only=True)
    endTime = serializers.TimeField(source="end_time", read_only=True)
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    updatedAt = serializers.DateTimeField(source="updated_at", read_only=True)

    class Meta:
        model = CalendarEvent
        fields = [
            "id",
            "title",
            "date",
            "time",
            "type",
            "projectId",
            "projectName",
            "location",
            "description",
            "project",
            "eventType",
            "eventDate",
            "startTime",
            "endTime",
            "createdAt",
            "updatedAt",
        ]
        read_only_fields = fields

    def get_time(self, obj):
        if obj.start_time is not None:
            return obj.start_time.strftime("%H:%M:%S")
        return None

    def get_type(self, obj):
        if obj.event_type == "client_meeting":
            return "meeting"
        return obj.event_type


class CalendarEventCreateSerializer(serializers.Serializer):
    project_id = serializers.PrimaryKeyRelatedField(
        source="project",
        queryset=Project.objects.all(),
    )
    event_type = serializers.ChoiceField(choices=CalendarEventType.CHOICES)
    title = serializers.CharField(max_length=255)
    event_date = serializers.DateField()
    start_time = serializers.TimeField(required=False, allow_null=True)
    end_time = serializers.TimeField(required=False, allow_null=True)
    location = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
    description = serializers.CharField(required=False, allow_blank=True, default="")

    def to_internal_value(self, data):
        if hasattr(data, "copy"):
            data = data.copy()
        else:
            data = dict(data)
        if "projectId" in data and "project_id" not in data:
            data["project_id"] = data["projectId"]
        if "type" in data and "event_type" not in data:
            data["event_type"] = data["type"]
        if data.get("event_type") == "meeting":
            data["event_type"] = "client_meeting"
        if "date" in data and "event_date" not in data:
            data["event_date"] = data["date"]
        if "time" in data and "start_time" not in data:
            data["start_time"] = data["time"]
        return super().to_internal_value(data)

    def validate_title(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Title is required.")
        return value

    def validate(self, attrs):
        start_time = attrs.get("start_time")
        end_time = attrs.get("end_time")
        if start_time and end_time and end_time <= start_time:
            raise serializers.ValidationError({"end_time": ["End time must be after start time."]})
        return attrs


class CalendarEventUpdateSerializer(serializers.Serializer):
    project_id = serializers.PrimaryKeyRelatedField(
        source="project",
        queryset=Project.objects.all(),
        required=False,
    )
    event_type = serializers.ChoiceField(choices=CalendarEventType.CHOICES, required=False)
    title = serializers.CharField(max_length=255, required=False)
    event_date = serializers.DateField(required=False)
    start_time = serializers.TimeField(required=False, allow_null=True)
    end_time = serializers.TimeField(required=False, allow_null=True)
    location = serializers.CharField(max_length=255, required=False, allow_blank=True)
    description = serializers.CharField(required=False, allow_blank=True)

    def to_internal_value(self, data):
        if hasattr(data, "copy"):
            data = data.copy()
        else:
            data = dict(data)
        if "projectId" in data and "project_id" not in data:
            data["project_id"] = data["projectId"]
        if "type" in data and "event_type" not in data:
            data["event_type"] = data["type"]
        if data.get("event_type") == "meeting":
            data["event_type"] = "client_meeting"
        if "date" in data and "event_date" not in data:
            data["event_date"] = data["date"]
        if "time" in data and "start_time" not in data:
            data["start_time"] = data["time"]
        return super().to_internal_value(data)

    def validate_title(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Title cannot be blank.")
        return value

    def validate(self, attrs):
        start_time = attrs.get("start_time")
        end_time = attrs.get("end_time")
        if start_time and end_time and end_time <= start_time:
            raise serializers.ValidationError({"end_time": ["End time must be after start time."]})
        return attrs


class MilestoneCalendarEventSerializer(CalendarEventSerializer):
    project = None

    class Meta(CalendarEventSerializer.Meta):
        fields = [f for f in CalendarEventSerializer.Meta.fields if f != "project"]
        read_only_fields = fields


class ProjectMilestoneSerializer(serializers.ModelSerializer):
    projectId = serializers.IntegerField(source="project_id", read_only=True)
    projectName = serializers.CharField(source="project.name", read_only=True)
    milestoneDate = serializers.DateField(source="milestone_date", read_only=True)
    calendarEvent = serializers.SerializerMethodField()
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    updatedAt = serializers.DateTimeField(source="updated_at", read_only=True)

    class Meta:
        model = ProjectMilestone
        fields = [
            "id",
            "projectId",
            "projectName",
            "title",
            "milestoneDate",
            "status",
            "calendarEvent",
            "createdAt",
            "updatedAt",
        ]
        read_only_fields = fields

    def get_calendarEvent(self, obj):
        event = obj.calendar_event
        if event is None or event.is_deleted or getattr(event.project, "is_deleted", False):
            return None
        return MilestoneCalendarEventSerializer(event).data


class ProjectMilestoneCreateSerializer(serializers.Serializer):
    project_id = serializers.PrimaryKeyRelatedField(
        source="project",
        queryset=Project.objects.all(),
    )
    title = serializers.CharField(max_length=255)
    milestone_date = serializers.DateField()
    status = serializers.ChoiceField(
        choices=MilestoneStatus.CHOICES,
        required=False,
        default=MilestoneStatus.DEFAULT,
    )
    calendar_event_id = serializers.PrimaryKeyRelatedField(
        source="calendar_event",
        queryset=CalendarEvent.objects.all(),
        required=False,
        allow_null=True,
    )

    def validate_title(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Title is required.")
        return value

    def validate(self, attrs):
        project = attrs["project"]
        calendar_event = attrs.get("calendar_event")
        if calendar_event is not None and calendar_event.project_id != project.pk:
            raise serializers.ValidationError(
                {"calendar_event_id": ["Calendar event must belong to the same project."]}
            )
        return attrs


class ProjectMilestoneUpdateSerializer(serializers.Serializer):
    project_id = serializers.PrimaryKeyRelatedField(
        source="project",
        queryset=Project.objects.all(),
        required=False,
    )
    title = serializers.CharField(max_length=255, required=False)
    milestone_date = serializers.DateField(required=False)
    status = serializers.ChoiceField(choices=MilestoneStatus.CHOICES, required=False)
    calendar_event_id = serializers.PrimaryKeyRelatedField(
        source="calendar_event",
        queryset=CalendarEvent.objects.all(),
        required=False,
        allow_null=True,
    )

    def validate_title(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Title cannot be blank.")
        return value

    def validate(self, attrs):
        milestone = self.context.get("milestone")
        project = attrs.get("project")
        if project is None and milestone is not None:
            project = milestone.project

        calendar_event = attrs.get("calendar_event", serializers.empty)
        if calendar_event is serializers.empty and milestone is not None:
            calendar_event = milestone.calendar_event
        elif calendar_event is serializers.empty:
            calendar_event = None

        if calendar_event is not None and calendar_event.project_id != project.pk:
            raise serializers.ValidationError(
                {"calendar_event_id": ["Calendar event must belong to the same project."]}
            )
        return attrs
