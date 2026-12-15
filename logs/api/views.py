from django.utils.dateparse import parse_date
from rest_framework import viewsets

from core.constants.roles.role_groups import AUDIT_VIEWERS, MANAGEMENT
from core.models import AuditLog
from core.permissions import RoleRequired
from logs.api.serializers import (
    AuditLogSerializer,
    BroadcastLogSerializer,
    StaffActivityLogSerializer,
)
from logs.models import BroadcastLog, StaffActivityLog


class BroadcastLogViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Read-only endpoint for Jazlah Soho broadcast logs.
    Logs are populated by the Jazlah Soho sync service.
    """
    queryset = BroadcastLog.objects.all()
    serializer_class = BroadcastLogSerializer
    permission_classes = [RoleRequired(MANAGEMENT)]
    filterset_fields = ["program_name"]
    search_fields = ["program_name"]
    ordering_fields = ["air_date", "duration_seconds", "created_at"]


class StaffActivityLogViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Read-only endpoint for the per-request staff activity trail.
    """
    queryset = StaffActivityLog.objects.select_related("user")
    serializer_class = StaffActivityLogSerializer
    permission_classes = [RoleRequired(AUDIT_VIEWERS)]
    filterset_fields = ["user", "action"]
    search_fields = ["action", "details"]
    ordering_fields = ["created_at"]


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    """
    GET /api/v1/logs/audit/ — the append-only business audit trail.

    Query parameters: action, entity, entity_id, actor (user id),
    date_from / date_to (YYYY-MM-DD), search (free text over action,
    entity and actor name).
    """
    serializer_class = AuditLogSerializer
    permission_classes = [RoleRequired(AUDIT_VIEWERS)]
    filterset_fields = ["action", "entity", "entity_id", "actor"]
    search_fields = ["action", "entity", "entity_id", "actor_repr"]
    ordering_fields = ["created_at", "action", "entity"]

    def get_queryset(self):
        qs = AuditLog.objects.all()
        params = self.request.query_params
        if date_from := parse_date(params.get("date_from") or ""):
            qs = qs.filter(created_at__date__gte=date_from)
        if date_to := parse_date(params.get("date_to") or ""):
            qs = qs.filter(created_at__date__lte=date_to)
        return qs
