from copy import deepcopy

from apps.audit.models import AuditLog

SENSITIVE_KEYS = {
    "password",
    "token",
    "secret",
    "api_key",
    "api_secret",
    "authorization",
    "cloudinary_api_secret",
    "new_password",
    "reset_token",
}


class AuditAction:
    CREATE = "CREATE"
    UPDATE = "UPDATE"
    DELETE = "DELETE"
    LOGIN = "LOGIN"
    LOGOUT = "LOGOUT"
    PASSWORD_RESET_REQUEST = "PASSWORD_RESET_REQUEST"
    PASSWORD_RESET_CONFIRM = "PASSWORD_RESET_CONFIRM"
    ACCESS_DENIED = "ACCESS_DENIED"


def get_client_ip(request):
    """Extract the client IP address from a Django/DRF request."""
    if request is None:
        return None

    forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()

    return request.META.get("REMOTE_ADDR")


def _sanitize_value(value):
    """Remove sensitive fields before storing audit JSON payloads."""
    if value is None:
        return None

    if isinstance(value, dict):
        sanitized = {}
        for key, item in value.items():
            if key.lower() in SENSITIVE_KEYS:
                sanitized[key] = "[redacted]"
            else:
                sanitized[key] = _sanitize_value(item)
        return sanitized

    if isinstance(value, list):
        return [_sanitize_value(item) for item in value]

    return value


def log_audit(
    *,
    user,
    action,
    entity_type,
    entity_id,
    old_value=None,
    new_value=None,
    ip_address=None,
):
    """Append a single immutable audit log record."""
    audit_user = user if getattr(user, "is_authenticated", False) else None
    AuditLog.objects.create(
        user=audit_user,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        old_value=_sanitize_value(deepcopy(old_value)),
        new_value=_sanitize_value(deepcopy(new_value)),
        ip_address=ip_address,
    )


def log_create(*, user, entity_type, entity_id, new_value, ip_address=None):
    """Record a CREATE audit event."""
    log_audit(
        user=user,
        action=AuditAction.CREATE,
        entity_type=entity_type,
        entity_id=entity_id,
        old_value=None,
        new_value=new_value,
        ip_address=ip_address,
    )


def log_update(*, user, entity_type, entity_id, old_value, new_value, ip_address=None):
    """Record an UPDATE audit event."""
    log_audit(
        user=user,
        action=AuditAction.UPDATE,
        entity_type=entity_type,
        entity_id=entity_id,
        old_value=old_value,
        new_value=new_value,
        ip_address=ip_address,
    )


def log_delete(*, user, entity_type, entity_id, old_value, ip_address=None):
    """Record a DELETE audit event."""
    log_audit(
        user=user,
        action=AuditAction.DELETE,
        entity_type=entity_type,
        entity_id=entity_id,
        old_value=old_value,
        new_value=None,
        ip_address=ip_address,
    )
