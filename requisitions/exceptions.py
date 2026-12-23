"""
requisitions/exceptions.py
==========================

Module-specific exceptions for the Requisition workflow.

Every refusal the service layer raises is one of these classes. The
naming matches the spec's vocabulary — a reader of the spec and a
reader of this file should meet in the middle.

Structure
---------
Each class inherits from RequisitionException (the domain base in
core.exceptions) plus one of the HTTP classes (NotFound, ConflictError,
BusinessRuleViolation). The global DRF handler uses the HTTP class to
pick a status code and the domain base to pick the error category.
That's why "CannotSkipLevel" returns 422 (business rule) while
"RequisitionNotFound" returns 404 (resource).
"""
from core.exceptions import (
    BusinessRuleViolation,
    ConflictError,
    NotFound,
    RequisitionException,
)


# =============================================================================
# NOT FOUND (404)
# -----------------------------------------------------------------------------
# The resource id doesn't resolve to a live row. Soft-deleted rows are
# invisible to `.objects`, so a soft-deleted id behaves like a missing
# id — the caller sees a 404 either way.
# =============================================================================

class RequisitionNotFound(RequisitionException, NotFound):
    message = "No requisition found with the given ID."
    code = "REQUISITION_NOT_FOUND"


class RequisitionCommentNotFound(RequisitionException, NotFound):
    message = "No comment found with the given ID."
    code = "REQUISITION_COMMENT_NOT_FOUND"


class RequisitionDocumentNotFound(RequisitionException, NotFound):
    message = "No document found with the given ID."
    code = "REQUISITION_DOCUMENT_NOT_FOUND"


# =============================================================================
# WORKFLOW RULES (422)
# -----------------------------------------------------------------------------
# The heart of the module. These are the refusals that make the
# workflow mean something — they encode the spec's rules as code.
# =============================================================================

class InvalidTransition(RequisitionException, BusinessRuleViolation):
    """The requested status change is not allowed from the current state.

    Example: a DRAFT requisition cannot be authorized by the Director —
    it must first pass through submission, finance review, and Station
    Manager approval. Every workflow method raises this when the
    current status doesn't match the expected predecessor.

    Maps to §8: "No requisition can skip approval levels."
    """
    message = "This transition is not allowed from the current status."
    code = "REQUISITION_INVALID_TRANSITION"


class CannotSkipLevel(RequisitionException, BusinessRuleViolation):
    """A workflow step was skipped.

    Reserved for a future explicit skip-prevention check. Currently
    InvalidTransition catches every case; this class exists so that
    adding a finer rule later doesn't require introducing a new
    exception type."""
    message = "Requisitions must pass through every approval level in order."
    code = "REQUISITION_CANNOT_SKIP_LEVEL"


class SelfApprovalForbidden(RequisitionException, BusinessRuleViolation):
    """§5.A: "Requestor cannot approve own request."

    Applied at every approval level — Finance review, Station Manager,
    Director, and Accountant payment execution. Even a Director who
    created their own requisition cannot authorize it."""
    message = "You cannot review or approve your own requisition."
    code = "REQUISITION_SELF_APPROVAL"


class RequisitionNotEditable(RequisitionException, BusinessRuleViolation):
    """§5.A: "Cannot modify after approval stage."

    Only DRAFT requisitions are editable. Once submitted, the content
    is frozen — the requestor can only advance or abandon it. This
    preserves the audit trail: what was approved is what was paid."""
    message = "Only draft requisitions can be edited."
    code = "REQUISITION_NOT_EDITABLE"


class RequisitionNotAuthorized(RequisitionException, BusinessRuleViolation):
    """§1: "No payment is effected without structured multi-level approval."

    Payment cannot be executed unless the requisition is in the
    AUTHORIZED state. This is the enforcement point for the spec's
    most consequential rule."""
    message = "Payment can only be executed on a Director-authorized requisition."
    code = "REQUISITION_NOT_AUTHORIZED"


class DuplicateRequisition(RequisitionException, BusinessRuleViolation):
    """§8: "Duplicate requisition detection."

    A requisition with the same requester, amount, and description was
    submitted within the last 24 hours. Protects against accidental
    double-submission (e.g. the client double-clicks the submit
    button)."""
    message = "A similar requisition was submitted recently."
    code = "REQUISITION_DUPLICATE"


class PossibleDuplicateRequisition(RequisitionException, ConflictError):
    """§8: a colleague asked for the same thing in the last few days. It may
    be a different purchase, so the requester can confirm and go on."""
    message = "A colleague already asked for the same thing."
    code = "REQUISITION_POSSIBLE_DUPLICATE"


class ThresholdExceeded(RequisitionException, BusinessRuleViolation):
    """§8: "Threshold rules (e.g., large amounts require extra approval)."

    The amount reaches ``RequisitionSettings.extra_approval_amount`` and
    nobody has given the extra approval yet, so the Director cannot
    authorize it."""
    message = "This amount needs an extra approval before the Director can authorize it."
    code = "REQUISITION_THRESHOLD_EXCEEDED"


class BudgetUnavailable(RequisitionException, BusinessRuleViolation):
    """§8: "Budget validation before approval."

    The requisition's amount exceeds the remaining budget on its
    budget line for the current period. Reserved until the Finance
    module exposes a budget-availability check the workflow can
    consult."""
    message = "There is no remaining budget on this line for this period."
    code = "REQUISITION_BUDGET_UNAVAILABLE"


# =============================================================================
# CONFLICTS (409)
# -----------------------------------------------------------------------------
# A request that is valid in principle but clashes with the current
# state of the resource. The client should re-fetch and try again, not
# change the payload.
# =============================================================================

class RequisitionAlreadyInStatus(RequisitionException, ConflictError):
    """Attempted to set the same status twice in a row. Usually a
    retry where the workflow already advanced the requisition."""
    message = "This requisition is already in that status."
    code = "REQUISITION_ALREADY_IN_STATUS"


class PaymentAlreadyRecorded(RequisitionException, ConflictError):
    """A payment has already been processed for this requisition.

    Distinct from RequisitionNotAuthorized: this one means the payment
    already happened (which is not an error — it's information), while
    the other means it never should have."""
    message = "Payment has already been recorded for this requisition."
    code = "REQUISITION_PAYMENT_ALREADY_RECORDED"


__all__ = [
    "BudgetUnavailable",
    "CannotSkipLevel",
    "DuplicateRequisition",
    "InvalidTransition",
    "PaymentAlreadyRecorded",
    "PossibleDuplicateRequisition",
    "RequisitionAlreadyInStatus",
    "RequisitionCommentNotFound",
    "RequisitionDocumentNotFound",
    "RequisitionNotAuthorized",
    "RequisitionNotEditable",
    "RequisitionNotFound",
    "SelfApprovalForbidden",
    "ThresholdExceeded",
]