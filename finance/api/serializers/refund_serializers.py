from rest_framework import serializers
from finance.models import Refund

class RefundSerializer(serializers.ModelSerializer):
    client_name = serializers.CharField(source="payment.invoice.client.display_name", read_only=True)
    invoice_ref = serializers.CharField(source="payment.invoice.reference_number", read_only=True)
    requested_by_name = serializers.CharField(source="requested_by.get_full_name", read_only=True)
    
    class Meta:
        model = Refund
        fields = [
            "id", "payment", "client_name", "invoice_ref", "amount", "reason",
            "status", "requested_by_name", "manager_notes", "director_notes",
            "created_at",
        ]
        read_only_fields = ["id", "status", "created_at", "manager_notes", "director_notes"]