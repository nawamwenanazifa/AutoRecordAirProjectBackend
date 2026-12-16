"""finance/api/serializers/payment_serializers.py"""
from rest_framework import serializers

from core.constants.choices import PaymentMethod
from finance.models import Payment


def sms_summary(entity, entity_id):
    """The latest client SMS about a record, for the UI."""
    from sms.services import latest_for

    sms = latest_for(entity, entity_id)
    if sms is None:
        return None
    return {
        "id": str(sms.pk),
        "purpose": sms.purpose,
        "purpose_display": sms.get_purpose_display(),
        "status": sms.status,
        "status_display": sms.get_status_display(),
        "to": sms.to,
        "provider": sms.provider,
        "sent_at": sms.sent_at,
        "created_at": sms.created_at,
        "error": sms.error,
    }


class _PaymentSmsMixin(serializers.Serializer):
    sms = serializers.SerializerMethodField()

    def get_sms(self, obj):
        return sms_summary("finance.Payment", obj.pk)


class PaymentListSerializer(_PaymentSmsMixin, serializers.ModelSerializer):
    invoice_reference = serializers.CharField(
        source="invoice.reference_number", read_only=True,
    )
    client_display = serializers.CharField(
        source="invoice.client.display_name", read_only=True,
    )
    method_display = serializers.CharField(source="get_method_display", read_only=True)

    class Meta:
        model = Payment
        fields = [
            "id", "invoice", "invoice_reference", "client_display",
            "amount", "currency",
            "method", "method_display",
            "reference_number",
            "received_at",
            "confirmed_at", "receipt_number",
            "sms",
        ]


class PaymentDetailSerializer(_PaymentSmsMixin, serializers.ModelSerializer):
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
            "notes", "sms",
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