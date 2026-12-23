from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from core.services.audit import record_audit_log
from finance.api.permissions import (
    CanApproveRefund,
    CanAuthorizeRefund,
    CanProcessRefund,
    CanRecordFinance,
    CanViewFinance,
)
from finance.api.serializers.refund_serializers import RefundSerializer
from finance.models import Refund, RefundStatus

# Refund chain: Finance raises → Station Manager approves → Director
# authorizes → Accountant pays out. Each step only from its predecessor.
_STEPS = {
    "approve": (RefundStatus.PENDING, RefundStatus.APPROVED, "approved_by", "manager_notes"),
    "decline": (None, RefundStatus.DECLINED, "approved_by", "manager_notes"),
    "authorize": (RefundStatus.APPROVED, RefundStatus.AUTHORIZED, "authorized_by", "director_notes"),
    "process": (RefundStatus.AUTHORIZED, RefundStatus.PROCESSED, "processed_by", None),
}
_DECLINABLE = {RefundStatus.PENDING, RefundStatus.APPROVED}


def _stop_unpaid_airings(refund, *, actor):
    """Money paid back no longer pays for airtime (§7 "Ensure no unpaid
    program airs"), so the airings it covered come off air at once."""
    from clients.models import Client
    from finance.services.payment_gate import airings_unpaid_after_refund
    from programs.services.airtime_slot_service import take_airings_off_air

    invoice = refund.payment.invoice
    # Locked, so no booking uses the money while it is being paid back.
    Client.objects.select_for_update().filter(pk=invoice.client_id).first()
    take_airings_off_air(
        slot_ids=airings_unpaid_after_refund(invoice), actor=actor,
        reason=f"Payment on invoice {invoice.reference_number} was refunded.",
    )


class RefundViewSet(viewsets.ModelViewSet):
    queryset = Refund.objects.select_related("payment", "payment__invoice", "requested_by").order_by("-created_at")
    serializer_class = RefundSerializer
    http_method_names = ["get", "post", "head", "options"]

    def get_permissions(self):
        if self.action in {"approve", "decline"}:
            return [CanApproveRefund()]
        if self.action == "authorize":
            return [CanAuthorizeRefund()]
        if self.action == "process":
            return [CanProcessRefund()]
        if self.action == "create":
            return [CanRecordFinance()]
        return [CanViewFinance()]

    def perform_create(self, serializer):
        payment = serializer.validated_data["payment"]
        amount = serializer.validated_data["amount"]
        if payment.confirmed_at is None:
            raise serializers.ValidationError({"payment": "Only a confirmed payment can be refunded."})
        if amount <= 0:
            raise serializers.ValidationError({"amount": "Amount must be greater than zero."})
        already = (
            Refund.objects.filter(payment=payment, is_deleted=False)
            .exclude(status=RefundStatus.DECLINED)
            .aggregate(total=Sum("amount"))["total"] or Decimal("0")
        )
        if already + amount > payment.amount:
            raise serializers.ValidationError(
                {"amount": f"Refunds would exceed the payment ({payment.amount}); {already} already refunded or pending."}
            )
        refund = serializer.save(requested_by=self.request.user, status=RefundStatus.PENDING)
        record_audit_log(
            actor=self.request.user, action="refund.requested", entity="finance.Refund",
            entity_id=refund.pk, extra={"payment_id": payment.pk, "amount": amount},
        )

    def _step(self, request, pk, name):
        expected, new_status, actor_field, notes_field = _STEPS[name]
        with transaction.atomic():
            refund = Refund.objects.select_for_update().filter(pk=pk, is_deleted=False).first()
            if refund is None:
                return Response({"error": "Refund not found."}, status=status.HTTP_404_NOT_FOUND)
            allowed = _DECLINABLE if expected is None else {expected}
            if refund.status not in allowed:
                return Response(
                    {"error": f"Cannot {name} a refund that is '{refund.get_status_display()}'."},
                    status=status.HTTP_409_CONFLICT,
                )
            if refund.requested_by_id == request.user.pk:
                return Response(
                    {"error": "You cannot act on a refund you requested."},
                    status=status.HTTP_403_FORBIDDEN,
                )
            previous = refund.status
            refund.status = new_status
            setattr(refund, actor_field, request.user)
            notes = request.data.get("notes", "")
            if notes_field:
                setattr(refund, notes_field, notes)
            refund.updated_by = request.user
            refund.save()
            record_audit_log(
                actor=request.user, action=f"refund.{name}", entity="finance.Refund",
                entity_id=refund.pk,
                extra={"previous_status": previous, "new_status": new_status, "notes": notes},
            )
            if name == "process":
                _stop_unpaid_airings(refund, actor=request.user)
        return Response(RefundSerializer(refund).data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        return self._step(request, pk, "approve")

    @action(detail=True, methods=["post"])
    def decline(self, request, pk=None):
        return self._step(request, pk, "decline")

    @action(detail=True, methods=["post"])
    def authorize(self, request, pk=None):
        return self._step(request, pk, "authorize")

    @action(detail=True, methods=["post"])
    def process(self, request, pk=None):
        return self._step(request, pk, "process")
