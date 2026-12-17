"""accounts/api/filters.py"""
import django_filters

from accounts.models import User


class UserFilterSet(django_filters.FilterSet):
    # ?role=presenter (slug) as well as ?role=<id>
    role = django_filters.CharFilter(method="filter_role")

    class Meta:
        model = User
        fields = ["department", "employee_type", "nationality", "is_active_staff", "is_active", "has_system_access"]

    def filter_role(self, queryset, name, value):
        if str(value).isdigit():
            return queryset.filter(role_id=value)
        return queryset.filter(role__name=value)