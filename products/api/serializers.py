from rest_framework import serializers

from clients.services.standing import check_client_can_buy
from products.models import Enrollment, Product


class ProductSerializer(serializers.ModelSerializer):
    program_name = serializers.CharField(
        source="program.name",
        read_only=True,
        allow_null=True,
    )
    # The program's category (News, Sports...), so a client can pick by it.
    program_category = serializers.UUIDField(
        source="program.category_id", read_only=True, allow_null=True, default=None,
    )
    program_category_name = serializers.CharField(
        source="program.category.name", read_only=True, allow_null=True, default=None,
    )
    category_display = serializers.CharField(
        source="get_category_display",
        read_only=True,
    )
    final_price = serializers.DecimalField(
        max_digits=12, 
        decimal_places=2, 
        read_only=True
    )

    class Meta:
        model = Product
        fields = [
            "id",
            "name",
            "program",
            "program_name",
            "program_category",
            "program_category_name",
            "category",
            "category_display",
            "default_price",
            "discount_percentage",
            "final_price",
            "description",
            "is_active",
        ]
        read_only_fields = ["id", "category_display", "final_price"]


class EnrollmentSerializer(serializers.ModelSerializer):
    client_id = serializers.CharField(
        source="client.id",
        read_only=True,
    )
    client_display = serializers.CharField(
        source="client.display_name",
        read_only=True,
    )
    client_code = serializers.CharField(
        source="client.client_code",
        read_only=True,
    )
    product_name = serializers.CharField(
        source="product.name",
        read_only=True,
    )
    product_category = serializers.CharField(
        source="product.get_category_display",
        read_only=True,
    )
    product_program = serializers.UUIDField(
        source="product.program_id",
        read_only=True,
        allow_null=True,
    )
    product_program_name = serializers.CharField(
        source="product.program.name",
        read_only=True,
        default=None,
    )
    product_price = serializers.DecimalField(
        source="product.final_price", 
        max_digits=12,
        decimal_places=2,
        read_only=True,
    )
    total_bill = serializers.ReadOnlyField()
    status_display = serializers.CharField(
        source="get_status_display",
        read_only=True,
    )
    enrolled_by_name = serializers.CharField(
        source="enrolled_by.get_full_name",
        read_only=True,
    )
    confirmed_by_name = serializers.CharField(
        source="confirmed_by.get_full_name",
        read_only=True,
    )
    # What the scheduler needs to know about payment for this order.
    airtime_paid = serializers.BooleanField(read_only=True, default=None)
    airings_paid = serializers.SerializerMethodField()
    airings_left = serializers.SerializerMethodField()
    invoice_reference = serializers.CharField(source="invoice.reference_number", read_only=True, default=None)
    invoice_status = serializers.CharField(source="invoice.status", read_only=True, default=None)
    invoice_period_start = serializers.DateField(source="invoice.period_start", read_only=True, default=None)
    invoice_period_end = serializers.DateField(source="invoice.period_end", read_only=True, default=None)
    purchase_order_id = serializers.UUIDField(
        source="purchase_order.id", read_only=True, allow_null=True
    )

    class Meta:
        model = Enrollment
        fields = [
            "id",
            "client",
            "client_id",
            "client_display",
            "client_code",
            "product",
            "product_name",
            "product_category",
            "product_program",
            "product_program_name",
            "product_price",
            "total_bill",
            "enrolled_by_name",
            "confirmed_by_name",
            "purchase_order_id",
            "quantity",
            "booking_start",
            "booking_end",
            "frequency",
            "times",
            "status",
            "status_display",
            "source",
            "invoice",
            "airtime_paid",
            "airings_paid",
            "airings_left",
            "invoice_reference",
            "invoice_status",
            "invoice_period_start",
            "invoice_period_end",
            "notes",
            "serial_number",
            "created_at",
        ]
        read_only_fields = ["id", "created_at", "invoice"]

    def validate_client(self, client):
        # An order already taken can still be corrected.
        if self.instance is not None and self.instance.client_id == client.pk:
            return client
        return check_client_can_buy(client)

    def get_airings_paid(self, order) -> int:
        """How many airings the order may have once its invoice is paid."""
        from finance.services.payment_gate import airings_paid_for

        return airings_paid_for(order)

    def get_airings_left(self, order) -> int | None:
        booked = getattr(order, "airings_booked", None)
        return None if booked is None else max(self.get_airings_paid(order) - booked, 0)

    def validate_times(self, value):
        if not isinstance(value, list) or not value:
            raise serializers.ValidationError(
                "Provide at least one time in HH:MM format."
            )
        for t in value:
            if not isinstance(t, str) or len(t) != 5 or t[2] != ":":
                raise serializers.ValidationError(
                    f"'{t}' is not a valid HH:MM string."
                )
        return value

    def validate(self, attrs):
        start = attrs.get("booking_start")
        end = attrs.get("booking_end")
        if start and end and end < start:
            raise serializers.ValidationError(
                {"booking_end": "End date must be on or after the start date."}
            )
        return attrs