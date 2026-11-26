"""
applications/membership/constants.py
====================================

Enums specific to the Membership application.

Membership is the layer that binds a client to airtime. It re-exports
the relevant enums from the underlying ``programs`` and ``finance``
modules so callers of the Membership application don't need to know
those modules exist.
"""
# --- Airtime lifecycle (§2.B, §2.E) ---
from programs.constants import ClearanceStatus

# --- Invoice and payment lifecycle (§2.C) ---
from finance.constants import InvoiceStatus, RevenueCategory

# --- Shared choices (§2.A, §2.B) ---
from core.constants.choices import ApprovalStatus, Frequency, PaymentMethod


# =============================================================================
# MEMBERSHIP-LEVEL GROUPINGS
# -----------------------------------------------------------------------------
# Convenience tuples that group the underlying statuses by what they
# mean to the "is this membership in good standing?" question. The UI
# uses these to decide which badge to render.
# =============================================================================

class MembershipInvoiceGroups:
    """Groupings of InvoiceStatus values by their meaning to a
    membership (a client's airtime booking)."""

    # Invoices still awaiting settlement — a membership with any of
    # these has an outstanding obligation.
    OUTSTANDING = (
        InvoiceStatus.ISSUED,
        InvoiceStatus.PARTIAL,
        InvoiceStatus.OVERDUE,
    )

    # Invoices fully settled — the membership has met its obligation.
    SETTLED = (InvoiceStatus.PAID,)

    # Invoices that no longer count — cancelled or still in draft.
    INERT = (InvoiceStatus.DRAFT, InvoiceStatus.CANCELLED)


class MembershipAirtimeGroups:
    """Groupings of ClearanceStatus values by their meaning to the
    airtime lifecycle (§2.E)."""

    # Slots still needing attention before broadcast.
    PENDING_CLEARANCE = (ClearanceStatus.PENDING,)

    # Slots cleared for broadcast.
    READY = (ClearanceStatus.CLEARED,)

    # Slots blocked — payment or approval rescinded.
    BLOCKED = (ClearanceStatus.BLOCKED,)


__all__ = [
    "ApprovalStatus",
    "ClearanceStatus",
    "Frequency",
    "InvoiceStatus",
    "MembershipAirtimeGroups",
    "MembershipInvoiceGroups",
    "PaymentMethod",
    "RevenueCategory",
]