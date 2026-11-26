"""programs/api/serializers/airtime_slot_serializers.py"""
from rest_framework import serializers
from django.contrib.auth import get_user_model

from programs.models import AirtimeSlot

User = get_user_model()


class AirtimeSlotListSerializer(serializers.ModelSerializer):
    program_name = serializers.CharField(source="program.name", read_only=True)
    client_display = serializers.CharField(source="client.display_name", read_only=True)
    presenter_name = serializers.CharField(
        source="presenter.get_full_name", read_only=True,
    )
    clearance_status_display = serializers.CharField(
        source="get_clearance_status_display", read_only=True,
    )

    class Meta:
        model = AirtimeSlot
        fields = [
            "id", "program", "program_name",
            "client", "client_display",
            "presenter", "presenter_name",
            "scheduled_start", "scheduled_end",
            "clearance_status", "clearance_status_display",
            "completion_logged_at",
            "ad_copy",
            "completion_proof", # <-- ADDED
        ]


class AirtimeSlotDetailSerializer(serializers.ModelSerializer):
    program_name = serializers.CharField(source="program.name", read_only=True)
    client_display = serializers.CharField(source="client.display_name", read_only=True)
    presenter_name = serializers.CharField(
        source="presenter.get_full_name", read_only=True,
    )
    cleared_by_name = serializers.CharField(
        source="cleared_by.get_full_name", read_only=True,
    )
    completed_by_name = serializers.CharField(
        source="completed_by.get_full_name", read_only=True,
    )
    clearance_status_display = serializers.CharField(
        source="get_clearance_status_display", read_only=True,
    )

    class Meta:
        model = AirtimeSlot
        fields = [
            "id", "program", "program_name",
            "client", "client_display",
            "presenter", "presenter_name",
            "scheduled_start", "scheduled_end",
            "clearance_status", "clearance_status_display",
            "cleared_by", "cleared_by_name", "cleared_at",
            "completion_logged_at", "completion_notes",
            "completed_by", "completed_by_name",
            "created_at", "updated_at",
            "ad_copy",
            "completion_proof", # <-- ADDED
        ]
        read_only_fields = [
            "id",
            "clearance_status", "cleared_by", "cleared_at",
            "completion_logged_at", "completion_notes", "completed_by",
            "created_at", "updated_at",
        ]


class AirtimeSlotCreateSerializer(serializers.Serializer):
    """Input for create_airtime_slot service.

    The service performs the three §2.E gates (approval, active client,
    confirmed payment). This serializer only validates shape.
    """
    program = serializers.UUIDField()
    client = serializers.UUIDField()
    scheduled_start = serializers.DateTimeField()
    scheduled_end = serializers.DateTimeField()
    presenter = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(), required=False, allow_null=True,
    )
    ad_copy = serializers.CharField(required=False, allow_blank=True, default="")

    def validate(self, attrs):
        if attrs["scheduled_end"] <= attrs["scheduled_start"]:
            raise serializers.ValidationError(
                {"scheduled_end": "Must be after scheduled_start."}
            )
        return attrs
