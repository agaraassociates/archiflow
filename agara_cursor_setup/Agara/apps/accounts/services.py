import logging
import time
from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.db import IntegrityError, OperationalError, connections, models, transaction
from django.template.loader import render_to_string
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework.authtoken.models import Token

from apps.accounts.models import User, UserRole
from apps.audit.services import AuditAction, get_client_ip, log_audit, log_create, log_update
from apps.core.permissions import CANONICAL_PERMISSIONS

logger = logging.getLogger("apps.accounts")


class AuthenticationError(Exception):
    """Raised when user login credentials are invalid or account is inactive."""

    def __init__(self, message="Invalid email or password."):
        self.message = message
        super().__init__(self.message)


class PasswordResetError(Exception):
    """Raised when password reset token or UID is invalid or expired."""

    def __init__(self, message="Invalid or expired reset token."):
        self.message = message
        super().__init__(self.message)


class UserManagementError(Exception):
    """Base exception for user management operations."""

    def __init__(self, message="User management operation failed."):
        self.message = message
        super().__init__(self.message)


class FounderProtectionError(UserManagementError):
    """Raised when an operation violates Founder protection rules."""
    pass


class PrivilegeEscalationError(UserManagementError):
    """Raised when an operation attempts unauthorized privilege escalation."""
    pass


class ClientLinkingError(UserManagementError):
    """Raised when Client association invariants are violated."""
    pass


class UserRelationshipConflictError(UserManagementError):
    """Raised when a user account cannot be deleted due to referencing business records."""
    pass


class AccountConflictError(UserManagementError):
    """Raised when a concurrent database conflict or lock exhaustion prevents an account mutation."""
    pass


def _is_sqlite_lock_error(exc):
    msg = str(exc).lower()
    return "locked" in msg or "busy" in msg


def _map_user_integrity_error(*, exc, email=None, role=None, client=None, exclude_pk=None):
    """
    Convert IntegrityError raised inside a rolled-back atomic block into a controlled
    domain exception without exposing raw database error messages.
    """
    if email:
        qs = User.objects.filter(email__iexact=email)
        if exclude_pk is not None:
            qs = qs.exclude(pk=exclude_pk)
        if qs.exists():
            return UserManagementError("A user with this email address already exists.")

    if role == UserRole.CLIENT and client is not None:
        qs = User.objects.filter(client=client, role=UserRole.CLIENT)
        if exclude_pk is not None:
            qs = qs.exclude(pk=exclude_pk)
        if qs.exists():
            return ClientLinkingError("A login account already exists for this client.")

    err_text = str(exc).lower()
    if "email" in err_text:
        return UserManagementError("A user with this email address already exists.")
    if "unique_client_user_account" in err_text or "client_id" in err_text:
        return ClientLinkingError("A login account already exists for this client.")
    if "founder" in err_text:
        return FounderProtectionError("Founder account constraint violated.")

    return AccountConflictError("Unable to complete account operation due to a conflicting record.")


ROLE_FLAGS = {
    UserRole.FOUNDER: {"is_staff": True, "is_superuser": True},
    UserRole.CO_FOUNDER: {"is_staff": True, "is_superuser": False},
    UserRole.ADMIN: {"is_staff": True, "is_superuser": False},
    UserRole.CLIENT: {"is_staff": False, "is_superuser": False},
}


def user_to_audit_dict(user):
    """Serialize User fields for audit payloads."""
    return {
        "id": user.pk,
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "role": user.role,
        "founder_slot": getattr(user, "founder_slot", None),
        "is_active": user.is_active,
        "is_staff": user.is_staff,
        "is_superuser": user.is_superuser,
        "client_id": user.client_id,
        "restrictions": user.restrictions,
    }


def login_user(*, email, password, request):
    """
    Authenticate user by email + password across all supported roles.
    Requires user.is_active=True.
    Replaces existing DRF token with a fresh token.
    Logs an error and raises AuthenticationError when credentials are invalid or user is inactive.
    """
    user = authenticate(request, username=email, password=password)

    if user is None or not user.is_active:
        client_ip = get_client_ip(request)
        logger.error(
            "Authentication failed for email: '%s' (IP: %s) - Invalid credentials or inactive account",
            email,
            client_ip,
        )
        log_audit(
            user=None,
            action="FAILED_LOGIN",
            entity_type="User",
            entity_id=email,
            old_value=None,
            new_value={"email": email, "reason": "Invalid credentials or inactive account"},
            ip_address=client_ip,
        )
        raise AuthenticationError("Invalid email or password.")

    if user.role == UserRole.CLIENT and user.client_id:
        from apps.clients.models import Client

        if not Client.objects.filter(pk=user.client_id, is_deleted=False).exists():
            client_ip = get_client_ip(request)
            logger.error(
                "Authentication failed for email: '%s' (IP: %s) - Linked CRM client is inactive",
                email,
                client_ip,
            )
            log_audit(
                user=None,
                action="FAILED_LOGIN",
                entity_type="User",
                entity_id=email,
                old_value=None,
                new_value={"email": email, "reason": "Linked CRM client is inactive"},
                ip_address=client_ip,
            )
            raise AuthenticationError("Invalid email or password.")

    logger.info("User login successful for email: '%s' (role: %s)", email, user.role)

    with transaction.atomic():
        Token.objects.filter(user=user).delete()
        token = Token.objects.create(user=user)
        log_audit(
            user=user,
            action=AuditAction.LOGIN,
            entity_type="User",
            entity_id=str(user.pk),
            old_value=None,
            new_value={"email": user.email, "role": user.role},
            ip_address=get_client_ip(request),
        )

    return token, user


login_admin = login_user


def logout_user(*, user, request):
    """Delete the user's DRF token and record a logout audit entry atomically."""
    with transaction.atomic():
        Token.objects.filter(user=user).delete()
        log_audit(
            user=user,
            action=AuditAction.LOGOUT,
            entity_type="User",
            entity_id=str(user.pk),
            old_value=None,
            new_value={"email": user.email},
            ip_address=get_client_ip(request),
        )


logout_admin = logout_user


def get_admin_user(user_id):
    """Return an active Admin user or None."""
    try:
        user = User.objects.get(pk=user_id, is_active=True, is_staff=True)
    except User.DoesNotExist:
        return None
    return user


def request_password_reset(*, email, request):
    """Initiate a password reset flow for the given email address."""
    user = User.objects.filter(email__iexact=email.strip()).first()

    if not user or not user.is_active:
        logger.info(
            "Password reset requested for non-existent or inactive email: '%s'",
            email,
        )
        return

    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    frontend_url = getattr(settings, "FRONTEND_URL", "http://localhost:5173").rstrip("/")
    reset_url = f"{frontend_url}/reset-password?uid={uid}&token={token}"

    timeout_seconds = getattr(settings, "PASSWORD_RESET_TIMEOUT", 3600)
    timeout_hours = max(1, timeout_seconds // 3600)

    context = {
        "user": user,
        "reset_url": reset_url,
        "uid": uid,
        "token": token,
        "timeout_hours": timeout_hours,
    }

    try:
        html_message = render_to_string("accounts/email/password_reset_email.html", context)
    except Exception as exc:
        logger.warning("Could not render HTML password reset template: %s", exc)
        html_message = None

    text_message = (
        f"Hello,\n\n"
        f"We received a request to reset your password for your Agara Architect account.\n\n"
        f"Click the link below to set a new password:\n{reset_url}\n\n"
        f"This link will expire in {timeout_hours} hour{'s' if timeout_hours != 1 else ''}.\n\n"
        f"If you did not request this, you can safely ignore this email.\n\n"
        f"— Agara Architect\n"
    )

    from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "Agara Architect <noreply@agara.local>")

    send_mail(
        subject="Reset Your Password - Agara Architect",
        message=text_message,
        from_email=from_email,
        recipient_list=[user.email],
        html_message=html_message,
        fail_silently=False,
    )

    logger.info("Password reset email sent to email: '%s'", user.email)

    log_audit(
        user=user,
        action=AuditAction.PASSWORD_RESET_REQUEST,
        entity_type="User",
        entity_id=str(user.pk),
        old_value=None,
        new_value={"email": user.email},
        ip_address=get_client_ip(request),
    )


def confirm_password_reset(*, uid, token, new_password, request):
    """Complete password reset with UID, token, and new password."""
    try:
        user_id = force_str(urlsafe_base64_decode(uid))
    except (TypeError, ValueError, OverflowError):
        logger.warning("Password reset confirmation failed: Invalid UID format '%s'", uid)
        raise PasswordResetError("Invalid or expired reset token.")

    try:
        user = User.objects.get(pk=user_id, is_active=True)
    except (User.DoesNotExist, ValueError):
        logger.warning("Password reset confirmation failed: User not found for decoded UID '%s'", user_id)
        raise PasswordResetError("Invalid or expired reset token.")

    if not default_token_generator.check_token(user, token):
        logger.warning("Password reset confirmation failed: Token check failed for user '%s'", user.email)
        raise PasswordResetError("Invalid or expired reset token.")

    _validate_service_password(new_password, user=user, error_cls=PasswordResetError)

    with transaction.atomic():
        fresh_user = _lock_user_for_update(user.pk)
        if fresh_user is None or not fresh_user.is_active:
            raise PasswordResetError("Invalid or expired reset token.")
        fresh_user.set_password(new_password)
        fresh_user.save(update_fields=["password"])
        Token.objects.filter(user=fresh_user).delete()
        log_audit(
            user=fresh_user,
            action=AuditAction.PASSWORD_RESET_CONFIRM,
            entity_type="User",
            entity_id=str(fresh_user.pk),
            old_value=None,
            new_value={"email": fresh_user.email},
            ip_address=get_client_ip(request),
        )

    logger.info("Password reset successfully confirmed for user: '%s'", fresh_user.email)
    return fresh_user


def _log_founder_protection_blocked(actor, target_user, reason, request=None):
    """Best-effort security audit logger for Founder protection blocks."""
    try:
        log_audit(
            user=actor if getattr(actor, "is_authenticated", False) else None,
            action="FOUNDER_PROTECTION_BLOCKED",
            entity_type="User",
            entity_id=str(getattr(target_user, "pk", None) or "founder"),
            old_value=None,
            new_value={"reason": reason},
            ip_address=get_client_ip(request),
        )
    except Exception as exc:
        logger.warning("Failed to record FOUNDER_PROTECTION_BLOCKED audit log: %s", exc)


def _log_user_access_denied(actor, entity_id, reason, request=None):
    """Best-effort security audit logger for user-management privilege denials."""
    try:
        log_audit(
            user=actor if getattr(actor, "is_authenticated", False) else None,
            action="ACCESS_DENIED",
            entity_type="UserManagement",
            entity_id=str(entity_id),
            old_value=None,
            new_value={"reason": reason},
            ip_address=get_client_ip(request),
        )
    except Exception as exc:
        logger.warning("Failed to record ACCESS_DENIED user-management log: %s", exc)


def _enforce_active_authenticated_actor(actor, entity_id, *, request=None):
    """Fail closed for None, unauthenticated, or inactive actors across user services."""
    if not actor or getattr(actor, "is_authenticated", False) is not True:
        _log_user_access_denied(actor, entity_id, "Unauthenticated actor attempted user management", request)
        raise PrivilegeEscalationError("Authentication is required to perform user management actions.")
    if getattr(actor, "is_active", False) is not True:
        _log_user_access_denied(actor, entity_id, "Inactive actor attempted user management", request)
        raise PrivilegeEscalationError("Inactive accounts cannot perform user management actions.")


def _validate_restrictions_payload(restrictions):
    """Validate that `restrictions` is a dict containing only canonical permission keys with bool values."""
    if not isinstance(restrictions, dict):
        raise UserManagementError("Restrictions must be a JSON object (dictionary).")
    for key, val in restrictions.items():
        if not isinstance(key, str) or key not in CANONICAL_PERMISSIONS:
            raise UserManagementError(
                f"Invalid permission key '{key}'. Must be one of the canonical permissions."
            )
        if type(val) is not bool:
            raise UserManagementError(
                f"Restriction value for '{key}' must be a boolean (true or false)."
            )
    return dict(restrictions)


def _lock_user_for_update(user_id):
    """Reload User inside transaction.atomic() using select_for_update() when supported."""
    conn = connections[User.objects.db]
    qs = User.objects.filter(pk=user_id)
    if conn.features.has_select_for_update:
        qs = qs.select_for_update()
    return qs.first()


def _normalize_and_validate_email(raw_email, *, error_cls=UserManagementError):
    if not isinstance(raw_email, str):
        raise error_cls("A valid email address is required.")
    normalized = raw_email.strip().lower()
    if not normalized:
        raise error_cls("A valid email address is required.")
    try:
        validate_email(normalized)
    except DjangoValidationError as exc:
        raise error_cls("Enter a valid email address.") from exc
    return normalized


def _validate_service_password(password, *, user=None, error_cls=UserManagementError):
    if not isinstance(password, str) or not password:
        raise error_cls("A valid password is required.")
    try:
        validate_password(password, user=user)
    except DjangoValidationError as exc:
        raise error_cls(" ".join(exc.messages)) from exc
    return password


def _require_active_client_by_id(client_id):
    from apps.clients.models import Client

    if not client_id:
        raise ClientLinkingError("Client accounts must be associated with an active Client record.")
    conn = connections[Client.objects.db]
    qs = Client.all_objects.filter(pk=client_id, is_deleted=False)
    if conn.features.has_select_for_update and conn.in_atomic_block:
        qs = qs.select_for_update()
    client_obj = qs.first()
    if client_obj is None:
        raise ClientLinkingError("Client accounts must be associated with an active Client record.")
    return client_obj


def _require_active_client_record(client):
    client_id = getattr(client, "pk", None)
    if client is None or client_id is None or getattr(client, "is_deleted", False):
        raise ClientLinkingError("Client accounts must be associated with an active Client record.")
    return _require_active_client_by_id(client_id)


def create_user_account(*, actor, validated_data, request=None):
    """
    Create a new user account adhering to role permissions, Founder invariants,
    and client linkage rules.
    - Only active Founders may create Admin or Client accounts.
    - Admins, legacy Co-Founders, Clients, and inactive/unauthenticated actors cannot create accounts.
    - Deprecated CO_FOUNDER and API-created FOUNDER roles are rejected.
    """
    _enforce_active_authenticated_actor(actor, "create_user", request=request)

    raw_email = validated_data.get("email")
    password = validated_data.get("password")
    role = validated_data.get("role", UserRole.ADMIN)
    first_name = (validated_data.get("first_name") or "").strip()
    last_name = (validated_data.get("last_name") or "").strip()
    client = validated_data.get("client")

    # 1. Role creation authorization
    if role == UserRole.FOUNDER:
        _log_founder_protection_blocked(actor, actor, "Founder accounts cannot be created via user management service.", request)
        raise FounderProtectionError("Founder accounts cannot be created via the API.")

    if role == UserRole.CO_FOUNDER:
        _log_user_access_denied(actor, "create_user", "Deprecated Co-Founder role creation blocked", request)
        raise PrivilegeEscalationError("The Co-Founder role is deprecated and cannot be created.")

    if actor.role == UserRole.CLIENT:
        _log_user_access_denied(actor, "create_user", "Client attempted to create user account", request)
        raise PrivilegeEscalationError("Client accounts cannot create users.")

    if actor.role != UserRole.FOUNDER:
        _log_user_access_denied(actor, "create_user", f"Non-Founder ({actor.role}) attempted to create {role} account", request)
        raise PrivilegeEscalationError("Only Founder accounts can create user accounts.")

    if role not in (UserRole.ADMIN, UserRole.CLIENT):
        raise UserManagementError(f"Unsupported role '{role}'. Must be 'admin' or 'client'.")

    email = _normalize_and_validate_email(raw_email)
    if "password" in validated_data and password is not None:
        _validate_service_password(password, error_cls=UserManagementError)

    # 2. Restrictions validation at service boundary
    if "restrictions" in validated_data:
        restrictions = _validate_restrictions_payload(validated_data["restrictions"])
    else:
        restrictions = {}

    # 3. Client linkage validation
    if role == UserRole.CLIENT:
        _require_active_client_record(client)
        if User.objects.filter(client=client, role=UserRole.CLIENT).exists():
            raise ClientLinkingError("A login account already exists for this client.")
    else:
        if client is not None:
            raise ClientLinkingError("Internal staff accounts (Founder, Co-Founder, Admin) cannot be linked to a Client.")

    # 4. Email uniqueness
    if User.objects.filter(email__iexact=email).exists():
        raise UserManagementError("A user with this email address already exists.")

    # 5. Privilege flag assignment
    flags = ROLE_FLAGS.get(role, {"is_staff": False, "is_superuser": False})

    max_attempts = 4
    user = None
    for attempt in range(max_attempts):
        try:
            with transaction.atomic():
                active_client = None
                if role == UserRole.CLIENT:
                    active_client = _require_active_client_by_id(client.pk)
                    if User.objects.filter(client=active_client, role=UserRole.CLIENT).exists():
                        raise ClientLinkingError("A login account already exists for this client.")

                user = User(
                    email=email,
                    first_name=first_name,
                    last_name=last_name,
                    role=role,
                    restrictions=restrictions,
                    client=active_client,
                    is_staff=flags["is_staff"],
                    is_superuser=flags["is_superuser"],
                    is_active=True,
                )
                if password:
                    user.set_password(password)
                else:
                    user.set_unusable_password()
                user.save()

                ip_addr = get_client_ip(request)
                log_create(
                    user=actor,
                    entity_type="User",
                    entity_id=user.pk,
                    new_value=user_to_audit_dict(user),
                    ip_address=ip_addr,
                )

                if role == UserRole.ADMIN:
                    log_audit(
                        user=actor,
                        action="ADMIN_CREATED",
                        entity_type="User",
                        entity_id=str(user.pk),
                        old_value=None,
                        new_value=user_to_audit_dict(user),
                        ip_address=ip_addr,
                    )
            break
        except IntegrityError as exc:
            raise _map_user_integrity_error(
                exc=exc,
                email=email,
                role=role,
                client=client,
            ) from exc
        except OperationalError as exc:
            if not _is_sqlite_lock_error(exc):
                raise
            if attempt == max_attempts - 1:
                raise AccountConflictError(
                    "Unable to create user account due to temporary database contention. Please retry."
                ) from exc
            time.sleep(0.05 * (attempt + 1))

    logger.info("User %s (%s) created by %s (%s)", user.email, user.role, actor.email, actor.role)
    return user


def update_user_account(*, actor, target_user, validated_data, request=None):
    """
    Update an existing user account with strict role, founder mutual protection,
    and client linking invariants.
    """
    _enforce_active_authenticated_actor(actor, getattr(target_user, "pk", "update_user"), request=request)
    ip_addr = get_client_ip(request)

    if target_user is None or getattr(target_user, "pk", None) is None:
        if actor.role != UserRole.FOUNDER:
            _log_user_access_denied(actor, "update_user", "Non-Founder attempted user update", request)
            raise PrivilegeEscalationError("Only Founder accounts can modify other user accounts.")
        raise UserManagementError("User account no longer exists.")

    # 1. Founder mutual protection & self-immutability rules
    if target_user.role == UserRole.FOUNDER:
        if actor.role != UserRole.FOUNDER:
            _log_founder_protection_blocked(actor, target_user, "Non-Founder users cannot modify a Founder account.", request)
            raise FounderProtectionError("Non-Founder users cannot modify a Founder account.")

        if actor.pk != target_user.pk:
            _log_founder_protection_blocked(actor, target_user, "Neither Founder can modify, deactivate, demote, restrict, or delete the other Founder.", request)
            raise FounderProtectionError("Neither Founder can modify, deactivate, demote, restrict, or delete the other Founder.")

        # Founder self-update restrictions: name and password only
        if "email" in validated_data and _normalize_and_validate_email(validated_data["email"]) != target_user.email.lower():
            _log_founder_protection_blocked(actor, target_user, "Founder cannot change their own email address.", request)
            raise FounderProtectionError("Founder email address cannot be changed.")
        if "founder_slot" in validated_data and validated_data["founder_slot"] != target_user.founder_slot:
            _log_founder_protection_blocked(actor, target_user, "Founder cannot change their own Founder slot.", request)
            raise FounderProtectionError("Founder slot cannot be changed.")
        if "role" in validated_data and validated_data["role"] != UserRole.FOUNDER:
            _log_founder_protection_blocked(actor, target_user, "The Founder account role cannot be changed.", request)
            raise FounderProtectionError("The Founder account role cannot be changed.")
        if "restrictions" in validated_data:
            _log_founder_protection_blocked(actor, target_user, "Founders cannot have restrictions configured.", request)
            raise FounderProtectionError("Founders cannot have restrictions configured.")
        if "is_active" in validated_data and not validated_data["is_active"]:
            _log_founder_protection_blocked(actor, target_user, "Founders cannot deactivate their own account.", request)
            raise FounderProtectionError("Founders cannot deactivate their own account.")
        if ("is_staff" in validated_data and not validated_data["is_staff"]) or ("is_superuser" in validated_data and not validated_data["is_superuser"]):
            _log_founder_protection_blocked(actor, target_user, "Founder system flags cannot be downgraded.", request)
            raise FounderProtectionError("Founder privileges cannot be modified.")

    # 2. Promotion to Founder or deprecated Co-Founder is strictly forbidden
    if validated_data.get("role") == UserRole.FOUNDER and target_user.role != UserRole.FOUNDER:
        _log_founder_protection_blocked(actor, target_user, "Users cannot be promoted to Founder.", request)
        raise FounderProtectionError("Users cannot be promoted to Founder.")

    if "role" in validated_data and validated_data["role"] == UserRole.CO_FOUNDER:
        _log_user_access_denied(actor, target_user.pk, "Attempted assignment of deprecated Co-Founder role", request)
        raise PrivilegeEscalationError("The Co-Founder role is deprecated and cannot be assigned.")

    # 3. Client actor boundaries
    if actor.role == UserRole.CLIENT:
        _log_user_access_denied(actor, target_user.pk, "Client attempted to modify user account", request)
        raise PrivilegeEscalationError("Client accounts cannot modify users.")

    # 4. Non-Founder staff (canonical Admin only; deprecated Co-Founder falls through to denial)
    if actor.role == UserRole.ADMIN:
        if target_user.role in (UserRole.FOUNDER, UserRole.CO_FOUNDER) and target_user.pk != actor.pk:
            _log_user_access_denied(actor, target_user.pk, "Non-Founder attempted to modify Founder or Co-Founder", request)
            raise PrivilegeEscalationError("Administrators cannot modify Founder or Co-Founder accounts.")
        if "role" in validated_data and validated_data["role"] != target_user.role:
            _log_user_access_denied(actor, target_user.pk, "Non-Founder attempted to change user role", request)
            raise PrivilegeEscalationError("Administrators cannot modify user roles.")
        if actor.pk != target_user.pk:
            _log_user_access_denied(actor, target_user.pk, "Non-Founder attempted to modify another user account", request)
            raise PrivilegeEscalationError("Only Founder accounts can modify other user accounts.")
        if "is_active" in validated_data and not validated_data["is_active"]:
            _log_user_access_denied(actor, target_user.pk, "Non-Founder attempted self-deactivation via update", request)
            raise PrivilegeEscalationError("Administrators cannot deactivate their own account.")
        if "email" in validated_data and _normalize_and_validate_email(validated_data["email"]) != target_user.email.lower():
            _log_user_access_denied(actor, target_user.pk, "Non-Founder attempted self-email change", request)
            raise PrivilegeEscalationError("Administrators cannot change their own email address.")
        if "client" in validated_data and validated_data["client"] != target_user.client:
            _log_user_access_denied(actor, target_user.pk, "Non-Founder attempted client link modification", request)
            raise PrivilegeEscalationError("Administrators cannot modify client association.")
    elif actor.role != UserRole.FOUNDER:
        _log_user_access_denied(actor, target_user.pk, f"Unauthorized role {actor.role} attempted user update", request)
        raise PrivilegeEscalationError("Unauthorized role for user update.")

    # 5. Service-level role, email, and password validation
    if "role" in validated_data:
        requested_role = validated_data["role"]
        if target_user.role != UserRole.FOUNDER and requested_role not in (UserRole.ADMIN, UserRole.CLIENT):
            raise UserManagementError(f"Unsupported role '{requested_role}'. Must be 'admin' or 'client'.")

    normalized_email = None
    if "email" in validated_data:
        normalized_email = _normalize_and_validate_email(validated_data["email"])
        if normalized_email != target_user.email.lower():
            if User.objects.filter(email__iexact=normalized_email).exclude(pk=target_user.pk).exists():
                raise UserManagementError("A user with this email address already exists.")

    if "password" in validated_data and validated_data["password"] is not None:
        _validate_service_password(validated_data["password"], user=target_user, error_cls=UserManagementError)

    # 6. Restrictions payload validation (re-checked against fresh state inside transaction)
    validated_restrictions = None
    if "restrictions" in validated_data:
        if actor.role != UserRole.FOUNDER:
            raise PrivilegeEscalationError("Only the Founder can configure user restrictions.")
        validated_restrictions = _validate_restrictions_payload(validated_data["restrictions"])

    # 7. Preliminary client linkage invariants (re-verified inside transaction on fresh state)
    new_role = validated_data.get("role", target_user.role)
    new_client = validated_data["client"] if "client" in validated_data else target_user.client

    if new_role == UserRole.CLIENT:
        if new_client is None:
            raise ClientLinkingError("Client accounts must be associated with a valid Client record.")
        if (
            "client" in validated_data
            or validated_data.get("role") == UserRole.CLIENT
            or validated_data.get("is_active") is True
        ):
            _require_active_client_record(new_client)
        if User.objects.filter(client=new_client, role=UserRole.CLIENT).exclude(pk=target_user.pk).exists():
            raise ClientLinkingError("A login account already exists for this client.")
    else:
        if new_client is not None:
            raise ClientLinkingError("Internal staff accounts (Founder, Co-Founder, Admin) cannot be linked to a Client.")

    max_attempts = 4
    fresh_user = None
    updated_field_names = []
    for attempt in range(max_attempts):
        try:
            with transaction.atomic():
                fresh_user = _lock_user_for_update(target_user.pk)
                if fresh_user is None:
                    raise UserManagementError("User account no longer exists.")

                # Re-verify critical protections on reloaded fresh_user state
                if fresh_user.role == UserRole.FOUNDER:
                    if actor.role != UserRole.FOUNDER:
                        raise FounderProtectionError("Non-Founder users cannot modify a Founder account.")
                    if actor.pk != fresh_user.pk:
                        raise FounderProtectionError(
                            "Neither Founder can modify, deactivate, demote, restrict, or delete the other Founder."
                        )
                    if normalized_email is not None and normalized_email != fresh_user.email.lower():
                        raise FounderProtectionError("Founder email address cannot be changed.")
                    if "founder_slot" in validated_data and validated_data["founder_slot"] != fresh_user.founder_slot:
                        raise FounderProtectionError("Founder slot cannot be changed.")
                    if "role" in validated_data and validated_data["role"] != UserRole.FOUNDER:
                        raise FounderProtectionError("The Founder account role cannot be changed.")
                    if "restrictions" in validated_data:
                        raise FounderProtectionError("Founders cannot have restrictions configured.")
                    if "is_active" in validated_data and not validated_data["is_active"]:
                        raise FounderProtectionError("Founders cannot deactivate their own account.")
                    if ("is_staff" in validated_data and not validated_data["is_staff"]) or (
                        "is_superuser" in validated_data and not validated_data["is_superuser"]
                    ):
                        raise FounderProtectionError("Founder privileges cannot be modified.")

                if validated_data.get("role") == UserRole.FOUNDER and fresh_user.role != UserRole.FOUNDER:
                    raise FounderProtectionError("Users cannot be promoted to Founder.")

                if "role" in validated_data and validated_data["role"] == UserRole.CO_FOUNDER:
                    raise PrivilegeEscalationError("The Co-Founder role is deprecated and cannot be assigned.")

                if "role" in validated_data and fresh_user.role != UserRole.FOUNDER and validated_data["role"] not in (UserRole.ADMIN, UserRole.CLIENT):
                    raise UserManagementError(f"Unsupported role '{validated_data['role']}'. Must be 'admin' or 'client'.")

                effective_role = validated_data.get("role", fresh_user.role)
                effective_client = validated_data["client"] if "client" in validated_data else fresh_user.client
                if effective_role == UserRole.CLIENT:
                    if effective_client is None:
                        raise ClientLinkingError("Client accounts must be associated with a valid Client record.")
                    if (
                        "client" in validated_data
                        or validated_data.get("role") == UserRole.CLIENT
                        or validated_data.get("is_active") is True
                    ):
                        effective_client = _require_active_client_by_id(effective_client.pk)
                    if User.objects.filter(client=effective_client, role=UserRole.CLIENT).exclude(pk=fresh_user.pk).exists():
                        raise ClientLinkingError("A login account already exists for this client.")
                else:
                    if effective_client is not None:
                        raise ClientLinkingError(
                            "Internal staff accounts (Founder, Co-Founder, Admin) cannot be linked to a Client."
                        )

                old_value = user_to_audit_dict(fresh_user)
                was_active = bool(old_value.get("is_active"))
                update_fields = []

                if normalized_email is not None:
                    fresh_user.email = normalized_email
                    update_fields.append("email")
                if "first_name" in validated_data:
                    fresh_user.first_name = (validated_data["first_name"] or "").strip()
                    update_fields.append("first_name")
                if "last_name" in validated_data:
                    fresh_user.last_name = (validated_data["last_name"] or "").strip()
                    update_fields.append("last_name")
                if "restrictions" in validated_data:
                    fresh_user.restrictions = validated_restrictions
                    update_fields.append("restrictions")
                if "client" in validated_data:
                    fresh_user.client = effective_client
                    update_fields.append("client")
                if "password" in validated_data and validated_data["password"]:
                    fresh_user.set_password(validated_data["password"])
                    update_fields.append("password")
                if "is_active" in validated_data:
                    fresh_user.is_active = bool(validated_data["is_active"])
                    update_fields.append("is_active")
                if "role" in validated_data:
                    fresh_user.role = effective_role
                    flags = ROLE_FLAGS.get(effective_role, {"is_staff": False, "is_superuser": False})
                    fresh_user.is_staff = flags["is_staff"]
                    fresh_user.is_superuser = flags["is_superuser"]
                    update_fields.extend(["role", "is_staff", "is_superuser"])

                deduped_fields = list(dict.fromkeys(update_fields))
                if deduped_fields:
                    fresh_user.save(update_fields=deduped_fields)
                updated_field_names = deduped_fields

                deactivating = "is_active" in validated_data and not fresh_user.is_active
                if deactivating:
                    Token.objects.filter(user=fresh_user).delete()

                permissions_updated = (
                    "restrictions" in validated_data
                    and old_value.get("restrictions") != fresh_user.restrictions
                )

                log_update(
                    user=actor,
                    entity_type="User",
                    entity_id=fresh_user.pk,
                    old_value=old_value,
                    new_value=user_to_audit_dict(fresh_user),
                    ip_address=ip_addr,
                )

                if was_active and not fresh_user.is_active:
                    log_audit(
                        user=actor,
                        action="DEACTIVATE",
                        entity_type="User",
                        entity_id=str(fresh_user.pk),
                        old_value=old_value,
                        new_value=user_to_audit_dict(fresh_user),
                        ip_address=ip_addr,
                    )
                    if fresh_user.role == UserRole.ADMIN:
                        log_audit(
                            user=actor,
                            action="ADMIN_STATUS_CHANGED",
                            entity_type="User",
                            entity_id=str(fresh_user.pk),
                            old_value={"is_active": True},
                            new_value={"is_active": False},
                            ip_address=ip_addr,
                        )

                if permissions_updated and fresh_user.role == UserRole.ADMIN:
                    log_audit(
                        user=actor,
                        action="ADMIN_PERMISSIONS_UPDATED",
                        entity_type="User",
                        entity_id=str(fresh_user.pk),
                        old_value={"restrictions": old_value.get("restrictions")},
                        new_value={"restrictions": fresh_user.restrictions},
                        ip_address=ip_addr,
                    )
            break
        except IntegrityError as exc:
            raise _map_user_integrity_error(
                exc=exc,
                email=normalized_email,
                role=new_role,
                client=new_client,
                exclude_pk=target_user.pk,
            ) from exc
        except OperationalError as exc:
            if not _is_sqlite_lock_error(exc):
                raise
            if attempt == max_attempts - 1:
                raise AccountConflictError(
                    "Unable to update user account due to temporary database contention. Please retry."
                ) from exc
            time.sleep(0.05 * (attempt + 1))

    for field in updated_field_names:
        setattr(target_user, field, getattr(fresh_user, field))

    logger.info("User %s updated by %s", fresh_user.email, actor.email)
    return fresh_user


def activate_user_account(*, actor, target_user, request=None):
    """
    Activate a user account.
    Only active Founders may activate Admin and Client accounts.
    """
    _enforce_active_authenticated_actor(actor, getattr(target_user, "pk", "activate_user"), request=request)
    ip_addr = get_client_ip(request)

    if target_user is None or getattr(target_user, "pk", None) is None:
        if actor.role == UserRole.CLIENT:
            _log_user_access_denied(actor, "activate_user", "Client attempted to activate account", request)
            raise PrivilegeEscalationError("Client accounts cannot activate users.")
        if actor.role != UserRole.FOUNDER:
            _log_user_access_denied(actor, "activate_user", f"Non-Founder ({actor.role}) attempted to activate account", request)
            raise PrivilegeEscalationError("Only Founder accounts can activate user or client portal accounts.")
        raise UserManagementError("User account no longer exists.")

    if target_user.role == UserRole.FOUNDER and (actor.role != UserRole.FOUNDER or actor.pk != target_user.pk):
        _log_founder_protection_blocked(actor, target_user, "Attempted to activate/modify another Founder account.", request)
        raise FounderProtectionError("Neither Founder can activate or modify the other Founder.")

    if actor.role == UserRole.CLIENT:
        _log_user_access_denied(actor, target_user.pk, "Client attempted to activate account", request)
        raise PrivilegeEscalationError("Client accounts cannot activate users.")
    if actor.role != UserRole.FOUNDER:
        _log_user_access_denied(actor, target_user.pk, f"Non-Founder ({actor.role}) attempted to activate account", request)
        raise PrivilegeEscalationError("Only Founder accounts can activate user or client portal accounts.")

    max_attempts = 4
    fresh_user = None
    for attempt in range(max_attempts):
        try:
            with transaction.atomic():
                fresh_user = _lock_user_for_update(target_user.pk)
                if fresh_user is None:
                    raise UserManagementError("User account no longer exists.")

                if fresh_user.role == UserRole.FOUNDER and (actor.role != UserRole.FOUNDER or actor.pk != fresh_user.pk):
                    raise FounderProtectionError("Neither Founder can activate or modify the other Founder.")
                if actor.role == UserRole.CLIENT:
                    raise PrivilegeEscalationError("Client accounts cannot activate users.")
                if actor.role != UserRole.FOUNDER:
                    raise PrivilegeEscalationError("Only Founder accounts can activate user or client portal accounts.")

                if fresh_user.is_active:
                    break

                if fresh_user.role == UserRole.CLIENT:
                    _require_active_client_by_id(fresh_user.client_id)

                old_value = user_to_audit_dict(fresh_user)
                fresh_user.is_active = True
                fresh_user.save(update_fields=["is_active"])

                log_audit(
                    user=actor,
                    action="ACTIVATE",
                    entity_type="User",
                    entity_id=str(fresh_user.pk),
                    old_value=old_value,
                    new_value=user_to_audit_dict(fresh_user),
                    ip_address=ip_addr,
                )

                if fresh_user.role == UserRole.ADMIN:
                    log_audit(
                        user=actor,
                        action="ADMIN_STATUS_CHANGED",
                        entity_type="User",
                        entity_id=str(fresh_user.pk),
                        old_value={"is_active": False},
                        new_value={"is_active": True},
                        ip_address=ip_addr,
                    )
            break
        except OperationalError as exc:
            if not _is_sqlite_lock_error(exc):
                raise
            if attempt == max_attempts - 1:
                raise AccountConflictError(
                    "Unable to activate user account due to temporary database contention. Please retry."
                ) from exc
            time.sleep(0.05 * (attempt + 1))

    target_user.is_active = fresh_user.is_active
    logger.info("User %s activated by %s", fresh_user.email, actor.email)
    return fresh_user


def deactivate_user_account(*, actor, target_user, request=None):
    """
    Deactivate a user account and immediately revoke all active DRF authentication tokens.
    Founders CANNOT be deactivated by anyone.
    Only active Founders may deactivate Admin and Client accounts.
    """
    _enforce_active_authenticated_actor(actor, getattr(target_user, "pk", "deactivate_user"), request=request)
    ip_addr = get_client_ip(request)

    if target_user is None or getattr(target_user, "pk", None) is None:
        if actor.role == UserRole.CLIENT:
            _log_user_access_denied(actor, "deactivate_user", "Client attempted to deactivate account", request)
            raise PrivilegeEscalationError("Client accounts cannot deactivate users.")
        if actor.role != UserRole.FOUNDER:
            _log_user_access_denied(actor, "deactivate_user", f"Non-Founder ({actor.role}) attempted to deactivate account", request)
            raise PrivilegeEscalationError("Only Founder accounts can deactivate user or client portal accounts.")
        raise UserManagementError("User account no longer exists.")

    # Founder protection: Sole active Founder cannot be deactivated, and neither Founder can deactivate the other
    if target_user.role == UserRole.FOUNDER:
        log_audit(
            user=actor,
            action="FOUNDER_PROTECTION_BLOCKED",
            entity_type="User",
            entity_id=str(target_user.pk),
            old_value=None,
            new_value={"reason": "Attempted to deactivate a Founder account"},
            ip_address=ip_addr,
        )
        if actor.role != UserRole.FOUNDER:
            raise FounderProtectionError("Non-Founder users cannot deactivate a Founder account.")
        active_founders = User.objects.filter(role=UserRole.FOUNDER, is_active=True).count()
        if active_founders <= 1:
            raise FounderProtectionError("Cannot deactivate the sole active Founder account.")
        raise FounderProtectionError("Founder accounts cannot be deactivated: neither Founder can deactivate the other.")

    if actor.role == UserRole.CLIENT:
        _log_user_access_denied(actor, target_user.pk, "Client attempted to deactivate account", request)
        raise PrivilegeEscalationError("Client accounts cannot deactivate users.")
    if actor.role != UserRole.FOUNDER:
        _log_user_access_denied(actor, target_user.pk, f"Non-Founder ({actor.role}) attempted to deactivate account", request)
        raise PrivilegeEscalationError("Only Founder accounts can deactivate user or client portal accounts.")

    max_attempts = 4
    fresh_user = None
    for attempt in range(max_attempts):
        try:
            with transaction.atomic():
                fresh_user = _lock_user_for_update(target_user.pk)
                if fresh_user is None:
                    raise UserManagementError("User account no longer exists.")

                if fresh_user.role == UserRole.FOUNDER:
                    if actor.role != UserRole.FOUNDER:
                        raise FounderProtectionError("Non-Founder users cannot deactivate a Founder account.")
                    active_founders = User.objects.filter(role=UserRole.FOUNDER, is_active=True).count()
                    if active_founders <= 1:
                        raise FounderProtectionError("Cannot deactivate the sole active Founder account.")
                    raise FounderProtectionError(
                        "Founder accounts cannot be deactivated: neither Founder can deactivate the other."
                    )

                if actor.role == UserRole.CLIENT:
                    raise PrivilegeEscalationError("Client accounts cannot deactivate users.")
                if actor.role != UserRole.FOUNDER:
                    raise PrivilegeEscalationError("Only Founder accounts can deactivate user or client portal accounts.")

                if not fresh_user.is_active:
                    Token.objects.filter(user=fresh_user).delete()
                    break

                old_value = user_to_audit_dict(fresh_user)
                fresh_user.is_active = False
                fresh_user.save(update_fields=["is_active"])
                Token.objects.filter(user=fresh_user).delete()

                log_audit(
                    user=actor,
                    action="DEACTIVATE",
                    entity_type="User",
                    entity_id=str(fresh_user.pk),
                    old_value=old_value,
                    new_value=user_to_audit_dict(fresh_user),
                    ip_address=ip_addr,
                )

                if fresh_user.role == UserRole.ADMIN:
                    log_audit(
                        user=actor,
                        action="ADMIN_STATUS_CHANGED",
                        entity_type="User",
                        entity_id=str(fresh_user.pk),
                        old_value={"is_active": True},
                        new_value={"is_active": False},
                        ip_address=ip_addr,
                    )
            break
        except OperationalError as exc:
            if not _is_sqlite_lock_error(exc):
                raise
            if attempt == max_attempts - 1:
                raise AccountConflictError(
                    "Unable to deactivate user account due to temporary database contention. Please retry."
                ) from exc
            time.sleep(0.05 * (attempt + 1))

    target_user.is_active = fresh_user.is_active
    logger.info("User %s deactivated by %s (tokens revoked)", fresh_user.email, actor.email)
    return fresh_user


def permanent_delete_user_account(*, actor, target_user, request=None):
    """
    Permanently delete a user account.
    Exclusively permitted for Founder accounts.
    Founder accounts CANNOT be deleted: neither Founder can delete the other,
    and the last active Founder must remain.
    """
    _enforce_active_authenticated_actor(actor, getattr(target_user, "pk", "delete_user"), request=request)
    ip_addr = get_client_ip(request)

    if target_user is None or getattr(target_user, "pk", None) is None:
        if actor.role != UserRole.FOUNDER:
            _log_user_access_denied(actor, "delete_user", "Non-Founder attempted permanent user deletion", request)
            raise PrivilegeEscalationError("Only Founder accounts can permanently delete team members.")
        raise UserManagementError("User account no longer exists.")

    if actor.role != UserRole.FOUNDER:
        _log_user_access_denied(actor, target_user.pk, "Non-Founder attempted permanent user deletion", request)
        raise PrivilegeEscalationError("Only Founder accounts can permanently delete team members.")

    if actor.pk == target_user.pk:
        _log_founder_protection_blocked(actor, target_user, "Founder attempted self-deletion.", request)
        raise FounderProtectionError("You cannot delete your own account.")

    if target_user.role == UserRole.FOUNDER:
        log_audit(
            user=actor,
            action="FOUNDER_PROTECTION_BLOCKED",
            entity_type="User",
            entity_id=str(target_user.pk),
            old_value=None,
            new_value={"reason": "Attempted to delete a Founder account"},
            ip_address=ip_addr,
        )
        raise FounderProtectionError("Cannot delete Founder account: neither Founder can delete the other, and the last active Founder must remain.")

    with transaction.atomic():
        fresh_user = _lock_user_for_update(target_user.pk)
        if fresh_user is None:
            raise UserManagementError("User account no longer exists.")
        if actor.pk == fresh_user.pk:
            raise FounderProtectionError("You cannot delete your own account.")
        if fresh_user.role == UserRole.FOUNDER:
            raise FounderProtectionError(
                "Cannot delete Founder account: neither Founder can delete the other, and the last active Founder must remain."
            )

        old_value = user_to_audit_dict(fresh_user)

        log_audit(
            user=actor,
            action=AuditAction.DELETE,
            entity_type="User",
            entity_id=str(fresh_user.pk),
            old_value=old_value,
            new_value=None,
            ip_address=ip_addr,
        )

        log_audit(
            user=actor,
            action="PERMANENT_DELETE",
            entity_type="User",
            entity_id=str(fresh_user.pk),
            old_value=old_value,
            new_value=None,
            ip_address=ip_addr,
        )

        target_user_id = fresh_user.pk
        target_user_email = fresh_user.email
        target_user_name = fresh_user.get_full_name() or fresh_user.email

        try:
            Token.objects.filter(user=fresh_user).delete()
            fresh_user.delete()
        except models.ProtectedError as exc:
            protected_objects = list(exc.protected_objects)
            types = {obj._meta.verbose_name.title() for obj in protected_objects}
            types_str = ", ".join(sorted(types))
            raise UserRelationshipConflictError(
                f"Cannot delete user account: The user is referenced by protected business records ({types_str})."
            ) from exc

    logger.info("User %s (ID %s) permanently deleted by Founder %s", target_user_email, target_user_id, actor.email)
    return {
        "id": target_user_id,
        "email": target_user_email,
        "name": target_user_name,
    }
