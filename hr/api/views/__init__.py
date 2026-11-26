"""hr/api/views/__init__.py — re-exports of the HR viewsets."""
from hr.api.views.attendance_views import AttendanceViewSet  # noqa: F401
from hr.api.views.leave_views import LeaveViewSet  # noqa: F401
from hr.api.views.performance_review_views import (  # noqa: F401
    PerformanceReviewViewSet,
)
from hr.api.views.salary_structure_views import SalaryStructureViewSet  # noqa: F401


__all__ = [
    "AttendanceViewSet",
    "LeaveViewSet",
    "PerformanceReviewViewSet",
    "SalaryStructureViewSet",
]