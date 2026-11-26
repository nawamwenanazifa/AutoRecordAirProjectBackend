"""
membership
==========

Membership application — the public package.

See ``company/__init__.py`` for the full rationale on the lazy import
pattern (PEP 562). The shape is identical here.

Usage::

    from membership import schedule_membership_airtime
    # or
    from membership.facade import schedule_membership_airtime
"""
from typing import Any

__all__ = [
    # Constants
    "ApprovalStatus",
    "ClearanceStatus",
    "Frequency",
    "InvoiceStatus",
    "MembershipAirtimeGroups",
    "MembershipInvoiceGroups",
    "PaymentMethod",
    "RevenueCategory",
    # Exceptions
    "MembershipAlreadyScheduled",
    "MembershipClientNotActive",
    "MembershipNotFound",
    "MembershipPaymentNotConfirmed",
    "MembershipProgramNotApproved",
    # Selectors
    "get_membership_overview",
    "has_confirmed_payment_for",
    "list_airtime_for_client",
    "list_invoices_for_client",
    "list_payments_for_client",
    # Services
    "clear_membership_airtime",
    "complete_membership_airtime",
    "confirm_membership_payment",
    "create_membership_invoice",
    "record_membership_payment",
    "schedule_membership_airtime",
]


def __getattr__(name: str) -> Any:
    if name in __all__:
        from membership import facade
        return getattr(facade, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__():
    return sorted(list(globals().keys()) + __all__)