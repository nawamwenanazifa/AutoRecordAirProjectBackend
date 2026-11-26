"""
hr/api/permissions.py
=====================

Module-specific DRF permission classes for HR.

Uses the Permission() factory from core.permissions.base — each class
gates on one granular permission code from HRPermission. When a view
needs a combination, compose with AllOf / AnyOf from the same module.

Views should use these instead of hand-rolling has_permission() logic.
"""
from core.constants.permissions.hr_permissions import HRPermission
from core.permissions.base import Permission


# --- Staff records ---------------------------------------------------------
CanViewStaff = Permission(HRPermission.VIEW_STAFF)
CanRegisterStaff = Permission(HRPermission.REGISTER_STAFF)
CanUpdateStaff = Permission(HRPermission.UPDATE_STAFF)
CanViewActivityLogs = Permission(HRPermission.VIEW_ACTIVITY_LOGS)

# --- Attendance ------------------------------------------------------------
CanRecordAttendance = Permission(HRPermission.RECORD_ATTENDANCE)

# --- Leave -----------------------------------------------------------------
CanApproveLeave = Permission(HRPermission.APPROVE_LEAVE)

# --- Performance -----------------------------------------------------------
CanCreatePerformanceReview = Permission(HRPermission.CREATE_PERFORMANCE_REVIEW)

# --- Salary ----------------------------------------------------------------
CanManageSalary = Permission(HRPermission.MANAGE_SALARY)
CanViewSalary = Permission(HRPermission.VIEW_SALARY)


__all__ = [
    "CanApproveLeave",
    "CanCreatePerformanceReview",
    "CanManageSalary",
    "CanRecordAttendance",
    "CanRegisterStaff",
    "CanUpdateStaff",
    "CanViewActivityLogs",
    "CanViewSalary",
    "CanViewStaff",
]