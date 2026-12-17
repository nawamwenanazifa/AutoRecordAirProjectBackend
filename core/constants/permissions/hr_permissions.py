"""
Granular permission codes for the Human Resource module (§2.D).

Naming convention: ``hr.<action>``. The action verb is snake_case and
describes the operation, not the role. Roles map to codes via
core/access/capabilities.py.
"""
from django.db import models


class HRPermission(models.TextChoices):
    # --- Staff records -------------------------------------------------------
    VIEW_STAFF = "hr.view_staff", "View staff"
    REGISTER_STAFF = "hr.register_staff", "Register staff"
    UPDATE_STAFF = "hr.update_staff", "Update staff"
    VIEW_ACTIVITY_LOGS = "hr.view_activity_logs", "View staff activity logs"

    # --- Attendance (§2.D optional feature) ----------------------------------
    RECORD_ATTENDANCE = "hr.record_attendance", "Record attendance"
    VIEW_ATTENDANCE = "hr.view_attendance", "View everyone's attendance"

    # --- Leave management (§2.D optional feature) ----------------------------
    APPROVE_LEAVE = "hr.approve_leave", "Approve or reject leave"

    # --- Performance tracking (§2.D) -----------------------------------------
    CREATE_PERFORMANCE_REVIEW = (
        "hr.create_performance_review", "Create performance review"
    )

    # --- Salary structure (§2.D optional, restricted) ------------------------
    MANAGE_SALARY = "hr.manage_salary", "Create or update salary structures"
    VIEW_SALARY = "hr.view_salary", "View salary data"
    PAY_SALARIES = "hr.pay_salaries", "Pay salaries and allowances"

    # --- HR settings (employee types, NSSF, PAYE, leave days) ----------------
    MANAGE_SETTINGS = "hr.manage_settings", "Edit HR settings"


__all__ = ["HRPermission"]