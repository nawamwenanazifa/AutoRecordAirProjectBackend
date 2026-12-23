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

An invoice raised for an order pays for that order only, and an order
with its own invoice is paid for by nothing else.

An invoice also pays for a limited number of airings:

  * for an order, the quantity ordered. An invoice for less than the
    order pays only for the airings its amount covers;
  * otherwise, as many as its amount buys at the program's price per
    airing.

``explain_airing_limit`` applies that when airings are scheduled. Airings
taken off air give their place back.

One exception: an order whose invoice is fully paid but whose dates have
passed may air on new dates (see ``is_late_order_paid``).

Unconfirmed payments do not count (Finance must confirm, §2.E step 5).
A partial payment does not clear airtime. A refund that has been paid
out reduces what counts as paid, so refunding a client blocks their
remaining slots.
"""
from __future__ import annotations

from datetime import datetime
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


def _is_paid(invoice):
    return net_paid(invoice) >= invoice.amount


def _day(when):
    """The station's date of a date or datetime."""
    if not isinstance(when, datetime):
        return when
    return timezone.localtime(when).date() if timezone.is_aware(when) else when.date()


def order_invoice(enrollment):
    """The live invoice raised for an order, or None."""
    invoice = enrollment.invoice if enrollment is not None else None
    if invoice is None or invoice.is_deleted or invoice.status == InvoiceStatus.CANCELLED:
        return None
    return invoice


def _general_invoices(client):
    """The client's live invoices that were not raised for an order."""
    return (
        Invoice.objects.filter(client=client, is_deleted=False, enrollments__isnull=True)
        .exclude(status=InvoiceStatus.CANCELLED)
    )


def is_payment_confirmed(*, client, scheduled_start, program=None, enrollment=None):
    """Return True if the client has a fully paid invoice covering
    ``scheduled_start`` (a date or datetime).

    When ``program`` is given, an invoice raised for a *different*
    program does not count; invoices with no program still do. When
    ``enrollment`` has its own invoice, only that one counts.
    """
    day = _day(scheduled_start)
    own = order_invoice(enrollment)
    if own is not None:
        invoices = Invoice.objects.filter(pk=own.pk, client=client)
    else:
        invoices = _general_invoices(client)
    invoices = invoices.filter(period_start__lte=day, period_end__gte=day)
    if program is not None:
        invoices = invoices.filter(Q(program__isnull=True) | Q(program=program))
    return any(_is_paid(inv) for inv in invoices)


def is_late_order_paid(*, enrollment, program):
    """True if the order is fully paid but its paid dates have passed.

    Such an order may air on new dates against the same payment. The
    scheduling service limits it to the airings the order paid for.
    """
    invoice = order_invoice(enrollment)
    return (
        invoice is not None
        and invoice.client_id == enrollment.client_id
        and invoice.program_id in (None, program.pk)
        and invoice.period_end < timezone.localdate()
        and _is_paid(invoice)
    )


# =============================================================================
# HOW MANY AIRINGS ARE PAID FOR
# =============================================================================

def airings_paid_for(enrollment):
    """How many airings the order's invoice pays for once it is settled.

    ``airings_invoiced`` is set when the invoice is raised for the full
    order, so later price changes don't matter. Older invoices don't have
    it, and pay for what their amount buys at the product's price.
    """
    invoice = order_invoice(enrollment)
    if invoice is None:
        return enrollment.quantity
    if enrollment.airings_invoiced is not None:
        return min(enrollment.quantity, enrollment.airings_invoiced)
    price = enrollment.product.final_price
    if price <= 0:
        return enrollment.quantity
    return min(enrollment.quantity, int(invoice.amount // price))


def _slots_holding_payment():
    from programs.constants import ClearanceStatus
    from programs.models import AirtimeSlot

    return AirtimeSlot.objects.exclude(clearance_status=ClearanceStatus.BLOCKED)


def _allocate(client, extra=(), exclude_slot=None):
    """Share the client's paid general invoices out over their airings.

    ``extra`` holds (day, program id, price) for airings about to be
    scheduled; they come last. Each airing goes on the matching invoice
    that ends first and still has enough left. Returns the money left on
    each invoice, the ids of the existing airings nothing is left for,
    and how many of ``extra`` have nothing left for them.
    """
    invoices = sorted(
        (inv for inv in _general_invoices(client) if _is_paid(inv)),
        key=lambda inv: (inv.program_id is None, inv.period_end),
    )
    left = {inv: inv.amount for inv in invoices}

    def take(day, program_id, price):
        for inv in invoices:
            if (
                inv.period_start <= day <= inv.period_end
                and inv.program_id in (None, program_id)
                and left[inv] >= price
            ):
                left[inv] -= price
                return True
        return False

    slots = (
        _slots_holding_payment().filter(client=client)
        .select_related("program", "enrollment__product", "enrollment__invoice")
        .order_by("scheduled_start")
    )
    slots = [s for s in slots if s.pk != exclude_slot and order_invoice(s.enrollment) is None]
    # What has already aired keeps its payment.
    slots.sort(key=lambda s: s.completion_logged_at is None)
    unfunded = [
        s.pk for s in slots
        if not take(
            _day(s.scheduled_start), s.program_id,
            s.enrollment.product.final_price if s.enrollment else s.program.amount,
        )
    ]
    return left, unfunded, sum(not take(*airing) for airing in extra)


def general_airtime_left(client):
    """{invoice: money left on it} for the client's paid general invoices."""
    return _allocate(client)[0]


def _airings(n):
    return f"{n} airing{'' if n == 1 else 's'}"


def explain_airing_limit(*, client, program, starts, enrollment=None, exclude_slot=None):
    """Say why these airings are more than was paid for, or return "".

    Call it after the payment check, which looks at the dates.
    ``exclude_slot`` is an existing airing that is being moved.
    """
    wanted = len(starts)
    if enrollment is not None:
        paid = airings_paid_for(enrollment)
        booked = (
            _slots_holding_payment().filter(enrollment=enrollment)
            .exclude(pk=exclude_slot).count()
        )
        left = max(paid - booked, 0)
        if wanted > left:
            short = (
                f" Invoice {enrollment.invoice.reference_number} does not cover all "
                f"{enrollment.quantity} airings ordered." if paid < enrollment.quantity else ""
            )
            return (
                f"This order paid for {_airings(paid)} and has {left} left to schedule, "
                f"but this would schedule {wanted}.{short} Choose fewer dates or times."
            )
        if order_invoice(enrollment) is not None:
            return ""

    price = enrollment.product.final_price if enrollment is not None else program.amount
    over = _allocate(
        client, [(_day(start), program.pk, price) for start in starts], exclude_slot,
    )[2]
    if not over:
        return ""
    return (
        f"The client's paid invoices cover {wanted - over} more of these airings at "
        f"{price:,.0f} each, but this would schedule {wanted}. "
        "Choose fewer dates or times, or ask accounts to invoice the rest."
    )


def airings_unpaid_after_refund(invoice):
    """The ids of the airings still to come that ``invoice`` paid for and
    that nothing pays for now that money was refunded on it."""
    from programs.models import AirtimeSlot

    upcoming = AirtimeSlot.objects.filter(
        pk__in=_slots_holding_payment(), client=invoice.client_id,
        completion_logged_at__isnull=True, scheduled_end__gt=timezone.now(),
    )
    if invoice.enrollments.exists():
        if _is_paid(invoice):
            return []
        return list(upcoming.filter(enrollment__invoice=invoice).values_list("pk", flat=True))
    unfunded = set(_allocate(invoice.client)[1])
    return [
        slot.pk for slot in upcoming.filter(pk__in=unfunded)
        if invoice.period_start <= _day(slot.scheduled_start) <= invoice.period_end
        and invoice.program_id in (None, slot.program_id)
    ]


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
            _general_invoices(client).order_by("-period_end")
        )
        if not invoices:
            if client.invoices.exclude(status=InvoiceStatus.CANCELLED).exists():
                return (
                    "This client's invoices were raised for orders. "
                    "Schedule those orders from the Scheduling Desk."
                )
            return "This client has no invoice."

    paid = [inv for inv in invoices if _is_paid(inv)]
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


__all__ = [
    "airings_paid_for",
    "airings_unpaid_after_refund",
    "explain_airing_limit",
    "explain_payment_block",
    "general_airtime_left",
    "is_late_order_paid",
    "is_payment_confirmed",
    "net_paid",
    "order_invoice",
]
