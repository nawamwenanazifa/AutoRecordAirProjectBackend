"""products/selectors.py — read-side helpers for client orders."""
from django.db.models import Exists, OuterRef, Q
from django.utils import timezone

from finance.models import Invoice
from products.models import Enrollment


def with_airtime_paid(qs=None):
    """Annotate each order with ``airtime_paid``: can it be scheduled as far
    as payment goes?

    Yes if its own invoice is fully paid, or if the client has another paid
    invoice for the order's program that is still running and was not
    raised for a different order.
    """
    qs = Enrollment.objects.all() if qs is None else qs
    paid = Invoice.objects.fully_paid()
    general = paid.filter(
        client=OuterRef("client"),
        period_end__gte=timezone.localdate(),
        enrollments__isnull=True,
    ).filter(Q(program__isnull=True) | Q(program=OuterRef("product__program")))
    return qs.annotate(
        airtime_paid=Exists(paid.filter(pk=OuterRef("invoice"), client=OuterRef("client"))) | Exists(general),
    )


__all__ = ["with_airtime_paid"]
