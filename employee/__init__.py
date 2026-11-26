"""
employee
========

Employee application — the public package.

See ``company/__init__.py`` for the full rationale on the lazy import
pattern (PEP 562). The shape is identical here.

Usage::

    from employee import register_employee, list_employees
    # or
    from employee.facade import register_employee, list_employees
"""
from typing import Any

__all__ = [
    # Constants
    "ALL_ROLES",
    "AttendanceStatus",
    "EmploymentStatus",
    "LeaveStatus",
    "LeaveType",
    "PerformanceRating",
    "ROLE_DISPLAY_NAMES",
    "ROLE_TIERS",
    "RoleTier",
    "get_assignable_roles",
    "get_highest_tier",
    # Exceptions
    "CannotDeactivateSelf",
    "DepartmentNotFound",
    "EmployeeAlreadyInStatus",
    "EmployeeNotFound",
    "EmployeeUsernameTaken",
    "RoleNotAssignable",
    "RoleNotFound",
    # Selectors
    "active_employees",
    "employees_by_department",
    "employees_by_role",
    "get_employee",
    "list_departments",
    "list_employees",
    "list_roles",
    # Services
    "approve_employee_leave",
    "change_department",
    "change_password",
    "change_role",
    "deactivate_employee",
    "file_employee_leave",
    "reactivate_employee",
    "record_employee_attendance",
    "register_employee",
    "set_employee_salary",
    "update_employee",
    "write_employee_review",
]


def __getattr__(name: str) -> Any:
    if name in __all__:
        from employee import facade
        return getattr(facade, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__():
    return sorted(list(globals().keys()) + __all__)