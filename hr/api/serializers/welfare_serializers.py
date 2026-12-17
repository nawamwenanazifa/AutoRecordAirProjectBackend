"""
hr/api/serializers/welfare_serializers.py
=========================================

Employee types, HR settings, PAYE bands, payroll runs and leave
recording. Payroll figures are classified like salary structures: the
views gate them behind hr.view_salary / hr.pay_salaries.
"""
from rest_framework import serializers

from core.constants.choices import Nationality, PaymentMethod
from hr.constants import LeaveType, PayType
from hr.models import EmployeeType, HRSettings, PayeBand, PayrollLine, PayrollRun


class EmployeeTypeSerializer(serializers.ModelSerializer):
    employee_count = serializers.SerializerMethodField()

    class Meta:
        model = EmployeeType
        fields = ["id", "name", "description", "employee_count"]
        read_only_fields = ["id", "employee_count"]

    def get_employee_count(self, obj):
        annotated = getattr(obj, "active_employee_count", None)
        return annotated if annotated is not None else obj.employees.filter(is_active_staff=True).count()


class HRSettingsSerializer(serializers.ModelSerializer):
    updated_by_name = serializers.SerializerMethodField()

    class Meta:
        model = HRSettings
        fields = [
            "nssf_employee_percent", "nssf_employer_percent",
            "official_leave_days", "currency", "updated_at", "updated_by_name",
        ]
        read_only_fields = ["updated_at", "updated_by_name"]

    def validate(self, attrs):
        for key in ("nssf_employee_percent", "nssf_employer_percent"):
            value = attrs.get(key)
            if value is not None and not (0 <= value <= 100):
                raise serializers.ValidationError({key: "Must be between 0 and 100."})
        return attrs

    def get_updated_by_name(self, obj):
        by = obj.updated_by
        return (by.get_full_name() or by.username) if by else None


class PayeBandSerializer(serializers.ModelSerializer):
    nationality_display = serializers.CharField(source="get_nationality_display", read_only=True)

    class Meta:
        model = PayeBand
        fields = ["id", "nationality", "nationality_display", "lower_bound", "upper_bound", "rate_percent"]
        read_only_fields = ["id", "nationality_display"]

    def validate_rate_percent(self, value):
        if not (0 <= value <= 100):
            raise serializers.ValidationError("Must be between 0 and 100.")
        return value

    def validate_lower_bound(self, value):
        if value < 0:
            raise serializers.ValidationError("Cannot be negative.")
        return value


class PayeCalculatorSerializer(serializers.Serializer):
    gross = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=0)
    nationality = serializers.ChoiceField(choices=Nationality.choices, default=Nationality.UGANDAN)


class PayrollPaySerializer(serializers.Serializer):
    employees = serializers.ListField(child=serializers.IntegerField(), allow_empty=False)
    pay_type = serializers.ChoiceField(choices=PayType.choices)
    money_source = serializers.ChoiceField(choices=PaymentMethod.choices)
    period = serializers.CharField(required=False, allow_blank=True, help_text="YYYY-MM; default this month.")
    paid_on = serializers.DateField(required=False)
    notes = serializers.CharField(required=False, allow_blank=True)


class PayrollLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = PayrollLine
        fields = [
            "id", "employee", "employee_name", "employee_type_name", "period",
            "includes_salary", "includes_allowance",
            "gross_salary", "nssf", "paye", "net_salary", "allowance", "amount_paid",
        ]


class PayrollRunListSerializer(serializers.ModelSerializer):
    pay_type_display = serializers.CharField(source="get_pay_type_display", read_only=True)
    money_source_display = serializers.CharField(source="get_money_source_display", read_only=True)
    paid_by_name = serializers.SerializerMethodField()
    employee_count = serializers.IntegerField(source="lines.count", read_only=True)
    expense_reference = serializers.CharField(source="expense.reference_number", read_only=True, default=None)

    class Meta:
        model = PayrollRun
        fields = [
            "id", "reference_number", "period", "pay_type", "pay_type_display",
            "money_source", "money_source_display", "paid_on", "currency",
            "total_gross", "total_nssf", "total_paye", "total_net",
            "total_allowances", "total_paid", "employee_count",
            "expense_reference", "notes", "paid_by_name", "created_at",
        ]

    def get_paid_by_name(self, obj):
        by = obj.paid_by
        return (by.get_full_name() or by.username) if by else None


class PayrollRunDetailSerializer(PayrollRunListSerializer):
    lines = PayrollLineSerializer(many=True, read_only=True)

    class Meta(PayrollRunListSerializer.Meta):
        fields = PayrollRunListSerializer.Meta.fields + ["lines"]


class LeaveRecordSerializer(serializers.Serializer):
    """HR records a leave given to an employee (saved as approved)."""
    user = serializers.IntegerField()
    leave_type = serializers.ChoiceField(choices=LeaveType.choices)
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    reason = serializers.CharField(required=False, allow_blank=True)


__all__ = [
    "EmployeeTypeSerializer",
    "HRSettingsSerializer",
    "LeaveRecordSerializer",
    "PayeBandSerializer",
    "PayeCalculatorSerializer",
    "PayrollLineSerializer",
    "PayrollPaySerializer",
    "PayrollRunDetailSerializer",
    "PayrollRunListSerializer",
]
