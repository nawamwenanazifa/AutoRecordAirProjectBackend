"""accounts/api/filters.py"""
import django_filters

from accounts.models import User
from accounts.selectors.user_selectors import administrators


class UserFilterSet(django_filters.FilterSet):
    # ?role=presenter (slug) as well as ?role=<id>
    role = django_filters.CharFilter(method="filter_role")
    # ?administrator=true: system administrators only; false: everyone else
    administrator = django_filters.BooleanFilter(method="filter_administrator")

    class Meta:
        model = User
        fields = ["department", "employee_type", "nationality", "is_active_staff", "is_active", "has_system_access"]

    def filter_role(self, queryset, name, value):
        if str(value).isdigit():
            return queryset.filter(role_id=value)
        return queryset.filter(role__name=value)

    def filter_administrator(self, queryset, name, value):
        admins = administrators(User.objects.all()).values("pk")
        return queryset.filter(pk__in=admins) if value else queryset.exclude(pk__in=admins)
