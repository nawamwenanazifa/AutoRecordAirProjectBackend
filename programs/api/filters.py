"""programs/api/filters.py — querystring filters for Programs endpoints."""
from django.db.models import Q
from django_filters import rest_framework as filters

from programs.models import AirtimeSlot, PresenterAssignment, Program


class ProgramFilter(filters.FilterSet):
    category = filters.UUIDFilter(field_name="category_id")
    approval_status = filters.CharFilter(field_name="approval_status")
    frequency = filters.CharFilter(field_name="frequency")
    search = filters.CharFilter(method="filter_search")

    class Meta:
        model = Program
        fields = ["category", "approval_status", "frequency", "search"]

    def filter_search(self, qs, name, value):
        return qs.search(value)


class AirtimeSlotFilter(filters.FilterSet):
    client = filters.UUIDFilter(field_name="client_id")
    presenter = filters.UUIDFilter(field_name="presenter_id")
    clearance_status = filters.CharFilter(field_name="clearance_status")
    program = filters.UUIDFilter(field_name="program_id")
    booking = filters.UUIDFilter(field_name="booking_id")
    completed = filters.BooleanFilter(
        field_name="completion_logged_at", lookup_expr="isnull", exclude=True,
    )
    search = filters.CharFilter(method="filter_search")
    start = filters.IsoDateTimeFilter(field_name="scheduled_start", lookup_expr="gte")
    end = filters.IsoDateTimeFilter(field_name="scheduled_end", lookup_expr="lte")

    class Meta:
        model = AirtimeSlot
        fields = [
            "client", "presenter", "program", "booking",
            "clearance_status", "completed", "search", "start", "end",
        ]

    def filter_search(self, qs, name, value):
        value = value.strip()
        return qs.filter(
            Q(program__name__icontains=value)
            | Q(client__company_name__icontains=value)
            | Q(client__first_name__icontains=value)
            | Q(client__last_name__icontains=value)
            | Q(client__client_code__icontains=value)
            | Q(enrollment__product__name__icontains=value)
        )


class PresenterAssignmentFilter(filters.FilterSet):
    program = filters.UUIDFilter(field_name="program_id")
    presenter = filters.UUIDFilter(field_name="presenter_id")
    is_primary = filters.BooleanFilter(field_name="is_primary")

    class Meta:
        model = PresenterAssignment
        fields = ["program", "presenter", "is_primary"]