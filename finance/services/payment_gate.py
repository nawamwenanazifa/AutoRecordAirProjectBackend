"""
finance/services/payment_gate.py
================================
The payment-confirmation checker behind §2.E / §7 "Ensure no unpaid
program airs".

Programs' airtime service refuses to schedule, clear or log a slot
unless this checker says the client has paid. Finance installs it at
AppConfig.ready().

Definition of "paid"
--------------------
For the client and the airing date there is at least one invoice that

  * is not cancelled,
  * covers that date (period_start <= date <= period_end),
  * is for the slot's program, or for no program in particular, and
  * is fully settled: confirmed payments minus processed refunds
    >= the invoice amount.

Unconfirmed payments do not count (Finance must confirm, §2.E step 5).
A partial payment does not clear airtime. A refund that has been paid
out reduces what counts as paid, so refunding a client blocks their
remaining slots.
"""
from __future__ import annotations

from decimal import Decimal

from django.db.models import Q, Sum

from finance.constants import InvoiceStatus
from finance.models import Invoice, Payment, Refund, RefundStatus


def net_paid(invoice) -> Decimal:
    """Confirmed payments on ``invoice`` minus refunds already paid out."""
    paid = (
        Payment.objects.filter(invoice=invoice, confirmed_at__isnull=False, is_deleted=False)
        .aggregate(total=Sum("amount"))["total"] or Decimal("0")
    )
    refunded = (
        Refund.objects.filter(
            payment__invoice=invoice, status=RefundStatus.PROCESSED, is_deleted=False,
        ).aggregate(total=Sum("amount"))["total"] or Decimal("0")
    )
    return paid - refunded


def is_payment_confirmed(*, client, scheduled_start, program=None):
    """Return True if the client has a fully paid invoice covering
    ``scheduled_start`` (a date or datetime).

    When ``program`` is given, an invoice raised for a *different*
    program does not count; invoices with no program still do.
    """
    day = scheduled_start.date() if hasattr(scheduled_start, "date") else scheduled_start
    invoices = (
        Invoice.objects.filter(
            client=client,
            period_start__lte=day,
            period_end__gte=day,
            is_deleted=False,
        )
        .exclude(status=InvoiceStatus.CANCELLED)
    )
    if program is not None:
        invoices = invoices.filter(Q(program__isnull=True) | Q(program=program))
    return any(net_paid(inv) >= inv.amount for inv in invoices)


__all__ = ["is_payment_confirmed", "net_paid"]
