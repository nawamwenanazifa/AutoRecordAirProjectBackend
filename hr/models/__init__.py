"""
hr/models/__init__.py
=====================

Public exports of the HR models package.

Every other module imports from ``hr.models``, never from individual
files. This keeps imports stable if the file layout changes and makes
``from hr.models import Leave`` the one idiom everyone uses.
"""
from hr.models.attendance_model import Attendance  # noqa: F401
from hr.models.leave_model import Leave  # noqa: F401
from hr.models.performance_review_model import PerformanceReview  # noqa: F401
from hr.models.salary_structure_model import SalaryStructure  # noqa: F401


__all__ = [
    "Attendance",
    "Leave",
    "PerformanceReview",
    "SalaryStructure",
]