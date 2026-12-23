"""finance/api/serializers/invoice_serializers.py"""
from rest_framework import serializers

from accounts.models import Department
from core.utils.money import only_ugx
from finance.models import Invoice


class InvoiceListSerializer(serializers.ModelSerializer):
    client_display = serializers.CharField(source="client.display_name", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    category_display = serializers.CharField(source="get_category_display", read_only=True)

    class Meta:
        model = Invoice
        fields = [
            "id", "reference_number",
            "client", "client_display",
            "category", "category_display",
            "amount", "currency",
            "period_start", "period_end",
            "status", "status_display",
            "due_at", "paid_at",
            "created_at",
        ]


class InvoiceDetailSerializer(serializers.ModelSerializer):
    client_display = serializers.CharField(source="client.display_name", read_only=True)
    program_name = serializers.CharField(source="program.name", read_only=True, default="")
    department_name = serializers.CharField(source="department.name", read_only=True, default="")
    issued_by_name = serializers.CharField(
        source="issued_by.get_full_name", read_only=True,
    )
    cancelled_by_name = serializers.CharField(
        source="cancelled_by.get_full_name", read_only=True,
    )
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    category_display = serializers.CharField(source="get_category_display", read_only=True)
    outstanding_balance = serializers.DecimalField(
        max_digits=14, decimal_places=2, read_only=True,
    )
    confirmed_paid_total = serializers.DecimalField(
        max_digits=14, decimal_places=2, read_only=True,
    )
    client_phone = serializers.CharField(source="client.phone_number", read_only=True)
    client_email = serializers.CharField(source="client.email", read_only=True)
    # The latest SMS and email the client was sent about this invoice.
    client_messages = serializers.SerializerMethodField()

    def get_client_messages(self, obj):
        from outbox.api.serializers import client_messages_for

        return client_messages_for("finance.Invoice", obj.pk)
    # Payments recorded but not yet confirmed, and what can still be
    # recorded on top of them (the record-payment form starts from this).
    pending_payments_total = serializers.SerializerMethodField()
    available_to_record = serializers.SerializerMethodField()

    def _pending(self, obj):
        from django.db.models import Sum

        if not hasattr(obj, "_pending_total"):
            obj._pending_total = (
                obj.payments.filter(confirmed_at__isnull=True, is_deleted=False)
                .aggregate(total=Sum("amount")).get("total") or 0
            )
        return obj._pending_total

    def get_pending_payments_total(self, obj):
        return str(self._pending(obj))

    def get_available_to_record(self, obj):
        return str(max(obj.outstanding_balance - self._pending(obj), 0))

    class Meta:
        model = Invoice
        fields = [
            "id", "reference_number",
            "client", "client_display",
            "category", "category_display", "description",
            "program", "program_name",
            "department", "department_name",
            "amount", "currency",
            "period_start", "period_end",
            "status", "status_display",
            "issued_at", "issued_by", "issued_by_name",
            "due_at", "paid_at",
            "cancelled_at", "cancelled_by", "cancelled_by_name", "cancelled_reason",
            "outstanding_balance", "confirmed_paid_total",
            "pending_payments_total", "available_to_record",
            "client_phone", "client_email", "client_messages",
            "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "reference_number", "status",
            "issued_at", "issued_by",
            "paid_at", "cancelled_at", "cancelled_by", "cancelled_reason",
            "created_at", "updated_at",
        ]


class InvoiceCreateSerializer(serializers.Serializer):
    """Input for issue_invoice service."""
    client = serializers.UUIDField()
    category = serializers.CharField()
    amount = serializers.DecimalField(max_digits=14, decimal_places=2)
    currency = serializers.CharField(required=False, default="UGX", validators=[only_ugx])
    period_start = serializers.DateField()
    period_end = serializers.DateField()
    due_at = serializers.DateField(required=False, allow_null=True)
    description = serializers.CharField(required=False, allow_blank=True)
    program = serializers.UUIDField(required=False, allow_null=True)
    department = serializers.PrimaryKeyRelatedField(
        queryset=Department.objects.all(), required=False, allow_null=True,
    )
    enrollment = serializers.UUIDField(required=False, allow_null=True)

    def validate(self, attrs):
        if attrs["period_end"] < attrs["period_start"]:
            raise serializers.ValidationError(
                {"period_end": "Must be on or after period_start."},
            )
        return attrs


class InvoiceCancelSerializer(serializers.Serializer):
    reason = serializers.CharField()