from datetime import datetime

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import UserRole
from apps.clients.selectors import get_active_client
from apps.core.permissions import (
    IsAdminOrClientReadOnly,
    IsAdminUser,
    IsStudioOrClientScoped,
    IsStudioPermission,
)
from apps.dashboard.constants import ReportType
from apps.dashboard.selectors import (
    get_boq_summary_report,
    get_client_portfolio_report,
    get_financial_summary_report,
    get_project_summary_report,
)
from apps.dashboard.serializers import (
    BoqSummaryReportSerializer,
    ClientPortfolioReportSerializer,
    FinancialSummaryReportSerializer,
    ProjectSummaryReportSerializer,
    ReportGeneratePdfSerializer,
    ReportPdfResultSerializer,
)
from apps.dashboard.services import (
    ClientProjectMismatchError,
    InvalidClientError,
    InvalidProjectError,
    InvalidReportTypeError,
    ReportPdfUploadError,
    generate_report_pdf_document,
)
from apps.projects.constants import ProjectStatus
from apps.projects.selectors import get_active_project


def _error_response(errors, status_code):
    return Response({"success": False, "errors": errors}, status=status_code)


def _parse_date(value, field_name):
    if value in (None, ""):
        return None, None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date(), None
    except ValueError:
        return None, {field_name: ["Invalid date format. Use YYYY-MM-DD."]}


class ReportFilterMixin:
    def _parse_common_filters(self, request):
        errors = {}
        client_id = request.query_params.get("client_id")
        project_id = request.query_params.get("project_id")
        status_filter = request.query_params.get("status")
        date_from, date_error = _parse_date(request.query_params.get("date_from"), "date_from")
        date_to, date_error_to = _parse_date(request.query_params.get("date_to"), "date_to")

        if date_error:
            errors.update(date_error)
        if date_error_to:
            errors.update(date_error_to)

        if client_id is not None:
            if not client_id.isdigit():
                errors["client_id"] = ["Invalid client ID."]
            elif get_active_client(int(client_id), user=request.user) is None:
                errors["client_id"] = ["Client not found."]

        if project_id is not None:
            if not project_id.isdigit():
                errors["project_id"] = ["Invalid project ID."]
            elif get_active_project(int(project_id), user=request.user) is None:
                errors["project_id"] = ["Project not found."]

        if status_filter:
            valid_statuses = {choice[0] for choice in ProjectStatus.CHOICES}
            if status_filter not in valid_statuses:
                errors["status"] = ["Invalid project status."]

        if errors:
            return None, errors

        return {
            "client_id": int(client_id) if client_id else None,
            "project_id": int(project_id) if project_id else None,
            "status": status_filter or None,
            "date_from": date_from,
            "date_to": date_to,
        }, None


class ReportRootView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission("reports.view")]

    def get(self, request):
        report_types = [
            {
                "type": report_type,
                "label": label,
                "endpoint": f"/api/reports/{ReportType.ENDPOINTS[report_type]}",
                "pdf_endpoint": f"/api/reports/{report_type}/generate-pdf/",
            }
            for report_type, label in ReportType.CHOICES
        ]
        return Response({"success": True, "report_types": report_types})


class ReportTypesView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission("reports.view")]

    def get(self, request):
        report_types = [
            {"type": report_type, "label": label}
            for report_type, label in ReportType.CHOICES
        ]
        return Response({"success": True, "report_types": report_types})


class ProjectSummaryReportView(ReportFilterMixin, APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission("reports.view")]

    def get(self, request):
        filters, errors = self._parse_common_filters(request)
        if errors:
            return _error_response(errors, status.HTTP_400_BAD_REQUEST)

        report = get_project_summary_report(
            client_id=filters["client_id"],
            project_id=filters["project_id"],
            status=filters["status"],
            user=request.user,
        )
        serializer = ProjectSummaryReportSerializer(report)
        return Response({"success": True, "report": serializer.data})


class BoqSummaryReportView(ReportFilterMixin, APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission("reports.view")]

    def get(self, request):
        filters, errors = self._parse_common_filters(request)
        if errors:
            return _error_response(errors, status.HTTP_400_BAD_REQUEST)

        report = get_boq_summary_report(
            client_id=filters["client_id"],
            project_id=filters["project_id"],
            user=request.user,
        )
        serializer = BoqSummaryReportSerializer(report)
        return Response({"success": True, "data": serializer.data})


class FinancialSummaryReportView(ReportFilterMixin, APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission("reports.view"), IsStudioPermission("finance.view")]

    def get(self, request):
        filters, errors = self._parse_common_filters(request)
        if errors:
            return _error_response(errors, status.HTTP_400_BAD_REQUEST)

        report = get_financial_summary_report(
            client_id=filters["client_id"],
            project_id=filters["project_id"],
            date_from=filters["date_from"],
            date_to=filters["date_to"],
            user=request.user,
        )
        serializer = FinancialSummaryReportSerializer(report)
        return Response({"success": True, "report": serializer.data})


class ClientPortfolioReportView(ReportFilterMixin, APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission("reports.view")]

    def get(self, request):
        filters, errors = self._parse_common_filters(request)
        if errors:
            return _error_response(errors, status.HTTP_400_BAD_REQUEST)

        report = get_client_portfolio_report(client_id=filters["client_id"], user=request.user)
        serializer = ClientPortfolioReportSerializer(report)
        return Response({"success": True, "report": serializer.data})


class ReportGeneratePdfView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission("reports.export")]

    def post(self, request, report_type):
        if report_type not in ReportType.ALL:
            return _error_response({"report_type": ["Invalid report type."]}, status.HTTP_404_NOT_FOUND)

        if report_type == ReportType.FINANCIAL_SUMMARY:
            from apps.core.permissions import _log_access_denied, has_studio_permission

            if not has_studio_permission(request.user, "finance.view"):
                _log_access_denied(
                    request.user,
                    entity_type="Permission",
                    entity_id="finance.view",
                    new_value={"permission": "finance.view", "report_type": report_type, "reason": "Missing finance.view permission for PDF export"},
                    request=request,
                )
                return Response(
                    {"detail": "Admin accounts require the 'finance.view' permission."},
                    status=status.HTTP_403_FORBIDDEN,
                )

        serializer = ReportGeneratePdfSerializer(data=request.data)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        validated = serializer.validated_data
        project_id = validated.get("project_id")
        if project_id is not None and get_active_project(project_id, user=request.user) is None:
            return _error_response({"project_id": ["Project not found."]}, status.HTTP_400_BAD_REQUEST)
        if get_active_client(validated["client_id"], user=request.user) is None:
            return _error_response({"client_id": ["Client not found."]}, status.HTTP_400_BAD_REQUEST)

        try:
            result = generate_report_pdf_document(
                user=request.user,
                report_type=report_type,
                client_id=validated["client_id"],
                project_id=project_id,
                status=validated.get("status") or None,
                date_from=validated.get("date_from"),
                date_to=validated.get("date_to"),
                request=request,
            )
        except InvalidReportTypeError as exc:
            return _error_response({"report_type": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except InvalidClientError as exc:
            return _error_response({"client_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except InvalidProjectError as exc:
            return _error_response({"project_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except ClientProjectMismatchError as exc:
            return _error_response({"project_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except ReportPdfUploadError as exc:
            return _error_response({"pdf": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        return Response(
            {"success": True, "result": ReportPdfResultSerializer(result).data},
            status=status.HTTP_201_CREATED,
        )


class DashboardView(APIView):
    permission_classes = [IsAuthenticated, IsStudioOrClientScoped]
    required_permission = "reports.view"
    client_allowed_methods = ("GET", "HEAD", "OPTIONS")

    def get(self, request):
        if request.user.role == UserRole.CLIENT:
            from apps.dashboard.selectors import get_client_dashboard_data
            from apps.dashboard.serializers import ClientDashboardSerializer

            dashboard = get_client_dashboard_data(user=request.user)
            serializer = ClientDashboardSerializer(dashboard)
            return Response({"success": True, "data": serializer.data})

        from apps.dashboard.selectors import get_dashboard_data
        from apps.dashboard.serializers import DashboardSerializer

        dashboard = get_dashboard_data(user=request.user)
        serializer = DashboardSerializer(dashboard)
        return Response({"success": True, "data": serializer.data})
