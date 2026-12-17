from django.db.models import Q
from apps.accounts.models import User, UserRole
from apps.core.permissions import _check_restriction_value


def get_user_by_id(user_id):
    """Return a User by primary key or None."""
    try:
        return User.objects.select_related("client").get(pk=user_id)
    except (User.DoesNotExist, ValueError):
        return None


def list_users_for_actor(actor, *, search=None, role=None, is_active=None):
    """
    Return queryset of users visible to the actor based on role visibility rules:
    - Founder: sees all users.
    - Admin: sees operational users (Admin, Client) ONLY if `restrictions` is a dict
      and `users.view` is boolean True. Founder and deprecated Co-Founder are excluded.
    - Client / Deprecated Co-Founder / Inactive / Others: returns empty queryset.
    """
    if (
        not actor
        or getattr(actor, "is_authenticated", False) is not True
        or getattr(actor, "is_active", False) is not True
    ):
        return User.objects.none()

    actor_role = getattr(actor, "role", None)
    if actor_role == UserRole.FOUNDER:
        queryset = User.objects.all()
    elif actor_role == UserRole.ADMIN:
        restrictions = getattr(actor, "restrictions", None)
        if _check_restriction_value(restrictions, "users.view"):
            queryset = User.objects.filter(role__in=[UserRole.ADMIN, UserRole.CLIENT])
        else:
            return User.objects.none()
    else:
        return User.objects.none()

    queryset = queryset.select_related("client")

    if role:
        queryset = queryset.filter(role=role)

    if is_active is not None:
        if isinstance(is_active, str):
            val = is_active.strip().lower()
            if val in ("true", "1", "yes"):
                queryset = queryset.filter(is_active=True)
            elif val in ("false", "0", "no"):
                queryset = queryset.filter(is_active=False)
        else:
            queryset = queryset.filter(is_active=bool(is_active))

    if search:
        search_term = search.strip()
        queryset = queryset.filter(
            Q(email__icontains=search_term)
            | Q(first_name__icontains=search_term)
            | Q(last_name__icontains=search_term)
        )

    return queryset.order_by("id")

