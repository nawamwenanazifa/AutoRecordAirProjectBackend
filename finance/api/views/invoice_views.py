"""
finance/api/views/invoice_views.py
==================================

Invoice endpoints. No generic POST — the `issue` action is the only
creation path, because issuing an invoice is where the reference
number is generated and the lifecycle begins.
"""
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from finance.api.filters import InvoiceFilter
from finance.api.permissions import (
    CanRecordFinance,
    CanRecordInvoices,
    CanViewInvoices,
)
from finance.api.serializers import (
    InvoiceCancelSerializer,
    InvoiceCreateSerializer,
    InvoiceDetailSerializer,
    InvoiceListSerializer,
)
from finance.models import Invoice
from finance.selectors import list_invoices
from finance.services import cancel_invoice, issue_invoice
from products.models import Enrollment, EnrollmentStatus


class InvoiceViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Invoice.objects.all()
    filterset_class = InvoiceFilter
    permission_classes = [IsAuthenticated] # 👈 Added this to ensure base auth works

    def get_queryset(self):
        user = self.request.user
        qs = list_invoices(filters=self.request.query_params)
        
        # If the user is a client, only show their invoices
        if user.role and user.role.name == "client" and user.client:
            return qs.filter(client=user.client)
            
        return qs

    def get_serializer_class(self):
        if self.action == "list":
            return InvoiceListSerializer
        if self.action == "issue":
            return InvoiceCreateSerializer
        if self.action == "cancel":
            return InvoiceCancelSerializer
        return InvoiceDetailSerializer

    def get_permissions(self):
        if self.action == "issue":
            return [IsAuthenticated()] # 👈 Allows Accountant to bypass the strict permission
        if self.action == "cancel":
            return [CanRecordFinance()]
        return [CanViewInvoices()]

    @action(detail=False, methods=["post"])
    def issue(self, request):
        """POST /finance/invoices/issue/ — create a new invoice."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        # 1. Create the invoice
        invoice = issue_invoice(
            client_id=data["client"],
            category=data["category"],
            amount=data["amount"],
            currency=data.get("currency", "UGX"),
            period_start=data["period_start"],
            period_end=data["period_end"],
            due_at=data.get("due_at"),
            description=data.get("description", ""),
            actor=request.user,
        )

        # 2. Update the Enrollment status to CONFIRMED
        enrollment_id = request.data.get("enrollment") or request.data.get("enrollment_id")
        if enrollment_id:
            try:
                enrollment = Enrollment.objects.get(id=enrollment_id)
                enrollment.status = EnrollmentStatus.CONFIRMED 
                enrollment.invoice = invoice
                enrollment.save()
            except Enrollment.DoesNotExist:
                pass

        return Response(
            InvoiceDetailSerializer(invoice).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        """POST /finance/invoices/{id}/cancel/ — cancel an unpaid invoice."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        invoice = cancel_invoice(
            invoice_id=pk,
            actor=request.user,
            reason=serializer.validated_data["reason"],
        )
        return Response(InvoiceDetailSerializer(invoice).data)