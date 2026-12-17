from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import CanManageUsers
from apps.accounts.selectors import get_user_by_id, list_users_for_actor
from apps.accounts.serializers import (
    LoginSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    UserCreateSerializer,
    UserSerializer,
    UserUpdateSerializer,
)
from apps.accounts.services import (
    AccountConflictError,
    AuthenticationError,
    ClientLinkingError,
    FounderProtectionError,
    PasswordResetError,
    PrivilegeEscalationError,
    UserManagementError,
    UserRelationshipConflictError,
    activate_user_account,
    confirm_password_reset,
    create_user_account,
    deactivate_user_account,
    login_user,
    logout_user,
    permanent_delete_user_account,
    request_password_reset,
    update_user_account,
)
from apps.accounts.throttling import PasswordResetRateThrottle


class LoginView(APIView):
    permission_classes = [AllowAny]
    serializer_class = LoginSerializer

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"success": False, "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            token, user = login_user(
                email=serializer.validated_data["email"],
                password=serializer.validated_data["password"],
                request=request,
            )
        except AuthenticationError as exc:
            return Response(
                {
                    "success": False,
                    "message": exc.message,
                    "errors": {"non_field_errors": [exc.message]},
                },
                status=status.HTTP_401_UNAUTHORIZED,
            )

        return Response(
            {
                "success": True,
                "message": "Login successful.",
                "token": token.key if token else "",
                "user": UserSerializer(user).data,
            },
            status=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        logout_user(user=request.user, request=request)
        return Response({"success": True}, status=status.HTTP_200_OK)


class MeView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = UserSerializer

    def get(self, request):
        return Response(
            {
                "success": True,
                "user": UserSerializer(request.user).data,
            },
            status=status.HTTP_200_OK,
        )


class PasswordResetRequestView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [PasswordResetRateThrottle]
    serializer_class = PasswordResetRequestSerializer

    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"success": False, "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        request_password_reset(
            email=serializer.validated_data["email"],
            request=request,
        )

        return Response(
            {
                "success": True,
                "message": "If an account with that email exists, reset instructions have been sent.",
            },
            status=status.HTTP_200_OK,
        )


class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]
    serializer_class = PasswordResetConfirmSerializer

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"success": False, "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            confirm_password_reset(
                uid=serializer.validated_data["uid"],
                token=serializer.validated_data["token"],
                new_password=serializer.validated_data["new_password"],
                request=request,
            )
        except PasswordResetError as exc:
            return Response(
                {
                    "success": False,
                    "message": exc.message,
                    "errors": {"token": [exc.message]},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                "success": True,
                "message": "Password has been successfully reset. You can now sign in.",
            },
            status=status.HTTP_200_OK,
        )


class UserPagination(PageNumberPagination):
    page_size = 20

    def get_paginated_response(self, data):
        return Response({
            "success": True,
            "count": self.page.paginator.count,
            "next": self.get_next_link(),
            "previous": self.get_previous_link(),
            "data": data,
        })


class UserListCreateView(APIView):
    permission_classes = [IsAuthenticated, CanManageUsers]

    def get(self, request):
        search = request.query_params.get("search")
        role = request.query_params.get("role")
        is_active = request.query_params.get("is_active") or request.query_params.get("isActive")

        queryset = list_users_for_actor(
            request.user,
            search=search,
            role=role,
            is_active=is_active,
        )

        paginator = UserPagination()
        page = paginator.paginate_queryset(queryset, request)
        if page is not None:
            serializer = UserSerializer(page, many=True)
            return paginator.get_paginated_response(serializer.data)

        serializer = UserSerializer(queryset, many=True)
        return Response({
            "success": True,
            "count": queryset.count(),
            "next": None,
            "previous": None,
            "data": serializer.data,
        })

    def post(self, request):
        serializer = UserCreateSerializer(data=request.data, context={"request": request})
        if not serializer.is_valid():
            return Response(
                {"success": False, "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            user = create_user_account(
                actor=request.user,
                validated_data=serializer.validated_data,
                request=request,
            )
        except PrivilegeEscalationError as exc:
            return Response(
                {"success": False, "message": exc.message, "errors": {"role": [exc.message]}},
                status=status.HTTP_403_FORBIDDEN,
            )
        except FounderProtectionError as exc:
            return Response(
                {"success": False, "message": exc.message, "errors": {"role": [exc.message]}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except ClientLinkingError as exc:
            return Response(
                {"success": False, "message": exc.message, "errors": {"client": [exc.message]}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except AccountConflictError as exc:
            return Response(
                {"success": False, "message": exc.message, "errors": {"non_field_errors": [exc.message]}},
                status=status.HTTP_409_CONFLICT,
            )
        except UserManagementError as exc:
            return Response(
                {"success": False, "message": exc.message, "errors": {"non_field_errors": [exc.message]}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user_data = UserSerializer(user).data
        return Response(
            {
                "success": True,
                "message": "User created successfully.",
                "data": user_data,
            },
            status=status.HTTP_201_CREATED,
        )


class UserDetailView(APIView):
    permission_classes = [IsAuthenticated, CanManageUsers]

    def get(self, request, pk):
        user = get_user_by_id(pk)
        if user is None:
            return Response(
                {"success": False, "errors": {"non_field_errors": ["User not found."]}},
                status=status.HTTP_404_NOT_FOUND,
            )
        self.check_object_permissions(request, user)

        return Response(
            {
                "success": True,
                "data": UserSerializer(user).data,
            },
            status=status.HTTP_200_OK,
        )

    def put(self, request, pk):
        return self.patch(request, pk)

    def patch(self, request, pk):
        user = get_user_by_id(pk)
        if user is None:
            return Response(
                {"success": False, "errors": {"non_field_errors": ["User not found."]}},
                status=status.HTTP_404_NOT_FOUND,
            )
        self.check_object_permissions(request, user)

        serializer = UserUpdateSerializer(
            instance=user,
            data=request.data,
            partial=True,
            context={"request": request},
        )
        if not serializer.is_valid():
            return Response(
                {"success": False, "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            updated_user = update_user_account(
                actor=request.user,
                target_user=user,
                validated_data=serializer.validated_data,
                request=request,
            )
        except PrivilegeEscalationError as exc:
            return Response(
                {"success": False, "message": exc.message, "errors": {"detail": [exc.message]}},
                status=status.HTTP_403_FORBIDDEN,
            )
        except FounderProtectionError as exc:
            return Response(
                {"success": False, "message": exc.message, "errors": {"detail": [exc.message]}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except ClientLinkingError as exc:
            return Response(
                {"success": False, "message": exc.message, "errors": {"client": [exc.message]}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except AccountConflictError as exc:
            return Response(
                {"success": False, "message": exc.message, "errors": {"non_field_errors": [exc.message]}},
                status=status.HTTP_409_CONFLICT,
            )
        except UserManagementError as exc:
            return Response(
                {"success": False, "message": exc.message, "errors": {"non_field_errors": [exc.message]}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                "success": True,
                "message": "User updated successfully.",
                "data": UserSerializer(updated_user).data,
            },
            status=status.HTTP_200_OK,
        )

    def delete(self, request, pk):
        user = get_user_by_id(pk)
        if user is None:
            return Response(
                {"success": False, "errors": {"non_field_errors": ["User not found."]}},
                status=status.HTTP_404_NOT_FOUND,
            )
        self.check_object_permissions(request, user)

        try:
            deleted_data = permanent_delete_user_account(
                actor=request.user,
                target_user=user,
                request=request,
            )
        except PrivilegeEscalationError as exc:
            return Response(
                {"success": False, "message": exc.message, "errors": {"detail": [exc.message]}},
                status=status.HTTP_403_FORBIDDEN,
            )
        except FounderProtectionError as exc:
            return Response(
                {"success": False, "message": exc.message, "errors": {"detail": [exc.message]}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except UserRelationshipConflictError as exc:
            return Response(
                {"success": False, "message": exc.message, "errors": {"detail": [exc.message]}},
                status=status.HTTP_409_CONFLICT,
            )
        except UserManagementError as exc:
            return Response(
                {"success": False, "message": exc.message, "errors": {"non_field_errors": [exc.message]}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                "success": True,
                "message": "User permanently deleted.",
                "data": deleted_data,
            },
            status=status.HTTP_200_OK,
        )


class UserActivateView(APIView):
    permission_classes = [IsAuthenticated, CanManageUsers]

    def post(self, request, pk):
        user = get_user_by_id(pk)
        if user is None:
            return Response(
                {"success": False, "errors": {"non_field_errors": ["User not found."]}},
                status=status.HTTP_404_NOT_FOUND,
            )
        self.check_object_permissions(request, user)

        try:
            activated_user = activate_user_account(
                actor=request.user,
                target_user=user,
                request=request,
            )
        except PrivilegeEscalationError as exc:
            return Response(
                {"success": False, "message": exc.message, "errors": {"detail": [exc.message]}},
                status=status.HTTP_403_FORBIDDEN,
            )
        except FounderProtectionError as exc:
            return Response(
                {"success": False, "message": exc.message, "errors": {"detail": [exc.message]}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except ClientLinkingError as exc:
            return Response(
                {"success": False, "message": exc.message, "errors": {"client": [exc.message]}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except AccountConflictError as exc:
            return Response(
                {"success": False, "message": exc.message, "errors": {"non_field_errors": [exc.message]}},
                status=status.HTTP_409_CONFLICT,
            )
        except UserManagementError as exc:
            return Response(
                {"success": False, "message": exc.message, "errors": {"non_field_errors": [exc.message]}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                "success": True,
                "message": "User activated successfully.",
                "data": UserSerializer(activated_user).data,
            },
            status=status.HTTP_200_OK,
        )


class UserDeactivateView(APIView):
    permission_classes = [IsAuthenticated, CanManageUsers]

    def post(self, request, pk):
        user = get_user_by_id(pk)
        if user is None:
            return Response(
                {"success": False, "errors": {"non_field_errors": ["User not found."]}},
                status=status.HTTP_404_NOT_FOUND,
            )
        self.check_object_permissions(request, user)

        try:
            deactivated_user = deactivate_user_account(
                actor=request.user,
                target_user=user,
                request=request,
            )
        except PrivilegeEscalationError as exc:
            return Response(
                {"success": False, "message": exc.message, "errors": {"detail": [exc.message]}},
                status=status.HTTP_403_FORBIDDEN,
            )
        except FounderProtectionError as exc:
            return Response(
                {"success": False, "message": exc.message, "errors": {"detail": [exc.message]}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except ClientLinkingError as exc:
            return Response(
                {"success": False, "message": exc.message, "errors": {"client": [exc.message]}},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except AccountConflictError as exc:
            return Response(
                {"success": False, "message": exc.message, "errors": {"non_field_errors": [exc.message]}},
                status=status.HTTP_409_CONFLICT,
            )
        except UserManagementError as exc:
            return Response(
                {"success": False, "message": exc.message, "errors": {"non_field_errors": [exc.message]}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                "success": True,
                "message": "User deactivated successfully.",
                "data": UserSerializer(deactivated_user).data,
            },
            status=status.HTTP_200_OK,
        )
