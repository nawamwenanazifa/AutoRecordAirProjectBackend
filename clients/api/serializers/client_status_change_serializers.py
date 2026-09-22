from rest_framework import serializers

from clients.models import ClientStatusChange


class ClientStatusChangeSerializer(serializers.ModelSerializer):
    changed_by_name = serializers.CharField(source="changed_by.get_full_name", read_only=True)

    class Meta:
        model = ClientStatusChange
        fields = ["id", "previous_status", "new_status", "reason", "changed_by", "changed_by_name", "created_at"]
        read_only_fields = fields