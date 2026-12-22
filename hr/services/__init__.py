"""
hr/services/__init__.py
=======================

Public API of the HR services package. Views import from here.
"""
from hr.services.attendance_service import (  # noqa: F401
    clock_in,
    clock_out,
    file_leave_attendance,
    clock_in_on_login,
    clock_out_on_logout,
    open_shift,
    record_attendance,
    update_attendance,
)
from hr.services.leave_service import (  # noqa: F401
    approve_leave,
    cancel_leave,
    create_leave_request,
    leave_balances,
    record_leave,
    reject_leave,
)
from hr.services.hr_lists_service import (  # noqa: F401
    create_employee_type,
    delete_employee_type,
    delete_paye_band,
    save_paye_band,
    update_employee_type,
)
from hr.services.payroll_service import (  # noqa: F401
    compute_nssf,
    compute_paye,
    get_hr_settings,
    pay_payroll,
    payroll_sheet,
    update_hr_settings,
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
    "clock_in_on_login",
    "clock_out_on_logout",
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