"""
core/constants/permissions/employee_permissions.py
==================================================

Permission codes for the Employee application.

Employee is the staff-management facade over ``accounts`` and ``hr``.
Its codes cover the full employee lifecycle: register, update, change
role, change department, deactivate, reactivate, plus the HR
operations (attendance, leave, reviews, salary) that the facade
delegates to.
"""
from django.db import models


class EmployeePermission(models.TextChoices):
    # --- Lifecycle ---
    VIEW_EMPLOYEE = "employee.view", "View employee records"
    REGISTER_EMPLOYEE = "employee.register", "Register a new employee"
    UPDATE_EMPLOYEE = "employee.update", "Update employee details"
    DEACTIVATE_EMPLOYEE = "employee.deactivate", "Deactivate an employee"
    REACTIVATE_EMPLOYEE = "employee.reactivate", "Reactivate an employee"

    # --- Role and department ---
    CHANGE_ROLE = "employee.change_role", "Change an employee's role"
    CHANGE_DEPARTMENT = "employee.change_department", "Change an employee's department"

    # --- HR operations ---
    RECORD_ATTENDANCE = "employee.record_attendance", "Record employee attendance"
    FILE_LEAVE = "employee.file_leave", "File an employee leave request"
    APPROVE_LEAVE = "employee.approve_leave", "Approve or reject employee leave"
    WRITE_REVIEW = "employee.write_review", "Write a performance review"
    SET_SALARY = "employee.set_salary", "Create an employee salary structure"


__all__ = ["EmployeePermission"]