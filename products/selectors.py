"""products/selectors.py — read-side helpers for client orders."""
from decimal import Decimal

from django.db.models import Count, DecimalField, Exists, ExpressionWrapper, F, IntegerField, OuterRef, Q, Subquery
from django.db.models.functions import Coalesce
from django.utils import timezone

from finance.constants import InvoiceStatus
from finance.models import Invoice
from products.models import Enrollment
from programs.constants import ClearanceStatus
from programs.models import AirtimeSlot


def with_airtime_paid(qs=None):
    """Annotate each order with ``airings_booked``, the airings scheduled and
    not taken off air, and with ``airtime_paid``: can it be scheduled as far
    as payment goes?

    Yes if its own invoice is fully paid and pays for at least one airing.
    An order with no invoice of its own needs another paid invoice of the
    client that is still running, is for the order's program, covers the
    whole order and was not raised for a different order.
    """
    qs = Enrollment.objects.all() if qs is None else qs
    paid = Invoice.objects.fully_paid()
    price = F("product__default_price") * (Decimal("1") - F("product__discount_percentage") / Decimal("100"))
    qs = qs.annotate(
        _price=ExpressionWrapper(price, output_field=DecimalField(max_digits=14, decimal_places=4)),
        _total=ExpressionWrapper(price * F("quantity"), output_field=DecimalField(max_digits=18, decimal_places=4)),
    )
    general = paid.filter(
        client=OuterRef("client"),
        period_end__gte=timezone.localdate(),
        enrollments__isnull=True,
        amount__gte=OuterRef("_total"),
    ).filter(Q(program__isnull=True) | Q(program=OuterRef("product__program")))
    own = paid.filter(pk=OuterRef("invoice"), client=OuterRef("client"))
    no_invoice = Q(invoice__isnull=True) | Q(invoice__status=InvoiceStatus.CANCELLED) | Q(invoice__is_deleted=True)
    booked = (
        AirtimeSlot.objects.filter(enrollment=OuterRef("pk"))
        .exclude(clearance_status=ClearanceStatus.BLOCKED)
        .order_by().values("enrollment").annotate(n=Count("pk")).values("n")
    )
    qs = qs.annotate(airings_booked=Coalesce(Subquery(booked), 0, output_field=IntegerField()))
    return qs.annotate(airtime_paid=(
        Exists(own.filter(amount__gte=OuterRef("_price")))
        | (Q(airings_invoiced__isnull=False) & Exists(own))
        | (no_invoice & Exists(general))
    ))


__all__ = ["with_airtime_paid"]
