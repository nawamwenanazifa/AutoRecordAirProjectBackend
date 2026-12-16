"""programs/api/serializers/airtime_slot_serializers.py"""
from rest_framework import serializers
from django.contrib.auth import get_user_model

from programs.models import AirtimeSlot

User = get_user_model()


class AirtimeSlotListSerializer(serializers.ModelSerializer):
    program_name = serializers.CharField(source="program.name", read_only=True)
    product_name = serializers.CharField(source="enrollment.product.name", read_only=True, default=None)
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
            "enrollment", "product_name",
            "presenter", "presenter_name",
            "scheduled_start", "scheduled_end",
            "clearance_status", "clearance_status_display",
            "completion_logged_at",
            "customer_confirmation_status",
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
    enrollment = serializers.UUIDField(required=False, allow_null=True)

    def validate(self, attrs):
        if attrs["scheduled_end"] <= attrs["scheduled_start"]:
            raise serializers.ValidationError(
                {"scheduled_end": "Must be after scheduled_start."}
            )
        return attrs


class ShowLogSerializer(serializers.ModelSerializer):
    """One row of a customer's show log: a booked airing, whether it
    aired, the proof, and whether the customer confirmed it."""
    client_display = serializers.CharField(source="client.display_name", read_only=True)
    client_code = serializers.CharField(source="client.client_code", read_only=True)
    program_name = serializers.CharField(source="program.name", read_only=True)
    product_name = serializers.CharField(source="enrollment.product.name", read_only=True, default=None)
    presenter_name = serializers.CharField(source="presenter.get_full_name", read_only=True, default=None)
    completed_by_name = serializers.CharField(source="completed_by.get_full_name", read_only=True, default=None)
    customer_confirmation_status_display = serializers.CharField(
        source="get_customer_confirmation_status_display", read_only=True,
    )
    customer_confirmation_channel_display = serializers.CharField(
        source="get_customer_confirmation_channel_display", read_only=True,
    )
    customer_confirmation_recorded_by_name = serializers.CharField(
        source="customer_confirmation_recorded_by.get_full_name", read_only=True, default=None,
    )
    state = serializers.SerializerMethodField()

    class Meta:
        model = AirtimeSlot
        fields = [
            "id", "state",
            "client", "client_display", "client_code",
            "program", "program_name",
            "enrollment", "product_name",
            "presenter", "presenter_name",
            "scheduled_start", "scheduled_end",
            "clearance_status",
            "completion_logged_at", "completion_notes", "completed_by_name", "completion_proof",
            "customer_confirmation_status", "customer_confirmation_status_display",
            "customer_confirmed_at", "customer_contact_name",
            "customer_confirmation_channel", "customer_confirmation_channel_display",
            "customer_confirmation_note", "customer_confirmation_recorded_by_name",
        ]
        read_only_fields = fields

    def get_state(self, obj):
        """One word for where the show stands: scheduled, aired,
        confirmed or disputed."""
        if obj.completion_logged_at is None:
            return "scheduled"
        if obj.customer_confirmation_status == "pending":
            return "aired"
        return obj.customer_confirmation_status


class CustomerConfirmationSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["confirmed", "disputed"])
    channel = serializers.ChoiceField(choices=[
        "phone", "in_person", "sms", "whatsapp", "email",
    ])
    contact_name = serializers.CharField(required=False, allow_blank=True, max_length=150, default="")
    note = serializers.CharField(required=False, allow_blank=True, default="")
