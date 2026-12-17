"""
hr/constants.py
===============

Module-local choices for the HR module. Anything shared with other
modules (Frequency, PaymentMethod, ApprovalStatus) lives in
core.constants.choices and is imported from there, never re-declared.

Everything below is HR-specific and stays in this file.
"""
from django.db import models


# =============================================================================
# ATTENDANCE (§2.D optional feature)
# =============================================================================

class AttendanceStatus(models.TextChoices):
    """Status of a single day's attendance record."""
    PRESENT = "present", "Present"
    ABSENT = "absent", "Absent"
    LATE = "late", "Late"
    HALF_DAY = "half_day", "Half day"
    ON_LEAVE = "on_leave", "On leave"
    HOLIDAY = "holiday", "Public holiday"


# =============================================================================
# LEAVE MANAGEMENT (§2.D optional feature)
# =============================================================================

class LeaveType(models.TextChoices):
    """Category of leave requested."""
    ANNUAL = "annual", "Annual leave"
    SICK = "sick", "Sick leave"
    MATERNITY = "maternity", "Maternity leave"
    PATERNITY = "paternity", "Paternity leave"
    COMPASSIONATE = "compassionate", "Compassionate leave"
    UNPAID = "unpaid", "Unpaid leave"
    STUDY = "study", "Study leave"
    OTHER = "other", "Other"


class LeaveStatus(models.TextChoices):
    """State machine for a leave request.

    Lifecycle:
        PENDING  → APPROVED  (by approver)
        PENDING  → REJECTED  (by approver)
        PENDING  → CANCELLED (by requestor, before decision)
        APPROVED → CANCELLED (by requestor, only if leave hasn't started)

    Once a leave is APPROVED and the start date has passed, it cannot be
    cancelled — attendance records already reflect it.
    """
    PENDING = "pending", "Pending"
    APPROVED = "approved", "Approved"
    REJECTED = "rejected", "Rejected"
    CANCELLED = "cancelled", "Cancelled"


# =============================================================================
# PERFORMANCE (§2.D)
# =============================================================================

class PerformanceRating(models.TextChoices):
    """Coarse rating scale. Deliberately 5-point to match common HR
    practice; the exact rubric lives in the review's notes field."""
    POOR = "poor", "Poor"
    BELOW_EXPECTATIONS = "below_expectations", "Below expectations"
    MEETS_EXPECTATIONS = "meets_expectations", "Meets expectations"
    EXCEEDS_EXPECTATIONS = "exceeds_expectations", "Exceeds expectations"
    OUTSTANDING = "outstanding", "Outstanding"


# =============================================================================
# PAYROLL (employee welfare)
# =============================================================================

class PayType(models.TextChoices):
    """What a payroll run pays: the reference workflow's three buttons."""
    ALL = "all", "Salaries and allowances"
    SALARIES = "salaries", "Salaries only"
    ALLOWANCES = "allowances", "Allowances only"


__all__ = [
    "AttendanceStatus",
    "PayType",
    "LeaveStatus",
    "LeaveType",
    "PerformanceRating",
]