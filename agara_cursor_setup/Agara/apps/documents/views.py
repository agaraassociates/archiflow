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
    is_deleted_query_requested,
)
from apps.documents.constants import DocumentType
from apps.documents.models import Document
from apps.documents.selectors import (
    get_active_document,
    get_deleted_document,
    list_deleted_documents,
    list_documents,
)
from apps.documents.serializers import (
    ClientDocumentSerializer,
    DocumentCreateSerializer,
    DocumentSerializer,
    DocumentUpdateSerializer,
)
from apps.documents.services import (
    ClientProjectMismatchError,
    DocumentAlreadyActiveError,
    DocumentCloudinaryDeleteError,
    DocumentNotDeletedError,
    DocumentNotFoundError,
    DocumentUploadError,
    InvalidClientError,
    InvalidProjectError,
    create_document,
    permanent_delete_document,
    restore_document,
    soft_delete_document,
    update_document,
)


class DocumentPagination(PageNumberPagination):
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


def _is_report_type_payload(request):
    """Return True when request payload targets DocumentType.REPORT via `document_type` or `type`."""
    data = request.data
    if not hasattr(data, "get"):
        return False
    return (
        str(data.get("document_type", "")).strip().lower() == DocumentType.REPORT
        or str(data.get("type", "")).strip().lower() == DocumentType.REPORT
    )


class DocumentListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            if is_deleted_query_requested(self.request):
                return [IsAuthenticated(), IsStudioPermission(("documents.restore", "documents.delete"))]
            return [IsAuthenticated(), IsStudioOrClientScoped("documents.view", client_allowed_methods=("GET", "HEAD", "OPTIONS"))]
        perms = [IsAuthenticated(), IsStudioPermission("documents.upload")]
        if _is_report_type_payload(self.request):
            perms.append(IsStudioPermission("finance.view"))
        return perms

    def get(self, request):
        client_id = request.query_params.get("client_id") or request.query_params.get("clientId")
        project_id = request.query_params.get("project_id") or request.query_params.get("projectId")
        document_type = request.query_params.get("document_type") or request.query_params.get("type")
        status_filter = request.query_params.get("status")
        is_internal_param = request.query_params.get("is_internal") or request.query_params.get("isInternal")

        if client_id is not None and not str(client_id).isdigit():
            return _error_response({"client_id": ["Invalid client ID."]}, status.HTTP_400_BAD_REQUEST)
        if project_id is not None and not str(project_id).isdigit():
            return _error_response({"project_id": ["Invalid project ID."]}, status.HTTP_400_BAD_REQUEST)

        is_internal_filter = None
        if is_internal_param is not None:
            is_internal_filter = str(is_internal_param).lower() in ("true", "1", "yes")

        is_deleted_query = is_deleted_query_requested(request)

        if is_deleted_query:
            if request.user.role == UserRole.CLIENT:
                queryset = Document.objects.none()
            else:
                queryset = list_deleted_documents(
                    user=request.user,
                    client_id=int(client_id) if client_id else None,
                    project_id=int(project_id) if project_id else None,
                    document_type=document_type,
                    status=status_filter,
                    is_internal=is_internal_filter,
                )
        else:
            if request.user.role == UserRole.CLIENT:
                queryset = list_documents(
                    user=request.user,
                    project_id=int(project_id) if project_id else None,
                    document_type=document_type,
                    status=status_filter,
                )
            else:
                queryset = list_documents(
                    user=request.user,
                    client_id=int(client_id) if client_id else None,
                    project_id=int(project_id) if project_id else None,
                    document_type=document_type,
                    status=status_filter,
                    is_internal=is_internal_filter,
                )
        paginator = DocumentPagination()
        page = paginator.paginate_queryset(queryset, request)
        if request.user.role == UserRole.CLIENT:
            serializer_data = ClientDocumentSerializer(page, many=True).data
        else:
            serializer_data = DocumentSerializer(page, many=True, context={"request": request}).data
        return paginator.get_paginated_response(serializer_data)

    def post(self, request):
        serializer = DocumentCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        uploaded_file = request.FILES.get("file")
        if uploaded_file is None:
            return _error_response({"file": ["File is required."]}, status.HTTP_400_BAD_REQUEST)

        try:
            document = create_document(
                user=request.user,
                validated_data=serializer.validated_data,
                uploaded_file=uploaded_file,
                request=request,
            )
        except InvalidClientError as exc:
            return _error_response({"client_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except InvalidProjectError as exc:
            return _error_response({"project_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except ClientProjectMismatchError as exc:
            return _error_response({"project_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except DocumentUploadError as exc:
            return _error_response({"file": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        doc_data = DocumentSerializer(document, context={"request": request}).data
        return Response(
            {
                "success": True,
                "data": doc_data,
                "document": doc_data,
            },
            status=status.HTTP_201_CREATED,
        )


class DocumentDetailView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [IsAuthenticated(), IsStudioOrClientScoped("documents.view", client_allowed_methods=("GET", "HEAD", "OPTIONS"))]
        if self.request.method in ("PATCH", "PUT"):
            perms = [IsAuthenticated(), IsStudioPermission("documents.update")]
            if _is_report_type_payload(self.request):
                perms.append(IsStudioPermission("finance.view"))
            return perms
        if self.request.method == "DELETE":
            return [IsAuthenticated(), IsStudioPermission("documents.delete")]
        return [IsAuthenticated(), IsStudioPermission("documents.view")]

    def get(self, request, document_id):
        document = get_active_document(document_id, user=request.user)
        if document is None:
            return _error_response({"non_field_errors": ["Document not found."]}, status.HTTP_404_NOT_FOUND)

        if request.user.role == UserRole.CLIENT:
            doc_data = ClientDocumentSerializer(document).data
        else:
            doc_data = DocumentSerializer(document, context={"request": request}).data
        return Response({"success": True, "data": doc_data, "document": doc_data})

    def patch(self, request, document_id):
        document = get_active_document(document_id, user=request.user)
        if document is None:
            return _error_response({"non_field_errors": ["Document not found."]}, status.HTTP_404_NOT_FOUND)

        serializer = DocumentUpdateSerializer(
            data=request.data,
            partial=True,
            context={"document": document},
        )
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        try:
            document = update_document(
                user=request.user,
                document=document,
                validated_data=serializer.validated_data,
                uploaded_file=request.FILES.get("file"),
                request=request,
            )
        except DocumentNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except InvalidClientError as exc:
            return _error_response({"client_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except InvalidProjectError as exc:
            return _error_response({"project_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except ClientProjectMismatchError as exc:
            return _error_response({"project_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except DocumentUploadError as exc:
            return _error_response({"file": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        doc_data = DocumentSerializer(document, context={"request": request}).data
        return Response({"success": True, "data": doc_data, "document": doc_data})

    def delete(self, request, document_id):
        document = get_active_document(document_id, user=request.user)
        if document is None:
            return _error_response({"non_field_errors": ["Document not found."]}, status.HTTP_404_NOT_FOUND)

        try:
            soft_delete_document(user=request.user, document=document, request=request)
        except DocumentNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        return Response({"success": True}, status=status.HTTP_200_OK)


class DocumentDeletedListView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission(("documents.restore", "documents.delete"))]

    def get(self, request):
        if request.user.role == UserRole.CLIENT:
            paginator = DocumentPagination()
            page = paginator.paginate_queryset(Document.objects.none(), request)
            return paginator.get_paginated_response([])

        client_id = request.query_params.get("client_id") or request.query_params.get("clientId")
        project_id = request.query_params.get("project_id") or request.query_params.get("projectId")
        document_type = request.query_params.get("document_type") or request.query_params.get("type")
        status_filter = request.query_params.get("status")
        is_internal_param = request.query_params.get("is_internal") or request.query_params.get("isInternal")

        if client_id is not None and not str(client_id).isdigit():
            return _error_response({"client_id": ["Invalid client ID."]}, status.HTTP_400_BAD_REQUEST)
        if project_id is not None and not str(project_id).isdigit():
            return _error_response({"project_id": ["Invalid project ID."]}, status.HTTP_400_BAD_REQUEST)

        is_internal_filter = None
        if is_internal_param is not None:
            is_internal_filter = str(is_internal_param).lower() in ("true", "1", "yes")

        queryset = list_deleted_documents(
            user=request.user,
            client_id=int(client_id) if client_id else None,
            project_id=int(project_id) if project_id else None,
            document_type=document_type,
            status=status_filter,
            is_internal=is_internal_filter,
        )
        paginator = DocumentPagination()
        page = paginator.paginate_queryset(queryset, request)
        serializer_data = DocumentSerializer(page, many=True, context={"request": request}).data
        return paginator.get_paginated_response(serializer_data)


class DocumentRestoreView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission("documents.restore")]

    def post(self, request, document_id):
        try:
            document, file_check = restore_document(
                user=request.user,
                document_id=document_id,
                request=request,
            )
        except DocumentNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except DocumentAlreadyActiveError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except InvalidClientError as exc:
            return _error_response({"client_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except InvalidProjectError as exc:
            return _error_response({"project_id": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        doc_data = DocumentSerializer(document, context={"request": request}).data
        return Response(
            {
                "success": True,
                "data": doc_data,
                "document": doc_data,
                "fileAvailable": file_check["available"],
                "fileStatus": file_check["status"],
                "fileDetail": file_check["detail"],
            },
            status=status.HTTP_200_OK,
        )


class DocumentPermanentDeleteView(APIView):
    permission_classes = [IsAuthenticated, CanPermanentlyDeleteRecords]

    def delete(self, request, document_id):
        try:
            permanent_delete_document(
                user=request.user,
                document_id=document_id,
                request=request,
            )
        except DocumentNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except DocumentNotDeletedError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except DocumentCloudinaryDeleteError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_502_BAD_GATEWAY)

        return Response({"success": True}, status=status.HTTP_200_OK)
