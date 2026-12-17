from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, OperationalError

from apps.accounts.models import User, UserRole


def _log_admin_founder_block(request, target_user, reason):
    try:
        from apps.audit.services import get_client_ip, log_audit

        actor = request.user if getattr(request.user, "is_authenticated", False) else None
        log_audit(
            user=actor,
            action="FOUNDER_PROTECTION_BLOCKED",
            entity_type="User",
            entity_id=str(getattr(target_user, "pk", None) or "new"),
            old_value=None,
            new_value={"reason": reason, "source": "django_admin"},
            ip_address=get_client_ip(request),
        )
    except Exception:
        pass


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    ordering = ("email",)
    list_display = ("email", "role", "founder_slot", "first_name", "last_name", "is_staff", "is_active")
    search_fields = ("email", "first_name", "last_name")

    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Personal info", {"fields": ("first_name", "last_name")}),
        ("Role & Scope", {"fields": ("role", "founder_slot", "restrictions", "client")}),
        ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser")}),
        ("Important dates", {"fields": ("last_login", "date_joined")}),
    )

    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("email", "password1", "password2", "role", "is_staff", "is_superuser"),
            },
        ),
    )

    filter_horizontal = ()

    def get_readonly_fields(self, request, obj=None):
        readonly = list(super().get_readonly_fields(request, obj))
        if obj is not None and obj.role == UserRole.FOUNDER:
            readonly.extend([
                "email",
                "role",
                "founder_slot",
                "restrictions",
                "client",
                "is_active",
                "is_staff",
                "is_superuser",
            ])
        return tuple(dict.fromkeys(readonly))

    def has_add_permission(self, request):
        if not super().has_add_permission(request):
            return False
        return getattr(request.user, "role", None) == UserRole.FOUNDER

    def has_change_permission(self, request, obj=None):
        allowed = super().has_change_permission(request, obj=obj)
        if not allowed:
            return False
        if obj is not None and obj.role == UserRole.FOUNDER:
            actor = request.user
            if getattr(actor, "role", None) != UserRole.FOUNDER or actor.pk != obj.pk:
                return False
        return True

    def has_delete_permission(self, request, obj=None):
        allowed = super().has_delete_permission(request, obj=obj)
        if not allowed:
            return False
        if obj is not None and obj.role == UserRole.FOUNDER:
            return False
        return getattr(request.user, "role", None) == UserRole.FOUNDER

    def get_actions(self, request):
        actions = super().get_actions(request)
        if getattr(request.user, "role", None) != UserRole.FOUNDER and "delete_selected" in actions:
            del actions["delete_selected"]
        return actions

    def save_model(self, request, obj, form, change):
        actor = request.user
        if change:
            existing = User.objects.filter(pk=obj.pk).first()
            if existing is not None and existing.role == UserRole.FOUNDER:
                if getattr(actor, "role", None) != UserRole.FOUNDER or actor.pk != existing.pk:
                    _log_admin_founder_block(request, existing, "Blocked cross-Founder or non-Founder modification in Django Admin.")
                    raise PermissionDenied("Neither Founder can modify the other Founder.")
                if (
                    obj.email.strip().lower() != existing.email.lower()
                    or obj.role != UserRole.FOUNDER
                    or obj.founder_slot != existing.founder_slot
                    or not obj.is_active
                    or obj.restrictions != existing.restrictions
                ):
                    _log_admin_founder_block(request, existing, "Blocked restricted Founder self-modification in Django Admin.")
                    raise PermissionDenied("Founders cannot modify their own email, role, slot, privileges, or active status.")
            elif existing is not None and obj.role == UserRole.FOUNDER and existing.role != UserRole.FOUNDER:
                _log_admin_founder_block(request, existing, "Blocked promotion to Founder in Django Admin.")
                raise PermissionDenied("Users cannot be promoted to Founder.")
            elif existing is not None and obj.role == UserRole.CO_FOUNDER and existing.role != UserRole.CO_FOUNDER:
                _log_admin_founder_block(request, existing, "Blocked deprecated Co-Founder role assignment in Django Admin.")
                raise PermissionDenied("The Co-Founder role is deprecated and cannot be assigned.")
        elif obj.role == UserRole.CO_FOUNDER:
            _log_admin_founder_block(request, obj, "Blocked deprecated Co-Founder creation in Django Admin.")
            raise PermissionDenied("The Co-Founder role is deprecated and cannot be created.")
        elif obj.role == UserRole.FOUNDER:
            if getattr(actor, "role", None) != UserRole.FOUNDER:
                _log_admin_founder_block(request, obj, "Non-Founder attempted to create a Founder in Django Admin.")
                raise PermissionDenied("Only Founder accounts can create Founder accounts.")
            obj.is_staff = True
            obj.is_superuser = True
            try:
                User.objects.allocate_and_save_founder(obj)
            except IntegrityError as exc:
                normalized_email = User.objects.normalize_email(obj.email or "")
                if normalized_email and User.objects.filter(email__iexact=normalized_email).exists():
                    raise PermissionDenied("A user with this email address already exists.") from exc
                if User.objects.filter(role=UserRole.FOUNDER).count() >= 2:
                    _log_admin_founder_block(request, obj, "Blocked creating more than two Founders in Django Admin.")
                    raise PermissionDenied("Exactly two Founder accounts are permitted.") from exc
                if getattr(obj, "founder_slot", None) not in (None, 1, 2):
                    raise PermissionDenied("Invalid Founder slot: must be 1 or 2.") from exc
                raise PermissionDenied("Unable to create Founder account due to a database constraint conflict.") from exc
            except OperationalError as exc:
                raise PermissionDenied("Database is temporarily busy while creating Founder account. Please retry.") from exc
            return

        super().save_model(request, obj, form, change)

    def delete_model(self, request, obj):
        if obj.role == UserRole.FOUNDER or getattr(request.user, "role", None) != UserRole.FOUNDER:
            _log_admin_founder_block(request, obj, "Blocked Founder deletion in Django Admin.")
            raise PermissionDenied("Founder accounts cannot be deleted.")
        super().delete_model(request, obj)

    def delete_queryset(self, request, queryset):
        if getattr(request.user, "role", None) != UserRole.FOUNDER or queryset.filter(role=UserRole.FOUNDER).exists():
            for founder_obj in queryset.filter(role=UserRole.FOUNDER):
                _log_admin_founder_block(request, founder_obj, "Blocked bulk Founder deletion in Django Admin.")
            raise PermissionDenied("Founder accounts cannot be deleted.")
        super().delete_queryset(request, queryset)
