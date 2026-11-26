"""
applications/company/exceptions.py
==================================

Application-level exceptions for the Company application.

Why a separate exception hierarchy
----------------------------------
Callers of the Company application should only know about company
errors, not about the underlying ``clients`` module's error types.
This file is the boundary. If the ``clients`` module is ever replaced
or restructured, the application's public exceptions stay the same —
callers catch ``CompanyNotFound``, not ``clients.exceptions.ClientNotFound``.

Every class inherits from one of the HTTP classes in core.exceptions,
so the global DRF handler renders them correctly without the
application having to know about status codes.
"""
from core.exceptions import (
    BusinessRuleViolation,
    ConflictError,
    NotFound,
)


# =============================================================================
# NOT FOUND (404)
# =============================================================================

class CompanyNotFound(NotFound):
    """The id doesn't resolve to a live company row.

    A row that exists but has client_type=INDIVIDUAL returns this same
    error — an individual is not a company, even if the caller has the
    right id."""
    message = "No company found with the given ID."
    code = "COMPANY_NOT_FOUND"


# =============================================================================
# CONFLICTS (409)
# =============================================================================

class CompanyAlreadyInStatus(ConflictError):
    """The requested status change is a no-op.

    Example: suspending a company that is already suspended, or
    blacklisting one that is already blacklisted. This is a conflict,
    not a silent success — the caller's intent doesn't match reality."""
    message = "This company is already in that status."
    code = "COMPANY_ALREADY_IN_STATUS"


# =============================================================================
# BUSINESS RULES (422)
# =============================================================================

class CompanyNotActive(BusinessRuleViolation):
    """A suspended or blacklisted company cannot be used for new
    commercial activity.

    §2.A: a suspended or blacklisted company is excluded from new
    bookings and invoices. Existing history remains readable. This
    exception is raised by downstream applications (Membership) that
    need to check company status before creating a booking."""
    message = "This company is not active and cannot be used for new bookings."
    code = "COMPANY_NOT_ACTIVE"


__all__ = [
    "CompanyAlreadyInStatus",
    "CompanyNotActive",
    "CompanyNotFound",
]