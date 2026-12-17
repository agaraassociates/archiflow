from rest_framework.exceptions import PermissionDenied

from apps.configuration.models import COMPANY_SETTINGS_PK, CompanySettings
from apps.core.permissions import authorize_studio_object

_ALLOWED_SETTINGS_PERMISSIONS = ("settings.view", "settings.update")


def _get_company_settings_instance():
    """Return the singleton CompanySettings record for trusted internal callers."""
    settings, _ = CompanySettings.objects.get_or_create(
        pk=COMPANY_SETTINGS_PK,
        defaults={
            "name": "",
            "email": "",
            "phone": "",
        },
    )
    return settings


def get_company_settings(*, user=None, required_permission="settings.view"):
    """
    Return the singleton CompanySettings record for authorized studio callers.
    - Rejects unsupported `required_permission` values with PermissionDenied.
    - Missing/unauthenticated/inactive user -> None.
    - Client / deprecated Co-Founder / invalid role / Admin without permission -> PermissionDenied.
    - Founder or Admin with explicit `required_permission` -> CompanySettings instance.
    """
    if required_permission not in _ALLOWED_SETTINGS_PERMISSIONS:
        raise PermissionDenied("Invalid settings permission requested.")
    if not authorize_studio_object(
        user,
        required_permission,
        entity_type="CompanySettings",
        entity_id=COMPANY_SETTINGS_PK,
    ):
        return None
    return _get_company_settings_instance()
