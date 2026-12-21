"""finance/api/serializers/payment_serializers.py"""
from rest_framework import serializers

from core.constants.choices import PaymentMethod
from finance.models import Payment



class PaymentListSerializer(serializers.ModelSerializer):
    invoice_reference = serializers.CharField(
        source="invoice.reference_number", read_only=True,
    )
    client_display = serializers.CharField(
        source="invoice.client.display_name", read_only=True,
    )
    method_display = serializers.CharField(source="get_method_display", read_only=True)
    # Filled in by the list view for the whole page in one query.
    client_messages = serializers.SerializerMethodField()

    def get_client_messages(self, obj):
        found = self.context.get("client_messages")
        return found.get(str(obj.pk)) if found is not None else None

    class Meta:
        model = Payment
        fields = [
            "id", "invoice", "invoice_reference", "client_display",
            "amount", "currency",
            "method", "method_display",
            "reference_number",
            "received_at",
            "confirmed_at", "receipt_number",
            "client_messages",
        ]


class PaymentDetailSerializer(serializers.ModelSerializer):
    invoice_reference = serializers.CharField(
        source="invoice.reference_number", read_only=True,
    )
    client_display = serializers.CharField(
        source="invoice.client.display_name", read_only=True,
    )
    recorded_by_name = serializers.CharField(
        source="recorded_by.get_full_name", read_only=True,
    )
    confirmed_by_name = serializers.CharField(
        source="confirmed_by.get_full_name", read_only=True,
    )
    method_display = serializers.CharField(source="get_method_display", read_only=True)
    is_confirmed = serializers.BooleanField(read_only=True)

    # The latest SMS and email the client was sent about this payment.
    client_messages = serializers.SerializerMethodField()

    def get_client_messages(self, obj):
        from outbox.api.serializers import client_messages_for

        return client_messages_for("finance.Payment", obj.pk)

    class Meta:
        model = Payment
        fields = [
            "id", "invoice", "invoice_reference", "client_display",
            "amount", "currency",
            "method", "method_display",
            "reference_number",
            "received_at",
            "recorded_by", "recorded_by_name",
            "confirmed_by", "confirmed_by_name", "confirmed_at",
            "receipt_number", "is_confirmed",
            "notes", "client_messages",
            "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "recorded_by", "confirmed_by", "confirmed_at",
            "receipt_number", "created_at", "updated_at",
        ]


class PaymentCreateSerializer(serializers.Serializer):
    """Input for record_payment service."""
    invoice = serializers.UUIDField()
    amount = serializers.DecimalField(max_digits=14, decimal_places=2)
    method = serializers.ChoiceField(choices=PaymentMethod.choices)
    received_at = serializers.DateTimeField()
    reference_number = serializers.CharField(required=False, allow_blank=True)
    notes = serializers.CharField(required=False, allow_blank=True)


class PaymentRejectSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True)