"""finance/api/serializers/budget_serializers.py"""
from rest_framework import serializers

from finance.models import Budget


class BudgetListSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    department_name = serializers.CharField(
        source="department.name", read_only=True, default="",
    )

    class Meta:
        model = Budget
        fields = [
            "id", "name",
            "department", "department_name",
            "period_start", "period_end",
            "amount", "currency",
            "status", "status_display",
            "created_at",
        ]


class BudgetDetailSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    department_name = serializers.CharField(
        source="department.name", read_only=True, default="",
    )
    approved_by_name = serializers.CharField(
        source="approved_by.get_full_name", read_only=True,
    )

    class Meta:
        model = Budget
        fields = [
            "id", "name",
            "department", "department_name",
            "period_start", "period_end",
            "amount", "currency",
            "status", "status_display",
            "approved_by", "approved_by_name", "approved_at",
            "notes",
            "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "status", "approved_by", "approved_at",
            "created_at", "updated_at",
        ]


class BudgetCreateSerializer(serializers.Serializer):
    """Input for create_budget service."""
    name = serializers.CharField()
    amount = serializers.DecimalField(max_digits=14, decimal_places=2)
    currency = serializers.CharField(required=False, default="UGX")
    period_start = serializers.DateField()
    period_end = serializers.DateField()
    department = serializers.UUIDField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True)

    def validate(self, attrs):
        if attrs["period_end"] < attrs["period_start"]:
            raise serializers.ValidationError(
                {"period_end": "Must be on or after period_start."},
            )
        return attrs