"""programs/api/serializers/airtime_slot_serializers.py"""
from rest_framework import serializers
from django.contrib.auth import get_user_model

from programs.constants import BookingFrequency
from programs.models import AirtimeSlot
from programs.selectors import on_air_state

User = get_user_model()


SCHEDULE_FIELDS = [
    "duration_seconds", "frequency", "frequency_display",
    "period_start", "period_end", "weekdays", "times",
    "booking", "airing_number", "total_airings",
    "product_name", "product_category", "order_quantity",
]


class ScheduleDetailsMixin(serializers.Serializer):
    """How a slot was booked: frequency, duration, period, days and times.

    Read from the booking the slot belongs to. A slot scheduled on its own
    falls back to the client's order, and is blank if it has neither.
    """
    duration_seconds = serializers.IntegerField(read_only=True)
    frequency = serializers.SerializerMethodField()
    frequency_display = serializers.SerializerMethodField()
    period_start = serializers.SerializerMethodField()
    period_end = serializers.SerializerMethodField()
    weekdays = serializers.JSONField(source="booking.weekdays", read_only=True, default=list)
    times = serializers.SerializerMethodField()
    total_airings = serializers.IntegerField(source="booking.total_airings", read_only=True, default=None)
    product_name = serializers.CharField(source="enrollment.product.name", read_only=True, default=None)
    product_category = serializers.CharField(
        source="enrollment.product.get_category_display", read_only=True, default=None,
    )
    order_quantity = serializers.IntegerField(source="enrollment.quantity", read_only=True, default=None)

    @staticmethod
    def _terms(obj):
        return obj.booking or obj.enrollment

    def get_frequency(self, obj):
        terms = self._terms(obj)
        return terms.frequency if terms else None

    def get_frequency_display(self, obj):
        terms = self._terms(obj)
        return terms.get_frequency_display() if terms else None

    def get_period_start(self, obj):
        if obj.booking:
            return obj.booking.period_start
        return obj.enrollment.booking_start if obj.enrollment else None

    def get_period_end(self, obj):
        if obj.booking:
            return obj.booking.period_end
        return obj.enrollment.booking_end if obj.enrollment else None

    def get_times(self, obj):
        terms = self._terms(obj)
        return terms.times if terms else []


class StaffNotesMixin(serializers.Serializer):
    """Internal notes about a slot: left out for the client portal."""
    block_reason = serializers.SerializerMethodField()

    def _is_client_portal(self):
        role = getattr(getattr(self.context.get("request"), "user", None), "role", None)
        return getattr(role, "name", None) == "client"

    def get_block_reason(self, obj):
        return "" if self._is_client_portal() else obj.block_reason


class AirtimeSlotListSerializer(ScheduleDetailsMixin, StaffNotesMixin, serializers.ModelSerializer):
    program_name = serializers.CharField(source="program.name", read_only=True)
    client_display = serializers.CharField(source="client.display_name", read_only=True)
    station_program = serializers.BooleanField(source="client.is_station", read_only=True)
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
            "client", "client_display", "station_program",
            "enrollment", "product_name",
            "presenter", "presenter_name",
            "scheduled_start", "scheduled_end",
            "clearance_status", "clearance_status_display", "block_reason",
            "completion_logged_at",
            "customer_confirmation_status",
            "ad_copy",
            "completion_proof", # <-- ADDED
            *(f for f in SCHEDULE_FIELDS if f != "product_name"),
        ]


class RunningOrderSlotSerializer(AirtimeSlotListSerializer):
    """One line of the day's running order; the view passes ``now``."""
    state = serializers.SerializerMethodField()

    class Meta(AirtimeSlotListSerializer.Meta):
        fields = [*AirtimeSlotListSerializer.Meta.fields, "state"]

    def get_state(self, obj):
        return on_air_state(obj, self.context["now"])


class AirtimeSlotDetailSerializer(ScheduleDetailsMixin, StaffNotesMixin, serializers.ModelSerializer):
    client_code = serializers.CharField(source="client.client_code", read_only=True)
    program_category = serializers.CharField(source="program.category.name", read_only=True)
    producer_name = serializers.CharField(
        source="program.producer.get_full_name", read_only=True, default=None,
    )
    scheduled_by_name = serializers.CharField(
        source="created_by.get_full_name", read_only=True, default=None,
    )
    instructions = serializers.SerializerMethodField()
    program_name = serializers.CharField(source="program.name", read_only=True)
    client_display = serializers.CharField(source="client.display_name", read_only=True)
    station_program = serializers.BooleanField(source="client.is_station", read_only=True)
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
            "client", "client_display", "station_program",
            "presenter", "presenter_name",
            "scheduled_start", "scheduled_end",
            "clearance_status", "clearance_status_display",
            "cleared_by", "cleared_by_name", "cleared_at", "block_reason",
            "completion_logged_at", "completion_notes",
            "completed_by", "completed_by_name",
            "created_at", "updated_at",
            "ad_copy",
            "completion_proof", # <-- ADDED
            "client_code", "program_category", "producer_name",
            "scheduled_by_name", "instructions", "enrollment",
            *SCHEDULE_FIELDS,
        ]
        read_only_fields = [
            "id",
            "clearance_status", "cleared_by", "cleared_at",
            "completion_logged_at", "completion_notes", "completed_by",
            "created_at", "updated_at",
        ]


    def get_instructions(self, obj):
        if obj.booking is None or self._is_client_portal():
            return ""
        return obj.booking.instructions


class StationProgramMixin(serializers.Serializer):
    """A client, or ``station_program`` for a program the station airs for
    itself. It has to be said outright, so a forgotten client is an error."""
    client = serializers.UUIDField(required=False, allow_null=True, default=None)
    station_program = serializers.BooleanField(default=False)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        if not attrs["station_program"]:
            if attrs["client"] is None:
                raise serializers.ValidationError({"client": "Choose the client."})
        elif attrs["client"] or attrs.get("enrollment"):
            raise serializers.ValidationError(
                {"station_program": "The station's own program has no client or order."}
            )
        return attrs


class AirtimeBookingCreateSerializer(StationProgramMixin):
    """Input for the book_airtime service: a whole booking at once."""
    program = serializers.UUIDField()
    enrollment = serializers.UUIDField(required=False, allow_null=True)
    presenter = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(), required=False, allow_null=True,
    )
    frequency = serializers.ChoiceField(choices=BookingFrequency.choices)
    period_start = serializers.DateField()
    period_end = serializers.DateField(required=False, allow_null=True)
    weekdays = serializers.ListField(
        child=serializers.IntegerField(min_value=0, max_value=6), required=False, default=list,
    )
    times = serializers.ListField(
        child=serializers.TimeField(), allow_empty=False, max_length=48,
    )
    duration_seconds = serializers.IntegerField(min_value=1, max_value=24 * 60 * 60)
    ad_copy = serializers.CharField(required=False, allow_blank=True, default="")
    instructions = serializers.CharField(required=False, allow_blank=True, default="")

    def validate(self, attrs):
        attrs = super().validate(attrs)
        if attrs["frequency"] == BookingFrequency.ONCE:
            attrs["period_end"] = attrs["period_start"]
        elif attrs.get("period_end") is None:
            raise serializers.ValidationError({"period_end": "Enter the last date of the booking."})
        elif attrs["period_end"] < attrs["period_start"]:
            raise serializers.ValidationError(
                {"period_end": "The end date must be on or after the start date."}
            )
        elif (attrs["period_end"] - attrs["period_start"]).days > 3660:
            raise serializers.ValidationError({"period_end": "A booking can run for at most ten years."})
        return attrs


class AirtimeSlotCreateSerializer(StationProgramMixin):
    """Input for create_airtime_slot service.

    The service performs the three §2.E gates (approval, active client,
    confirmed payment). This serializer only validates shape.
    """
    program = serializers.UUIDField()
    scheduled_start = serializers.DateTimeField()
    scheduled_end = serializers.DateTimeField()
    presenter = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(), required=False, allow_null=True,
    )
    ad_copy = serializers.CharField(required=False, allow_blank=True, default="")
    enrollment = serializers.UUIDField(required=False, allow_null=True)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        if attrs["scheduled_end"] <= attrs["scheduled_start"]:
            raise serializers.ValidationError(
                {"scheduled_end": "Must be after scheduled_start."}
            )
        return attrs


class AirtimeSlotBlockSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255)


class AirtimeSlotChangeSerializer(serializers.Serializer):
    """Input for change_airtime_slot. Leave out what stays the same; a new
    start without an end keeps the slot's length."""
    scheduled_start = serializers.DateTimeField(required=False)
    scheduled_end = serializers.DateTimeField(required=False)
    presenter = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(is_active=True).exclude(role__name="client"), required=False,
    )
    ad_copy = serializers.CharField(required=False, allow_blank=True)


class ShowLogSerializer(ScheduleDetailsMixin, serializers.ModelSerializer):
    """One row of a customer's show log: a booked airing, whether it
    aired, the proof, and whether the customer confirmed it."""
    client_display = serializers.CharField(source="client.display_name", read_only=True)
    client_code = serializers.CharField(source="client.client_code", read_only=True)
    program_name = serializers.CharField(source="program.name", read_only=True)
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
            *(f for f in SCHEDULE_FIELDS if f != "product_name"),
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
