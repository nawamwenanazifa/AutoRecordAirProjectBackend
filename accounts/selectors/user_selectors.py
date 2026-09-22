"""accounts/selectors/user_selectors.py - read-only query functions
views call instead of building querysets inline."""
from django.contrib.auth import get_user_model

User = get_user_model()


def get_user_by_id(user_id):
    return User.objects.select_related("department", "role").filter(pk=user_id).first()


def list_staff(*, department_id=None, role_slug=None):
    queryset = User.objects.select_related("department", "role").order_by("username")
    if department_id:
        queryset = queryset.filter(department_id=department_id)
    if role_slug:
        queryset = queryset.filter(role__name=role_slug)
    return queryset