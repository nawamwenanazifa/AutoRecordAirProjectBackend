"""
hr/managers/__init__.py
=======================

Re-exports of the HR managers. Models import from here.
"""
from hr.managers.attendance_manager import (  # noqa: F401
    ActiveAttendanceManager,
    AllAttendanceManager,
)
from hr.managers.leave_manager import (  # noqa: F401
    ActiveLeaveManager,
    AllLeaveManager,
)
from hr.managers.performance_review_manager import (  # noqa: F401
    ActivePerformanceReviewManager,
    AllPerformanceReviewManager,
)
from hr.managers.salary_structure_manager import (  # noqa: F401
    ActiveSalaryStructureManager,
    AllSalaryStructureManager,
)


__all__ = [
    "ActiveAttendanceManager",
    "ActiveLeaveManager",
    "ActivePerformanceReviewManager",
    "ActiveSalaryStructureManager",
    "AllAttendanceManager",
    "AllLeaveManager",
    "AllPerformanceReviewManager",
    "AllSalaryStructureManager",
]