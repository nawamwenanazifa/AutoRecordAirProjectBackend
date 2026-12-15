from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from finance.models import Refund, RefundStatus
from finance.api.serializers.refund_serializers import RefundSerializer


class RefundViewSet(viewsets.ModelViewSet):
    queryset = Refund.objects.all().order_by("-created_at")
    serializer_class = RefundSerializer
    permission_classes = [IsAuthenticated]

    def perform_create(self, serializer):
        serializer.save(requested_by=self.request.user, status=RefundStatus.PENDING)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        refund = self.get_object()
        if refund.requested_by == request.user:
            return Response({"error": "You cannot approve your own refund."}, status=status.HTTP_403_FORBIDDEN)
            
        refund.status = RefundStatus.APPROVED
        refund.approved_by = request.user
        refund.manager_notes = request.data.get("notes", "")
        refund.save()
        return Response(RefundSerializer(refund).data)

    @action(detail=True, methods=["post"])
    def decline(self, request, pk=None):
        refund = self.get_object()
        refund.status = RefundStatus.DECLINED
        refund.approved_by = request.user
        refund.manager_notes = request.data.get("notes", "")
        refund.save()
        return Response(RefundSerializer(refund).data)

    @action(detail=True, methods=["post"])
    def authorize(self, request, pk=None):
        refund = self.get_object()
        refund.status = RefundStatus.AUTHORIZED
        refund.authorized_by = request.user
        refund.director_notes = request.data.get("notes", "")
        refund.save()
        return Response(RefundSerializer(refund).data)

    @action(detail=True, methods=["post"])
    def process(self, request, pk=None):
        refund = self.get_object()
        refund.status = RefundStatus.PROCESSED
        refund.processed_by = request.user
        refund.save()
        return Response(RefundSerializer(refund).data)