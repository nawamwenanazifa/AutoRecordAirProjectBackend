from rest_framework import serializers

from logs.models import BroadcastLog, StaffActivityLog


class BroadcastLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = BroadcastLog
        fields = [
            "id",
            "program_name",
            "air_date",
            "duration_seconds",
            "log_details",
        ]
        read_only_fields = ["id"]


class StaffActivityLogSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source="user.get_full_name", read_only=True)
    
    class Meta:
        model = StaffActivityLog
        fields = [
            "id", 
            "user_name", 
            "action", 
            "details", 
            "ip_address", 
            "created_at"
        ]
        read_only_fields = ["id", "created_at"]

class AuditLogSerializer(serializers.ModelSerializer):
    class Meta:
        from core.models import AuditLog

        model = AuditLog
        fields = [
            "id",
            "created_at",
            "actor",
            "actor_repr",
            "actor_role",
            "action",
            "entity",
            "entity_id",
            "extra",
        ]
        read_only_fields = fields
