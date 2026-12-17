"""
Cloudinary configuration placeholder.

File upload integration is implemented in a later step.
Read credentials from Django settings; never hard-code secrets.
"""
from django.conf import settings


def get_cloudinary_config():
    """Return Cloudinary settings when integration is enabled."""
    return {
        "enabled": getattr(settings, "CLOUDINARY_ENABLED", False),
        "cloud_name": getattr(settings, "CLOUDINARY_CLOUD_NAME", ""),
        "api_key": getattr(settings, "CLOUDINARY_API_KEY", ""),
        "api_secret": getattr(settings, "CLOUDINARY_API_SECRET", ""),
        "auth_token_key": getattr(settings, "CLOUDINARY_AUTH_TOKEN_KEY", ""),
    }
