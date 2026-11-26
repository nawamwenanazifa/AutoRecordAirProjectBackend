from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView
from django.conf import settings
from finance.models import PurchaseOrder, PurchaseOrderStatus
from finance.api.serializers.purchase_order_serializers import PurchaseOrderSerializer

class PurchaseOrderViewSet(viewsets.ModelViewSet):
    queryset = PurchaseOrder.objects.select_related("client", "program", "created_by").prefetch_related(
        "items__product", "items__program"
    ).all().order_by("-created_at")
    serializer_class = PurchaseOrderSerializer
    permission_classes = [IsAuthenticated]


    @action(detail=True, methods=["post"])
    def approve_cash(self, request, pk=None):
        """Accountant approves for immediate cash payment."""
        po = self.get_object()
        po.status = PurchaseOrderStatus.CASH_APPROVED
        po.payment_method = "Cash"
        po.accountant_notes = request.data.get("notes", "")
        if "supporting_document" in request.FILES:
            po.supporting_document = request.FILES["supporting_document"]
        po.save()
        return Response(PurchaseOrderSerializer(po).data)

    @action(detail=True, methods=["post"])
    def generate_invoice(self, request, pk=None):
        """Accountant generates an invoice, moving it to Authorization."""
        po = self.get_object()
        po.status = PurchaseOrderStatus.INVOICED
        po.payment_method = "Invoicing"
        po.accountant_notes = request.data.get("notes", "")
        if "supporting_document" in request.FILES:
            po.supporting_document = request.FILES["supporting_document"]
        po.save()
        return Response(PurchaseOrderSerializer(po).data)

    @action(detail=True, methods=["post"])
    def authorize(self, request, pk=None):
        """Director or Manager authorizes the invoice."""
        po = self.get_object()
        po.status = PurchaseOrderStatus.AUTHORIZED
        po.manager_authorized = True # Logic could check user role here
        po.director_authorized = True
        po.save()
        return Response(PurchaseOrderSerializer(po).data)

    @action(detail=True, methods=["post"])
    def receive_payment(self, request, pk=None):
        """Accountant confirms money has been received."""
        po = self.get_object()
        po.status = PurchaseOrderStatus.READY
        po.save()
        return Response(PurchaseOrderSerializer(po).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        """Reject the purchase order at any stage."""
        po = self.get_object()
        po.status = PurchaseOrderStatus.REJECTED
        po.accountant_notes = request.data.get("reason", "")
        po.save()
        return Response(PurchaseOrderSerializer(po).data)


class StationInfoView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({"name": settings.STATION_NAME, "address": settings.STATION_ADDRESS,
                         "phones": settings.STATION_PHONES, "emails": settings.STATION_EMAILS,
                         "website": settings.STATION_WEBSITE})
