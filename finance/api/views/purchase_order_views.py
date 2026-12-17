from django.conf import settings
from django.db import transaction
from core.validators.uploads import check_upload
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.services.audit import record_audit_log
from finance.api.permissions import (
    CanAuthorizeFinance,
    CanRecordFinance,
    CanCreatePurchaseOrder,
    CanViewInvoices,
)
from finance.api.serializers.purchase_order_serializers import PurchaseOrderSerializer
from finance.models import PurchaseOrder, PurchaseOrderStatus

# Which statuses each action may start from. Anything else is refused,
# so a PO cannot jump straight to "ready" or be authorized twice.
_ALLOWED_FROM = {
    "approve_cash": {PurchaseOrderStatus.PENDING},
    "generate_invoice": {PurchaseOrderStatus.PENDING},
    "authorize": {PurchaseOrderStatus.INVOICED},
    "receive_payment": {PurchaseOrderStatus.AUTHORIZED, PurchaseOrderStatus.CASH_APPROVED},
    "reject": {
        PurchaseOrderStatus.PENDING,
        PurchaseOrderStatus.CASH_APPROVED,
        PurchaseOrderStatus.INVOICED,
        PurchaseOrderStatus.AUTHORIZED,
    },
}


class PurchaseOrderViewSet(viewsets.ModelViewSet):
    queryset = PurchaseOrder.objects.select_related("client", "program", "created_by").prefetch_related(
        "items__product", "items__program"
    ).all().order_by("-created_at")
    serializer_class = PurchaseOrderSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_permissions(self):
        if self.action in {"list", "retrieve"}:
            return [CanViewInvoices()]
        if self.action in {"create", "partial_update"}:
            return [CanCreatePurchaseOrder()]
        if self.action == "authorize":
            return [CanAuthorizeFinance()]
        return [CanRecordFinance()]

    def _transition(self, request, pk, action_name, new_status, **changes):
        with transaction.atomic():
            po = PurchaseOrder.objects.select_for_update().filter(pk=pk).first()
            if po is None:
                return Response({"error": "Purchase order not found."}, status=status.HTTP_404_NOT_FOUND)
            if po.status not in _ALLOWED_FROM[action_name]:
                return Response(
                    {"error": f"Cannot {action_name.replace('_', ' ')} a purchase order that is '{po.get_status_display()}'."},
                    status=status.HTTP_409_CONFLICT,
                )
            previous = po.status
            po.status = new_status
            for field, value in changes.items():
                setattr(po, field, value)
            if "supporting_document" in request.FILES:
                check_upload(request.FILES["supporting_document"])
                po.supporting_document = request.FILES["supporting_document"]
            po.updated_by = request.user
            po.save()
            record_audit_log(
                actor=request.user,
                action=f"purchase_order.{action_name}",
                entity="finance.PurchaseOrder",
                entity_id=po.pk,
                extra={"previous_status": previous, "new_status": new_status,
                       "notes": request.data.get("notes") or request.data.get("reason", "")},
            )
        return Response(PurchaseOrderSerializer(po, context={"request": request}).data)

    def perform_create(self, serializer):
        po = serializer.save(created_by=self.request.user, updated_by=self.request.user)
        record_audit_log(
            actor=self.request.user, action="purchase_order.created",
            entity="finance.PurchaseOrder", entity_id=po.pk,
            extra={"amount": po.amount, "client_id": po.client_id},
        )

    def partial_update(self, request, *args, **kwargs):
        po = self.get_object()
        if po.status != PurchaseOrderStatus.PENDING:
            return Response(
                {"error": "Only a pending purchase order can be edited."},
                status=status.HTTP_409_CONFLICT,
            )
        return super().partial_update(request, *args, **kwargs)

    @action(detail=True, methods=["post"])
    def approve_cash(self, request, pk=None):
        """Accountant approves for immediate cash payment."""
        return self._transition(
            request, pk, "approve_cash", PurchaseOrderStatus.CASH_APPROVED,
            payment_method="Cash", accountant_notes=request.data.get("notes", ""),
        )

    @action(detail=True, methods=["post"])
    def generate_invoice(self, request, pk=None):
        """Accountant generates an invoice, moving it to Authorization."""
        return self._transition(
            request, pk, "generate_invoice", PurchaseOrderStatus.INVOICED,
            payment_method="Invoicing", accountant_notes=request.data.get("notes", ""),
        )

    @action(detail=True, methods=["post"])
    def authorize(self, request, pk=None):
        """Finance Manager, Station Manager or Director authorizes the invoice."""
        slugs = getattr(request.user, "active_role_slugs", frozenset())
        return self._transition(
            request, pk, "authorize", PurchaseOrderStatus.AUTHORIZED,
            manager_authorized=True,
            director_authorized=("director" in slugs) or request.user.is_superuser,
        )

    @action(detail=True, methods=["post"])
    def receive_payment(self, request, pk=None):
        """Accountant confirms money has been received."""
        return self._transition(
            request, pk, "receive_payment", PurchaseOrderStatus.READY,
            payment_reference=request.data.get("payment_reference", "") or "",
        )

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        """Reject the purchase order at any stage before it is ready."""
        reason = (request.data.get("reason") or "").strip()
        if not reason:
            return Response({"error": "A reason is required."}, status=status.HTTP_400_BAD_REQUEST)
        return self._transition(
            request, pk, "reject", PurchaseOrderStatus.REJECTED, accountant_notes=reason,
        )


class StationInfoView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({"name": settings.STATION_NAME, "address": settings.STATION_ADDRESS,
                         "phones": settings.STATION_PHONES, "emails": settings.STATION_EMAILS,
                         "website": settings.STATION_WEBSITE})
