"""
hr/exceptions.py
================

Module-specific exceptions for the HR module.

Each class inherits from two parents:
  1. HRException        — the domain base (from core.exceptions), gives
                          every HR error the category "hr" and the code
                          prefix "HR_".
  2. An HTTP class      — NotFound, ConflictError, BusinessRuleViolation
                          (from core.exceptions), so the global DRF
                          exception handler knows what status code to
                          return.

The message and code are class attributes; instances can override both
by passing them to __init__ if a specific case needs more context.
"""
from core.exceptions import (
    BusinessRuleViolation,
    ConflictError,
    HRException,
    NotFound,
)


# =============================================================================
# NOT FOUND (404)
# =============================================================================

class AttendanceNotFound(HRException, NotFound):
    message = "No attendance record found with the given ID."
    code = "HR_ATTENDANCE_NOT_FOUND"


class LeaveNotFound(HRException, NotFound):
    message = "No leave request found with the given ID."
    code = "HR_LEAVE_NOT_FOUND"


class PerformanceReviewNotFound(HRException, NotFound):
    message = "No performance review found with the given ID."
    code = "HR_PERFORMANCE_REVIEW_NOT_FOUND"


class SalaryStructureNotFound(HRException, NotFound):
    message = "No salary structure found with the given ID."
    code = "HR_SALARY_STRUCTURE_NOT_FOUND"


# =============================================================================
# BUSINESS RULE VIOLATIONS (422)
# =============================================================================

class LeaveAlreadyDecided(HRException, BusinessRuleViolation):
    """Attempted to approve/reject a leave that is no longer PENDING."""
    message = "This leave request has already been approved or rejected."
    code = "HR_LEAVE_ALREADY_DECIDED"


class LeaveCannotBeCancelled(HRException, BusinessRuleViolation):
    """Cancellation blocked because the leave has already started, or
    the status is not cancellable."""
    message = "This leave request cannot be cancelled at this stage."
    code = "HR_LEAVE_CANNOT_BE_CANCELLED"


class LeaveDatesInvalid(HRException, BusinessRuleViolation):
    """End date before start date, or start date in the past."""
    message = "Leave end date must be on or after the start date."
    code = "HR_LEAVE_DATES_INVALID"


class LeaveOverlapsExisting(HRException, BusinessRuleViolation):
    """The requested dates overlap an already-approved leave for the same user."""
    message = "This leave overlaps an existing approved leave for the same staff member."
    code = "HR_LEAVE_OVERLAPS_EXISTING"


class CannotReviewSelf(HRException, BusinessRuleViolation):
    """A user attempted to approve their own leave or write their own
    performance review."""
    message = "You cannot approve or review your own request."
    code = "HR_CANNOT_REVIEW_SELF"


class AttendanceDuplicate(HRException, BusinessRuleViolation):
    """One attendance row per user per day."""
    message = "An attendance record already exists for this staff member on this date."
    code = "HR_ATTENDANCE_DUPLICATE"


class ClockInRefused(HRException, BusinessRuleViolation):
    """Clock-in is not possible right now (already in, on leave, done)."""
    message = "You cannot clock in right now."
    code = "HR_CLOCK_IN_REFUSED"


class ClockOutRefused(HRException, BusinessRuleViolation):
    """There is no open clock-in to close."""
    message = "You are not clocked in."
    code = "HR_CLOCK_OUT_REFUSED"


class SalaryAlreadyExists(HRException, BusinessRuleViolation):
    """One active salary structure per user at a time."""
    message = "This staff member already has an active salary structure."
    code = "HR_SALARY_ALREADY_EXISTS"


# =============================================================================
# CONFLICTS (409)
# =============================================================================

class LeaveAlreadyInStatus(HRException, ConflictError):
    """Idempotent guard for the status transition services."""
    message = "This leave request is already in that status."
    code = "HR_LEAVE_ALREADY_IN_STATUS"


class AttendanceAlreadyInStatus(HRException, ConflictError):
    message = "This attendance record is already in that status."
    code = "HR_ATTENDANCE_ALREADY_IN_STATUS"


__all__ = [
    "AttendanceAlreadyInStatus",
    "AttendanceDuplicate",
    "ClockInRefused",
    "ClockOutRefused",
    "AttendanceNotFound",
    "CannotReviewSelf",
    "LeaveAlreadyDecided",
    "LeaveAlreadyInStatus",
    "LeaveCannotBeCancelled",
    "LeaveDatesInvalid",
    "LeaveNotFound",
    "LeaveOverlapsExisting",
    "PerformanceReviewNotFound",
    "SalaryAlreadyExists",
    "SalaryStructureNotFound",
]