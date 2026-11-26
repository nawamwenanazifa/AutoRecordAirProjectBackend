"""
applications/client/exceptions.py
=================================

Application-level exceptions for the Client application.

Every class inherits from one of the HTTP classes in core.exceptions,
so the global DRF handler renders them correctly. Callers catch
``ClientNotFound`` — never the underlying ``clients.exceptions.*``
types — so the application's public surface is decoupled from the
module it wraps.
"""
from core.exceptions import (
    BusinessRuleViolation,
    ConflictError,
    NotFound,
)


# =============================================================================
# NOT FOUND (404)
# =============================================================================

class ClientNotFound(NotFound):
    """The id doesn't resolve to a live individual-client row.

    A row that exists but has client_type=COMPANY returns this same
    error — a company is not an individual, even if the caller has the
    right id."""
    message = "No client found with the given ID."
    code = "CLIENT_NOT_FOUND"


# =============================================================================
# CONFLICTS (409)
# =============================================================================

class ClientAlreadyInStatus(ConflictError):
    """The requested status change is a no-op.

    Example: suspending a client who is already suspended, or
    blacklisting one who is already blacklisted."""
    message = "This client is already in that status."
    code = "CLIENT_ALREADY_IN_STATUS"


# =============================================================================
# BUSINESS RULES (422)
# =============================================================================

class ClientNotActive(BusinessRuleViolation):
    """A suspended or blacklisted client cannot be booked for new
    commercial activity.

    §2.A: suspended and blacklisted clients are excluded from new
    bookings and invoices. Existing history remains readable. This
    exception is raised by downstream applications (Membership) when
    they try to create a booking for a non-active client."""
    message = "This client is not active and cannot be used for new bookings."
    code = "CLIENT_NOT_ACTIVE"


__all__ = [
    "ClientAlreadyInStatus",
    "ClientNotActive",
    "ClientNotFound",
]