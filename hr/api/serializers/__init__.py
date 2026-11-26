"""
hr/api/serializers/__init__.py
==============================

Re-exports of the HR serializers. Views import from here.
"""
from hr.api.serializers.attendance_serializers import (  # noqa: F401
    AttendanceCreateSerializer,
    AttendanceDetailSerializer,
    AttendanceListSerializer,
    AttendanceUpdateSerializer,
)
from hr.api.serializers.leave_serializers import (  # noqa: F401
    LeaveCreateSerializer,
    LeaveDecisionActionSerializer,
    LeaveDetailSerializer,
    LeaveListSerializer,
)
from hr.api.serializers.performance_review_serializers import (  # noqa: F401
    PerformanceReviewCreateSerializer,
    PerformanceReviewDetailSerializer,
    PerformanceReviewListSerializer,
)
from hr.api.serializers.salary_structure_serializers import (  # noqa: F401
    SalaryStructureCreateSerializer,
    SalaryStructureDetailSerializer,
    SalaryStructureListSerializer,
    SalaryStructureUpdateSerializer,
)


__all__ = [
    # Attendance
    "AttendanceCreateSerializer",
    "AttendanceDetailSerializer",
    "AttendanceListSerializer",
    "AttendanceUpdateSerializer",
    # Leave
    "LeaveCreateSerializer",
    "LeaveDecisionActionSerializer",
    "LeaveDetailSerializer",
    "LeaveListSerializer",
    # Performance
    "PerformanceReviewCreateSerializer",
    "PerformanceReviewDetailSerializer",
    "PerformanceReviewListSerializer",
    # Salary
    "SalaryStructureCreateSerializer",
    "SalaryStructureDetailSerializer",
    "SalaryStructureListSerializer",
    "SalaryStructureUpdateSerializer",
]