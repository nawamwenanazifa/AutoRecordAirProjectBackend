"""requisitions/api/serializers/status_change_serializers.py"""
from rest_framework import serializers

from requisitions.models import RequisitionStatusChange


class RequisitionStatusChangeSerializer(serializers.ModelSerializer):
    changed_by_name = serializers.CharField(
        source="changed_by.get_full_name", read_only=True,
    )
    previous_status_display = serializers.CharField(
        source="get_previous_status_display", read_only=True,
    )
    new_status_display = serializers.CharField(
        source="get_new_status_display", read_only=True,
    )

    class Meta:
        model = RequisitionStatusChange
        fields = [
            "id",
            "previous_status", "previous_status_display",
            "new_status", "new_status_display",
            "changed_by", "changed_by_name",
            "reason",
            "created_at",
        ]
        read_only_fields = fields