"""finance/api/serializers/budget_serializers.py"""
from rest_framework import serializers

from accounts.models import Department
from core.utils.money import only_ugx
from finance.models import Budget
from finance.services.requisition_ledger import budget_usage


class BudgetUsageMixin(serializers.Serializer):
    """What has been spent from the budget and what is left of it."""
    spent = serializers.SerializerMethodField()
    committed = serializers.SerializerMethodField()
    remaining = serializers.SerializerMethodField()

    def _usage(self, obj):
        if not hasattr(obj, "_usage"):
            obj._usage = budget_usage(obj)
        return obj._usage

    def get_spent(self, obj):
        return f"{self._usage(obj)['spent']:.2f}"

    def get_committed(self, obj):
        return f"{self._usage(obj)['committed']:.2f}"

    def get_remaining(self, obj):
        return f"{self._usage(obj)['remaining']:.2f}"


class BudgetListSerializer(BudgetUsageMixin, serializers.ModelSerializer):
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
            "spent", "committed", "remaining",
            "status", "status_display",
            "created_at",
        ]


class BudgetDetailSerializer(BudgetUsageMixin, serializers.ModelSerializer):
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
            "spent", "committed", "remaining",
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
    amount = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=0)
    currency = serializers.CharField(required=False, default="UGX", validators=[only_ugx])
    period_start = serializers.DateField()
    period_end = serializers.DateField()
    department = serializers.PrimaryKeyRelatedField(
        queryset=Department.objects.all(), required=False, allow_null=True,
    )
    notes = serializers.CharField(required=False, allow_blank=True)

    def validate(self, attrs):
        if attrs["period_end"] < attrs["period_start"]:
            raise serializers.ValidationError(
                {"period_end": "Must be on or after period_start."},
            )
        return attrs