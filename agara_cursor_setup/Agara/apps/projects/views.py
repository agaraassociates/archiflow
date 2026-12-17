from django.db.models import Q
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.models import AuditLog
from apps.audit.services import AuditAction
from apps.accounts.models import UserRole
from apps.core.permissions import (
    CanDeleteProjects,
    CanPermanentlyDeleteRecords,
    CanRestoreProjects,
    IsAdminOrClientReadOnly,
    IsAdminUser,
    IsStudioOrClientScoped,
    IsStudioPermission,
    has_studio_permission,
    is_deleted_query_requested,
)
from apps.projects.models import Project
from apps.projects.selectors import (
    get_active_project,
    list_completed_projects,
    list_deleted_projects,
    list_projects,
)
from apps.projects.serializers import (
    ClientProjectSerializer,
    ProjectActivitySerializer,
    ProjectCreateSerializer,
    ProjectSerializer,
    ProjectUpdateSerializer,
)
from apps.projects.services import (
    InvalidClientError,
    ProjectAlreadyActiveError,
    ProjectNotDeletedError,
    ProjectNotFoundError,
    ProjectPermanentDeleteBlockedError,
    create_project,
    permanent_delete_project,
    restore_project,
    soft_delete_project,
    update_project,
)


class ProjectPagination(PageNumberPagination):
    page_size = 20

    def get_paginated_response(self, data):
        return Response(
            {
                "success": True,
                "count": self.page.paginator.count,
                "next": self.get_next_link(),
                "previous": self.get_previous_link(),
                "data": data,
            }
        )


class ProjectListCreateView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission]

    def get_permissions(self):
        if self.request.method == "GET":
            if is_deleted_query_requested(self.request):
                return [IsAuthenticated(), IsStudioPermission(("projects.restore", "projects.delete"))]
            return [IsAuthenticated(), IsStudioOrClientScoped(required_permission="projects.view", client_allowed_methods=("GET", "HEAD", "OPTIONS"))]
        return [IsAuthenticated(), IsStudioPermission(required_permission="projects.create")]

    def get(self, request):
        client_id = request.query_params.get("client_id") or request.query_params.get("clientId")
        if client_id is not None and not str(client_id).isdigit():
            return Response(
                {"success": False, "errors": {"client_id": ["Invalid client ID."]}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        is_deleted_query = is_deleted_query_requested(request)

        if is_deleted_query:
            if request.user.role == UserRole.CLIENT:
                queryset = Project.objects.none()
            else:
                queryset = list_deleted_projects(
                    client_id=int(client_id) if client_id else None,
                    user=request.user,
                )
        else:
            if request.user.role == UserRole.CLIENT:
                queryset = list_projects(user=request.user)
            else:
                queryset = list_projects(user=request.user)
                if client_id:
                    queryset = queryset.filter(client_id=int(client_id))

            status_param = request.query_params.get("status")
            exclude_status = request.query_params.get("exclude_status")
            if status_param:
                queryset = queryset.filter(status=status_param)
            elif exclude_status:
                queryset = queryset.exclude(status=exclude_status)

        paginator = ProjectPagination()
        page = paginator.paginate_queryset(queryset, request)
        if request.user.role == UserRole.CLIENT:
            serializer = ClientProjectSerializer(page, many=True)
        else:
            serializer = ProjectSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)

    def post(self, request):
        serializer = ProjectCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"success": False, "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            project = create_project(
                user=request.user,
                validated_data=serializer.validated_data,
                request=request,
            )
        except InvalidClientError as exc:
            return Response(
                {
                    "success": False,
                    "errors": {"client_id": [exc.message]},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as exc:
            from apps.accounts.services import (
                AccountConflictError,
                ClientLinkingError,
                PrivilegeEscalationError,
                UserManagementError,
            )

            if isinstance(exc, PrivilegeEscalationError):
                return Response(
                    {
                        "success": False,
                        "errors": {"non_field_errors": [exc.message]},
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )
            if isinstance(exc, ClientLinkingError):
                return Response(
                    {
                        "success": False,
                        "errors": {"account": [exc.message]},
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if isinstance(exc, AccountConflictError):
                return Response(
                    {
                        "success": False,
                        "errors": {"account": [exc.message]},
                    },
                    status=status.HTTP_409_CONFLICT,
                )
            if isinstance(exc, UserManagementError):
                return Response(
                    {
                        "success": False,
                        "errors": {"account": [exc.message]},
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            raise

        serialized = ProjectSerializer(project).data
        return Response(
            {"success": True, "data": serialized},
            status=status.HTTP_201_CREATED,
        )


class ProjectDetailView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission]

    def get_permissions(self):
        if self.request.method == "GET":
            return [IsAuthenticated(), IsStudioOrClientScoped(required_permission="projects.view", client_allowed_methods=("GET", "HEAD", "OPTIONS"))]
        if self.request.method in ("PUT", "PATCH"):
            return [IsAuthenticated(), IsStudioPermission(required_permission="projects.update")]
        if self.request.method == "DELETE":
            return [IsAuthenticated(), IsStudioPermission(required_permission="projects.delete")]
        return [IsAuthenticated(), IsStudioPermission(required_permission="projects.view")]

    def get(self, request, project_id):
        project = get_active_project(project_id, user=request.user)
        if project is None:
            return Response(
                {
                    "success": False,
                    "errors": {"non_field_errors": ["Project not found."]},
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        if request.user.role == UserRole.CLIENT:
            serialized = ClientProjectSerializer(project).data
        else:
            serialized = ProjectSerializer(project).data
        return Response(
            {"success": True, "data": serialized},
            status=status.HTTP_200_OK,
        )

    def patch(self, request, project_id):
        project = get_active_project(project_id, user=request.user)
        if project is None:
            return Response(
                {
                    "success": False,
                    "errors": {"non_field_errors": ["Project not found."]},
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = ProjectUpdateSerializer(project, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response(
                {"success": False, "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            project = update_project(
                user=request.user,
                project=project,
                validated_data=serializer.validated_data,
                request=request,
            )
        except ProjectNotFoundError as exc:
            return Response(
                {
                    "success": False,
                    "errors": {"non_field_errors": [exc.message]},
                },
                status=status.HTTP_404_NOT_FOUND,
            )
        except InvalidClientError as exc:
            return Response(
                {
                    "success": False,
                    "errors": {"client_id": [exc.message]},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as exc:
            from apps.accounts.services import (
                AccountConflictError,
                ClientLinkingError,
                PrivilegeEscalationError,
                UserManagementError,
            )

            if isinstance(exc, PrivilegeEscalationError):
                return Response(
                    {
                        "success": False,
                        "errors": {"non_field_errors": [exc.message]},
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )
            if isinstance(exc, ClientLinkingError):
                return Response(
                    {
                        "success": False,
                        "errors": {"account": [exc.message]},
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if isinstance(exc, AccountConflictError):
                return Response(
                    {
                        "success": False,
                        "errors": {"account": [exc.message]},
                    },
                    status=status.HTTP_409_CONFLICT,
                )
            if isinstance(exc, UserManagementError):
                return Response(
                    {
                        "success": False,
                        "errors": {"account": [exc.message]},
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            raise

        serialized = ProjectSerializer(project).data
        return Response(
            {"success": True, "data": serialized},
            status=status.HTTP_200_OK,
        )

    def put(self, request, project_id):
        return self.patch(request, project_id)

    def delete(self, request, project_id):
        project = get_active_project(project_id, user=request.user)
        if project is None:
            return Response(
                {
                    "success": False,
                    "errors": {"non_field_errors": ["Project not found."]},
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            soft_delete_project(user=request.user, project=project, request=request)
        except ProjectNotFoundError as exc:
            return Response(
                {
                    "success": False,
                    "errors": {"non_field_errors": [exc.message]},
                },
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response({"success": True}, status=status.HTTP_200_OK)


class ProjectActivityListView(APIView):
    """
    Read-only endpoint returning persistent audit log activities for a specific project.
    Provides a unified chronological timeline across the project and its child entities
    (Documents, Designs, Invoices, Payments, Milestones, and for staff: BOQs, Quotations).
    GET /api/projects/<project_id>/activities/
    """

    permission_classes = [IsAuthenticated, IsStudioOrClientScoped("projects.view", client_allowed_methods=("GET", "HEAD", "OPTIONS"))]

    def get_permissions(self):
        if self.request.method == "GET":
            return [IsAuthenticated(), IsStudioOrClientScoped("projects.view", client_allowed_methods=("GET", "HEAD", "OPTIONS"))]
        return [IsAuthenticated(), IsStudioPermission("projects.view")]

    def get(self, request, project_id):
        project = get_active_project(project_id, user=request.user, required_permission="projects.view")
        if project is None:
            return Response(
                {
                    "success": False,
                    "errors": {"non_field_errors": ["Project not found."]},
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        from apps.boq.models import BOQ
        from apps.calendar.models import ProjectMilestone
        from apps.designs.models import Design
        from apps.documents.constants import DocumentType
        from apps.documents.models import Document
        from apps.projects.models import ClientQuery, Invoice, Payment
        from apps.quotations.models import Quotation

        role = getattr(request.user, "role", None)
        is_founder = role == UserRole.FOUNDER
        is_client = role == UserRole.CLIENT

        # Aggregate relevant audit events for the given project, fail-closed per module permission
        q_filter = Q(entity_type="Project", entity_id=str(project.pk))

        if is_client:
            doc_ids = list(
                Document.objects.filter(project_id=project.pk, is_internal=False)
                .exclude(document_type=DocumentType.REPORT)
                .values_list("pk", flat=True)
            )
            design_ids = list(Design.objects.filter(project_id=project.pk).values_list("pk", flat=True))
            inv_ids = list(Invoice.objects.filter(project_id=project.pk).values_list("pk", flat=True))
            payment_ids = list(Payment.objects.filter(project_id=project.pk).values_list("pk", flat=True))
            milestone_ids = list(ProjectMilestone.objects.filter(project_id=project.pk).values_list("pk", flat=True))
            query_ids = list(ClientQuery.objects.filter(project_id=project.pk).values_list("pk", flat=True))
            boq_ids = []
            quotation_ids = []
        elif is_founder:
            doc_ids = list(Document.all_objects.filter(project_id=project.pk).values_list("pk", flat=True))
            design_ids = list(Design.all_objects.filter(project_id=project.pk).values_list("pk", flat=True))
            inv_ids = list(Invoice.all_objects.filter(project_id=project.pk).values_list("pk", flat=True))
            payment_ids = list(Payment.all_objects.filter(project_id=project.pk).values_list("pk", flat=True))
            milestone_ids = list(ProjectMilestone.all_objects.filter(project_id=project.pk).values_list("pk", flat=True))
            query_ids = list(ClientQuery.all_objects.filter(project_id=project.pk).values_list("pk", flat=True))
            boq_ids = list(BOQ.all_objects.filter(project_id=project.pk).values_list("pk", flat=True))
            quotation_ids = list(Quotation.all_objects.filter(project_id=project.pk).values_list("pk", flat=True))
        else:
            can_finance = has_studio_permission(request.user, "finance.view")
            can_documents = has_studio_permission(request.user, "documents.view")
            can_designs = has_studio_permission(request.user, "designs.view")
            can_boq = has_studio_permission(request.user, "boq.view")
            can_quotations = has_studio_permission(request.user, "quotations.view")
            can_queries = has_studio_permission(request.user, "queries.view")
            can_milestones = has_studio_permission(request.user, ("calendar.view", "site_progress.view"))

            if can_documents:
                doc_qs = Document.all_objects.filter(project_id=project.pk)
                if not can_finance:
                    doc_qs = doc_qs.exclude(document_type=DocumentType.REPORT)
                doc_ids = list(doc_qs.values_list("pk", flat=True))
            else:
                doc_ids = []

            design_ids = (
                list(Design.all_objects.filter(project_id=project.pk).values_list("pk", flat=True))
                if can_designs
                else []
            )
            inv_ids = (
                list(Invoice.all_objects.filter(project_id=project.pk).values_list("pk", flat=True))
                if can_finance
                else []
            )
            payment_ids = (
                list(Payment.all_objects.filter(project_id=project.pk).values_list("pk", flat=True))
                if can_finance
                else []
            )
            milestone_ids = (
                list(ProjectMilestone.all_objects.filter(project_id=project.pk).values_list("pk", flat=True))
                if can_milestones
                else []
            )
            query_ids = (
                list(ClientQuery.all_objects.filter(project_id=project.pk).values_list("pk", flat=True))
                if can_queries
                else []
            )
            boq_ids = (
                list(BOQ.all_objects.filter(project_id=project.pk).values_list("pk", flat=True))
                if can_boq
                else []
            )
            quotation_ids = (
                list(Quotation.all_objects.filter(project_id=project.pk).values_list("pk", flat=True))
                if can_quotations
                else []
            )

        if doc_ids:
            q_filter |= Q(entity_type="Document", entity_id__in=[str(x) for x in doc_ids])
        if design_ids:
            q_filter |= Q(entity_type="Design", entity_id__in=[str(x) for x in design_ids])
        if inv_ids:
            q_filter |= Q(entity_type="Invoice", entity_id__in=[str(x) for x in inv_ids])
        if payment_ids:
            q_filter |= Q(entity_type="Payment", entity_id__in=[str(x) for x in payment_ids])
        if milestone_ids:
            q_filter |= Q(entity_type="ProjectMilestone", entity_id__in=[str(x) for x in milestone_ids])
        if query_ids:
            q_filter |= Q(entity_type="ClientQuery", entity_id__in=[str(x) for x in query_ids])
        if boq_ids:
            q_filter |= Q(entity_type="BOQ", entity_id__in=[str(x) for x in boq_ids])
        if quotation_ids:
            q_filter |= Q(entity_type="Quotation", entity_id__in=[str(x) for x in quotation_ids])

        limit = 50
        try:
            if "limit" in request.query_params:
                limit = max(1, min(int(request.query_params["limit"]), 100))
        except (ValueError, TypeError):
            limit = 50

        activity_qs = AuditLog.objects.filter(q_filter)
        if not is_founder:
            activity_qs = activity_qs.filter(
                action__in=[AuditAction.CREATE, AuditAction.UPDATE, AuditAction.DELETE]
            ).exclude(
                action__in=[AuditAction.ACCESS_DENIED, "FOUNDER_PROTECTION_BLOCKED"]
            )

        activities = (
            activity_qs
            .select_related("user")
            .order_by("-created_at", "-id")[:limit]
        )
        serializer = ProjectActivitySerializer(
            activities,
            many=True,
            context={"project_id": project.pk, "is_client": is_client, "request": request},
        )
        return Response(
            {
                "success": True,
                "data": serializer.data,
            },
            status=status.HTTP_200_OK,
        )


class ProjectRestoreView(APIView):
    permission_classes = [IsAuthenticated, CanRestoreProjects]

    def get_permissions(self):
        return [IsAuthenticated(), CanRestoreProjects()]

    def post(self, request, project_id):
        try:
            project = restore_project(
                user=request.user,
                project_id=project_id,
                request=request,
            )
        except ProjectNotFoundError as exc:
            return Response(
                {
                    "success": False,
                    "errors": {"non_field_errors": [exc.message]},
                },
                status=status.HTTP_404_NOT_FOUND,
            )
        except ProjectAlreadyActiveError as exc:
            return Response(
                {
                    "success": False,
                    "errors": {"non_field_errors": [exc.message]},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        except InvalidClientError as exc:
            return Response(
                {
                    "success": False,
                    "errors": {"client_id": [exc.message]},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as exc:
            from apps.accounts.services import (
                AccountConflictError,
                ClientLinkingError,
                PrivilegeEscalationError,
                UserManagementError,
            )

            if isinstance(exc, PrivilegeEscalationError):
                return Response(
                    {
                        "success": False,
                        "errors": {"non_field_errors": [exc.message]},
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )
            if isinstance(exc, ClientLinkingError):
                return Response(
                    {
                        "success": False,
                        "errors": {"account": [exc.message]},
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if isinstance(exc, AccountConflictError):
                return Response(
                    {
                        "success": False,
                        "errors": {"account": [exc.message]},
                    },
                    status=status.HTTP_409_CONFLICT,
                )
            if isinstance(exc, UserManagementError):
                return Response(
                    {
                        "success": False,
                        "errors": {"account": [exc.message]},
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            raise

        serialized = ProjectSerializer(project).data
        return Response(
            {"success": True, "data": serialized},
            status=status.HTTP_200_OK,
        )


class ProjectDeletedListView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission]

    def get_permissions(self):
        return [
            IsAuthenticated(),
            IsStudioPermission(
                required_permission=("projects.restore", "projects.delete"),
            ),
        ]

    def get(self, request):
        client_id = request.query_params.get("client_id") or request.query_params.get("clientId")
        if client_id is not None and not str(client_id).isdigit():
            return Response(
                {"success": False, "errors": {"client_id": ["Invalid client ID."]}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        queryset = list_deleted_projects(
            client_id=int(client_id) if client_id else None,
            user=request.user,
        )
        paginator = ProjectPagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = ProjectSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class ProjectCompletedListView(APIView):
    """
    Returns only completed, non-deleted projects.
    GET /api/projects/completed/
    """

    permission_classes = [IsAuthenticated, IsStudioPermission]

    def get_permissions(self):
        return [IsAuthenticated(), IsStudioPermission(required_permission="projects.view")]

    def get(self, request):
        client_id = request.query_params.get("client_id") or request.query_params.get("clientId")
        if client_id is not None and not str(client_id).isdigit():
            return Response(
                {"success": False, "errors": {"client_id": ["Invalid client ID."]}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        queryset = list_completed_projects(
            user=request.user,
            client_id=int(client_id) if client_id else None,
        )
        paginator = ProjectPagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer = ProjectSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class ProjectPermanentDeleteView(APIView):
    permission_classes = [IsAuthenticated, CanPermanentlyDeleteRecords]

    def get_permissions(self):
        return [IsAuthenticated(), CanPermanentlyDeleteRecords()]


    def delete(self, request, project_id):
        try:
            permanent_delete_project(user=request.user, project_id=project_id, request=request)
        except ProjectNotFoundError as exc:
            return Response(
                {"success": False, "errors": {"non_field_errors": [exc.message]}},
                status=status.HTTP_404_NOT_FOUND,
            )
        except ProjectNotDeletedError as exc:
            return Response(
                {"success": False, "errors": {"non_field_errors": [exc.message]}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except ProjectPermanentDeleteBlockedError as exc:
            return Response(
                {"success": False, "errors": {"non_field_errors": [exc.message]}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response({"success": True}, status=status.HTTP_200_OK)
