from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import UserRole
from apps.core.permissions import (
    CanPermanentlyDeleteRecords,
    IsAdminOrClientReadOnly,
    IsAdminUser,
    IsStudioOrClientScoped,
    IsStudioPermission,
)
from apps.designs.models import Design
from apps.designs.selectors import (
    get_active_design,
    list_designs,
    list_deleted_designs,
)
from apps.designs.serializers import (
    ClientDesignSerializer,
    DesignCreateSerializer,
    DesignSerializer,
    DesignUpdateSerializer,
)
from apps.designs.services import (
    DesignAlreadyActiveError,
    DesignCloudinaryDeleteError,
    DesignNotDeletedError,
    DesignNotFoundError,
    DesignUploadError,
    InvalidProjectError,
    create_design,
    permanent_delete_design,
    restore_design,
    soft_delete_design,
    update_design,
)



class DesignPagination(PageNumberPagination):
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


def _error_response(errors, status_code):
    return Response({"success": False, "errors": errors}, status=status_code)


class DesignListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [IsAuthenticated(), IsStudioOrClientScoped("designs.view", client_allowed_methods=("GET", "HEAD", "OPTIONS"))]
        return [IsAuthenticated(), IsStudioPermission("designs.upload")]

    def get(self, request):
        project_id = request.query_params.get("project_id") or request.query_params.get("projectId")
        client_id = request.query_params.get("client_id") or request.query_params.get("clientId")
        design_type = request.query_params.get("design_type") or request.query_params.get("type")
        status_filter = request.query_params.get("status")

        if project_id is not None and not str(project_id).isdigit():
            return _error_response({"project_id": ["Invalid project ID."]}, status.HTTP_400_BAD_REQUEST)
        if client_id is not None and not str(client_id).isdigit():
            return _error_response({"client_id": ["Invalid client ID."]}, status.HTTP_400_BAD_REQUEST)

        if request.user.role == UserRole.CLIENT:
            queryset = list_designs(
                user=request.user,
                project_id=int(project_id) if project_id else None,
                design_type=design_type,
                status=status_filter,
            )
        else:
            queryset = list_designs(
                user=request.user,
                project_id=int(project_id) if project_id else None,
                client_id=int(client_id) if client_id else None,
                design_type=design_type,
                status=status_filter,
            )

        paginator = DesignPagination()
        page = paginator.paginate_queryset(queryset, request)
        if request.user.role == UserRole.CLIENT:
            serializer_data = ClientDesignSerializer(page, many=True).data
        else:
            serializer_data = DesignSerializer(page, many=True).data
        return paginator.get_paginated_response(serializer_data)

    def post(self, request):
        serializer = DesignCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        uploaded_file = request.FILES.get("file")
        if uploaded_file is None:
            return _error_response({"file": ["File is required."]}, status.HTTP_400_BAD_REQUEST)

        try:
            design = create_design(
                user=request.user,
                project=serializer.validated_data["project"],
                validated_data=serializer.validated_data,
                uploaded_file=uploaded_file,
                request=request,
            )
        except InvalidProjectError as exc:
            return _error_response({"project_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except DesignUploadError as exc:
            return _error_response({"file": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        design_data = DesignSerializer(design).data
        return Response(
            {"success": True, "data": design_data},
            status=status.HTTP_201_CREATED,
        )


class DesignDetailView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [IsAuthenticated(), IsStudioOrClientScoped("designs.view", client_allowed_methods=("GET", "HEAD", "OPTIONS"))]
        if self.request.method in ("PATCH", "PUT"):
            return [IsAuthenticated(), IsStudioPermission("designs.update")]
        if self.request.method == "DELETE":
            return [IsAuthenticated(), IsStudioPermission("designs.delete")]
        return [IsAuthenticated(), IsStudioPermission("designs.view")]

    def get(self, request, design_id):
        design = get_active_design(design_id, user=request.user)
        if design is None:
            return _error_response({"non_field_errors": ["Design not found."]}, status.HTTP_404_NOT_FOUND)
        if request.user.role == UserRole.CLIENT:
            design_data = ClientDesignSerializer(design).data
        else:
            design_data = DesignSerializer(design).data
        return Response({"success": True, "data": design_data})

    def patch(self, request, design_id):
        design = get_active_design(design_id, user=request.user)
        if design is None:
            return _error_response({"non_field_errors": ["Design not found."]}, status.HTTP_404_NOT_FOUND)

        raw_data = request.data
        if not raw_data and request.query_params:
            raw_data = request.query_params.dict()

        if isinstance(raw_data, dict):
            if "data" in raw_data and isinstance(raw_data["data"], dict):
                raw_data = raw_data["data"]
            elif "design" in raw_data and isinstance(raw_data["design"], dict):
                raw_data = raw_data["design"]

        serializer = DesignUpdateSerializer(data=raw_data, partial=True)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        try:
            design = update_design(
                user=request.user,
                design=design,
                validated_data=serializer.validated_data,
                uploaded_file=request.FILES.get("file"),
                request=request,
            )
        except DesignNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except InvalidProjectError as exc:
            return _error_response({"project_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except DesignUploadError as exc:
            return _error_response({"file": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        design_data = DesignSerializer(design).data
        return Response({"success": True, "data": design_data})

    def delete(self, request, design_id):
        design = get_active_design(design_id, user=request.user)
        if design is None:
            return _error_response({"non_field_errors": ["Design not found."]}, status.HTTP_404_NOT_FOUND)

        try:
            soft_delete_design(user=request.user, design=design, request=request)
        except DesignNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        return Response({"success": True}, status=status.HTTP_200_OK)


class DesignDeletedListView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission(("designs.restore", "designs.delete"))]

    def get(self, request):
        if request.user.role == UserRole.CLIENT:
            paginator = DesignPagination()
            page = paginator.paginate_queryset(Design.objects.none(), request)
            return paginator.get_paginated_response([])

        project_id = request.query_params.get("project_id") or request.query_params.get("projectId")
        client_id = request.query_params.get("client_id") or request.query_params.get("clientId")
        design_type = request.query_params.get("design_type") or request.query_params.get("type")
        status_filter = request.query_params.get("status")

        if project_id is not None and not str(project_id).isdigit():
            return _error_response({"project_id": ["Invalid project ID."]}, status.HTTP_400_BAD_REQUEST)
        if client_id is not None and not str(client_id).isdigit():
            return _error_response({"client_id": ["Invalid client ID."]}, status.HTTP_400_BAD_REQUEST)

        queryset = list_deleted_designs(
            project_id=int(project_id) if project_id else None,
            client_id=int(client_id) if client_id else None,
            design_type=design_type,
            status=status_filter,
            user=request.user,
        )
        paginator = DesignPagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer_data = DesignSerializer(page, many=True).data
        return paginator.get_paginated_response(serializer_data)


class DesignRestoreView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission("designs.restore")]

    def post(self, request, design_id):
        try:
            design, file_check = restore_design(
                user=request.user,
                design_id=design_id,
                request=request,
            )
        except DesignNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except DesignAlreadyActiveError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except InvalidProjectError as exc:
            return _error_response({"project_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        design_data = DesignSerializer(design).data
        return Response(
            {
                "success": True,
                "data": design_data,
                "design": design_data,
                "fileAvailable": file_check["available"],
                "fileStatus": file_check["status"],
                "fileDetail": file_check["detail"],
            },
            status=status.HTTP_200_OK,
        )


class DesignPermanentDeleteView(APIView):
    permission_classes = [IsAuthenticated, CanPermanentlyDeleteRecords]

    def delete(self, request, design_id):
        try:
            permanent_delete_design(
                user=request.user,
                design_id=design_id,
                request=request,
            )
        except DesignNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except DesignNotDeletedError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except DesignCloudinaryDeleteError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_502_BAD_GATEWAY)

        return Response({"success": True}, status=status.HTTP_200_OK)

