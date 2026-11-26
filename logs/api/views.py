from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from logs.api.serializers import BroadcastLogSerializer, StaffActivityLogSerializer
from logs.models import BroadcastLog, StaffActivityLog


class BroadcastLogViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Read-only endpoint for Jazlah Soho broadcast logs.
    Logs are populated by the (future) Jazlah Soho sync service.

    TODO: Replace IsAuthenticated with core.permissions.base.IsAuthenticatedAndActive
          once Phase 0 permissions audit is complete.
    """

    queryset = BroadcastLog.objects.all()
    serializer_class = BroadcastLogSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["program_name"]
    search_fields = ["program_name"]
    ordering_fields = ["air_date", "duration_seconds", "created_at"]


class StaffActivityLogViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Read-only endpoint for the staff audit trail.
    """
    queryset = StaffActivityLog.objects.all()
    serializer_class = StaffActivityLogSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["user", "action"]
    search_fields = ["action", "details"]
    ordering_fields = ["created_at"]