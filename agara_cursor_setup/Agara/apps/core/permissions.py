import logging

from django.conf import settings
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import BasePermission, SAFE_METHODS

from apps.accounts.models import UserRole

logger = logging.getLogger(__name__)

# Canonical 56-Permission Catalog across 15 functional modules (Approved Baseline)
CANONICAL_PERMISSIONS = {
    # 1. Projects (5)
    "projects.view",
    "projects.create",
    "projects.update",
    "projects.delete",
    "projects.restore",
    # 2. Client Queries (2)
    "queries.view",
    "queries.manage",
    # 3. Site Progress (2)
    "site_progress.view",
    "site_progress.manage",
    # 4. Clients & Portal (6)
    "clients.view",
    "clients.create",
    "clients.update",
    "clients.delete",
    "clients.restore",
    "clients.manage_portal",
    # 5. Client Communications (2)
    "communications.view",
    "communications.create",
    # 6. Finance (5)
    "finance.view",
    "finance.create",
    "finance.update",
    "finance.delete",
    "finance.restore",
    # 7. BOQ (5)
    "boq.view",
    "boq.create",
    "boq.update",
    "boq.delete",
    "boq.restore",
    # 8. Quotations (7)
    "quotations.view",
    "quotations.create",
    "quotations.update",
    "quotations.delete",
    "quotations.restore",
    "quotations.freeze",
    "quotations.generate_pdf",
    # 9. Materials (5)
    "materials.view",
    "materials.create",
    "materials.update",
    "materials.delete",
    "materials.restore",
    # 10. Designs (5)
    "designs.view",
    "designs.upload",
    "designs.update",
    "designs.delete",
    "designs.restore",
    # 11. Documents (5)
    "documents.view",
    "documents.upload",
    "documents.update",
    "documents.delete",
    "documents.restore",
    # 12. Calendar (2)
    "calendar.view",
    "calendar.manage",
    # 13. Reports & Dashboard (2)
    "reports.view",
    "reports.export",
    # 14. Settings (2)
    "settings.view",
    "settings.update",
    # 15. User Directory (1)
    "users.view",
}

# Legacy restriction keys mapping for backward compatibility with legacy CO_FOUNDER tests/rows
LEGACY_RESTRICTION_MAP = {
    "can_manage_users": None,  # User management is Founder-only
    "can_delete_projects": "projects.delete",
    "can_restore_projects": "projects.restore",
    "can_permanently_delete_records": None,  # Permanent deletion is strictly Founder-only
    "can_manage_finance": "finance.view",
    "can_delete_finance": "finance.delete",
    "can_edit_settings": "settings.update",
}

SUPPORTED_RESTRICTION_KEYS = CANONICAL_PERMISSIONS | set(LEGACY_RESTRICTION_MAP.keys())


def _log_access_denied(user, *, entity_type, entity_id, new_value, request=None):
    """Best-effort security audit logger for authorization denials."""
    try:
        from apps.audit.services import get_client_ip, log_audit

        log_audit(
            user=user if getattr(user, "is_authenticated", False) else None,
            action="ACCESS_DENIED",
            entity_type=entity_type,
            entity_id=str(entity_id),
            old_value=None,
            new_value=new_value,
            ip_address=get_client_ip(request),
        )
    except Exception as exc:
        logger.warning("Failed to record ACCESS_DENIED audit log for %s:%s (%s)", entity_type, entity_id, exc)


def log_cross_project_client_denial(user, *, entity_type, entity_id, reason="cross_project_client_access"):
    """Record ACCESS_DENIED when a Client attempts to access an active record outside its scope."""
    if not user or not getattr(user, "is_authenticated", False) or getattr(user, "role", None) != UserRole.CLIENT:
        return
    _log_access_denied(
        user,
        entity_type=entity_type,
        entity_id=entity_id,
        new_value={
            "reason": reason,
            "role": getattr(user, "role", None),
            "client_id": getattr(user, "client_id", None),
        },
    )


def _check_restriction_value(restrictions, permission_key):
    """Return True iff `restrictions` is a dict with explicit boolean True for `permission_key`."""
    if not isinstance(restrictions, dict):
        return False
    if isinstance(permission_key, (list, tuple, set)):
        return any(
            isinstance(k, str) and type(restrictions.get(k)) is bool and restrictions.get(k) is True
            for k in permission_key
        )
    if not isinstance(permission_key, str) or not permission_key:
        return False
    val = restrictions.get(permission_key)
    return type(val) is bool and val is True


def has_studio_permission(user, permission_key):
    """
    Evaluate whether `user` holds the canonical studio permission.
    - Founder (active): Always permitted.
    - Admin (active): Permitted ONLY when `restrictions` is a dict and explicit boolean True is set for canonical key.
    - Client / deprecated Co-Founder / inactive / unauthenticated / invalid role / malformed restrictions: Denied.
    Legacy restriction keys cannot override an absent or False canonical key.
    Never bypasses on `is_superuser`.
    """
    if (
        not user
        or getattr(user, "is_authenticated", False) is not True
        or getattr(user, "is_active", False) is not True
    ):
        return False

    role = getattr(user, "role", None)
    if role == UserRole.FOUNDER:
        return True
    if role == UserRole.ADMIN:
        restrictions = getattr(user, "restrictions", None)
        if not isinstance(restrictions, dict):
            return False
        if isinstance(permission_key, str) and permission_key in LEGACY_RESTRICTION_MAP:
            canonical = LEGACY_RESTRICTION_MAP[permission_key]
            if not canonical:
                return False
            return _check_restriction_value(restrictions, canonical)
        return _check_restriction_value(restrictions, permission_key)
    return False


def enforce_founder_only(user, *, request=None, entity_type=None, entity_id=None):
    """
    Strict service-level guard restricting irreversible permanent deletions exclusively to active Founders.
    Admins, Co-Founders, Clients, and `is_superuser=True` non-Founders are strictly denied.
    """
    if (
        not user
        or getattr(user, "is_authenticated", False) is not True
        or getattr(user, "is_active", False) is not True
        or getattr(user, "role", None) != UserRole.FOUNDER
    ):
        _log_access_denied(
            user,
            entity_type=entity_type or "PermanentDelete",
            entity_id=entity_id or "permanent_delete",
            new_value={
                "restriction_key": "can_permanently_delete_records",
                "permission": None,
                "reason": "Only Founder accounts can permanently delete records.",
            },
            request=request,
        )
        raise PermissionDenied("Only Founder accounts can permanently delete records.")
    return True


def enforce_permission(user, permission_key, *, legacy_cofounder_key=None, request=None, entity_type=None, entity_id=None):
    """
    Service-level authorization guard for canonical permissions.
    - Unauthenticated / None / Inactive: Strictly fail-closed with PermissionDenied.
    - Founder (active): Always permitted.
    - Admin (active): Permitted ONLY if `restrictions` is a dict and canonical `permission_key` is boolean True.
      Default-deny if missing, False, empty, or malformed. Legacy keys cannot grant access. Never bypasses on is_superuser.
    - Client / deprecated Co-Founder / Invalid or missing role: Fail-closed with PermissionDenied.
    """
    if not user or getattr(user, "is_authenticated", False) is not True:
        _log_access_denied(
            user,
            entity_type=entity_type or "Permission",
            entity_id=entity_id or permission_key,
            new_value={"permission": permission_key, "reason": "Unauthenticated actor denied"},
            request=request,
        )
        raise PermissionDenied("Authentication is required to perform this action.")

    if getattr(user, "is_active", False) is not True:
        _log_access_denied(
            user,
            entity_type=entity_type or "Permission",
            entity_id=entity_id or permission_key,
            new_value={"permission": permission_key, "reason": "Inactive user denied"},
            request=request,
        )
        raise PermissionDenied("Inactive accounts cannot perform administrative actions.")

    role = getattr(user, "role", None)
    if role == UserRole.FOUNDER:
        return True

    if role == UserRole.CLIENT:
        _log_access_denied(
            user,
            entity_type=entity_type or "Permission",
            entity_id=entity_id or permission_key,
            new_value={"permission": permission_key, "reason": "Client attempted administrative action"},
            request=request,
        )
        raise PermissionDenied("Client accounts cannot perform administrative actions.")

    if role == UserRole.ADMIN:
        restrictions = getattr(user, "restrictions", None)
        if _check_restriction_value(restrictions, permission_key):
            return True

        _log_access_denied(
            user,
            entity_type=entity_type or "Permission",
            entity_id=entity_id or permission_key,
            new_value={
                "restriction_key": permission_key if isinstance(permission_key, str) else list(permission_key),
                "permission": permission_key if isinstance(permission_key, str) else list(permission_key),
                "reason": "Missing or false Admin permission",
            },
            request=request,
        )
        raise PermissionDenied(f"Admin accounts require the '{permission_key}' permission.")

    _log_access_denied(
        user,
        entity_type=entity_type or "Permission",
        entity_id=entity_id or permission_key,
        new_value={"permission": permission_key, "role": role, "reason": "Invalid or missing user role"},
        request=request,
    )
    raise PermissionDenied("Invalid or unauthorized account role.")


def enforce_cofounder_restriction(user, restriction_key, *, request=None, entity_type=None, entity_id=None):
    """
    Backward-compatible service-level authorization wrapper.
    Maps legacy keys to canonical keys and enforces strictly via `enforce_permission`.
    Legacy keys with no canonical Admin equivalent (`None`) deny non-Founders.
    """
    if isinstance(restriction_key, str) and restriction_key in LEGACY_RESTRICTION_MAP:
        canonical_key = LEGACY_RESTRICTION_MAP[restriction_key]
        if not canonical_key:
            # Fail closed on non-canonical legacy actions like can_permanently_delete_records / can_manage_users
            if (
                not user
                or getattr(user, "is_authenticated", False) is not True
                or getattr(user, "is_active", False) is not True
            ):
                raise PermissionDenied("Authentication is required to perform this action.")
            if getattr(user, "role", None) == UserRole.FOUNDER:
                return True
            _log_access_denied(
                user,
                entity_type=entity_type or "Restriction",
                entity_id=entity_id or restriction_key,
                new_value={
                    "restriction_key": restriction_key,
                    "permission": None,
                    "reason": "Founder-only action denied for non-Founder role",
                },
                request=request,
            )
            raise PermissionDenied(f"Only Founder accounts can perform '{restriction_key}'.")
    else:
        canonical_key = restriction_key

    return enforce_permission(
        user,
        canonical_key,
        request=request,
        entity_type=entity_type,
        entity_id=entity_id,
    )


class IsFounderUser(BasePermission):
    """Allows access only to active authenticated Founders."""

    message = "Only Founder accounts can perform this action."

    def has_permission(self, request, view):
        user = request.user
        if (
            user
            and getattr(user, "is_authenticated", False) is True
            and getattr(user, "is_active", False) is True
            and getattr(user, "role", None) == UserRole.FOUNDER
        ):
            return True
        if user and getattr(user, "is_authenticated", False):
            _log_access_denied(
                user,
                entity_type="FounderOnly",
                entity_id=getattr(view, "__class__", type(view)).__name__,
                new_value={
                    "reason": "Non-Founder attempted Founder-only action",
                    "path": request.path,
                    "method": request.method,
                },
                request=request,
            )
        return False


class CanPermanentlyDeleteRecords(BasePermission):
    """
    Permission class for permanent deletion.
    Strictly Founder-only (user.role == UserRole.FOUNDER).
    Admins, legacy Co-Founders, Clients, and is_superuser=True non-Founders are denied.
    """

    message = "Only Founder accounts can permanently delete records."

    def __call__(self):
        return self

    def has_permission(self, request, view):
        user = request.user
        if (
            not user
            or getattr(user, "is_authenticated", False) is not True
            or getattr(user, "is_active", False) is not True
        ):
            return False

        if user.role == UserRole.FOUNDER:
            return True

        _log_access_denied(
            user,
            entity_type="PermanentDelete",
            entity_id=getattr(view, "__class__", type(view)).__name__,
            new_value={
                "restriction_key": "can_permanently_delete_records",
                "reason": "Non-founder attempted permanent deletion",
            },
            request=request,
        )
        self.message = "Only Founder accounts can permanently delete records."
        return False


class IsStudioPermission(BasePermission):
    """
    Reusable DRF permission class to enforce canonical Admin permissions.
    - Founder (active): Always permitted.
    - Admin (active): Permitted ONLY if `restrictions` is a dict and the required canonical
      permission is explicitly boolean True in user.restrictions. Default-deny if missing,
      False, malformed, or invalid. Legacy keys never override or bypass canonical permissions.
    - Client / deprecated Co-Founder / Invalid role / Inactive: Denied.
    """

    required_permission = None
    restriction_key = None
    message = "You do not have permission to perform this action."

    def __init__(self, required_permission=None, restriction_key=None):
        if required_permission:
            self.required_permission = required_permission
        if restriction_key:
            self.restriction_key = restriction_key

    def __call__(self):
        return self

    def has_permission(self, request, view):
        user = request.user
        if (
            not user
            or getattr(user, "is_authenticated", False) is not True
            or getattr(user, "is_active", False) is not True
        ):
            return False

        role = getattr(user, "role", None)
        if role == UserRole.FOUNDER:
            return True

        if role == UserRole.CLIENT:
            _log_access_denied(
                user,
                entity_type="Permission",
                entity_id=self.required_permission or getattr(view, "required_permission", "studio"),
                new_value={"reason": "Client attempted studio-only action", "path": request.path, "method": request.method},
                request=request,
            )
            self.message = "Client accounts cannot perform administrative actions."
            return False

        canonical_perm = self.required_permission or getattr(view, "required_permission", None)
        if not canonical_perm:
            raw_key = self.restriction_key or getattr(view, "restriction_key", None)
            if isinstance(raw_key, str) and raw_key in LEGACY_RESTRICTION_MAP:
                canonical_perm = LEGACY_RESTRICTION_MAP[raw_key]
            else:
                canonical_perm = raw_key

        if not canonical_perm:
            _log_access_denied(
                user,
                entity_type="Permission",
                entity_id="unconfigured",
                new_value={"reason": "Missing canonical permission configuration"},
                request=request,
            )
            self.message = "You do not have permission to perform this action."
            return False

        if role == UserRole.ADMIN:
            restrictions = getattr(user, "restrictions", None)
            if _check_restriction_value(restrictions, canonical_perm):
                return True

            _log_access_denied(
                user,
                entity_type="Permission",
                entity_id=canonical_perm,
                new_value={
                    "permission": canonical_perm if isinstance(canonical_perm, str) else list(canonical_perm),
                    "reason": "Missing or false Admin permission",
                },
                request=request,
            )
            self.message = f"Admin accounts require the '{canonical_perm}' permission."
            return False

        _log_access_denied(
            user,
            entity_type="Permission",
            entity_id=canonical_perm,
            new_value={
                "permission": canonical_perm if isinstance(canonical_perm, str) else list(canonical_perm),
                "role": role,
                "reason": "Invalid or unsupported account role",
            },
            request=request,
        )
        self.message = "Invalid or unauthorized account role."
        return False


class BaseCoFounderRestrictionPermission(IsStudioPermission):
    """Backward compatibility alias for IsStudioPermission."""
    pass


class CanDeleteProjects(IsStudioPermission):
    required_permission = "projects.delete"
    message = "Admin accounts require the 'projects.delete' permission."


class CanRestoreProjects(IsStudioPermission):
    required_permission = "projects.restore"
    message = "Admin accounts require the 'projects.restore' permission."


class CanManageFinance(IsStudioPermission):
    required_permission = "finance.view"
    message = "Admin accounts require the 'finance.view' permission."


class CanDeleteFinance(IsStudioPermission):
    required_permission = "finance.delete"
    message = "Admin accounts require the 'finance.delete' permission."


class CanEditSettings(IsStudioPermission):
    required_permission = "settings.update"
    message = "Admin accounts require the 'settings.update' permission."


class RequireActionPermission(BasePermission):
    """
    Granular permission router for ViewSets and Views with multiple actions/methods.
    Inspects `action_permissions` dictionary:
      e.g. {"list": "projects.view", "create": "projects.create", ...}
      or {"GET": "projects.view", "POST": "projects.create", ...}
    """

    action_permissions = {}
    message = "You do not have permission to perform this action."

    def __call__(self):
        return self

    def get_required_permission(self, request, view):
        action = getattr(view, "action", None)
        mapping = getattr(view, "action_permissions", None) or self.action_permissions or {}
        if action and action in mapping:
            return mapping[action]

        method = request.method.upper()
        if method in mapping:
            return mapping[method]

        if request.method in SAFE_METHODS and "SAFE_METHODS" in mapping:
            return mapping["SAFE_METHODS"]

        return getattr(view, "required_permission", None)

    def has_permission(self, request, view):
        user = request.user
        if (
            not user
            or getattr(user, "is_authenticated", False) is not True
            or getattr(user, "is_active", False) is not True
        ):
            return False

        role = getattr(user, "role", None)
        if role == UserRole.FOUNDER:
            return True

        if role == UserRole.CLIENT:
            _log_access_denied(
                user,
                entity_type="Permission",
                entity_id=self.get_required_permission(request, view) or "action",
                new_value={"reason": "Client attempted studio-only action", "path": request.path, "method": request.method},
                request=request,
            )
            self.message = "Client accounts cannot perform this action."
            return False

        perm = self.get_required_permission(request, view)
        if not perm:
            self.message = "Action permission not configured."
            return False

        if role == UserRole.ADMIN:
            restrictions = getattr(user, "restrictions", None)
            if _check_restriction_value(restrictions, perm):
                return True

            _log_access_denied(
                user,
                entity_type="Permission",
                entity_id=perm,
                new_value={"permission": perm, "reason": "Missing or false Admin permission"},
                request=request,
            )
            self.message = f"Admin accounts require the '{perm}' permission."
            return False

        _log_access_denied(
            user,
            entity_type="Permission",
            entity_id=perm,
            new_value={"permission": perm, "role": role, "reason": "Invalid or unsupported account role"},
            request=request,
        )
        self.message = "Invalid or unauthorized account role."
        return False


class IsStudioOrClientScoped(BasePermission):
    """
    Decoupled dual-guard authorization class:
    - Founder: Always permitted.
    - Admin: Checked against explicit required_permission (dict check).
    - Client: Permitted for SAFE_METHODS (or view-configured client_allowed_methods)
              only if linked to an active Client record.
    - Deprecated Co-Founder / Invalid role / Inactive: Denied.
    """

    required_permission = None
    client_allowed_methods = ()
    message = "You do not have permission to perform this action."

    def __init__(self, required_permission=None, client_allowed_methods=None):
        if required_permission:
            self.required_permission = required_permission
        if client_allowed_methods:
            self.client_allowed_methods = client_allowed_methods

    def __call__(self):
        return self

    def has_permission(self, request, view):
        user = request.user
        if (
            not user
            or getattr(user, "is_authenticated", False) is not True
            or getattr(user, "is_active", False) is not True
        ):
            return False

        role = getattr(user, "role", None)
        if role == UserRole.FOUNDER:
            return True

        if role == UserRole.ADMIN:
            perm = self.required_permission or getattr(view, "required_permission", None)
            if not perm:
                return False

            restrictions = getattr(user, "restrictions", None)
            if _check_restriction_value(restrictions, perm):
                return True

            _log_access_denied(
                user,
                entity_type="Permission",
                entity_id=perm,
                new_value={"permission": perm, "reason": "Missing or false Admin permission"},
                request=request,
            )
            self.message = f"Admin accounts require the '{perm}' permission."
            return False

        if role == UserRole.CLIENT:
            if not getattr(user, "client_id", None):
                self.message = "Client account is not associated with an active client profile."
                return False
            from apps.clients.models import Client

            if not Client.objects.filter(pk=user.client_id, is_deleted=False).exists():
                self.message = "Client profile is inactive or deleted."
                return False

            allowed = getattr(view, "client_allowed_methods", self.client_allowed_methods)
            if request.method in allowed:
                return True

            self.message = "Client accounts have restricted access to this resource."
            return False

        _log_access_denied(
            user,
            entity_type="Permission",
            entity_id=self.required_permission or getattr(view, "required_permission", "studio"),
            new_value={"role": role, "reason": "Invalid or unsupported account role"},
            request=request,
        )
        self.message = "Invalid or unauthorized account role."
        return False


class IsAdminUser(BasePermission):
    """
    Allow access to staff Admin users (Founder or Admin).
    Note: For granular permission checks, use IsStudioPermission or RequireActionPermission.
    """

    message = "Admin authentication required."

    def has_permission(self, request, view):
        user = request.user
        if user and user.is_authenticated:
            return bool(user.is_staff)

        if getattr(settings, "DEV_AUTH_BYPASS", False) and getattr(settings, "DEBUG", False):
            return True

        return False


class IsStudioStaff(BasePermission):
    """
    Allows access only to authenticated studio staff (Founder, Admin).
    Returns HTTP 403 Forbidden for Client users and deprecated Co-Founders.
    """

    message = "Studio staff permissions required."

    def has_permission(self, request, view):
        user = request.user
        if (
            not user
            or getattr(user, "is_authenticated", False) is not True
            or getattr(user, "is_active", False) is not True
        ):
            return False

        role = getattr(user, "role", None)
        if role == UserRole.CLIENT:
            self.message = "Client accounts cannot access this resource."
            return False

        if role in (UserRole.FOUNDER, UserRole.ADMIN):
            return True

        return False


class IsAdminOrClientReadOnly(BasePermission):
    """
    Allows full access to staff Admin users (Founder, Admin).
    Allows Client users read-only access (GET, HEAD, OPTIONS) to their own permitted resources.
    Rejects all mutating methods (POST, PUT, PATCH, DELETE) for Client users and denies deprecated Co-Founders.
    """

    message = "You do not have permission to perform this action."

    def has_permission(self, request, view):
        user = request.user
        if (
            not user
            or getattr(user, "is_authenticated", False) is not True
            or getattr(user, "is_active", False) is not True
        ):
            if getattr(settings, "DEV_AUTH_BYPASS", False) and getattr(settings, "DEBUG", False):
                return True
            return False

        role = getattr(user, "role", None)
        if role in (UserRole.FOUNDER, UserRole.ADMIN):
            return bool(user.is_staff)

        if role == UserRole.CLIENT:
            if not getattr(user, "client_id", None):
                self.message = "Client account is not associated with an active client profile."
                return False
            from apps.clients.models import Client

            if not Client.objects.filter(pk=user.client_id, is_deleted=False).exists():
                self.message = "Client profile is inactive or deleted."
                return False
            if request.method in SAFE_METHODS:
                return True
            self.message = "Client accounts have read-only access to this resource."
            return False

        return False


def scope_queryset_for_user(queryset, user, client_field="client_id"):
    """
    Enforces client data isolation on a queryset.
    - Staff (Founder, Admin): returns queryset unmodified.
    - Client:
        - If user has no valid client or client is soft-deleted: returns queryset.none().
        - Otherwise: filters queryset by client_field = user.client_id.
    - Unauthenticated / Anonymous / deprecated Co-Founder: returns queryset.none().
    """
    if (
        not user
        or getattr(user, "is_authenticated", False) is not True
        or getattr(user, "is_active", False) is not True
    ):
        return queryset.none()

    role = getattr(user, "role", None)
    if role in (UserRole.FOUNDER, UserRole.ADMIN):
        return queryset

    if role == UserRole.CLIENT:
        client_id = getattr(user, "client_id", None)
        if not client_id:
            return queryset.none()
        from apps.clients.models import Client

        if not Client.objects.filter(pk=client_id, is_deleted=False).exists():
            return queryset.none()
        return queryset.filter(**{client_field: client_id})

    return queryset.none()


def is_active_authenticated_user(user):
    """Return True iff `user` is non-null, authenticated, and active."""
    return bool(
        user is not None
        and getattr(user, "is_authenticated", False) is True
        and getattr(user, "is_active", False) is True
    )


def has_active_client_profile(user):
    """Return True iff `user` is an active Client linked to a non-deleted Client row."""
    if not is_active_authenticated_user(user) or getattr(user, "role", None) != UserRole.CLIENT:
        return False
    client_id = getattr(user, "client_id", None)
    if not client_id:
        return False
    from apps.clients.models import Client

    return Client.objects.filter(pk=client_id, is_deleted=False).exists()


def authorize_studio_queryset(queryset, user, required_permission, *, entity_type="Permission", entity_id=None):
    """
    Fail-closed authorization guard for studio-only list selectors.
    - Missing/unauthenticated/inactive user: returns `queryset.none()`.
    - Client, deprecated Co-Founder, invalid role, or unauthorized Admin: raises `PermissionDenied`.
    - Active Founder or authorized Admin: returns `queryset`.
    """
    if not is_active_authenticated_user(user):
        return queryset.none()
    enforce_permission(user, required_permission, entity_type=entity_type, entity_id=entity_id)
    return queryset


def authorize_scoped_queryset(
    queryset,
    user,
    required_permission,
    *,
    client_field="client_id",
    entity_type="Permission",
    entity_id=None,
):
    """
    Fail-closed authorization guard for list selectors supporting Client own-record scoping.
    - Missing/unauthenticated/inactive user: returns `queryset.none()`.
    - Active Client: returns queryset scoped strictly to the Client's own active Client record.
    - Deprecated Co-Founder, invalid role, or unauthorized Admin: raises `PermissionDenied`.
    - Active Founder or authorized Admin: returns `queryset`.
    """
    if not is_active_authenticated_user(user):
        return queryset.none()
    if getattr(user, "role", None) == UserRole.CLIENT:
        return scope_queryset_for_user(queryset, user, client_field=client_field)
    enforce_permission(user, required_permission, entity_type=entity_type, entity_id=entity_id)
    return queryset


def authorize_studio_object(user, required_permission, *, entity_type="Permission", entity_id=None):
    """
    Fail-closed authorization guard for studio-only object selectors.
    - Missing/unauthenticated/inactive user: returns False (caller returns `None`).
    - Client, deprecated Co-Founder, invalid role, or unauthorized Admin: raises `PermissionDenied`.
    - Active Founder or authorized Admin: returns True.
    """
    if not is_active_authenticated_user(user):
        return False
    enforce_permission(user, required_permission, entity_type=entity_type, entity_id=entity_id)
    return True


def authorize_scoped_object(user, required_permission, *, entity_type="Permission", entity_id=None):
    """
    Fail-closed authorization guard for object selectors supporting Client own-record scoping.
    - Missing/unauthenticated/inactive user: returns None (caller returns `None`).
    - Active Client: returns "client" (caller scopes queryset via `scope_queryset_for_user`).
    - Deprecated Co-Founder, invalid role, or unauthorized Admin: raises `PermissionDenied`.
    - Active Founder or authorized Admin: returns "studio".
    """
    if not is_active_authenticated_user(user):
        return None
    if getattr(user, "role", None) == UserRole.CLIENT:
        return "client"
    enforce_permission(user, required_permission, entity_type=entity_type, entity_id=entity_id)
    return "studio"


def is_deleted_query_requested(request):
    """Return True when query params explicitly request soft-deleted records."""
    params = getattr(request, "query_params", None)
    if params is None:
        params = getattr(request, "GET", {})
    truthy = ("true", "1", "yes")
    return (
        str(params.get("deleted", "")).strip().lower() in truthy
        or str(params.get("is_deleted", "")).strip().lower() in truthy
    )
