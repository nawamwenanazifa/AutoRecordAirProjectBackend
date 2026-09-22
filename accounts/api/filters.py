"""accounts/api/filters.py"""
import django_filters

from accounts.models import User


class UserFilterSet(django_filters.FilterSet):
    class Meta:
        model = User
        fields = ["department", "role", "is_active_staff"]