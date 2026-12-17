from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import UserRole
from apps.configuration.selectors import get_company_settings
from apps.configuration.serializers import (
    ClientCompanySettingsSerializer,
    CompanySettingsSerializer,
    CompanySettingsUpdateSerializer,
)
from apps.configuration.services import update_company_settings
from apps.core.permissions import IsStudioPermission


class SettingsView(APIView):
    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [IsAuthenticated(), IsStudioPermission("settings.view")]
        return [IsAuthenticated(), IsStudioPermission("settings.update")]

    def get(self, request):
        settings = get_company_settings(
            user=request.user,
            required_permission="settings.view",
        )
        if request.user.role == UserRole.CLIENT:
            serialized = ClientCompanySettingsSerializer(settings).data
        else:
            serialized = CompanySettingsSerializer(settings).data
        return Response(
            {
                "success": True,
                "data": serialized,
                "settings": serialized,
            },
            status=status.HTTP_200_OK,
        )

    def patch(self, request):
        settings = get_company_settings(
            user=request.user,
            required_permission="settings.update",
        )
        serializer = CompanySettingsUpdateSerializer(settings, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response(
                {"success": False, "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        settings = update_company_settings(
            user=request.user,
            validated_data=serializer.validated_data,
            request=request,
        )

        serialized = CompanySettingsSerializer(settings).data
        return Response(
            {
                "success": True,
                "data": serialized,
                "settings": serialized,
            },
            status=status.HTTP_200_OK,
        )
