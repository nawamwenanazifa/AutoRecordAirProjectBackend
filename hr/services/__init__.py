"""
hr/services/__init__.py
=======================

Public API of the HR services package. Views import from here.
"""
from hr.services.attendance_service import (  # noqa: F401
    clock_in,
    clock_out,
    file_leave_attendance,
    open_shift,
    record_attendance,
    update_attendance,
)
from hr.services.leave_service import (  # noqa: F401
    approve_leave,
    cancel_leave,
    create_leave_request,
    reject_leave,
)
from hr.services.performance_service import create_review  # noqa: F401
from hr.services.salary_service import (  # noqa: F401
    create_structure,
    update_active_structure,
)


__all__ = [
    # Attendance
    "clock_in",
    "clock_out",
    "file_leave_attendance",
    "open_shift",
    "record_attendance",
    "update_attendance",
    # Leave
    "approve_leave",
    "cancel_leave",
    "create_leave_request",
    "reject_leave",
    # Performance
    "create_review",
    # Salary
    "create_structure",
    "update_active_structure",
]