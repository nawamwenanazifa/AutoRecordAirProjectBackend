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

One exception: an order whose invoice is fully paid but whose dates have
passed may air on new dates (see ``is_late_order_paid``).

Unconfirmed payments do not count (Finance must confirm, §2.E step 5).
A partial payment does not clear airtime. A refund that has been paid
out reduces what counts as paid, so refunding a client blocks their
remaining slots.
"""
from __future__ import annotations

from decimal import Decimal

from django.db.models import Q, Sum
from django.utils import timezone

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


def is_late_order_paid(*, enrollment, program):
    """True if the order is fully paid but its paid dates have passed.

    Such an order may air on new dates against the same payment. The
    scheduling service limits it to the airings the order paid for.
    """
    invoice = enrollment.invoice
    return (
        invoice is not None
        and not invoice.is_deleted
        and invoice.status != InvoiceStatus.CANCELLED
        and invoice.client_id == enrollment.client_id
        and invoice.program_id in (None, program.pk)
        and invoice.period_end < timezone.localdate()
        and net_paid(invoice) >= invoice.amount
    )


def _unpaid_reason(invoice):
    waiting = Payment.objects.filter(
        invoice=invoice, confirmed_at__isnull=True, is_deleted=False,
    ).exists()
    if waiting:
        return "has a payment that accounts have not confirmed yet"
    return "is only partly paid" if net_paid(invoice) > 0 else "has not been paid"


def explain_payment_block(*, client, program, enrollment=None):
    """Say, for the scheduler, why no invoice pays for the chosen dates.

    Call it only after ``is_payment_confirmed`` has said no. Looks at the
    order's own invoice when there is an order, otherwise at the client's
    invoices, and names what has to be put right.
    """
    if enrollment is not None:
        if enrollment.invoice is None:
            return "This order has no invoice yet. Ask accounts to issue one."
        invoices = [enrollment.invoice]
        if invoices[0].status == InvoiceStatus.CANCELLED:
            return f"Invoice {invoices[0].reference_number} for this order was cancelled."
    else:
        invoices = list(
            Invoice.objects.filter(client=client, is_deleted=False)
            .exclude(status=InvoiceStatus.CANCELLED).order_by("-period_end")
        )
        if not invoices:
            return "This client has no invoice."

    paid = [inv for inv in invoices if net_paid(inv) >= inv.amount]
    if not paid:
        return f"Invoice {invoices[0].reference_number} {_unpaid_reason(invoices[0])}."
    matching = [inv for inv in paid if inv.program_id in (None, program.pk)]
    if not matching:
        return f"Invoice {paid[0].reference_number} is paid, but for the program {paid[0].program.name}."
    inv = matching[0]
    return (
        f"Invoice {inv.reference_number} is paid, but only for airings from "
        f"{inv.period_start:%d %b %Y} to {inv.period_end:%d %b %Y}."
    )


__all__ = ["explain_payment_block", "is_late_order_paid", "is_payment_confirmed", "net_paid"]
