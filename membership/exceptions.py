"""
applications/membership/exceptions.py
=====================================

Application-level exceptions for the Membership application.

Every class inherits from one of the HTTP classes in core.exceptions,
so the global DRF handler renders them correctly. Callers catch these
instead of the underlying programs/finance exceptions.
"""
from core.exceptions import (
    BusinessRuleViolation,
    ConflictError,
    NotFound,
)


# =============================================================================
# NOT FOUND (404)
# =============================================================================

class MembershipNotFound(NotFound):
    """The client id doesn't resolve to a live client row, or the
    invoice/airtime slot id doesn't belong to that client."""
    message = "No membership found for the given client."
    code = "MEMBERSHIP_NOT_FOUND"


# =============================================================================
# BUSINESS RULES (422)
# =============================================================================

class MembershipClientNotActive(BusinessRuleViolation):
    """§2.A — a suspended or blacklisted client cannot be booked for
    new airtime."""
    message = "This client is not active and cannot be booked for new airtime."
    code = "MEMBERSHIP_CLIENT_NOT_ACTIVE"


class MembershipPaymentNotConfirmed(BusinessRuleViolation):
    """§2.E — a program cannot be scheduled without payment confirmation.

    Raised by ``schedule_membership_airtime`` when the payment gate
    (installed by the Finance module at startup) reports that no
    confirmed payment covers the scheduled window."""
    message = "Airtime scheduling requires confirmed payment for this period."
    code = "MEMBERSHIP_PAYMENT_NOT_CONFIRMED"


class MembershipProgramNotApproved(BusinessRuleViolation):
    """§2.B — a program must be approved by the Programs Director
    before any airtime can be scheduled against it."""
    message = "This program has not been approved for scheduling."
    code = "MEMBERSHIP_PROGRAM_NOT_APPROVED"


# =============================================================================
# CONFLICTS (409)
# =============================================================================

class MembershipAlreadyScheduled(ConflictError):
    """A slot already exists at the exact same time for this client
    and program. Prevents accidental duplicate bookings."""
    message = "This membership already has an airtime slot at that time."
    code = "MEMBERSHIP_ALREADY_SCHEDULED"


__all__ = [
    "MembershipAlreadyScheduled",
    "MembershipClientNotActive",
    "MembershipNotFound",
    "MembershipPaymentNotConfirmed",
    "MembershipProgramNotApproved",
]