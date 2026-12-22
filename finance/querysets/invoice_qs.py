"""finance/querysets/invoice_qs.py — query helpers for Invoice."""
from decimal import Decimal

from django.db.models import DecimalField, F, OuterRef, Q, Subquery, Sum
from django.db.models.functions import Coalesce

from core.models import SoftDeleteQuerySet
from finance.constants import InvoiceStatus


class InvoiceQuerySet(SoftDeleteQuerySet):

    def for_client(self, client_id):
        return self.filter(client_id=client_id)

    def by_status(self, status):
        return self.filter(status=status)

    def unpaid(self):
        return self.filter(status__in=[
            InvoiceStatus.ISSUED, InvoiceStatus.PARTIAL, InvoiceStatus.OVERDUE,
        ])

    def issued(self):
        return self.by_status(InvoiceStatus.ISSUED)

    def paid(self):
        return self.by_status(InvoiceStatus.PAID)

    def fully_paid(self):
        """Invoices whose confirmed payments, less refunds paid out, cover
        the amount. The same test as payment_gate.net_paid, in one query."""
        from finance.models import Payment, Refund, RefundStatus

        def total(rows, invoice_field):
            sums = (
                rows.filter(is_deleted=False, **{invoice_field: OuterRef("pk")})
                .order_by().values(invoice_field).annotate(total=Sum("amount")).values("total")
            )
            return Coalesce(Subquery(sums), Decimal("0"), output_field=DecimalField())

        return self.exclude(status=InvoiceStatus.CANCELLED).annotate(
            _paid=total(Payment.objects.filter(confirmed_at__isnull=False), "invoice"),
            _refunded=total(Refund.objects.filter(status=RefundStatus.PROCESSED), "payment__invoice"),
        ).filter(_paid__gte=F("amount") + F("_refunded"))

    def overdue(self):
        return self.by_status(InvoiceStatus.OVERDUE)

    def covering_date(self, when):
        """Invoices whose [period_start, period_end] includes `when`.

        `when` may be a date or a datetime — we use the date portion.
        This is the query that powers the payment-confirmation gate in
        programs.services.airtime_slot_service."""
        day = when.date() if hasattr(when, "date") else when
        return self.filter(period_start__lte=day, period_end__gte=day)

    def search(self, term):
        if not term:
            return self
        return self.filter(
            Q(reference_number__icontains=term)
            | Q(description__icontains=term)
            | Q(client__company_name__icontains=term)
            | Q(client__first_name__icontains=term)
            | Q(client__last_name__icontains=term)
        )