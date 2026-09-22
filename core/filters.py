"""
core/filters.py

Shared django-filter base classes. Module filter sets (e.g.
clients.api.filters.ClientFilterSet) extend these rather than
duplicating date-range boilerplate.
"""
import django_filters


class DateRangeFilterMixin(django_filters.FilterSet):
    """Adds `created_after` / `created_before` query params to any
    filter set that mixes this in — used across financial and
    requisition reports (spec sections 2.C, 2.E, Requisition module)."""

    created_after = django_filters.DateFilter(field_name="created_at", lookup_expr="date__gte")
    created_before = django_filters.DateFilter(field_name="created_at", lookup_expr="date__lte")

    class Meta:
        abstract = True


__all__ = ["DateRangeFilterMixin"]