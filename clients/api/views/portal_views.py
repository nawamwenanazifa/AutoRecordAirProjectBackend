"""clients/api/views/portal_views.py - the client portal: a client's own
invoices, payments and receipts. Read-only.

    GET /portal/summary/                 billed, paid, awaiting, balance
    GET /portal/invoices/                their invoices
    GET /portal/payments/                their payment history
    GET /portal/payments/{id}/receipt/   PDF receipt of a confirmed payment
"""
from django_filters import rest_framework as filters
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from clients.api.permissions import IsPortalClient
from clients.api.serializers.portal_serializers import PortalInvoiceSerializer, PortalPaymentSerializer
from clients.selectors.portal import portal_client, portal_invoices, portal_payments, portal_summary
from core.constants.choices import PaymentMethod
from core.exceptions import ConflictError
from core.utils.pdf_generator import generate_payment_receipt_pdf
from finance.constants import InvoiceStatus
from finance.models import Invoice, Payment


class PortalPaymentFilter(filters.FilterSet):
    invoice = filters.UUIDFilter(field_name="invoice_id")
    method = filters.ChoiceFilter(choices=PaymentMethod.choices)
    confirmed = filters.BooleanFilter(field_name="confirmed_at", lookup_expr="isnull", exclude=True)
    date_from = filters.DateFilter(field_name="received_at", lookup_expr="date__gte")
    date_to = filters.DateFilter(field_name="received_at", lookup_expr="date__lte")

    class Meta:
        model = Payment
        fields = ["invoice", "method", "confirmed", "date_from", "date_to"]


class PortalInvoiceFilter(filters.FilterSet):
    unpaid = filters.BooleanFilter(method="filter_unpaid")

    class Meta:
        model = Invoice
        fields = ["status", "unpaid"]

    def filter_unpaid(self, queryset, name, value):
        open_statuses = [InvoiceStatus.ISSUED, InvoiceStatus.PARTIAL, InvoiceStatus.OVERDUE]
        return queryset.filter(status__in=open_statuses) if value else queryset.exclude(status__in=open_statuses)


class PortalSummaryView(APIView):
    permission_classes = [IsPortalClient]

    def get(self, request):
        client = portal_client(request.user)
        return Response({
            "client": {"display_name": client.display_name, "client_code": client.client_code},
            "totals": portal_summary(client),
        })


class PortalInvoiceViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsPortalClient]
    serializer_class = PortalInvoiceSerializer
    filterset_class = PortalInvoiceFilter
    search_fields = ["reference_number", "description"]

    def get_queryset(self):
        return portal_invoices(portal_client(self.request.user))


class PortalPaymentViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsPortalClient]
    serializer_class = PortalPaymentSerializer
    filterset_class = PortalPaymentFilter
    search_fields = ["receipt_number", "reference_number", "invoice__reference_number"]

    def get_queryset(self):
        return portal_payments(portal_client(self.request.user))

    @action(detail=True, methods=["get"])
    def receipt(self, request, pk=None):
        payment = self.get_object()
        if not payment.is_confirmed:
            raise ConflictError(
                message="The receipt is ready once the station has confirmed this payment.",
                code="PAYMENT_NOT_CONFIRMED",
            )
        return generate_payment_receipt_pdf(payment)
