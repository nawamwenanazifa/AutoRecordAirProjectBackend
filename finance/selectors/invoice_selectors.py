"""
finance/selectors/invoice_selectors.py
======================================

Read-side helpers for Invoice.
"""
from finance.models import Invoice


def list_invoices(*, filters=None):
    """Return a filtered, eager-loaded Invoice queryset.

    Accepted filter keys:
        client    — Client UUID
        status    — InvoiceStatus value
        search    — substring match on reference, description, client name
        start     — inclusive lower bound on period_start
        end       — inclusive upper bound on period_end
    """
    qs = Invoice.objects.select_related("client", "issued_by")

    if not filters:
        return qs

    if client := filters.get("client"):
        qs = qs.for_client(client)
    if status := filters.get("status"):
        qs = qs.by_status(status)
    if term := filters.get("search"):
        qs = qs.search(term)
    if start := filters.get("start"):
        qs = qs.filter(period_start__gte=start)
    if end := filters.get("end"):
        qs = qs.filter(period_end__lte=end)

    return qs


def get_invoice(*, invoice_id):
    """Return one Invoice with related objects preloaded, or None."""
    return (
        Invoice.objects
        .select_related("client", "issued_by", "cancelled_by")
        .prefetch_related("payments")
        .filter(pk=invoice_id)
        .first()
    )


def unpaid_invoices_for_client(*, client_id):
    """All unpaid invoices for a client, most recent first."""
    return (
        Invoice.objects
        .for_client(client_id)
        .unpaid()
        .order_by("-period_start")
    )