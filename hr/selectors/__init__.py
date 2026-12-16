"""
hr/selectors/__init__.py
========================

Public API of the HR selectors package. Import from here, not from
individual files.
"""
from hr.selectors.attendance_selectors import (  # noqa: F401
    attendance_board,
    attendance_summary,
    get_attendance,
    list_attendance,
)
from hr.selectors.leave_selectors import (  # noqa: F401
    get_leave,
    list_leaves,
    my_leaves,
    pending_for_approver,
)
from hr.selectors.performance_review_selectors import (  # noqa: F401
    get_review,
    latest_for_user,
    list_reviews,
)
from hr.selectors.salary_structure_selectors import (  # noqa: F401
    current_for_user,
    get_structure,
    list_structures,
)


__all__ = [
    # Attendance
    "attendance_board",
    "attendance_summary",
    "get_attendance",
    "list_attendance",
    # Leave
    "get_leave",
    "list_leaves",
    "my_leaves",
    "pending_for_approver",
    # Performance
    "get_review",
    "latest_for_user",
    "list_reviews",
    # Salary
    "current_for_user",
    "get_structure",
    "list_structures",
]