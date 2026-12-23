"""GET /api/v1/outbox/messages/          every email and SMS sent (newest first)
GET /api/v1/outbox/messages/{id}/
POST /api/v1/outbox/messages/{id}/resend/
GET /api/v1/outbox/messages/status/   which SMS provider and email are set up
"""
from django.db.models import Q
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from core.exceptions import ValidationError
from core.permissions import Capability
from outbox.api.serializers import OutboundMessageSerializer, delivery_status
from outbox.constants import Purpose
from outbox.models import OutboundMessage
from outbox.services import resend

CanViewOutbox = Capability("system.view_outbox")


class OutboundMessageViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = OutboundMessageSerializer

    def get_permissions(self):
        return [CanViewOutbox()]

    def get_queryset(self):
        qs = OutboundMessage.objects.select_related("client", "recipient_user").order_by("-created_at")
        p = self.request.query_params
        for field in ("channel", "status", "purpose", "entity", "entity_id", "client"):
            if p.get(field):
                qs = qs.filter(**{field: p[field]})
        search = (p.get("search") or "").strip()
        if search:
            qs = qs.filter(Q(to__icontains=search) | Q(subject__icontains=search) | Q(body__icontains=search))
        return qs

    @action(detail=True, methods=["post"])
    def resend(self, request, pk=None):
        original = self.get_object()
        if original.purpose == Purpose.ACCESS_CODE:
            raise ValidationError(message="A sign-in code cannot be sent again. The client can ask for a new one.",
                                  code="CODE_NOT_RESENDABLE")
        msg = resend(original, actor=request.user)
        return Response(OutboundMessageSerializer(msg).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["get"])
    def status(self, request):
        return Response(delivery_status())
