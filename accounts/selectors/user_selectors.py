"""accounts/selectors/user_selectors.py - read-only query functions
views call instead of building querysets inline."""
from django.contrib.auth import get_user_model

from core.constants.roles import CLIENT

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