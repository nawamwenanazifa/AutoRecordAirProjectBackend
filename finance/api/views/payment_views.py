"""
finance/api/views/payment_views.py
==================================

Payment endpoints. This is the workflow that unlocks §2.E's airtime
gate: confirming a payment against an invoice makes the client's
scheduled airtime eligible to be booked.
"""
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from core.utils.pdf_generator import generate_payment_receipt_pdf
from finance.api.filters import PaymentFilter
from finance.api.permissions import (
    CanConfirmPayment,
    CanRecordAnyPayment,
    CanSendClientSms,
    CanViewFinance,
    CanViewInvoices,
    assert_can_record_method,
)
from finance.api.serializers import (
    PaymentCreateSerializer,
    PaymentDetailSerializer,
    PaymentListSerializer,
    PaymentRejectSerializer,
)
from finance.models import Payment
from finance.selectors import list_payments
from finance.services import confirm_payment, record_payment, reject_payment


class PaymentViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Payment.objects.all()
    filterset_class = PaymentFilter

    def get_queryset(self):
        return list_payments(filters=self.request.query_params)

    def get_serializer_class(self):
        if self.action == "list":
            return PaymentListSerializer
        if self.action == "record":
            return PaymentCreateSerializer
        if self.action == "reject":
            return PaymentRejectSerializer
        return PaymentDetailSerializer

    def get_permissions(self):
        if self.action == "record":
            # Front desk: cash only. Other methods: accountant's desk.
            return [CanRecordAnyPayment()]
        if self.action == "send_sms":
            return [CanSendClientSms()]
        if self.action in {"confirm", "reject"}:
            return [CanConfirmPayment()]
        if self.action in {"receipts", "download_receipt"}:
            # The front desk hands receipts to clients.
            return [CanViewInvoices()]
        return [CanViewFinance()]

    @action(detail=False, methods=["post"])
    def record(self, request):
        """POST /finance/payments/record/ — log an unconfirmed payment."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        assert_can_record_method(request.user, data["method"])

        payment = record_payment(
            invoice_id=data["invoice"],
            amount=data["amount"],
            method=data["method"],
            received_at=data["received_at"],
            actor=request.user,
            reference_number=data.get("reference_number", ""),
            notes=data.get("notes", ""),
        )
        return Response(
            PaymentDetailSerializer(payment).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"])
    def confirm(self, request, pk=None):
        """POST /finance/payments/{id}/confirm/ — Finance signs off."""
        payment = confirm_payment(payment_id=pk, actor=request.user)
        return Response(PaymentDetailSerializer(payment).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        """POST /finance/payments/{id}/reject/ — soft-delete unconfirmed payment."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payment = reject_payment(
            payment_id=pk,
            actor=request.user,
            reason=serializer.validated_data.get("reason", ""),
        )
        return Response(PaymentDetailSerializer(payment).data)

    @action(detail=True, methods=["post"])
    def send_sms(self, request, pk=None):
        """POST /finance/payments/{id}/send_sms/ — text the client again.

        Sends the official receipt once the payment is confirmed, the
        proof-of-payment message before that.
        """
        from sms.services import notify_payment_receipt, notify_payment_received

        payment = self.get_object()
        if payment.confirmed_at:
            notify_payment_receipt(payment, actor=request.user)
        else:
            notify_payment_received(payment, actor=request.user)
        return Response(PaymentDetailSerializer(payment).data)

    @action(detail=True, methods=["get"])
    def download_receipt(self, request, pk=None):
        """GET /finance/payments/{id}/download_receipt/ — generate PDF."""
        payment = self.get_object()
        return generate_payment_receipt_pdf(payment)

    @action(detail=False, methods=["get"])
    def receipts(self, request):
        """GET /finance/payments/receipts/ — List all payments with receipts."""
        receipts = (
            Payment.objects.filter(is_deleted=False, confirmed_at__isnull=False)
            .select_related("invoice", "invoice__client")
            .order_by("-confirmed_at")
        )
        page = self.paginate_queryset(receipts)
        if page is not None:
            return self.get_paginated_response(PaymentListSerializer(page, many=True).data)
        return Response(PaymentListSerializer(receipts, many=True).data)
