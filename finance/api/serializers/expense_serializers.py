"""finance/api/serializers/expense_serializers.py"""
from rest_framework import serializers

from core.constants.choices import PaymentMethod
from core.utils.money import FOREIGN_FIELDS, ForeignAmountSerializer
from finance.models import Expense


class ExpenseListSerializer(serializers.ModelSerializer):
    category_display = serializers.CharField(source="get_category_display", read_only=True)
    payment_method_display = serializers.CharField(source="get_payment_method_display", read_only=True)
    department_name = serializers.CharField(
        source="department.name", read_only=True, default="",
    )

    class Meta:
        model = Expense
        fields = [
            "id", "reference_number",
            "category", "category_display",
            "description", "paid_to",
            "amount", "currency", *FOREIGN_FIELDS,
            "payment_method", "payment_method_display",
            "incurred_on",
            "department", "department_name",
            "created_at",
        ]


class ExpenseDetailSerializer(serializers.ModelSerializer):
    category_display = serializers.CharField(source="get_category_display", read_only=True)
    payment_method_display = serializers.CharField(source="get_payment_method_display", read_only=True)
    department_name = serializers.CharField(
        source="department.name", read_only=True, default="",
    )
    recorded_by_name = serializers.CharField(
        source="recorded_by.get_full_name", read_only=True,
    )

    class Meta:
        model = Expense
        fields = [
            "id", "reference_number",
            "category", "category_display",
            "description", "paid_to",
            "amount", "currency", *FOREIGN_FIELDS,
            "payment_method", "payment_method_display",
            "incurred_on",
            "department", "department_name",
            "recorded_by", "recorded_by_name",
            "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "reference_number", "recorded_by", "created_at", "updated_at",
        ]


class ExpenseCreateSerializer(ForeignAmountSerializer):
    """Input for record_expense service."""
    category = serializers.CharField()
    description = serializers.CharField()
    paid_to = serializers.CharField()
    amount = serializers.DecimalField(max_digits=14, decimal_places=2)
    incurred_on = serializers.DateField()
    department = serializers.UUIDField(required=False, allow_null=True)
    payment_method = serializers.ChoiceField(choices=PaymentMethod.choices, required=False)


class ExpenseUpdateSerializer(serializers.Serializer):
    """Input for update_expense service. All fields optional."""
    category = serializers.CharField(required=False)
    description = serializers.CharField(required=False)
    paid_to = serializers.CharField(required=False)
    amount = serializers.DecimalField(max_digits=14, decimal_places=2, required=False)
    incurred_on = serializers.DateField(required=False)
    department = serializers.UUIDField(required=False, allow_null=True)
    payment_method = serializers.ChoiceField(choices=PaymentMethod.choices, required=False)