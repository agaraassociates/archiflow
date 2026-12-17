from rest_framework.permissions import BasePermission
from apps.accounts.models import UserRole
from apps.core.permissions import _check_restriction_value, _log_access_denied


def _is_toggle_view(request, view):
    view_name = getattr(getattr(view, "__class__", None), "__name__", "")
    return view_name in ("UserActivateView", "UserDeactivateView") or request.path.rstrip("/").endswith(("/activate", "/deactivate"))


def _log_founder_block(actor, target_user, reason, request):
    try:
        from apps.audit.services import get_client_ip, log_audit

        log_audit(
            user=actor if getattr(actor, "is_authenticated", False) else None,
            action="FOUNDER_PROTECTION_BLOCKED",
            entity_type="User",
            entity_id=str(target_user.pk),
            old_value=None,
            new_value={"reason": reason},
            ip_address=get_client_ip(request),
        )
    except Exception:
        pass


class IsFounderUser(BasePermission):
    """Allows access only to active authenticated Founders."""

    message = "Founder authentication required."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and getattr(user, "is_authenticated", False) is True
            and getattr(user, "is_active", False) is True
            and getattr(user, "role", None) == UserRole.FOUNDER
        )


class CanManageUsers(BasePermission):
    """
    Role- and permission-based access control for user management endpoints:
    - Founder (active): full access to list, create, retrieve, update, activate,
                        deactivate, delete non-Founders (service/serializer enforce
                        Founder mutual protection and self-immutability).
    - Admin (active): strictly default-deny on user/client account creation & management:
        * POST /api/users/: strictly forbidden (Founder-only).
        * DELETE /api/users/<pk>/: strictly forbidden (Founder-only).
        * POST /api/users/<pk>/activate|deactivate/: strictly forbidden (Founder-only).
        * PATCH/PUT /api/users/<pk>/: allowed ONLY for own profile (name/password).
        * GET /api/users/: requires explicit `users.view` permission (dict + bool True).
        * GET /api/users/<pk>/: allowed for own profile OR (Admin/Client target when `users.view` is True).
    - Client / deprecated Co-Founder / Inactive / Unauthenticated / Invalid role: strictly forbidden.
    """

    message = "You do not have permission to perform user management operations."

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
            _log_access_denied(
                user,
                entity_type="UserManagement",
                entity_id=request.path,
                new_value={"reason": "Client attempted user management", "method": request.method},
                request=request,
            )
            self.message = "Client accounts cannot access user management."
            return False

        if role == UserRole.FOUNDER:
            return True

        if request.method == "DELETE":
            _log_access_denied(
                user,
                entity_type="PermanentDelete",
                entity_id="User",
                new_value={"restriction_key": "can_permanently_delete_records", "reason": "Non-Founder attempted user permanent deletion"},
                request=request,
            )
            self.message = "Only Founder accounts can permanently delete team members."
            return False

        if role == UserRole.ADMIN:
            restrictions = getattr(user, "restrictions", None)
            kwargs = getattr(view, "kwargs", None) or {}
            has_pk = "pk" in kwargs
            method = (getattr(request, "method", None) or "").upper()

            if not has_pk:
                if method in ("GET", "HEAD", "OPTIONS"):
                    if _check_restriction_value(restrictions, "users.view"):
                        return True
                    _log_access_denied(
                        user,
                        entity_type="Permission",
                        entity_id="users.view",
                        new_value={"permission": "users.view", "reason": "Missing users.view permission", "method": method},
                        request=request,
                    )
                    self.message = "Admin accounts require the 'users.view' permission."
                    return False

                if method == "POST":
                    _log_access_denied(
                        user,
                        entity_type="UserManagement",
                        entity_id="create_user",
                        new_value={"requested_role": str(request.data.get("role", UserRole.ADMIN)).strip().lower(), "reason": "Only Founder accounts can create user or client accounts."},
                        request=request,
                    )
                    self.message = "Only Founder accounts can create user or client accounts."
                    return False

                _log_access_denied(
                    user,
                    entity_type="UserManagement",
                    entity_id=request.path,
                    new_value={"reason": "Unauthorized user management method", "method": method},
                    request=request,
                )
                self.message = "Only Founder accounts can perform user management operations."
                return False

            if _is_toggle_view(request, view):
                _log_access_denied(
                    user,
                    entity_type="User",
                    entity_id=str(kwargs.get("pk")),
                    new_value={"reason": "Only Founder accounts can activate or deactivate accounts", "method": method},
                    request=request,
                )
                self.message = "Only Founder accounts can activate or deactivate user or client accounts."
                return False

            target_pk = kwargs.get("pk")
            actor_pk = getattr(user, "pk", None)
            is_self = target_pk is not None and actor_pk is not None and str(target_pk) == str(actor_pk)

            if method in ("GET", "HEAD", "OPTIONS"):
                if is_self or _check_restriction_value(restrictions, "users.view"):
                    return True
                _log_access_denied(
                    user,
                    entity_type="Permission",
                    entity_id="users.view",
                    new_value={"permission": "users.view", "target_user_id": str(target_pk), "method": method},
                    request=request,
                )
                self.message = "Admin accounts require the 'users.view' permission."
                return False

            if method in ("PATCH", "PUT"):
                if is_self:
                    return True
                _log_access_denied(
                    user,
                    entity_type="User",
                    entity_id=str(target_pk),
                    new_value={"reason": "Non-Founder attempted to modify another user account", "method": method},
                    request=request,
                )
                self.message = "Only Founder accounts can modify other user accounts."
                return False

            _log_access_denied(
                user,
                entity_type="UserManagement",
                entity_id=str(target_pk),
                new_value={"reason": "Unauthorized user management method", "method": method},
                request=request,
            )
            self.message = "Only Founder accounts can perform user management operations."
            return False

        _log_access_denied(
            user,
            entity_type="UserManagement",
            entity_id=request.path,
            new_value={"role": role, "reason": "Unauthorized or deprecated user role", "method": request.method},
            request=request,
        )
        self.message = "Invalid or unauthorized account role."
        return False

    def has_object_permission(self, request, view, obj):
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
            if request.method == "DELETE":
                _log_access_denied(
                    user,
                    entity_type="PermanentDelete",
                    entity_id=str(obj.pk),
                    new_value={"reason": "Non-Founder attempted user permanent deletion"},
                    request=request,
                )
                self.message = "Only Founder accounts can permanently delete team members."
                return False

            if obj.role in (UserRole.FOUNDER, UserRole.CO_FOUNDER) and obj.pk != user.pk:
                if obj.role == UserRole.FOUNDER:
                    _log_founder_block(
                        user,
                        obj,
                        "Non-Founder user attempted to access or modify a Founder account.",
                        request,
                    )
                else:
                    _log_access_denied(
                        user,
                        entity_type="User",
                        entity_id=str(obj.pk),
                        new_value={"reason": "Non-Founder attempted to access Co-Founder account"},
                        request=request,
                    )
                self.message = "Administrators cannot access or modify Founder or Co-Founder accounts."
                return False

            restrictions = getattr(user, "restrictions", None)

            if _is_toggle_view(request, view):
                _log_access_denied(
                    user,
                    entity_type="User",
                    entity_id=str(obj.pk),
                    new_value={"reason": "Only Founder accounts can activate or deactivate accounts"},
                    request=request,
                )
                self.message = "Only Founder accounts can activate or deactivate user or client accounts."
                return False

            if request.method in ("GET", "HEAD", "OPTIONS"):
                if obj.pk == user.pk or _check_restriction_value(restrictions, "users.view"):
                    return True
                _log_access_denied(
                    user,
                    entity_type="Permission",
                    entity_id="users.view",
                    new_value={"permission": "users.view", "target_user_id": obj.pk},
                    request=request,
                )
                self.message = "Admin accounts require the 'users.view' permission."
                return False

            if request.method in ("PATCH", "PUT"):
                if obj.pk == user.pk:
                    return True
                _log_access_denied(
                    user,
                    entity_type="User",
                    entity_id=str(obj.pk),
                    new_value={"reason": "Non-Founder attempted to modify another user account"},
                    request=request,
                )
                self.message = "Only Founder accounts can modify other user accounts."
                return False

            return False

        _log_access_denied(
            user,
            entity_type="UserManagement",
            entity_id=str(getattr(obj, "pk", "user")),
            new_value={"role": role, "reason": "Unauthorized or deprecated user role"},
            request=request,
        )
        self.message = "Invalid or unauthorized account role."
        return False
