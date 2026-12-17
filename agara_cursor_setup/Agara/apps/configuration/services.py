from django.db import transaction

from apps.audit.services import get_client_ip, log_update
from apps.configuration.selectors import _get_company_settings_instance

ALLOWED_COMPANY_SETTINGS_FIELDS = frozenset({"name", "email", "phone"})


class InvalidCompanySettingsError(ValueError):
    """Raised when company settings payload validation fails in direct service calls."""

    def __init__(self, message="Invalid company settings payload."):
        self.message = message
        super().__init__(self.message)


def company_settings_to_audit_dict(settings):
    """Serialize CompanySettings fields for audit payloads."""
    return {
        "id": settings.pk,
        "name": settings.name,
        "email": settings.email,
        "phone": settings.phone,
    }


def _validate_company_settings_data(validated_data):
    if not isinstance(validated_data, dict) or not validated_data:
        raise InvalidCompanySettingsError("At least one field is required.")

    unknown_fields = sorted(set(validated_data.keys()) - ALLOWED_COMPANY_SETTINGS_FIELDS)
    if unknown_fields:
        raise InvalidCompanySettingsError(
            f"Unsupported company settings field(s): {', '.join(unknown_fields)}."
        )

    cleaned = {}
    if "name" in validated_data:
        raw_name = validated_data["name"]
        if not isinstance(raw_name, str) or not raw_name.strip():
            raise InvalidCompanySettingsError("Company name cannot be blank.")
        cleaned["name"] = raw_name.strip()

    if "email" in validated_data:
        raw_email = validated_data["email"]
        if not isinstance(raw_email, str):
            raise InvalidCompanySettingsError("Email must be a string.")
        cleaned["email"] = raw_email.strip()

    if "phone" in validated_data:
        raw_phone = validated_data["phone"]
        if not isinstance(raw_phone, str):
            raise InvalidCompanySettingsError("Phone must be a string.")
        cleaned["phone"] = raw_phone.strip()

    return cleaned


def update_company_settings(*, user, validated_data, request=None):
    """Update the singleton CompanySettings record and audit the change."""
    from apps.configuration.models import COMPANY_SETTINGS_PK
    from apps.core.permissions import enforce_permission

    enforce_permission(
        user,
        "settings.update",
        legacy_cofounder_key="can_edit_settings",
        request=request,
        entity_type="CompanySettings",
        entity_id=COMPANY_SETTINGS_PK,
    )
    cleaned_data = _validate_company_settings_data(validated_data)

    with transaction.atomic():
        settings = _get_company_settings_instance()
        old_value = company_settings_to_audit_dict(settings)

        for field, value in cleaned_data.items():
            setattr(settings, field, value)
        settings.save(update_fields=[*cleaned_data.keys(), "updated_at"])

        log_update(
            user=user,
            entity_type="CompanySettings",
            entity_id=settings.pk,
            old_value=old_value,
            new_value=company_settings_to_audit_dict(settings),
            ip_address=get_client_ip(request),
        )

    return settings
