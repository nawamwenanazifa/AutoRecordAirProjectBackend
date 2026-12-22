"""clients/selectors/portal.py - what a client sees of their own account.

A client login is an accounts.User with the ``client`` role and a link to one
Client record (User.client). Every query here starts from that link, so a
login can only ever reach its own client's records. A login with no link, or
whose client was deleted, reaches nothing.
"""
from decimal import Decimal

from django.db.models import DecimalField, OuterRef, Q, Subquery, Sum, Value
from django.db.models.functions import Coalesce

from core.constants.roles import CLIENT
from finance.constants import InvoiceStatus
from finance.models import Invoice, Payment, Refund, RefundStatus

_MONEY = DecimalField(max_digits=14, decimal_places=2)
ZERO = Decimal("0.00")


def is_portal_user(user) -> bool:
    return CLIENT in user.active_role_slugs


def portal_client(user):
    """The Client this login belongs to, or None."""
    client = user.client if is_portal_user(user) else None
    return client if client is not None and not client.is_deleted else None


def own_records(queryset, user):
    """``queryset`` (rows with a ``client``) cut down to the login's own client."""
    client = portal_client(user)
    return queryset.filter(client=client) if client else queryset.none()


def _sum(rows, group):
    """Total ``amount`` of ``rows`` for the outer row. A subquery, because
    joining payments and refunds in one query would count rows twice."""
    total = rows.order_by().values(group).annotate(total=Sum("amount")).values("total")
    return Coalesce(Subquery(total, output_field=_MONEY), Value(ZERO), output_field=_MONEY)


def portal_invoices(client):
    """The client's bills. Drafts are not shown: they were never issued."""
    payments = Payment.objects.filter(invoice=OuterRef("pk"))
    return (
        Invoice.objects.filter(client=client)
        .exclude(status=InvoiceStatus.DRAFT)
        .annotate(
            paid=_sum(payments.confirmed(), "invoice"),
            awaiting=_sum(payments.unconfirmed(), "invoice"),
        )
        .order_by("-issued_at", "-created_at")
    )


def portal_payments(client):
    """Every payment the client made, newest first."""
    refunds = Refund.objects.filter(
        payment=OuterRef("pk"), status=RefundStatus.PROCESSED, is_deleted=False,
    )
    return (
        Payment.objects.for_client(client.pk)
        .select_related("invoice")
        .annotate(refunded=_sum(refunds, "payment"))
        .order_by("-received_at", "-created_at")
    )


def portal_summary(client):
    """Totals per currency: billed, paid, awaiting confirmation, still owed."""
    totals = {}

    def row(currency):
        return totals.setdefault(currency, {
            "currency": currency, "billed": ZERO, "paid": ZERO, "awaiting": ZERO, "balance": ZERO,
        })

    invoices = portal_invoices(client).exclude(status=InvoiceStatus.CANCELLED)
    for currency, amount, paid in invoices.values_list("currency", "amount", "paid"):
        entry = row(currency)
        entry["billed"] += amount
        entry["balance"] += max(amount - paid, ZERO)
    payments = Payment.objects.for_client(client.pk).order_by().values("currency").annotate(
        paid=Sum("amount", filter=Q(confirmed_at__isnull=False)),
        awaiting=Sum("amount", filter=Q(confirmed_at__isnull=True)),
    )
    for p in payments:
        entry = row(p["currency"])
        entry["paid"] = p["paid"] or ZERO
        entry["awaiting"] = p["awaiting"] or ZERO
    if not totals:
        row("UGX")
    return sorted(totals.values(), key=lambda t: (t["currency"] != "UGX", t["currency"]))
