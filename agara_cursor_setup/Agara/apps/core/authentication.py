"""Custom authentication classes for Agara."""
from django.conf import settings
from rest_framework.authentication import BaseAuthentication
from apps.accounts.models import User


class OptionalAdminAuthentication(BaseAuthentication):
    """
    Fallback authentication backend for development and open API access.

    When enabled via settings.DEV_AUTH_BYPASS (and settings.DEBUG is True), this backend
    associates unauthenticated requests with the primary active staff Admin user.
    If an Authorization header is provided, this backend defers to subsequent authenticators
    (such as TokenAuthentication) so that explicit user credentials (including Client tokens)
    are preserved and never overridden.
    When disabled or in production (DEBUG=False), this backend is inactive (returns None),
    enforcing standard authentication and returning 401 for unauthenticated requests.
    """

    def authenticate(self, request):
        if not getattr(settings, "DEV_AUTH_BYPASS", False) or not getattr(settings, "DEBUG", False):
            return None

        # Defer to subsequent authenticators if credentials are provided in headers
        if "HTTP_AUTHORIZATION" in request.META:
            return None

        admin = User.objects.filter(is_active=True, is_staff=True).first()
        if admin:
            return (admin, None)
        return None
