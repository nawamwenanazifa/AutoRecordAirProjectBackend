"""programs/api/filters.py — querystring filters for Programs endpoints."""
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
    start = filters.IsoDateTimeFilter(field_name="scheduled_start", lookup_expr="gte")
    end = filters.IsoDateTimeFilter(field_name="scheduled_end", lookup_expr="lte")

    class Meta:
        model = AirtimeSlot
        fields = ["client", "presenter", "clearance_status", "start", "end"]


class PresenterAssignmentFilter(filters.FilterSet):
    program = filters.UUIDFilter(field_name="program_id")
    presenter = filters.UUIDFilter(field_name="presenter_id")
    is_primary = filters.BooleanFilter(field_name="is_primary")

    class Meta:
        model = PresenterAssignment
        fields = ["program", "presenter", "is_primary"]