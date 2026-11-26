"""
finance/selectors/payment_selectors.py
======================================

Read-side helpers for Payment.
"""
from finance.models import Payment


def list_payments(*, filters=None):
    """Return a filtered, eager-loaded Payment queryset.

    Accepted filter keys:
        invoice          — Invoice UUID
        client           — Client UUID (via invoice)
        method           — PaymentMethod value
        confirmed        — "true" / "false" to filter by confirmation state
        received_start   — inclusive lower bound on received_at
        received_end     — inclusive upper bound on received_at
    """
    qs = Payment.objects.select_related(
        "invoice", "invoice__client", "recorded_by", "confirmed_by",
    )

    if not filters:
        return qs

    if invoice := filters.get("invoice"):
        qs = qs.for_invoice(invoice)
    if client := filters.get("client"):
        qs = qs.for_client(client)
    if method := filters.get("method"):
        qs = qs.by_method(method)

    confirmed = filters.get("confirmed")
    if confirmed in ("true", "True", True):
        qs = qs.confirmed()
    elif confirmed in ("false", "False", False):
        qs = qs.unconfirmed()

    if start := filters.get("received_start"):
        qs = qs.filter(received_at__gte=start)
    if end := filters.get("received_end"):
        qs = qs.filter(received_at__lte=end)

    return qs


def get_payment(*, payment_id):
    """Return one Payment with related objects preloaded, or None."""
    return (
        Payment.objects
        .select_related("invoice", "invoice__client", "recorded_by", "confirmed_by")
        .filter(pk=payment_id)
        .first()
    )


def payments_for_invoice(*, invoice_id):
    """All payments for an invoice, most recent first."""
    return Payment.objects.for_invoice(invoice_id)