from rest_framework import serializers
from finance.models import PurchaseOrder, PurchaseOrderItem


class PurchaseOrderItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True, allow_null=True)
    program_name = serializers.CharField(source="program.name", read_only=True, allow_null=True)

    class Meta:
        model = PurchaseOrderItem
        fields = [
            "id", "description", "item_type", "product", "product_name",
            "program", "program_name", "quantity", "unit_price", "line_total",
            "other_specify", "tax_rate", "tax_amount", "line_total_with_tax",
        ]

class PurchaseOrderSerializer(serializers.ModelSerializer):
    client_name = serializers.CharField(source="client.display_name", read_only=True)
    program_name = serializers.CharField(source="program.name", read_only=True)
    prepared_by = serializers.SerializerMethodField()
    items = serializers.SerializerMethodField()

    def get_prepared_by(self, instance):
        user = instance.created_by
        if not user:
            return None
        return user.get_full_name() or user.get_username()

    def get_items(self, instance):
        items = list(instance.items.all())
        if items:
            return PurchaseOrderItemSerializer(items, many=True).data
        return [{
            "id": None,
            "description": instance.program.name,
            "item_type": "program",
            "product": None,
            "product_name": None,
            "program": instance.program_id,
            "program_name": instance.program.name,
            "quantity": 1,
            "unit_price": str(instance.amount),
            "line_total": str(instance.amount),
            "other_specify": "", "tax_rate": "0.0000", "tax_amount": "0.00",
            "line_total_with_tax": str(instance.amount),
        }]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["client"] = {
            "id": instance.client_id,
            "display_name": instance.client.display_name,
            "contact_person": instance.client.contact_person,
            "phone_number": instance.client.phone_number,
            "email": instance.client.email,
            "address": instance.client.address,
        }
        data["program"] = {"id": instance.program_id, "name": instance.program.name}
        return data
    
    class Meta:
        model = PurchaseOrder
        fields = [
            "id", "po_number", "client", "client_name", "program", "program_name",
            "amount", "status", "payment_method", "accountant_notes",
            "manual_order_no", "client_ack_name", "client_ack_title", "client_ack_date", "payment_reference",
            "manager_authorized", "director_authorized", 
            "supporting_document", "created_at", "updated_at", "prepared_by", "items",
        ]
        # Workflow fields only change through the PO actions (approve_cash,
        # generate_invoice, authorize, receive_payment, reject).
        read_only_fields = [
            "id", "po_number", "created_at", "updated_at", "prepared_by", "items",
            "status", "payment_method", "accountant_notes",
            "manager_authorized", "director_authorized",
        ]
