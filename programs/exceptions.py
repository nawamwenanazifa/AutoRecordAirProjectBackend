"""
programs/exceptions.py
======================

Module-specific exceptions. Each inherits from ProgramException (the
domain base in core.exceptions) plus the matching HTTP class, so the
global DRF handler renders them with the right status code.
"""
from core.exceptions import (
    BusinessRuleViolation,
    ConflictError,
    NotFound,
    ProgramException,
)


# --- Not found (404) --------------------------------------------------------

class ProgramNotFound(ProgramException, NotFound):
    message = "No program found with the given ID."
    code = "PROGRAM_NOT_FOUND"


class ProgramCategoryNotFound(ProgramException, NotFound):
    message = "No program category found with the given ID."
    code = "PROGRAM_CATEGORY_NOT_FOUND"


class AirtimeSlotNotFound(ProgramException, NotFound):
    message = "No airtime slot found with the given ID."
    code = "AIRTIME_SLOT_NOT_FOUND"


class PresenterAssignmentNotFound(ProgramException, NotFound):
    message = "No presenter assignment found with the given ID."
    code = "PRESENTER_ASSIGNMENT_NOT_FOUND"


# --- Business rules (422) ---------------------------------------------------

class ProgramNotApproved(ProgramException, BusinessRuleViolation):
    message = "This program has not been approved by the Programs Director."
    code = "PROGRAM_NOT_APPROVED"


class ClientNotActive(ProgramException, BusinessRuleViolation):
    message = "The client is not active and cannot be scheduled for airtime."
    code = "CLIENT_NOT_ACTIVE"


class PaymentGateNotSatisfied(ProgramException, BusinessRuleViolation):
    """Raised when airtime is scheduled without confirmed payment.

    §2.E — no program airs without payment confirmation, Director
    approval, and clearance. Finance installs the actual checker via
    a deferred hook; until then, scheduling is refused."""
    message = "Airtime scheduling requires confirmed payment."
    code = "PAYMENT_NOT_CONFIRMED"


class AirtimeSlotNotCleared(ProgramException, BusinessRuleViolation):
    message = "Airtime cannot be marked complete before it is cleared."
    code = "AIRTIME_NOT_CLEARED"


class AirtimeSlotAlreadyCompleted(ProgramException, BusinessRuleViolation):
    message = "This slot has already been logged as aired."
    code = "AIRTIME_ALREADY_COMPLETED"


class AirtimeSlotNotAired(ProgramException, BusinessRuleViolation):
    message = "The customer can only confirm a show after it has been logged as aired."
    code = "AIRTIME_NOT_AIRED"


class EnrollmentNotSchedulable(ProgramException, BusinessRuleViolation):
    message = "This order is not ready for scheduling, or belongs to another client."
    code = "ENROLLMENT_NOT_SCHEDULABLE"


# --- Conflicts (409) --------------------------------------------------------

class ProgramAlreadyInTargetStatus(ProgramException, ConflictError):
    message = "This program is already in that approval status."
    code = "PROGRAM_ALREADY_IN_STATUS"


class AirtimeOverlap(ProgramException, ConflictError):
    message = "Another airtime slot already occupies this presenter/time window."
    code = "AIRTIME_OVERLAP"


class AirtimeSlotAlreadyCleared(ProgramException, ConflictError):
    message = "This airtime slot is already cleared."
    code = "AIRTIME_ALREADY_CLEARED"


class AirtimeSlotAlreadyBlocked(ProgramException, ConflictError):
    message = "This airtime slot is already off air."
    code = "AIRTIME_ALREADY_BLOCKED"


class CustomerConfirmationLocked(ProgramException, ConflictError):
    message = "The customer has already confirmed this show."
    code = "CUSTOMER_CONFIRMATION_LOCKED"


__all__ = [
    "AirtimeOverlap",
    "AirtimeSlotNotAired",
    "CustomerConfirmationLocked",
    "EnrollmentNotSchedulable",
    "AirtimeSlotAlreadyBlocked",
    "AirtimeSlotAlreadyCleared",
    "AirtimeSlotAlreadyCompleted",
    "AirtimeSlotNotCleared",
    "AirtimeSlotNotFound",
    "ClientNotActive",
    "PaymentGateNotSatisfied",
    "PresenterAssignmentNotFound",
    "ProgramAlreadyInTargetStatus",
    "ProgramCategoryNotFound",
    "ProgramNotFound",
    "ProgramNotApproved",
]