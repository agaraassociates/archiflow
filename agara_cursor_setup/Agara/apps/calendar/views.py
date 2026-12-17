from datetime import datetime

from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.calendar.selectors import (
    get_active_calendar_event,
    get_active_project_milestone,
    get_upcoming_calendar_events,
    list_calendar_events,
    list_project_milestones,
)
from apps.calendar.serializers import (
    CalendarEventCreateSerializer,
    CalendarEventSerializer,
    CalendarEventUpdateSerializer,
    ProjectMilestoneCreateSerializer,
    ProjectMilestoneSerializer,
    ProjectMilestoneUpdateSerializer,
)
from apps.calendar.services import (
    CalendarEventNotFoundError,
    InvalidCalendarEventError,
    InvalidDateRangeError,
    InvalidProjectError,
    ProjectMilestoneNotFoundError,
    create_calendar_event,
    create_project_milestone,
    soft_delete_calendar_event,
    soft_delete_project_milestone,
    update_calendar_event,
    update_project_milestone,
)
from apps.core.permissions import (
    IsAdminUser,
    IsStudioPermission,
    RequireActionPermission,
)


class CalendarPagination(PageNumberPagination):
    page_size = 100
    page_size_query_param = "page_size"
    max_page_size = 500

    def get_paginated_response(self, data):
        return Response({
            "success": True,
            "count": self.page.paginator.count,
            "next": self.get_next_link(),
            "previous": self.get_previous_link(),
            "data": data,
        })


def _error_response(errors, status_code):
    return Response({"success": False, "errors": errors}, status=status_code)


def _parse_date(value, field_name):
    if value is None:
        return None, None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date(), None
    except ValueError:
        return None, {field_name: ["Invalid date format. Use YYYY-MM-DD."]}


class CalendarEventListCreateView(APIView):
    permission_classes = [IsAuthenticated, RequireActionPermission]
    action_permissions = {
        "GET": "calendar.view",
        "POST": "calendar.manage",
    }

    def get(self, request):
        project_id = request.query_params.get("project_id") or request.query_params.get("projectId")
        event_type = request.query_params.get("event_type") or request.query_params.get("eventType")
        if event_type == "meeting":
            event_type = "client_meeting"
        date_from_val = request.query_params.get("date_from") or request.query_params.get("dateFrom")
        date_from, error = _parse_date(date_from_val, "date_from")
        if error:
            return _error_response(error, status.HTTP_400_BAD_REQUEST)
        date_to_val = request.query_params.get("date_to") or request.query_params.get("dateTo")
        date_to, error = _parse_date(date_to_val, "date_to")
        if error:
            return _error_response(error, status.HTTP_400_BAD_REQUEST)

        if project_id is not None and not str(project_id).isdigit():
            return _error_response({"project_id": ["Invalid project ID."]}, status.HTTP_400_BAD_REQUEST)

        queryset = list_calendar_events(
            project_id=int(project_id) if project_id else None,
            event_type=event_type,
            date_from=date_from,
            date_to=date_to,
            user=request.user,
        )
        paginator = CalendarPagination()
        page = paginator.paginate_queryset(queryset, request)
        return paginator.get_paginated_response(CalendarEventSerializer(page, many=True).data)

    def post(self, request):
        serializer = CalendarEventCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)
        try:
            event = create_calendar_event(
                user=request.user,
                validated_data=serializer.validated_data,
                request=request,
            )
        except InvalidProjectError as exc:
            return _error_response({"project_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except InvalidDateRangeError as exc:
            return _error_response({"end_time": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        return Response(
            {"success": True, "event": CalendarEventSerializer(event).data},
            status=status.HTTP_201_CREATED,
        )


class CalendarEventDetailView(APIView):
    permission_classes = [IsAuthenticated, RequireActionPermission]
    action_permissions = {
        "GET": "calendar.view",
        "PATCH": "calendar.manage",
        "PUT": "calendar.manage",
        "DELETE": "calendar.manage",
    }

    def get(self, request, event_id):
        event = get_active_calendar_event(event_id, user=request.user)
        if event is None:
            return _error_response({"non_field_errors": ["Calendar event not found."]}, status.HTTP_404_NOT_FOUND)
        return Response({"success": True, "event": CalendarEventSerializer(event).data})

    def patch(self, request, event_id):
        event = get_active_calendar_event(event_id, user=request.user)
        if event is None:
            return _error_response({"non_field_errors": ["Calendar event not found."]}, status.HTTP_404_NOT_FOUND)

        serializer = CalendarEventUpdateSerializer(data=request.data, partial=True)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)
        try:
            event = update_calendar_event(
                user=request.user,
                event=event,
                validated_data=serializer.validated_data,
                request=request,
            )
        except CalendarEventNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except InvalidProjectError as exc:
            return _error_response({"project_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except InvalidCalendarEventError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except InvalidDateRangeError as exc:
            return _error_response({"end_time": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        return Response({"success": True, "event": CalendarEventSerializer(event).data})

    def delete(self, request, event_id):
        event = get_active_calendar_event(event_id, user=request.user)
        if event is None:
            return _error_response({"non_field_errors": ["Calendar event not found."]}, status.HTTP_404_NOT_FOUND)
        try:
            soft_delete_calendar_event(user=request.user, event=event, request=request)
        except CalendarEventNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except InvalidProjectError as exc:
            return _error_response({"project_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        return Response({"success": True}, status=status.HTTP_200_OK)


class ProjectMilestoneListCreateView(APIView):
    permission_classes = [IsAuthenticated, RequireActionPermission]
    action_permissions = {
        "GET": "calendar.view",
        "POST": "calendar.manage",
    }

    def get(self, request):
        project_id = request.query_params.get("project_id") or request.query_params.get("projectId")
        status_filter = request.query_params.get("status")
        date_from_val = request.query_params.get("date_from") or request.query_params.get("dateFrom")
        date_from, error = _parse_date(date_from_val, "date_from")
        if error:
            return _error_response(error, status.HTTP_400_BAD_REQUEST)
        date_to_val = request.query_params.get("date_to") or request.query_params.get("dateTo")
        date_to, error = _parse_date(date_to_val, "date_to")
        if error:
            return _error_response(error, status.HTTP_400_BAD_REQUEST)

        if project_id is not None and not str(project_id).isdigit():
            return _error_response({"project_id": ["Invalid project ID."]}, status.HTTP_400_BAD_REQUEST)

        queryset = list_project_milestones(
            project_id=int(project_id) if project_id else None,
            status=status_filter,
            date_from=date_from,
            date_to=date_to,
            user=request.user,
            required_permission="calendar.view",
        )
        paginator = CalendarPagination()
        page = paginator.paginate_queryset(queryset, request)
        return paginator.get_paginated_response(ProjectMilestoneSerializer(page, many=True).data)

    def post(self, request):
        serializer = ProjectMilestoneCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)
        try:
            milestone = create_project_milestone(
                user=request.user,
                validated_data=serializer.validated_data,
                request=request,
                required_permission="calendar.manage",
            )
        except InvalidProjectError as exc:
            return _error_response({"project_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except InvalidCalendarEventError as exc:
            return _error_response({"calendar_event_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        return Response(
            {"success": True, "data": ProjectMilestoneSerializer(milestone).data},
            status=status.HTTP_201_CREATED,
        )


class ProjectMilestoneDetailView(APIView):
    permission_classes = [IsAuthenticated, RequireActionPermission]
    action_permissions = {
        "GET": "calendar.view",
        "PATCH": "calendar.manage",
        "PUT": "calendar.manage",
        "DELETE": "calendar.manage",
    }

    def get(self, request, milestone_id):
        milestone = get_active_project_milestone(
            milestone_id,
            user=request.user,
            required_permission="calendar.view",
        )
        if milestone is None:
            return _error_response({"non_field_errors": ["Project milestone not found."]}, status.HTTP_404_NOT_FOUND)
        return Response({"success": True, "data": ProjectMilestoneSerializer(milestone).data})

    def patch(self, request, milestone_id):
        milestone = get_active_project_milestone(
            milestone_id,
            user=request.user,
            required_permission="calendar.manage",
        )
        if milestone is None:
            return _error_response({"non_field_errors": ["Project milestone not found."]}, status.HTTP_404_NOT_FOUND)

        serializer = ProjectMilestoneUpdateSerializer(
            data=request.data,
            partial=True,
            context={"milestone": milestone},
        )
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        try:
            milestone = update_project_milestone(
                user=request.user,
                milestone=milestone,
                validated_data=serializer.validated_data,
                request=request,
                required_permission="calendar.manage",
            )
        except ProjectMilestoneNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except InvalidProjectError as exc:
            return _error_response({"project_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except InvalidCalendarEventError as exc:
            return _error_response({"calendar_event_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        return Response({"success": True, "data": ProjectMilestoneSerializer(milestone).data})

    def delete(self, request, milestone_id):
        milestone = get_active_project_milestone(
            milestone_id,
            user=request.user,
            required_permission="calendar.manage",
        )
        if milestone is None:
            return _error_response({"non_field_errors": ["Project milestone not found."]}, status.HTTP_404_NOT_FOUND)
        try:
            soft_delete_project_milestone(
                user=request.user,
                milestone=milestone,
                request=request,
                required_permission="calendar.manage",
            )
        except ProjectMilestoneNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except InvalidProjectError as exc:
            return _error_response({"project_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        return Response({"success": True}, status=status.HTTP_200_OK)


class UpcomingCalendarEventsView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission("calendar.view")]

    def get(self, request):
        days = request.query_params.get("days", "30")
        if not str(days).isdigit():
            return _error_response({"days": ["Days must be a positive integer."]}, status.HTTP_400_BAD_REQUEST)
        days = int(days)
        if days <= 0:
            return _error_response({"days": ["Days must be a positive integer."]}, status.HTTP_400_BAD_REQUEST)

        events = get_upcoming_calendar_events(days=days, user=request.user)
        limit_param = request.query_params.get("limit")
        if limit_param is not None:
            if not str(limit_param).isdigit() or int(limit_param) <= 0:
                return _error_response({"limit": ["Limit must be a positive integer."]}, status.HTTP_400_BAD_REQUEST)
            limit = int(limit_param)
            events = list(events[:limit])

        paginator = CalendarPagination()
        page = paginator.paginate_queryset(events, request)
        return paginator.get_paginated_response(CalendarEventSerializer(page, many=True).data)
