from datetime import timedelta
from decimal import Decimal

from django.db.models import Sum
from django.db.models.functions import Coalesce
from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from clients.models import Client
from finance.models import Invoice, Payment
from products.models import Enrollment, Product
from finance.models import PurchaseOrder
from programs.models import AirtimeSlot, Program


class CashierStatsView(APIView):
    permission_classes = [IsAuthenticated]
    allowed_roles = {"reception", "admin", "director", "station_manager"}

    def get(self, request):
        role = getattr(getattr(request.user, "role", None), "name", None)
        if not (request.user.is_superuser or role in self.allowed_roles):
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied()

        period = request.query_params.get("period", "all")
        today = timezone.localdate()
        if period == "today":
            start = today
        elif period == "week":
            start = today - timedelta(days=today.weekday())
        elif period == "month":
            start = today.replace(day=1)
        elif period == "all":
            start = None
        else:
            from rest_framework.exceptions import ValidationError
            raise ValidationError({"period": "Use today, week, month, or all."})

        def created(qs):
            return qs.filter(created_at__date__gte=start) if start else qs

        invoices = Invoice.objects.exclude(status__in=["draft", "cancelled"])
        if start:
            invoices = invoices.filter(created_at__date__gte=start)
        invoices = invoices.annotate(confirmed_total=Coalesce(
            Sum("payments__amount", filter=__import__("django").db.models.Q(payments__confirmed_at__isnull=False, payments__is_deleted=False)),
            Decimal("0"),
        ))
        return Response({
            "period": period,
            "clients_enrolled": created(Enrollment.objects).values("client_id").distinct().count(),
            "clients_unpaid": invoices.filter(confirmed_total__lt=__import__("django").db.models.F("amount")).values("client_id").distinct().count(),
            "clients_paid": invoices.filter(confirmed_total__gte=__import__("django").db.models.F("amount")).values("client_id").distinct().count(),
            "programs_scheduled": (AirtimeSlot.objects.filter(scheduled_start__date__gte=start) if start else AirtimeSlot.objects.all()).values("program_id").distinct().count(),
            "products_under_scheduling": created(PurchaseOrder.objects.filter(status="ready", items__product__isnull=False).exclude(items__product__enrollments__client__airtime_slots__program_id=__import__("django").db.models.F("program_id")) ).values("items__product_id").distinct().count(),
            "products_scheduled": (Product.objects.filter(enrollments__client__airtime_slots__completion_logged_at__isnull=True, enrollments__client__airtime_slots__scheduled_start__date__gte=start) if start else Product.objects.filter(enrollments__client__airtime_slots__completion_logged_at__isnull=True)).values("id").distinct().count(),
            "products_played": (Product.objects.filter(enrollments__client__airtime_slots__completion_logged_at__isnull=False, enrollments__client__airtime_slots__completion_logged_at__date__gte=start) if start else Product.objects.filter(enrollments__client__airtime_slots__completion_logged_at__isnull=False)).values("id").distinct().count(),
        })
