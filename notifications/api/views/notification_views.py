"""
notifications/api/views/notification_views.py
=============================================

ViewSet for the Notification module. Each user can only see their own
notifications, so the queryset is filtered to the current request user.
"""
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from notifications.api.serializers import NotificationSerializer
from notifications.selectors import list_notifications, unread_count
from notifications.services import mark_all_read, mark_read


class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return list_notifications(
            recipient_id=self.request.user.pk,
            filters=self.request.query_params,
        )

    @action(detail=False, methods=["get"], url_path="unread-count")
    def unread_count_action(self, request):
        return Response({"unread": unread_count(recipient_id=request.user.pk)})

    @action(detail=True, methods=["post"])
    def read(self, request, pk=None):
        notif = mark_read(notification_id=pk, recipient=request.user)
        if notif is None:
            return Response(
                {"detail": "Not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(NotificationSerializer(notif).data)

    @action(detail=False, methods=["post"], url_path="read-all")
    def read_all(self, request):
        count = mark_all_read(recipient=request.user)
        return Response({"marked_read": count})