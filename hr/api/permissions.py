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
from core.permissions.base import Capability


# --- Staff records ---------------------------------------------------------
CanViewStaff = Capability(HRPermission.VIEW_STAFF.value)
CanRegisterStaff = Capability(HRPermission.REGISTER_STAFF.value)
CanUpdateStaff = Capability(HRPermission.UPDATE_STAFF.value)
CanViewActivityLogs = Capability(HRPermission.VIEW_ACTIVITY_LOGS.value)

# --- Attendance ------------------------------------------------------------
CanRecordAttendance = Capability(HRPermission.RECORD_ATTENDANCE.value)
CanViewAttendance = Capability(HRPermission.VIEW_ATTENDANCE.value)

# --- Leave -----------------------------------------------------------------
CanApproveLeave = Capability(HRPermission.APPROVE_LEAVE.value)

# --- Performance -----------------------------------------------------------
CanCreatePerformanceReview = Capability(HRPermission.CREATE_PERFORMANCE_REVIEW.value)

# --- Salary ----------------------------------------------------------------
CanManageSalary = Capability(HRPermission.MANAGE_SALARY.value)
CanViewSalary = Capability(HRPermission.VIEW_SALARY.value)
CanPaySalaries = Capability(HRPermission.PAY_SALARIES.value)

# --- Settings --------------------------------------------------------------
CanManageHRSettings = Capability(HRPermission.MANAGE_SETTINGS.value)


__all__ = [
    "CanApproveLeave",
    "CanCreatePerformanceReview",
    "CanManageHRSettings",
    "CanManageSalary",
    "CanPaySalaries",
    "CanRecordAttendance",
    "CanViewAttendance",
    "CanRegisterStaff",
    "CanUpdateStaff",
    "CanViewActivityLogs",
    "CanViewSalary",
    "CanViewStaff",
]