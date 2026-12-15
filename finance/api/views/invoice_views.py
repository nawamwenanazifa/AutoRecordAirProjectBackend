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
from products.models import Enrollment


class InvoiceViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Invoice.objects.all()
    filterset_class = InvoiceFilter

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
            return [CanRecordInvoices()]
        if self.action == "cancel":
            return [CanRecordFinance()]
        return [CanViewInvoices()]

    @action(detail=False, methods=["post"])
    def issue(self, request):
        """POST /finance/invoices/issue/ — create a new invoice."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        enrollment_id = data.get("enrollment") or request.data.get("enrollment_id")
        enrollment = Enrollment.objects.select_related("product").filter(id=enrollment_id).first() if enrollment_id else None
        program_id = data.get("program") or (enrollment.product.program_id if enrollment and enrollment.product else None)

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
            program_id=program_id,
        )

        # 2. Link the invoice to the enrollment. The enrollment's status is
        # NOT changed here: confirming it is the accountant's separate
        # maker-checker step (/products/enrollments/{id}/confirm/).
        if enrollment is not None:
            enrollment.invoice = invoice
            enrollment.save(update_fields=["invoice", "updated_at"])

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