"""finance/querysets/payment_qs.py — query helpers for Payment."""
from core.models import SoftDeleteQuerySet


class PaymentQuerySet(SoftDeleteQuerySet):

    def for_invoice(self, invoice_id):
        return self.filter(invoice_id=invoice_id)

    def for_client(self, client_id):
        return self.filter(invoice__client_id=client_id)

    def confirmed(self):
        return self.filter(confirmed_at__isnull=False)

    def unconfirmed(self):
        return self.filter(confirmed_at__isnull=True)

    def by_method(self, method):
        return self.filter(method=method)