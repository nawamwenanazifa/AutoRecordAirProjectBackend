"""clients/api/serializers/portal_serializers.py - the client portal.

These list exactly what a client may read. Staff names, internal notes and
message logs stay out, so do not reuse the finance serializers here.
"""
from rest_framework import serializers

from accounts.models import User
from finance.constants import InvoiceStatus
from finance.models import Invoice, Payment


class PortalInvoiceSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    category_display = serializers.CharField(source="get_category_display", read_only=True)
    paid = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    awaiting = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    balance = serializers.SerializerMethodField()

    class Meta:
        model = Invoice
        fields = [
            "id", "reference_number", "category_display", "description",
            "amount", "currency", "paid", "awaiting", "balance",
            "status", "status_display",
            "period_start", "period_end", "issued_at", "due_at",
        ]

    def get_balance(self, obj):
        if obj.status == InvoiceStatus.CANCELLED:
            return "0.00"
        return str(max(obj.amount - obj.paid, 0))


class PortalPaymentSerializer(serializers.ModelSerializer):
    invoice_reference = serializers.CharField(source="invoice.reference_number", read_only=True)
    invoice_description = serializers.CharField(source="invoice.description", read_only=True)
    method_display = serializers.CharField(source="get_method_display", read_only=True)
    is_confirmed = serializers.BooleanField(read_only=True)
    refunded = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)

    class Meta:
        model = Payment
        fields = [
            "id", "invoice", "invoice_reference", "invoice_description",
            "amount", "currency", "method", "method_display", "reference_number",
            "received_at", "is_confirmed", "confirmed_at", "receipt_number", "refunded",
        ]


class PortalLoginSerializer(serializers.ModelSerializer):
    """A client's login, as staff see it on the client's page."""

    class Meta:
        model = User
        fields = ["id", "username", "email", "has_system_access", "last_login", "access_granted_at"]
        read_only_fields = fields


class PortalLoginCreateSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(max_length=128, trim_whitespace=False)


class PortalPasswordSerializer(serializers.Serializer):
    password = serializers.CharField(max_length=128, trim_whitespace=False)
