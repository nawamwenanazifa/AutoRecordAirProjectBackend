"""notifications/api/serializers/notification_serializers.py"""
from rest_framework import serializers
from notifications.models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    actor_name = serializers.CharField(source="actor.get_full_name", read_only=True)
    category_display = serializers.CharField(source="get_category_display", read_only=True)
    priority_display = serializers.CharField(source="get_priority_display", read_only=True)
    body = serializers.CharField(read_only=True)

    class Meta:
        model = Notification
        fields = [
            "id", "category", "category_display",
            "priority", "priority_display",
            "title", "message", "body", "link",
            "actor", "actor_name",
            "entity", "entity_id",
            "is_read", "read_at",
            "extra",
            "created_at",
        ]
        read_only_fields = fields