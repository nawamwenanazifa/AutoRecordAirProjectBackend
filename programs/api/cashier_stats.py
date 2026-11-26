"""programs/api/cashier_stats.py - read-only counters for the cashier dashboard."""
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView


def _alive(qs):
    """Hide soft-deleted rows when the model has an is_deleted field."""
    if any(f.name == "is_deleted" for f in qs.model._meta.get_fields()):
        return qs.filter(is_deleted=False)
    return qs


class CashierStatsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # Imported here to avoid circular imports at URL load time.
        from finance.models import Invoice, Payment, PurchaseOrder, PurchaseOrderStatus
        from products.models import Enrollment
        from programs.models import AirtimeSlot

        enrolled = (
            _alive(Enrollment.objects.all())
            .exclude(status="cancelled")
            .values("client").distinct().count()
        )
        with_invoices = (
            _alive(Invoice.objects.all())
            .exclude(status__in=["draft", "cancelled"])
            .values("client").distinct().count()
        )
        paid = (
            _alive(Payment.objects.all())
            .filter(confirmed_at__isnull=False)
            .values("invoice__client").distinct().count()
        )
        slots = _alive(AirtimeSlot.objects.all())

        return Response({
            "clients_enrolled": enrolled,
            "clients_with_invoices": with_invoices,
            "clients_paid": paid,
            "programs_scheduled": slots.values("program").distinct().count(),
            "products_under_scheduling": PurchaseOrder.objects.filter(
                status=PurchaseOrderStatus.READY
            ).count(),
            "products_scheduled": slots.count(),
            "products_played": slots.filter(completion_logged_at__isnull=False).count(),
        })