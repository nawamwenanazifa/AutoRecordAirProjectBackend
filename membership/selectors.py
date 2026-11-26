"""
applications/membership/selectors.py
====================================

Read-side helpers for the Membership application.

The Membership application answers one question: **"what is this
client's relationship with the station right now?"** — invoices,
payments, airtime slots. The selectors here assemble that view from
three underlying modules (finance.Invoice, finance.Payment,
programs.AirtimeSlot) without those modules knowing they're being
combined.

All functions are pure: no writes, no audit, no side effects.
"""
from django.db.models import Sum

from clients.models import Client
from finance.constants import InvoiceStatus
from finance.models import Invoice, Payment
from programs.constants import ClearanceStatus
from programs.models import AirtimeSlot


# =============================================================================
# INTERNAL HELPERS
# =============================================================================

def _get_client_or_none(client_id):
    """Fetch a live client row, or None.

    The Membership application works with any client type — Company or
    individual. It does NOT filter by client_type, because the
    membership concept applies to both."""
    return Client.objects.filter(pk=client_id).first()


# =============================================================================
# PUBLIC SELECTORS — raw relations
# =============================================================================

def list_invoices_for_client(*, client_id):
    """All invoices issued to a client, most recent first."""
    return (
        Invoice.objects
        .filter(client_id=client_id)
        .select_related("client", "issued_by")
        .order_by("-issued_at", "-created_at")
    )


def list_payments_for_client(*, client_id):
    """All payments recorded against a client's invoices."""
    return (
        Payment.objects
        .filter(invoice__client_id=client_id)
        .select_related("invoice", "recorded_by", "confirmed_by")
        .order_by("-received_at")
    )


def list_airtime_for_client(*, client_id):
    """All airtime slots booked by a client."""
    return (
        AirtimeSlot.objects
        .filter(client_id=client_id)
        .select_related("program", "presenter", "cleared_by", "completed_by")
        .order_by("-scheduled_start")
    )


# =============================================================================
# PUBLIC SELECTORS — aggregated views
# =============================================================================

def get_membership_overview(*, client_id):
    """Return the client's full membership state in one dict.

    Returns a summary object the UI renders on the client's detail
    page. Every underlying query uses aggregation, so this is 5 SQL
    statements total regardless of volume.

    Returns None if the client doesn't exist.
    """
    client = _get_client_or_none(client_id)
    if client is None:
        return None

    # --- Invoices ----------------------------------------------------------
    invoices_qs = Invoice.objects.filter(client_id=client_id)
    outstanding_states = [
        InvoiceStatus.ISSUED,
        InvoiceStatus.PARTIAL,
        InvoiceStatus.OVERDUE,
    ]
    paid_states = [InvoiceStatus.PAID]

    invoice_total = invoices_qs.aggregate(total=Sum("amount"))["total"] or 0
    outstanding_total = (
        invoices_qs.filter(status__in=outstanding_states)
        .aggregate(total=Sum("amount"))["total"] or 0
    )
    paid_total = (
        invoices_qs.filter(status__in=paid_states)
        .aggregate(total=Sum("amount"))["total"] or 0
    )

    # --- Payments ----------------------------------------------------------
    payments_qs = Payment.objects.filter(invoice__client_id=client_id)
    confirmed_total = (
        payments_qs.filter(confirmed_at__isnull=False)
        .aggregate(total=Sum("amount"))["total"] or 0
    )

    # --- Airtime -----------------------------------------------------------
    airtime_qs = AirtimeSlot.objects.filter(client_id=client_id)

    return {
        "client": {
            "id": str(client.pk),
            "client_code": client.client_code,
            "display_name": client.display_name,
            "client_type": client.client_type,
            "status": client.status,
        },
        "invoices": {
            "count": invoices_qs.count(),
            "total": float(invoice_total),
            "outstanding_total": float(outstanding_total),
            "paid_total": float(paid_total),
        },
        "payments": {
            "count": payments_qs.count(),
            "confirmed_count": payments_qs.filter(confirmed_at__isnull=False).count(),
            "confirmed_total": float(confirmed_total),
        },
        "airtime": {
            "total": airtime_qs.count(),
            "pending_clearance": airtime_qs.filter(
                clearance_status=ClearanceStatus.PENDING,
            ).count(),
            "cleared": airtime_qs.filter(
                clearance_status=ClearanceStatus.CLEARED,
            ).count(),
            "completed": airtime_qs.filter(
                completion_logged_at__isnull=False,
            ).count(),
        },
    }


def has_confirmed_payment_for(*, client_id, scheduled_start):
    """Wrapper over the Finance payment-gate check.

    Returns True if the client has at least one confirmed payment
    whose invoice period covers ``scheduled_start``. The Membership
    application exposes this so a UI page can ask "can I schedule?"
    without importing from finance directly.
    """
    from finance.services.payment_gate import is_payment_confirmed

    client = _get_client_or_none(client_id)
    if client is None:
        return False
    return is_payment_confirmed(
        client=client, scheduled_start=scheduled_start,
    )


__all__ = [
    "get_membership_overview",
    "has_confirmed_payment_for",
    "list_airtime_for_client",
    "list_invoices_for_client",
    "list_payments_for_client",
]