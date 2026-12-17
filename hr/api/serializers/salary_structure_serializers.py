"""
hr/api/serializers/salary_structure_serializers.py
==================================================

Three serializers for SalaryStructure.

IMPORTANT: access to these serializers must be gated by CanViewSalary
at the view layer. The serializer itself does not know who is asking;
it only formats the data. If you expose these without the permission,
salary fields leak to unauthorized roles.
"""
from rest_framework import serializers

from hr.models import SalaryStructure


class SalaryStructureListSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source="user.get_full_name", read_only=True)

    class Meta:
        model = SalaryStructure
        fields = [
            "id", "user", "user_name",
            "gross_monthly", "currency", "total_monthly",
            "effective_from", "is_active",
        ]


class SalaryStructureDetailSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source="user.get_full_name", read_only=True)

    class Meta:
        model = SalaryStructure
        fields = [
            "id", "user", "user_name",
            "gross_monthly", "currency",
            "housing_allowance", "transport_allowance", "other_allowances",
            "total_monthly",
            "effective_from", "is_active",
            "notes",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class SalaryStructureCreateSerializer(serializers.Serializer):
    """Input for create_structure service. Creating a new structure
    automatically supersedes the current active one for the same user."""
    user = serializers.IntegerField()
    gross_monthly = serializers.DecimalField(max_digits=14, decimal_places=2)
    currency = serializers.CharField(required=False, allow_blank=True)
    housing_allowance = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False, default=0,
    )
    transport_allowance = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False, default=0,
    )
    other_allowances = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False, default=0,
    )
    effective_from = serializers.DateField(required=False)
    notes = serializers.CharField(required=False, allow_blank=True)


class SalaryStructureUpdateSerializer(serializers.Serializer):
    """Input for update_active_structure service. All fields optional.
    Only active structures may be updated."""
    gross_monthly = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False,
    )
    housing_allowance = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False,
    )
    transport_allowance = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False,
    )
    other_allowances = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False,
    )
    notes = serializers.CharField(required=False, allow_blank=True)