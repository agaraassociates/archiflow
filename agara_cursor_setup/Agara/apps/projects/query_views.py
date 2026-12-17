from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import UserRole
from apps.core.permissions import IsStudioOrClientScoped, IsStudioPermission
from apps.projects.constants import CommentVisibility
from apps.projects.selectors import (
    get_active_project,
    get_query,
    list_project_queries,
    list_query_comments,
)
from apps.projects.serializers import (
    ClientQueryCommentSerializer,
    ClientQueryCommentUpdateSerializer,
    ClientQueryCommentWriteSerializer,
    ClientQuerySerializer,
    ClientQueryStatusUpdateSerializer,
    ClientQueryUpdateSerializer,
    ClientQueryWriteSerializer,
)
from apps.projects.services import (
    CommentNotFoundError,
    CommentPermissionDeniedError,
    InactiveProjectQueryError,
    InternalCommentForbiddenError,
    InvalidQueryStatusTransitionError,
    ProjectNotFoundError,
    QueryNotFoundError,
    QueryPermissionDeniedError,
    create_query,
    create_query_comment,
    delete_query,
    delete_query_comment,
    update_query,
    update_query_comment,
    update_query_status,
)


def _error_response(errors, status_code):
    return Response({"success": False, "errors": errors}, status=status_code)


class ProjectQueryListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [IsAuthenticated(), IsStudioOrClientScoped("queries.view", client_allowed_methods=("GET", "HEAD", "OPTIONS"))]
        return [IsAuthenticated(), IsStudioOrClientScoped("queries.manage", client_allowed_methods=("GET", "POST"))]

    def get(self, request, project_id):
        project = get_active_project(project_id, user=request.user)
        if project is None:
            return _error_response(
                {"non_field_errors": ["Project not found."]},
                status.HTTP_404_NOT_FOUND,
            )

        status_param = request.query_params.get("status")
        queryset = list_project_queries(project_id, user=request.user, status=status_param)
        serializer = ClientQuerySerializer(
            queryset,
            many=True,
            context={"request": request, "user": request.user},
        )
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

        serializer = ClientQueryWriteSerializer(data=request.data)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        try:
            query = create_query(
                user=request.user,
                project_id=project_id,
                subject=serializer.validated_data["subject"],
                description=serializer.validated_data["description"],
                request=request,
            )
        except InactiveProjectQueryError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except ProjectNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)

        out = ClientQuerySerializer(query, context={"request": request, "user": request.user})
        return Response(
            {
                "success": True,
                "data": out.data,
            },
            status=status.HTTP_201_CREATED,
        )


class QueryDetailView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [IsAuthenticated(), IsStudioOrClientScoped("queries.view", client_allowed_methods=("GET", "HEAD", "OPTIONS"))]
        return [IsAuthenticated(), IsStudioOrClientScoped("queries.manage", client_allowed_methods=("GET", "PATCH", "PUT", "DELETE"))]

    def get(self, request, query_id):
        query = get_query(query_id, user=request.user)
        if query is None:
            return _error_response(
                {"non_field_errors": ["Query not found."]},
                status.HTTP_404_NOT_FOUND,
            )

        serializer = ClientQuerySerializer(
            query,
            context={"request": request, "user": request.user, "include_comments": True},
        )
        return Response(
            {
                "success": True,
                "data": serializer.data,
            },
            status=status.HTTP_200_OK,
        )

    def patch(self, request, query_id):
        serializer = ClientQueryUpdateSerializer(data=request.data)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        try:
            query = update_query(
                user=request.user,
                query_id=query_id,
                subject=serializer.validated_data.get("subject"),
                description=serializer.validated_data.get("description"),
                request=request,
            )
        except QueryNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except QueryPermissionDeniedError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_403_FORBIDDEN)
        except ValueError as exc:
            return _error_response({"description": [str(exc)]}, status.HTTP_400_BAD_REQUEST)

        out = ClientQuerySerializer(
            query,
            context={"request": request, "user": request.user, "include_comments": True},
        )
        return Response(
            {
                "success": True,
                "data": out.data,
            },
            status=status.HTTP_200_OK,
        )

    def put(self, request, query_id):
        return self.patch(request, query_id)

    def delete(self, request, query_id):
        try:
            delete_query(
                user=request.user,
                query_id=query_id,
                request=request,
            )
        except QueryNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)
        except QueryPermissionDeniedError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_403_FORBIDDEN)

        return Response(
            {
                "success": True,
                "message": "Query deleted successfully.",
            },
            status=status.HTTP_200_OK,
        )


class QueryStatusUpdateView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission("queries.manage")]

    def patch(self, request, query_id):
        if getattr(request.user, "role", None) == UserRole.CLIENT:
            return _error_response(
                {"non_field_errors": ["Client accounts are not permitted to change query status."]},
                status.HTTP_403_FORBIDDEN,
            )

        query = get_query(query_id, user=request.user)
        if query is None:
            return _error_response(
                {"non_field_errors": ["Query not found."]},
                status.HTTP_404_NOT_FOUND,
            )

        serializer = ClientQueryStatusUpdateSerializer(data=request.data)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        try:
            query = update_query_status(
                user=request.user,
                query_id=query_id,
                new_status=serializer.validated_data["status"],
                request=request,
            )
        except InvalidQueryStatusTransitionError as exc:
            return _error_response({"status": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except QueryNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)

        out = ClientQuerySerializer(query, context={"request": request, "user": request.user})
        return Response(
            {
                "success": True,
                "data": out.data,
            },
            status=status.HTTP_200_OK,
        )


class QueryCommentListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [IsAuthenticated(), IsStudioOrClientScoped("queries.view", client_allowed_methods=("GET", "HEAD", "OPTIONS"))]
        return [IsAuthenticated(), IsStudioOrClientScoped("queries.manage", client_allowed_methods=("GET", "POST"))]

    def get(self, request, query_id):
        query = get_query(query_id, user=request.user)
        if query is None:
            return _error_response(
                {"non_field_errors": ["Query not found."]},
                status.HTTP_404_NOT_FOUND,
            )

        comments = list_query_comments(query_id, user=request.user)
        serializer = ClientQueryCommentSerializer(
            comments,
            many=True,
            context={"request": request, "user": request.user},
        )
        return Response(
            {
                "success": True,
                "count": len(serializer.data),
                "data": serializer.data,
            },
            status=status.HTTP_200_OK,
        )

    def post(self, request, query_id):
        query = get_query(query_id, user=request.user)
        if query is None:
            return _error_response(
                {"non_field_errors": ["Query not found."]},
                status.HTTP_404_NOT_FOUND,
            )

        serializer = ClientQueryCommentWriteSerializer(data=request.data)
        if not serializer.is_valid():
            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)

        is_client = getattr(request.user, "role", None) == UserRole.CLIENT
        if is_client:
            raw_vis = request.data.get("visibility")
            if raw_vis and str(raw_vis).strip().lower() == CommentVisibility.INTERNAL:
                return _error_response(
                    {"visibility": ["Client accounts cannot create internal comments."]},
                    status.HTTP_400_BAD_REQUEST,
                )
            visibility = CommentVisibility.CLIENT_VISIBLE
        else:
            visibility = serializer.validated_data.get("visibility", CommentVisibility.CLIENT_VISIBLE)

        try:
            comment = create_query_comment(
                user=request.user,
                query_id=query_id,
                content=serializer.validated_data["content"],
                visibility=visibility,
                request=request,
            )
        except InternalCommentForbiddenError as exc:
            return _error_response({"visibility": [exc.message]}, status.HTTP_400_BAD_REQUEST)
        except QueryNotFoundError as exc:
            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)

        out = ClientQueryCommentSerializer(comment, context={"request": request, "user": request.user})
        return Response(
            {
                "success": True,
                "data": out.data,
            },
            status=status.HTTP_201_CREATED,
        )



class QueryCommentDetailView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [IsAuthenticated(), IsStudioOrClientScoped("queries.view", client_allowed_methods=("GET", "HEAD", "OPTIONS"))]
        return [IsAuthenticated(), IsStudioOrClientScoped("queries.manage", client_allowed_methods=("GET", "PATCH", "PUT", "DELETE"))]



    def patch(self, request, query_id, comment_id):

        serializer = ClientQueryCommentUpdateSerializer(data=request.data)

        if not serializer.is_valid():

            return _error_response(serializer.errors, status.HTTP_400_BAD_REQUEST)



        try:

            comment = update_query_comment(

                user=request.user,

                query_id=query_id,

                comment_id=comment_id,

                content=serializer.validated_data["content"],

                visibility=serializer.validated_data.get("visibility"),

                request=request,

            )

        except CommentNotFoundError as exc:

            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)

        except CommentPermissionDeniedError as exc:

            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_403_FORBIDDEN)

        except InternalCommentForbiddenError as exc:

            return _error_response({"visibility": [exc.message]}, status.HTTP_400_BAD_REQUEST)

        except ValueError as exc:

            return _error_response({"content": [str(exc)]}, status.HTTP_400_BAD_REQUEST)



        out = ClientQueryCommentSerializer(comment, context={"request": request, "user": request.user})

        return Response(

            {

                "success": True,

                "data": out.data,

            },

            status=status.HTTP_200_OK,

        )



    def delete(self, request, query_id, comment_id):

        try:

            delete_query_comment(

                user=request.user,

                query_id=query_id,

                comment_id=comment_id,

                request=request,

            )

        except CommentNotFoundError as exc:

            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_404_NOT_FOUND)

        except CommentPermissionDeniedError as exc:

            return _error_response({"non_field_errors": [exc.message]}, status.HTTP_403_FORBIDDEN)



        return Response(

            {

                "success": True,

                "message": "Reply deleted successfully.",

            },

            status=status.HTTP_200_OK,

        )



