"""Read-only cashier dashboard counters and daily series."""
from datetime import timedelta

from django.db.models import Count, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView


def _alive(qs):
    if any(f.name == "is_deleted" for f in qs.model._meta.get_fields()):
        return qs.filter(is_deleted=False)
    return qs


class CashierStatsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        from finance.models import Invoice, Payment, PurchaseOrder, PurchaseOrderStatus
        from requisitions.models import Requisition
        from requisitions.constants import RequisitionStatus
        from products.models import Enrollment
        from programs.models import AirtimeSlot

        try:
            days = int(request.query_params.get("days", 7))
        except (TypeError, ValueError):
            days = 7
        if days not in (1, 7, 30):
            days = 7

        today = timezone.localdate()
        start_date = today - timedelta(days=days - 1)
        start = timezone.make_aware(timezone.datetime.combine(start_date, timezone.datetime.min.time()))
        end = timezone.make_aware(timezone.datetime.combine(today + timedelta(days=1), timezone.datetime.min.time()))

        enrolled_qs = _alive(Enrollment.objects.all()).exclude(status="cancelled")
        invoice_qs = _alive(Invoice.objects.all()).exclude(status__in=["draft", "cancelled"])
        confirmed = _alive(Payment.objects.all()).filter(confirmed_at__isnull=False, received_at__gte=start, received_at__lt=end)
        payment_groups = list(confirmed.annotate(day=TruncDate("received_at")).values("day").annotate(total=Sum("amount"), count=Count("id")))
        payment_days = {row["day"]: row for row in payment_groups}
        enrollment_groups = list(enrolled_qs.filter(created_at__gte=start, created_at__lt=end).annotate(day=TruncDate("created_at")).values("day").annotate(count=Count("id")))
        enrollment_days = {row["day"]: row["count"] for row in enrollment_groups}
        series_dates = [start_date + timedelta(days=i) for i in range(days)]
        payment_by_day = [{"date": day.isoformat(), "value": float(payment_days.get(day, {}).get("total") or 0)} for day in series_dates]
        counts_by_day = [{"date": day.isoformat(), "value": enrollment_days.get(day, 0)} for day in series_dates]
        methods = confirmed.values("method").annotate(total=Sum("amount"), count=Count("id")).order_by("method")
        slots = _alive(AirtimeSlot.objects.all())
        role = getattr(getattr(request.user, "role", None), "name", "" )
        extended_roles = {"accountant", "finance", "admin", "director", "station_manager"}
        data = {
            "clients_enrolled": enrolled_qs.filter(created_at__gte=start, created_at__lt=end).values("client").distinct().count(),
            "clients_with_invoices": invoice_qs.filter(created_at__gte=start, created_at__lt=end).values("client").distinct().count(),
            "clients_paid": confirmed.filter(invoice__created_at__gte=start, invoice__created_at__lt=end).values("invoice__client").distinct().count(),
            "programs_scheduled": slots.filter(scheduled_start__gte=start, scheduled_start__lt=end).values("program").distinct().count(),
            "products_under_scheduling": PurchaseOrder.objects.filter(status=PurchaseOrderStatus.READY, created_at__gte=start, created_at__lt=end).count(),
            "products_scheduled": slots.filter(scheduled_start__gte=start, scheduled_start__lt=end).count(),
            "products_played": slots.filter(completion_logged_at__gte=start, completion_logged_at__lt=end).count(),
            "revenue_total": float(confirmed.aggregate(total=Sum("amount"))["total"] or 0),
            "revenue_per_day": payment_by_day,
            "payments_per_day": [{"date": d.isoformat(), "value": payment_days.get(d, {}).get("count", 0)} for d in series_dates],
            "enrollments_per_day": counts_by_day,
            "payments_by_method": list(methods),
            "scheduling_pipeline": {
                "under_scheduling": PurchaseOrder.objects.filter(status=PurchaseOrderStatus.READY).count(),
                "scheduled": slots.count(),
                "aired": slots.filter(completion_logged_at__isnull=False).count(),
            },
            "days": days,
        }
        if role in extended_roles:
            live_invoices = invoice_qs.exclude(status__in=["draft", "cancelled"])
            confirmed_all = _alive(Payment.objects.all()).filter(confirmed_at__isnull=False)
            invoice_total = live_invoices.aggregate(total=Sum("amount"))["total"] or 0
            paid_total = confirmed_all.filter(invoice__in=live_invoices).aggregate(total=Sum("amount"))["total"] or 0
            data.update({
                "payments_pending_confirmation": _alive(Payment.objects.all()).filter(confirmed_at__isnull=True).count(),
                "outstanding_balance": float(invoice_total - paid_total),
                "purchase_orders_waiting": _alive(PurchaseOrder.objects.all()).filter(status__in=[PurchaseOrderStatus.PENDING, PurchaseOrderStatus.AUTHORIZED]).count(),
                "requisitions_waiting": _alive(Requisition.objects.all()).filter(status__in=[RequisitionStatus.SUBMITTED, RequisitionStatus.UNDER_FINANCE_REVIEW]).count(),
            })
        return Response(data)
