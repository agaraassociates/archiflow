"""Root URL configuration for Agara Architect."""
from django.contrib import admin
from django.http import HttpResponseRedirect
from django.urls import include, path
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.core.permissions import IsFounderUser


class FounderDocsRedirectView(APIView):
    """Restrict /swagger/ and /docs/ shortcuts strictly to active Founders."""

    permission_classes = [IsAuthenticated, IsFounderUser]

    @extend_schema(exclude=True)
    def get(self, request):
        return HttpResponseRedirect("/api/docs/")


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("config.api_urls")),
    path("swagger/", FounderDocsRedirectView.as_view(), name="swagger-redirect"),
    path("docs/", FounderDocsRedirectView.as_view(), name="docs-redirect"),
]
