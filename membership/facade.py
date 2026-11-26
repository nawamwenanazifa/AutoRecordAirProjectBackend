"""
applications/membership/facade.py
=================================

The public API of the Membership application.

What the application offers
---------------------------
Reads
    get_membership_overview(client_id)
    list_invoices_for_client(client_id)
    list_payments_for_client(client_id)
    list_airtime_for_client(client_id)
    has_confirmed_payment_for(client_id, scheduled_start)

Writes — financial side (§2.C)
    create_membership_invoice(...)
    record_membership_payment(...)
    confirm_membership_payment(...)

Writes — operational side (§2.B, §2.E)
    schedule_membership_airtime(...)
    clear_membership_airtime(...)
    complete_membership_airtime(...)

Supporting types
    ClearanceStatus, Frequency, InvoiceStatus, PaymentMethod,
    RevenueCategory, ApprovalStatus
    MembershipNotFound, MembershipClientNotActive,
    MembershipPaymentNotConfirmed, MembershipProgramNotApproved,
    MembershipAlreadyScheduled
"""
# =============================================================================
# CONSTANTS — re-exported from underlying modules
# =============================================================================
from membership.constants import (  # noqa: F401
    ApprovalStatus,
    ClearanceStatus,
    Frequency,
    InvoiceStatus,
    MembershipAirtimeGroups,
    MembershipInvoiceGroups,
    PaymentMethod,
    RevenueCategory,
)

# =============================================================================
# EXCEPTIONS
# =============================================================================
from membership.exceptions import (  # noqa: F401
    MembershipAlreadyScheduled,
    MembershipClientNotActive,
    MembershipNotFound,
    MembershipPaymentNotConfirmed,
    MembershipProgramNotApproved,
)

# =============================================================================
# SELECTORS — read side
# =============================================================================
from membership.selectors import (  # noqa: F401
    get_membership_overview,
    has_confirmed_payment_for,
    list_airtime_for_client,
    list_invoices_for_client,
    list_payments_for_client,
)

# =============================================================================
# SERVICES — write side
# =============================================================================
from membership.services import (  # noqa: F401
    clear_membership_airtime,
    complete_membership_airtime,
    confirm_membership_payment,
    create_membership_invoice,
    record_membership_payment,
    schedule_membership_airtime,
)


__all__ = [
    # --- Constants ---
    "ApprovalStatus",
    "ClearanceStatus",
    "Frequency",
    "InvoiceStatus",
    "MembershipAirtimeGroups",
    "MembershipInvoiceGroups",
    "PaymentMethod",
    "RevenueCategory",
    # --- Exceptions ---
    "MembershipAlreadyScheduled",
    "MembershipClientNotActive",
    "MembershipNotFound",
    "MembershipPaymentNotConfirmed",
    "MembershipProgramNotApproved",
    # --- Selectors (reads) ---
    "get_membership_overview",
    "has_confirmed_payment_for",
    "list_airtime_for_client",
    "list_invoices_for_client",
    "list_payments_for_client",
    # --- Services (writes) ---
    "clear_membership_airtime",
    "complete_membership_airtime",
    "confirm_membership_payment",
    "create_membership_invoice",
    "record_membership_payment",
    "schedule_membership_airtime",
]