"""accounts/selectors/user_selectors.py - read-only query functions
views call instead of building querysets inline."""
from django.contrib.auth import get_user_model
from django.db.models import Q

from core.constants.roles import ADMIN, CLIENT

User = get_user_model()


def get_user_by_id(user_id):
    return User.objects.select_related("department", "role").filter(pk=user_id).first()


def list_staff(*, department_id=None, role_slug=None):
    # Clients who sign in to their portal are not staff.
    queryset = User.objects.select_related("department", "role").exclude(role__name=CLIENT).order_by("username")
    if department_id:
        queryset = queryset.filter(department_id=department_id)
    if role_slug:
        queryset = queryset.filter(role__name=role_slug)
    return queryset


def list_system_users():
    """Everyone who can hold a session: people with system access, and
    superusers (created on the server, they may have no role). Client logins
    are managed on the client's own page, not here."""
    return (
        User.objects.filter(Q(has_system_access=True) | Q(is_superuser=True))
        .exclude(role__name=CLIENT)
        .select_related("department", "role", "employee_type", "access_granted_by", "two_factor_device")
        .order_by("first_name", "last_name", "username")
    )


def administrators(queryset):
    """The system administrators: the Admin role, and superusers."""
    return queryset.filter(Q(role__name=ADMIN) | Q(is_superuser=True))
