from datetime import datetime

from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.calendar.selectors import get_active_project_milestone, list_project_milestones
from apps.calendar.serializers import ProjectMilestoneSerializer, ProjectMilestoneUpdateSerializer
from apps.calendar.services import (
    InvalidCalendarEventError,
    InvalidProjectError,
    ProjectMilestoneNotFoundError,
    create_project_milestone,
    soft_delete_project_milestone,
    update_project_milestone,
)
from apps.core.permissions import (
    IsAdminOrClientReadOnly,
    IsAdminUser,
    IsStudioOrClientScoped,
    IsStudioPermission,
    RequireActionPermission,
)
from apps.projects.constants import IssuePriority, IssueStatus, TaskColumn
from apps.projects.selectors import (
    get_active_project,
    get_daily_log,
    get_project_site_progress,
    get_project_task,
    get_site_issue,
    list_project_daily_logs,
    list_project_site_issues,
    list_project_tasks,
)
from apps.projects.serializers import (
    DailyLogCreateSerializer,
    DailyLogSerializer,
    DailyLogUpdateSerializer,
    ProjectProgressSerializer,
    ProjectProgressUpdateSerializer,
    ProjectScopedMilestoneCreateSerializer,
    ProjectTaskCreateSerializer,
    ProjectTaskSerializer,
    ProjectTaskUpdateSerializer,
    SiteIssueCreateSerializer,
    SiteIssueSerializer,
    SiteIssueUpdateSerializer,
)
from apps.projects.services import (
    DailyLogNotFoundError,
    InvalidDailyLogError,
    InvalidProjectError as ProjectInvalidProjectError,
    InvalidSiteIssueError,
    ProjectNotFoundError,
    ProjectTaskNotFoundError,
    SiteIssueNotFoundError,
    create_daily_log,
    create_project_task,
    create_site_issue,
    soft_delete_daily_log,
    soft_delete_project_task,
    soft_delete_site_issue,
    update_daily_log,
    update_project_progress,
    update_project_task,
    update_site_issue,
)


class SiteProgressPagination(PageNumberPagination):
    page_size = 20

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


class ProjectProgressView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [IsAuthenticated(), IsStudioOrClientScoped("site_progress.view", client_allowed_methods=("GET", "HEAD", "OPTIONS"))]
        return [IsAuthenticated(), IsStudioPermission("site_progress.manage")]

    def get(self, request, project_id):
        progress = get_project_site_progress(project_id, user=request.user)
        if progress is None:
            return _error_response(
                {"non_field_errors": ["Project not found."]},
                status.HTTP_404_NOT_FOUND,
            )

        serializer = ProjectProgressSerializer(progress)
        return Response({"success": True, "data": serializer.data})

    def patch(self, request, project_id):
        project = get_active_project(
            project_id,
            user=request.user,
            required_permission="site_progress.manage",
        )
        if project is None:
            return _error_response(
                {"non_field_errors": ["Project not found."]},
                status.HTTP_404_NOT_FOUND,
            )

        serializer = ProjectProgressUpdateSerializer(data=request.data)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        try:
            update_project_progress(
                user=request.user,
                project=project,
                progress_percent=serializer.validated_data["progress_percent"],
                request=request,
            )
        except ProjectNotFoundError as exc:
            return _error_response(
                {"non_field_errors": [exc.message]},
                status.HTTP_404_NOT_FOUND,
            )

        progress = get_project_site_progress(
            project_id,
            user=request.user,
            required_permission="site_progress.manage",
        )
        if progress is None:
            return _error_response(
                {"non_field_errors": ["Project not found."]},
                status.HTTP_404_NOT_FOUND,
            )
        return Response(
            {"success": True, "data": ProjectProgressSerializer(progress).data},
            status=status.HTTP_200_OK,
        )


class ProjectSiteMilestoneListCreateView(APIView):
    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [IsAuthenticated(), IsStudioOrClientScoped("site_progress.view", client_allowed_methods=("GET", "HEAD", "OPTIONS"))]
        return [IsAuthenticated(), IsStudioPermission("site_progress.manage")]

    def get(self, request, project_id):
        if get_active_project(project_id, user=request.user, required_permission="site_progress.view") is None:
            return _error_response(
                {"non_field_errors": ["Project not found."]},
                status.HTTP_404_NOT_FOUND,
            )

        status_filter = request.query_params.get("status")
        date_from, error = _parse_date(request.query_params.get("date_from"), "date_from")
        if error:
            return _error_response(error, status.HTTP_400_BAD_REQUEST)
        date_to, error = _parse_date(request.query_params.get("date_to"), "date_to")
        if error:
            return _error_response(error, status.HTTP_400_BAD_REQUEST)

        queryset = list_project_milestones(
            project_id=project_id,
            status=status_filter,
            date_from=date_from,
            date_to=date_to,
            user=request.user,
            required_permission="site_progress.view",
        )
        paginator = SiteProgressPagination()
        page = paginator.paginate_queryset(queryset, request)
        return paginator.get_paginated_response(ProjectMilestoneSerializer(page, many=True).data)

    def post(self, request, project_id):
        project = get_active_project(project_id, user=request.user, required_permission="site_progress.manage")
        if project is None:
            return _error_response(
                {"non_field_errors": ["Project not found."]},
                status.HTTP_404_NOT_FOUND,
            )

        serializer = ProjectScopedMilestoneCreateSerializer(
            data=request.data,
            context={"project": project},
        )
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        try:
            milestone = create_project_milestone(
                user=request.user,
                validated_data=serializer.validated_data,
                request=request,
                required_permission="site_progress.manage",
            )
        except InvalidProjectError as exc:
            return _error_response({"project_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except InvalidCalendarEventError as exc:
            return _error_response({"calendar_event_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        return Response(
            {"success": True, "data": ProjectMilestoneSerializer(milestone).data},
            status=status.HTTP_201_CREATED,
        )


class SiteMilestoneListCreateView(APIView):
    permission_classes = [IsAuthenticated, RequireActionPermission]
    action_permissions = {
        "GET": "site_progress.view",
        "POST": "site_progress.manage",
    }

    def get(self, request):
        project_id = request.query_params.get("project_id")
        status_filter = request.query_params.get("status")
        date_from, error = _parse_date(request.query_params.get("date_from"), "date_from")
        if error:
            return _error_response(error, status.HTTP_400_BAD_REQUEST)
        date_to, error = _parse_date(request.query_params.get("date_to"), "date_to")
        if error:
            return _error_response(error, status.HTTP_400_BAD_REQUEST)

        if project_id is not None and not project_id.isdigit():
            return _error_response({"project_id": ["Invalid project ID."]}, status.HTTP_400_BAD_REQUEST)

        queryset = list_project_milestones(
            project_id=int(project_id) if project_id else None,
            status=status_filter,
            date_from=date_from,
            date_to=date_to,
            user=request.user,
            required_permission="site_progress.view",
        )
        paginator = SiteProgressPagination()
        page = paginator.paginate_queryset(queryset, request)
        return paginator.get_paginated_response(ProjectMilestoneSerializer(page, many=True).data)

    def post(self, request):
        from apps.calendar.serializers import ProjectMilestoneCreateSerializer

        serializer = ProjectMilestoneCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        try:
            milestone = create_project_milestone(
                user=request.user,
                validated_data=serializer.validated_data,
                request=request,
                required_permission="site_progress.manage",
            )
        except InvalidProjectError as exc:
            return _error_response({"project_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except InvalidCalendarEventError as exc:
            return _error_response({"calendar_event_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        return Response(
            {"success": True, "data": ProjectMilestoneSerializer(milestone).data},
            status=status.HTTP_201_CREATED,
        )


class SiteMilestoneDetailView(APIView):
    permission_classes = [IsAuthenticated, RequireActionPermission]
    action_permissions = {
        "GET": "site_progress.view",
        "PATCH": "site_progress.manage",
        "PUT": "site_progress.manage",
        "DELETE": "site_progress.manage",
    }

    def get(self, request, milestone_id):
        milestone = get_active_project_milestone(
            milestone_id,
            user=request.user,
            required_permission="site_progress.view",
        )
        if milestone is None:
            return _error_response(
                {"non_field_errors": ["Project milestone not found."]},
                status.HTTP_404_NOT_FOUND,
            )
        return Response({"success": True, "data": ProjectMilestoneSerializer(milestone).data})

    def patch(self, request, milestone_id):
        milestone = get_active_project_milestone(
            milestone_id,
            user=request.user,
            required_permission="site_progress.manage",
        )
        if milestone is None:
            return _error_response(
                {"non_field_errors": ["Project milestone not found."]},
                status.HTTP_404_NOT_FOUND,
            )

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
                required_permission="site_progress.manage",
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
            required_permission="site_progress.manage",
        )
        if milestone is None:
            return _error_response(
                {"non_field_errors": ["Project milestone not found."]},
                status.HTTP_404_NOT_FOUND,
            )

        try:
            soft_delete_project_milestone(
                user=request.user,
                milestone=milestone,
                request=request,
                required_permission="site_progress.manage",
            )
        except ProjectMilestoneNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except InvalidProjectError as exc:
            return _error_response({"project_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        return Response({"success": True}, status=status.HTTP_200_OK)


class ProjectTaskListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [IsAuthenticated(), IsStudioPermission("site_progress.view")]
        return [IsAuthenticated(), IsStudioPermission("site_progress.manage")]

    def get(self, request, project_id):
        project = get_active_project(project_id, user=request.user)
        if project is None:
            return _error_response(
                {"non_field_errors": ["Project not found."]},
                status.HTTP_404_NOT_FOUND,
            )

        column = request.query_params.get("column")
        if column is not None:
            valid_columns = dict(TaskColumn.CHOICES)
            if column not in valid_columns:
                return _error_response(
                    {"column": [f"Invalid column '{column}'."]},
                    status.HTTP_400_BAD_REQUEST,
                )

        tasks = list_project_tasks(project_id, column=column, user=request.user)
        serializer = ProjectTaskSerializer(tasks, many=True)
        return Response(
            {
                "success": True,
                "count": len(serializer.data),
                "data": serializer.data,
            },
            status=status.HTTP_200_OK,
        )

    def post(self, request, project_id):
        project = get_active_project(project_id, user=request.user)
        if project is None:
            return _error_response(
                {"non_field_errors": ["Project not found."]},
                status.HTTP_404_NOT_FOUND,
            )

        serializer = ProjectTaskCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        try:
            task = create_project_task(
                user=request.user,
                project_id=project_id,
                validated_data=serializer.validated_data,
                request=request,
            )
        except ProjectNotFoundError as exc:
            return _error_response(
                {"non_field_errors": [str(exc)]},
                status.HTTP_404_NOT_FOUND,
            )

        return Response(
            {
                "success": True,
                "data": ProjectTaskSerializer(task).data,
            },
            status=status.HTTP_201_CREATED,
        )


class TaskDetailView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [IsAuthenticated(), IsStudioPermission("site_progress.view")]
        return [IsAuthenticated(), IsStudioPermission("site_progress.manage")]

    def get(self, request, task_id, project_id=None):
        task = get_project_task(task_id, project_id=project_id, user=request.user)
        if task is None:
            return _error_response(
                {"non_field_errors": ["Task not found."]},
                status.HTTP_404_NOT_FOUND,
            )
        return Response(
            {
                "success": True,
                "data": ProjectTaskSerializer(task).data,
            },
            status=status.HTTP_200_OK,
        )

    def patch(self, request, task_id, project_id=None):
        task = get_project_task(task_id, project_id=project_id, user=request.user)
        if task is None:
            return _error_response(
                {"non_field_errors": ["Task not found."]},
                status.HTTP_404_NOT_FOUND,
            )

        serializer = ProjectTaskUpdateSerializer(data=request.data, partial=True)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        try:
            task = update_project_task(
                user=request.user,
                task=task,
                validated_data=serializer.validated_data,
                request=request,
            )
        except ProjectTaskNotFoundError as exc:
            return _error_response(
                {"non_field_errors": [str(exc)]},
                status.HTTP_404_NOT_FOUND,
            )
        except (InvalidProjectError, ProjectInvalidProjectError, ValueError) as exc:
            return _error_response(
                {"non_field_errors": [str(exc)]},
                status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                "success": True,
                "data": ProjectTaskSerializer(task).data,
            },
            status=status.HTTP_200_OK,
        )

    def delete(self, request, task_id, project_id=None):
        task = get_project_task(task_id, project_id=project_id, user=request.user)
        if task is None:
            return _error_response(
                {"non_field_errors": ["Task not found."]},
                status.HTTP_404_NOT_FOUND,
            )

        try:
            soft_delete_project_task(user=request.user, task=task, request=request)
        except ProjectTaskNotFoundError as exc:
            return _error_response(
                {"non_field_errors": [str(exc)]},
                status.HTTP_404_NOT_FOUND,
            )
        except (InvalidProjectError, ProjectInvalidProjectError) as exc:
            return _error_response(
                {"non_field_errors": [str(exc)]},
                status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            {
                "success": True,
                "message": "Task deleted successfully.",
            },
            status=status.HTTP_200_OK,
        )


class ProjectIssueListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [IsAuthenticated(), IsStudioPermission("site_progress.view")]
        return [IsAuthenticated(), IsStudioPermission("site_progress.manage")]

    def get(self, request, project_id):
        project = get_active_project(project_id, user=request.user)
        if project is None:
            return _error_response(
                {"non_field_errors": ["Project not found."]},
                status.HTTP_404_NOT_FOUND,
            )

        status_param = request.query_params.get("status")
        if status_param is not None:
            valid_statuses = dict(IssueStatus.CHOICES)
            if status_param not in valid_statuses:
                return _error_response(
                    {"status": [f"Invalid status '{status_param}'."]},
                    status.HTTP_400_BAD_REQUEST,
                )

        priority_param = request.query_params.get("priority")
        if priority_param is not None:
            valid_priorities = dict(IssuePriority.CHOICES)
            if priority_param not in valid_priorities:
                return _error_response(
                    {"priority": [f"Invalid priority '{priority_param}'."]},
                    status.HTTP_400_BAD_REQUEST,
                )

        issues = list_project_site_issues(
            project_id,
            status=status_param,
            priority=priority_param,
            user=request.user,
        )
        serializer = SiteIssueSerializer(issues, many=True)
        return Response(
            {
                "success": True,
                "count": len(serializer.data),
                "data": serializer.data,
            },
            status=status.HTTP_200_OK,
        )

    def post(self, request, project_id):
        project = get_active_project(project_id, user=request.user)
        if project is None:
            return _error_response(
                {"non_field_errors": ["Project not found."]},
                status.HTTP_404_NOT_FOUND,
            )

        serializer = SiteIssueCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        try:
            issue = create_site_issue(
                user=request.user,
                project_id=project_id,
                validated_data=serializer.validated_data,
                request=request,
            )
        except ProjectNotFoundError as exc:
            return _error_response(
                {"non_field_errors": [str(exc)]},
                status.HTTP_404_NOT_FOUND,
            )
        except InvalidSiteIssueError as exc:
            return _error_response(
                {"non_field_errors": [str(exc)]},
                status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                "success": True,
                "data": SiteIssueSerializer(issue).data,
            },
            status=status.HTTP_201_CREATED,
        )


class IssueDetailView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [IsAuthenticated(), IsStudioPermission("site_progress.view")]
        return [IsAuthenticated(), IsStudioPermission("site_progress.manage")]

    def get(self, request, issue_id, project_id=None):
        issue = get_site_issue(issue_id, project_id=project_id, user=request.user)
        if issue is None:
            return _error_response(
                {"non_field_errors": ["Site issue not found."]},
                status.HTTP_404_NOT_FOUND,
            )
        return Response(
            {
                "success": True,
                "data": SiteIssueSerializer(issue).data,
            },
            status=status.HTTP_200_OK,
        )

    def patch(self, request, issue_id, project_id=None):
        issue = get_site_issue(issue_id, project_id=project_id, user=request.user)
        if issue is None:
            return _error_response(
                {"non_field_errors": ["Site issue not found."]},
                status.HTTP_404_NOT_FOUND,
            )

        serializer = SiteIssueUpdateSerializer(data=request.data, partial=True)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        try:
            issue = update_site_issue(
                user=request.user,
                issue=issue,
                validated_data=serializer.validated_data,
                request=request,
            )
        except SiteIssueNotFoundError as exc:
            return _error_response(
                {"non_field_errors": [str(exc)]},
                status.HTTP_404_NOT_FOUND,
            )
        except (InvalidSiteIssueError, InvalidProjectError, ProjectInvalidProjectError, ValueError) as exc:
            return _error_response(
                {"non_field_errors": [str(exc)]},
                status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                "success": True,
                "data": SiteIssueSerializer(issue).data,
            },
            status=status.HTTP_200_OK,
        )

    def delete(self, request, issue_id, project_id=None):
        issue = get_site_issue(issue_id, project_id=project_id, user=request.user)
        if issue is None:
            return _error_response(
                {"non_field_errors": ["Site issue not found."]},
                status.HTTP_404_NOT_FOUND,
            )

        try:
            soft_delete_site_issue(user=request.user, issue=issue, request=request)
        except SiteIssueNotFoundError as exc:
            return _error_response(
                {"non_field_errors": [str(exc)]},
                status.HTTP_404_NOT_FOUND,
            )
        except (InvalidProjectError, ProjectInvalidProjectError) as exc:
            return _error_response(
                {"non_field_errors": [str(exc)]},
                status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            {
                "success": True,
                "message": "Issue deleted successfully.",
            },
            status=status.HTTP_200_OK,
        )


class ProjectDailyLogListCreateView(APIView):
    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [IsAuthenticated(), IsStudioPermission("site_progress.view")]
        return [IsAuthenticated(), IsStudioPermission("site_progress.manage")]

    def get(self, request, project_id):
        project = get_active_project(project_id, user=request.user, required_permission="site_progress.view")
        if project is None:
            return _error_response(
                {"non_field_errors": ["Project not found."]},
                status.HTTP_404_NOT_FOUND,
            )

        logs = list_project_daily_logs(
            project_id,
            user=request.user,
        )
        serializer = DailyLogSerializer(logs, many=True)
        return Response(
            {
                "success": True,
                "count": len(serializer.data),
                "data": serializer.data,
            },
            status=status.HTTP_200_OK,
        )

    def post(self, request, project_id):
        project = get_active_project(project_id, user=request.user, required_permission="site_progress.manage")
        if project is None:
            return _error_response(
                {"non_field_errors": ["Project not found."]},
                status.HTTP_404_NOT_FOUND,
            )

        serializer = DailyLogCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        try:
            log = create_daily_log(
                user=request.user,
                project_id=project_id,
                validated_data=serializer.validated_data,
                request=request,
            )
        except ProjectNotFoundError as exc:
            return _error_response(
                {"non_field_errors": [str(exc)]},
                status.HTTP_404_NOT_FOUND,
            )
        except InvalidDailyLogError as exc:
            return _error_response(
                {"non_field_errors": [str(exc)]},
                status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                "success": True,
                "data": DailyLogSerializer(log).data,
            },
            status=status.HTTP_201_CREATED,
        )


class DailyLogDetailView(APIView):
    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [IsAuthenticated(), IsStudioPermission("site_progress.view")]
        return [IsAuthenticated(), IsStudioPermission("site_progress.manage")]

    def get(self, request, log_id, project_id=None):
        log = get_daily_log(
            log_id,
            project_id=project_id,
            user=request.user,
            required_permission="site_progress.view",
        )
        if log is None:
            return _error_response(
                {"non_field_errors": ["Daily log not found."]},
                status.HTTP_404_NOT_FOUND,
            )
        return Response(
            {
                "success": True,
                "data": DailyLogSerializer(log).data,
            },
            status=status.HTTP_200_OK,
        )

    def patch(self, request, log_id, project_id=None):
        log = get_daily_log(
            log_id,
            project_id=project_id,
            user=request.user,
            required_permission="site_progress.manage",
        )
        if log is None:
            return _error_response(
                {"non_field_errors": ["Daily log not found."]},
                status.HTTP_404_NOT_FOUND,
            )

        serializer = DailyLogUpdateSerializer(data=request.data, partial=True)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        try:
            log = update_daily_log(
                user=request.user,
                daily_log=log,
                validated_data=serializer.validated_data,
                request=request,
            )
        except DailyLogNotFoundError as exc:
            return _error_response(
                {"non_field_errors": [str(exc)]},
                status.HTTP_404_NOT_FOUND,
            )
        except (InvalidDailyLogError, InvalidProjectError, ProjectInvalidProjectError, ValueError) as exc:
            return _error_response(
                {"non_field_errors": [str(exc)]},
                status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                "success": True,
                "data": DailyLogSerializer(log).data,
            },
            status=status.HTTP_200_OK,
        )

    def delete(self, request, log_id, project_id=None):
        log = get_daily_log(
            log_id,
            project_id=project_id,
            user=request.user,
            required_permission="site_progress.manage",
        )
        if log is None:
            return _error_response(
                {"non_field_errors": ["Daily log not found."]},
                status.HTTP_404_NOT_FOUND,
            )

        try:
            soft_delete_daily_log(user=request.user, daily_log=log, request=request)
        except DailyLogNotFoundError as exc:
            return _error_response(
                {"non_field_errors": [str(exc)]},
                status.HTTP_404_NOT_FOUND,
            )
        except (InvalidProjectError, ProjectInvalidProjectError) as exc:
            return _error_response(
                {"non_field_errors": [str(exc)]},
                status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            {
                "success": True,
                "message": "Daily log deleted successfully.",
            },
            status=status.HTTP_200_OK,
        )



