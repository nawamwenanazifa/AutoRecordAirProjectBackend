"""
hr/api/filters.py
=================

Query-param filters for HR list endpoints. Uses the selectors'
conventions: one FilterSet per model, with named query parameters.
"""
from django_filters import rest_framework as filters

from hr.models import Attendance, Leave, PerformanceReview, SalaryStructure


# =============================================================================
# ATTENDANCE
# =============================================================================

class AttendanceFilter(filters.FilterSet):
    user = filters.NumberFilter(field_name="user_id")
    status = filters.CharFilter(field_name="status")
    is_late = filters.BooleanFilter(field_name="is_late")
    date_from = filters.DateFilter(field_name="date", lookup_expr="gte")
    date_to = filters.DateFilter(field_name="date", lookup_expr="lte")

    class Meta:
        model = Attendance
        fields = ["user", "status", "is_late", "date_from", "date_to"]


# =============================================================================
# LEAVE
# =============================================================================

class LeaveFilter(filters.FilterSet):
    user = filters.NumberFilter(field_name="user_id")
    status = filters.CharFilter(field_name="status")
    leave_type = filters.CharFilter(field_name="leave_type")
    start = filters.DateFilter(field_name="start_date", lookup_expr="gte")
    end = filters.DateFilter(field_name="end_date", lookup_expr="lte")
    current = filters.BooleanFilter(method="filter_current")

    class Meta:
        model = Leave
        fields = ["user", "status", "leave_type", "start", "end", "current"]

    def filter_current(self, qs, name, value):
        if value:
            return qs.current()
        return qs


# =============================================================================
# PERFORMANCE REVIEW
# =============================================================================

class PerformanceReviewFilter(filters.FilterSet):
    user = filters.NumberFilter(field_name="user_id")
    reviewed_by = filters.NumberFilter(field_name="reviewed_by_id")
    rating = filters.CharFilter(field_name="rating")
    start = filters.DateFilter(field_name="period_end", lookup_expr="gte")
    end = filters.DateFilter(field_name="period_start", lookup_expr="lte")

    class Meta:
        model = PerformanceReview
        fields = ["user", "reviewed_by", "rating", "start", "end"]


# =============================================================================
# SALARY STRUCTURE
# =============================================================================

class SalaryStructureFilter(filters.FilterSet):
    user = filters.NumberFilter(field_name="user_id")
    is_active = filters.BooleanFilter(field_name="is_active")

    class Meta:
        model = SalaryStructure
        fields = ["user", "is_active"]