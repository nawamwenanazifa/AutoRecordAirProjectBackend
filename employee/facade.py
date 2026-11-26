"""
applications/employee/facade.py
===============================

The public API of the Employee application.

What the application offers
---------------------------
Reads
    list_employees(filters)
    get_employee(employee_id)
    employees_by_department(department_id)
    employees_by_role(role_slug)
    active_employees()
    list_departments(active_only)
    list_roles()

Lifecycle writes
    register_employee(...)
    update_employee(...)
    deactivate_employee(...)
    reactivate_employee(...)
    change_password(...)

Role and department
    change_role(...)
    change_department(...)

HR delegations
    record_employee_attendance(...)
    file_employee_leave(...)
    approve_employee_leave(...)
    write_employee_review(...)
    set_employee_salary(...)

Supporting types
    ALL_ROLES, ROLE_DISPLAY_NAMES, ROLE_TIERS, RoleTier,
    EmploymentStatus, AttendanceStatus, LeaveStatus, LeaveType,
    PerformanceRating, get_assignable_roles, get_highest_tier
    EmployeeNotFound, RoleNotFound, DepartmentNotFound,
    RoleNotAssignable, CannotDeactivateSelf,
    EmployeeAlreadyInStatus, EmployeeUsernameTaken
"""
# =============================================================================
# CONSTANTS
# =============================================================================
from employee.constants import (  # noqa: F401
    ALL_ROLES,
    AttendanceStatus,
    EmploymentStatus,
    LeaveStatus,
    LeaveType,
    PerformanceRating,
    ROLE_DISPLAY_NAMES,
    ROLE_TIERS,
    RoleTier,
    get_assignable_roles,
    get_highest_tier,
)

# =============================================================================
# EXCEPTIONS
# =============================================================================
from employee.exceptions import (  # noqa: F401
    CannotDeactivateSelf,
    DepartmentNotFound,
    EmployeeAlreadyInStatus,
    EmployeeNotFound,
    EmployeeUsernameTaken,
    RoleNotAssignable,
    RoleNotFound,
)

# =============================================================================
# SELECTORS — read side
# =============================================================================
from employee.selectors import (  # noqa: F401
    active_employees,
    employees_by_department,
    employees_by_role,
    get_employee,
    list_departments,
    list_employees,
    list_roles,
)

# =============================================================================
# SERVICES — write side
# =============================================================================
from employee.services import (  # noqa: F401
    approve_employee_leave,
    change_department,
    change_password,
    change_role,
    deactivate_employee,
    file_employee_leave,
    reactivate_employee,
    record_employee_attendance,
    register_employee,
    set_employee_salary,
    update_employee,
    write_employee_review,
)


__all__ = [
    # --- Constants ---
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
    # --- Exceptions ---
    "CannotDeactivateSelf",
    "DepartmentNotFound",
    "EmployeeAlreadyInStatus",
    "EmployeeNotFound",
    "EmployeeUsernameTaken",
    "RoleNotAssignable",
    "RoleNotFound",
    # --- Selectors (reads) ---
    "active_employees",
    "employees_by_department",
    "employees_by_role",
    "get_employee",
    "list_departments",
    "list_employees",
    "list_roles",
    # --- Services (writes) ---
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