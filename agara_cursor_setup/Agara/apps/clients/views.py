from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.clients.selectors import (
    get_active_client,
    list_client_communications,
    list_clients,
    list_deleted_clients,
)
from apps.accounts.models import UserRole
from apps.accounts.permissions import CanManageUsers
from apps.accounts.services import (
    AccountConflictError,
    ClientLinkingError,
    PrivilegeEscalationError,
    UserManagementError,
    activate_user_account,
    deactivate_user_account,
)
from apps.clients.serializers import (
    ClientAccountCreateSerializer,
    ClientCommunicationSerializer,
    ClientCommunicationWriteSerializer,
    ClientCreateSerializer,
    ClientSerializer,
    ClientUpdateSerializer,
)
from apps.clients.services import (
    ClientAlreadyActiveError,
    ClientDeletionBlockedError,
    ClientNotDeletedError,
    ClientNotFoundError,
    ClientPermanentDeleteBlockedError,
    create_client,
    create_client_account,
    create_client_communication,
    permanent_delete_client,
    restore_client,
    soft_delete_client,
    update_client,
)
from apps.core.permissions import (
    CanPermanentlyDeleteRecords,
    IsAdminUser,
    IsFounderUser,
    IsStudioPermission,
    IsStudioStaff,
    RequireActionPermission,
    is_deleted_query_requested,
)


class ClientPagination(PageNumberPagination):
    page_size = 20

    def get_paginated_response(self, data):
        return Response({
            "success": True,
            "count": self.page.paginator.count,
            "next": self.get_next_link(),
            "previous": self.get_previous_link(),
            "data": data,
        })


class ClientListCreateView(APIView):
    permission_classes = [IsAuthenticated, RequireActionPermission]
    action_permissions = {"GET": "clients.view", "POST": "clients.create"}

    def get_permissions(self):
        if self.request.method == "GET" and is_deleted_query_requested(self.request):
            return [IsAuthenticated(), IsStudioPermission(("clients.restore", "clients.delete"))]
        return [IsAuthenticated(), RequireActionPermission()]

    def get(self, request):
        search = request.query_params.get("search")
        is_deleted_query = is_deleted_query_requested(request)

        if is_deleted_query:
            queryset = list_deleted_clients(search=search, user=request.user)
        else:
            queryset = list_clients(search=search, user=request.user)

        paginator = ClientPagination()
        page = paginator.paginate_queryset(queryset, request)
        if page is not None:
            serializer = ClientSerializer(page, many=True)
            return paginator.get_paginated_response(serializer.data)

        serializer = ClientSerializer(queryset, many=True)
        return Response({
            "success": True,
            "count": queryset.count(),
            "next": None,
            "previous": None,
            "data": serializer.data,
        })

    def post(self, request):
        serializer = ClientCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"success": False, "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            client = create_client(
                user=request.user,
                validated_data=serializer.validated_data,
                request=request,
            )
        except PrivilegeEscalationError as exc:
            return Response(
                {"success": False, "errors": {"non_field_errors": [exc.message]}},
                status=status.HTTP_403_FORBIDDEN,
            )
        except ClientLinkingError as exc:
            return Response(
                {"success": False, "errors": {"client": [exc.message]}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except AccountConflictError as exc:
            return Response(
                {"success": False, "errors": {"non_field_errors": [exc.message]}},
                status=status.HTTP_409_CONFLICT,
            )
        except UserManagementError as exc:
            return Response(
                {"success": False, "errors": {"non_field_errors": [exc.message]}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        client_data = ClientSerializer(client).data
        return Response(
            {
                "success": True,
                "data": client_data,
            },
            status=status.HTTP_201_CREATED,
        )


class ClientDetailView(APIView):
    permission_classes = [IsAuthenticated, RequireActionPermission]
    action_permissions = {"GET": "clients.view", "PUT": "clients.update", "PATCH": "clients.update", "DELETE": "clients.delete"}

    def get(self, request, client_id):
        client = get_active_client(client_id, user=request.user)
        if client is None:
            return Response(
                {
                    "success": False,
                    "errors": {"non_field_errors": ["Client not found."]},
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        client_data = ClientSerializer(client).data
        return Response(
            {
                "success": True,
                "data": client_data,
            },
            status=status.HTTP_200_OK,
        )

    def patch(self, request, client_id):
        client = get_active_client(client_id, user=request.user)
        if client is None:
            return Response(
                {
                    "success": False,
                    "errors": {"non_field_errors": ["Client not found."]},
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = ClientUpdateSerializer(client, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response(
                {"success": False, "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            client = update_client(
                user=request.user,
                client=client,
                validated_data=serializer.validated_data,
                request=request,
            )
        except ClientNotFoundError as exc:
            return Response(
                {
                    "success": False,
                    "errors": {"non_field_errors": [exc.message]},
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        client_data = ClientSerializer(client).data
        return Response(
            {
                "success": True,
                "data": client_data,
            },
            status=status.HTTP_200_OK,
        )

    def delete(self, request, client_id):
        client = get_active_client(client_id, user=request.user)
        if client is None:
            return Response(
                {
                    "success": False,
                    "errors": {"non_field_errors": ["Client not found."]},
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            soft_delete_client(user=request.user, client=client, request=request)
        except ClientNotFoundError as exc:
            return Response(
                {
                    "success": False,
                    "errors": {"non_field_errors": [exc.message]},
                },
                status=status.HTTP_404_NOT_FOUND,
            )
        except ClientDeletionBlockedError as exc:
            return Response(
                {
                    "success": False,
                    "errors": {"non_field_errors": [exc.message]},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response({"success": True}, status=status.HTTP_200_OK)


class ClientRestoreView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission]
    required_permission = "clients.restore"

    def post(self, request, client_id):
        try:
            client = restore_client(
                user=request.user,
                client_id=client_id,
                request=request,
            )
        except ClientAlreadyActiveError as exc:
            return Response(
                {
                    "success": False,
                    "errors": {"non_field_errors": [exc.message]},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        except ClientNotFoundError as exc:
            return Response(
                {
                    "success": False,
                    "errors": {"non_field_errors": [exc.message]},
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        client_data = ClientSerializer(client).data
        return Response(
            {
                "success": True,
                "data": client_data,
            },
            status=status.HTTP_200_OK,
        )


class ClientDeletedListView(APIView):
    permission_classes = [IsAuthenticated, IsStudioPermission]
    required_permission = ("clients.restore", "clients.delete")

    def get(self, request):
        search = request.query_params.get("search")
        queryset = list_deleted_clients(search=search, user=request.user)

        paginator = ClientPagination()
        page = paginator.paginate_queryset(queryset, request)
        if page is not None:
            serializer = ClientSerializer(page, many=True)
            return paginator.get_paginated_response(serializer.data)

        serializer = ClientSerializer(queryset, many=True)
        return Response({
            "success": True,
            "count": queryset.count(),
            "next": None,
            "previous": None,
            "data": serializer.data,
        })


class ClientPermanentDeleteView(APIView):
    permission_classes = [IsAuthenticated, CanPermanentlyDeleteRecords]

    def delete(self, request, client_id):
        try:
            permanent_delete_client(user=request.user, client_id=client_id, request=request)
        except ClientNotFoundError as exc:
            return Response(
                {"success": False, "errors": {"non_field_errors": [exc.message]}},
                status=status.HTTP_404_NOT_FOUND,
            )
        except ClientNotDeletedError as exc:
            return Response(
                {"success": False, "errors": {"non_field_errors": [exc.message]}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except ClientPermanentDeleteBlockedError as exc:
            return Response(
                {"success": False, "errors": {"non_field_errors": [exc.message]}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response({"success": True}, status=status.HTTP_200_OK)


class ClientCommunicationListCreateView(APIView):
    """
    GET /api/clients/<client_id>/communications/
    Returns communication history for the specified client.

    POST /api/clients/<client_id>/communications/
    Creates a new CRM communication record for the specified client.

    Permissions: Studio staff only (Founder, Co-Founder, Admin).
    Client accounts return 403 Forbidden.
    Unauthenticated requests return 401 Unauthorized.
    """

    permission_classes = [IsAuthenticated, RequireActionPermission]
    action_permissions = {
        "GET": "communications.view",
        "POST": "communications.create",
    }

    def get(self, request, client_id):
        client = get_active_client(client_id, user=request.user)
        if client is None:
            return Response(
                {"success": False, "errors": {"non_field_errors": ["Client not found."]}},
                status=status.HTTP_404_NOT_FOUND,
            )

        communications = list_client_communications(client_id, user=request.user)
        serializer = ClientCommunicationSerializer(communications, many=True)
        return Response(
            {
                "success": True,
                "count": len(serializer.data),
                "data": serializer.data,
            },
            status=status.HTTP_200_OK,
        )

    def post(self, request, client_id):
        client = get_active_client(client_id, user=request.user)
        if client is None:
            return Response(
                {"success": False, "errors": {"non_field_errors": ["Client not found."]}},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = ClientCommunicationWriteSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"success": False, "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            comm = create_client_communication(
                user=request.user,
                client_id=client_id,
                type=serializer.validated_data["type"],
                subject=serializer.validated_data["subject"],
                summary=serializer.validated_data["summary"],
                communication_date=serializer.validated_data["communication_date"],
                request=request,
            )
        except ClientNotFoundError as exc:
            return Response(
                {"success": False, "errors": {"non_field_errors": [exc.message]}},
                status=status.HTTP_404_NOT_FOUND,
            )

        output_serializer = ClientCommunicationSerializer(comm)
        return Response(
            {
                "success": True,
                "data": output_serializer.data,
            },
            status=status.HTTP_201_CREATED,
        )
class ClientAccountCreateView(APIView):
    """
    Create a login account for an existing Client record.
    Founder accounts only.
    POST /api/clients/<client_id>/account/
    """
    permission_classes = [IsAuthenticated, IsFounderUser]

    def post(self, request, client_id):
        client = get_active_client(client_id, user=request.user)
        if client is None:
            return Response(
                {"success": False, "errors": {"non_field_errors": ["Client not found."]}},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = ClientAccountCreateSerializer(
            data=request.data,
            context={"client": client, "request": request},
        )
        if not serializer.is_valid():
            return Response(
                {"success": False, "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            user = create_client_account(
                actor=request.user,
                client=client,
                validated_data=serializer.validated_data,
                request=request,
            )
        except PrivilegeEscalationError as exc:
            return Response(
                {"success": False, "errors": {"non_field_errors": [exc.message]}},
                status=status.HTTP_403_FORBIDDEN,
            )
        except ClientLinkingError as exc:
            return Response(
                {"success": False, "errors": {"client": [exc.message]}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except AccountConflictError as exc:
            return Response(
                {"success": False, "errors": {"non_field_errors": [exc.message]}},
                status=status.HTTP_409_CONFLICT,
            )
        except UserManagementError as exc:
            return Response(
                {"success": False, "errors": {"non_field_errors": [exc.message]}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        refreshed_client = get_active_client(client_id, user=request.user)
        return Response(
            {
                "success": True,
                "message": "Client login account created successfully.",
                "data": ClientSerializer(refreshed_client).data,
            },
            status=status.HTTP_201_CREATED,
        )


class ClientAccountActivateView(APIView):
    """
    Activate the login account of a Client record.
    Founder accounts only.
    POST /api/clients/<client_id>/account/activate/
    """
    permission_classes = [IsAuthenticated, IsFounderUser]

    def post(self, request, client_id):
        client = get_active_client(client_id, user=request.user)
        if client is None:
            return Response(
                {"success": False, "errors": {"non_field_errors": ["Client not found."]}},
                status=status.HTTP_404_NOT_FOUND,
            )

        client_user = client.users.filter(role=UserRole.CLIENT).first()
        if client_user is None:
            return Response(
                {"success": False, "errors": {"non_field_errors": ["Client does not have a login account."]}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            activate_user_account(
                actor=request.user,
                target_user=client_user,
                request=request,
            )
        except PrivilegeEscalationError as exc:
            return Response(
                {"success": False, "errors": {"non_field_errors": [exc.message]}},
                status=status.HTTP_403_FORBIDDEN,
            )
        except ClientLinkingError as exc:
            return Response(
                {"success": False, "errors": {"client": [exc.message]}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except AccountConflictError as exc:
            return Response(
                {"success": False, "errors": {"non_field_errors": [exc.message]}},
                status=status.HTTP_409_CONFLICT,
            )
        except UserManagementError as exc:
            return Response(
                {"success": False, "errors": {"non_field_errors": [exc.message]}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        refreshed_client = get_active_client(client_id, user=request.user)
        return Response(
            {
                "success": True,
                "message": "Client login account activated successfully.",
                "data": ClientSerializer(refreshed_client).data,
            },
            status=status.HTTP_200_OK,
        )


class ClientAccountDeactivateView(APIView):
    """
    Deactivate the login account of a Client record.
    Founder accounts only.
    POST /api/clients/<client_id>/account/deactivate/
    """
    permission_classes = [IsAuthenticated, IsFounderUser]

    def post(self, request, client_id):
        client = get_active_client(client_id, user=request.user)
        if client is None:
            return Response(
                {"success": False, "errors": {"non_field_errors": ["Client not found."]}},
                status=status.HTTP_404_NOT_FOUND,
            )

        client_user = client.users.filter(role=UserRole.CLIENT).first()
        if client_user is None:
            return Response(
                {"success": False, "errors": {"non_field_errors": ["Client does not have a login account."]}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            deactivate_user_account(
                actor=request.user,
                target_user=client_user,
                request=request,
            )
        except PrivilegeEscalationError as exc:
            return Response(
                {"success": False, "errors": {"non_field_errors": [exc.message]}},
                status=status.HTTP_403_FORBIDDEN,
            )
        except ClientLinkingError as exc:
            return Response(
                {"success": False, "errors": {"client": [exc.message]}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except AccountConflictError as exc:
            return Response(
                {"success": False, "errors": {"non_field_errors": [exc.message]}},
                status=status.HTTP_409_CONFLICT,
            )
        except UserManagementError as exc:
            return Response(
                {"success": False, "errors": {"non_field_errors": [exc.message]}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        refreshed_client = get_active_client(client_id, user=request.user)
        return Response(
            {
                "success": True,
                "message": "Client login account deactivated successfully.",
                "data": ClientSerializer(refreshed_client).data,
            },
            status=status.HTTP_200_OK,
        )
